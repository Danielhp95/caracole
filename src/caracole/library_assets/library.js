
(() => {
  "use strict";
  const byId = (id) => document.getElementById(id);
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  };
  // A link pressed that loads another page keeps its tint until that page shows (base.css a[href].pressed): a plain
  // click (the main button, no modifier) that nothing prevented, on a link whose address is another than the page's
  // beyond its fragment, with no download and that opens here (no target, or _self), sets class pressed on it alone
  // (pressLink); every pressed is taken off as a page is shown (pageshow: the page brought back from the browser's
  // cache comes back as it left) and PRESSED_MS after it was set (a link the app answers itself leaves the page where
  // it is). viewer/layers.js and web/guitar.js have the same block, as each page inlines its own scripts.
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
  addEventListener("pageshow", unpress);
  const list = byId("list");
  const masthead = document.querySelector(".masthead.lib");
  // A filter reset's focus: the control of the first line (never the box, which would be search and a keyboard; an
  // artist band's button only if no line has one), one a person can see and press, with no scroll: the list's, or the
  // sites' results' while they take its place. None: unchanged.
  const focusList = () => {
    const seen = (n) => (n.checkVisibility ? n.checkVisibility() : n.offsetParent !== null);
    const where = document.body.classList.contains("searching-all") ? results : list;
    const pick = (sel) => [...where.querySelectorAll(sel)].find((n) => seen(n));
    const first = pick("article.line a[href], article.line button:not(:disabled)") ||
      pick("a[href], button:not(:disabled)");
    if (first) first.focus({ preventScroll: true });
  };
  const input = byId("q");
  const clear = byId("clear");
  const leave = byId("leave");  // the ← at the box's left: out of the search (backFromSearch)
  const barStatus = byId("bar-status");
  const barCounts = byId("bar-counts");  // beside it, the marks of what each site found (drawCounts)
  const barSaid = barStatus.parentElement;
  const results = byId("results");
  const found = byId("found");
  const sort = byId("sort");
  const count = byId("count");
  // Filter, beside the search, and the panel it opens in the search bar (body.html): the songs' Status, what they have
  // something for, their Key.
  const filterButton = byId("filter");
  const panel = byId("filter-panel");
  const statusButtons = Array.from(panel.querySelectorAll("[data-show]"));
  const instChips = Array.from(panel.querySelectorAll("[data-inst]"));
  const modeButtons = Array.from(panel.querySelectorAll("[data-mode]"));
  const libraryView = byId("library-view");
  const progLine = byId("prog");

  let data;
  try {
    data = JSON.parse(byId("songs").textContent);
  } catch (err) {
    list.appendChild(el("p", "empty", "Song list unreadable. Run caracole todo to write it again."));
    return;
  }
  const songs = Array.isArray(data.songs) ? data.songs : [];
  const table = data.fold && typeof data.fold === "object" ? data.fold : {};
  const own = Object.prototype.hasOwnProperty;
  // A Chinese song's title and its artist's name in the characters the sheet viewer shows Chinese in: the choice it
  // keeps for every page (localStorage), Simplified when there is none to read; each card's hanzi
  // (library_page.py), by the name. Searching is the same either way: it folds the two scripts.
  let traditional = false;
  try {
    traditional = localStorage.getItem("caracole-viewer-hanzi") === "traditional";
  } catch (err) { /* no storage: Simplified, as the viewer starts */ }
  const shownName = (s, text) => {
    const names = s && s.hanzi && typeof s.hanzi === "object" ? s.hanzi[traditional ? "traditional" : "simplified"]
      : null;
    return names && typeof names === "object" && own.call(names, String(text)) ? String(names[String(text)]) : text;
  };
  const listOf = (value) => (Array.isArray(value) ? value : []);
  // Served by caracole serve: its forms' token, and the songs it is fetching already. The one place the page tells
  // the two apart: the file on disk has no ``server``, and nor has caracole's Android app's offline copy, which is
  // that file (web/offline_routes.py), so both ask nothing of anyone, wherever they are opened.
  const server = data.server && typeof data.server === "object" ? data.server : null;
  const busy = new Set(listOf(server && server.busy).map(Number));
  const removing = new Set(listOf(server && server.removing).map(Number));
  // A timer of the page's, in ms: its own, unless the tests that drive it on real time set it (WebControls.timers).
  const paced = (name, ms) => {
    const set = server && server.timers && typeof server.timers === "object" ? Number(server.timers[name]) : NaN;
    return set > 0 && set < Infinity ? set : ms;
  };
  // The phone's: while its version and the computer's differ (core.sync.Behind), its Sync carries an accent dot, named
  // for a screen reader; the sheet it opens says why at its top (sync.js), and tells it anew as it compares.
  const appSync = document.getElementById("app-sync");
  const syncBehind = (found) => {
    if (!appSync) return;
    const name = "Sync" + (found ? " · " + String(found.named) : "");
    appSync.classList.toggle("behind", Boolean(found));
    appSync.setAttribute("aria-label", name);
    appSync.title = name;
  };
  syncBehind(server && server.behind && typeof server.behind === "object" ? server.behind : null);

  // The same folding as caracole's normalize.fold: NFKD, no accents, a few letters spelled out, lowercase.
  // An accent is a mark with a canonical combining class (unicodedata.combining), not every \p{Mn}: a Devanagari
  // vowel sign ("ु") has none, and stays, and a few \p{Mc} have one. JavaScript can't read the class, but canonical
  // ordering shows it: a mark with one goes before U+0301 (class 230) when its class is lower, or after U+0334 (1)
  // when it is higher, and one without moves nowhere.
  const classed = new Map();
  const accent = (ch) => {
    if (!classed.has(ch)) {
      const before = "x\u0301" + ch;
      const after = "x" + ch + "\u0334";
      classed.set(ch, /\p{M}/u.test(ch) && (before.normalize("NFD") !== before || after.normalize("NFD") !== after));
    }
    return classed.get(ch);
  };
  const fold = (text) => {
    let out = "";
    for (const ch of String(text).normalize("NFKD")) {
      if (!accent(ch)) out += own.call(table, ch) ? table[ch] : ch;
    }
    return out.toLowerCase();
  };
  // Apostrophes go, as in caracole's keys: "don’t" and "don't" both find "dont" (the search text has every
  // name without punctuation too). Other punctuation is only trimmed off the ends of a word.
  const APOSTROPHES = /['’‘`´ʼ]/g;
  const EDGES = /^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu;
  const term = (word) => word.replace(APOSTROPHES, "").replace(EDGES, "");
  const terms = (folded) => folded.split(/\s+/).map(term).filter(Boolean);
  // Each word in single quotes, each ' written '\'': bash and zsh expand ! even in double quotes.
  const shellQuote = (text) => "'" + String(text).replace(/'/g, "'\\''") + "'";
  // The names a command takes, each quoted, after "--" when one starts with "-" (-M-, an artist): caracole would
  // take it for an option ("No such option: -M"). caracole serve's own command lines always have it.
  const shellNames = (...names) => (names.some((n) => String(n).startsWith("-")) ? "-- " : "") +
    names.map(shellQuote).join(" ");
  const hay = songs.map((s) => String(s.search || ""));
  const inits = songs.map((s) => String(s.initials || ""));  // a title's initials: "wywh" finds Wish You Were Here

  const STATUS_TEXT = { found: "Found", device: "On device", wanted: "Wanted", ignored: "Ignored" };
  const label = (texts, value) => (own.call(texts, value) ? texts[value] : "");
  const SHOWS = {
    all: () => true,
    found: (s) => s.status === "found",
    // On device (the owner's ask of 2026-12-04, docs/superpowers/specs/2026-12-04-filter-on-device.md): a song that
    // holds something this device opens now with no network, as its tiles would (card.js opensHere); never an ignored
    // or removed one. While it is on, a search stays in your songs (goesToSites).
    device: (s) => s.status !== "ignored" && s.status !== "removed" && card.opensHere(s),
    wanted: (s) => s.status === "wanted",
    // Not a song removed since the page loaded, which counts nowhere (counted, below), as found and wanted have it.
    review: (s) => Boolean(s.review) && s.status !== "ignored" && s.status !== "removed",
  };
  const SORTS = ["artist", "title", "recent"];
  // A key is "A minor" or "C" (keys.py); where it came from, as keys.SOURCES says.
  const KEY_SOURCES = { tab: "from the tab", chords: "guessed from the chords", audio: "from the audio" };
  const keyName = (key) => (/ minor$/.test(key) ? key : key + " major");
  const keyText = (s) => "Key " + keyName(String(s.key)) +
    (label(KEY_SOURCES, s.key_source) ? " (" + label(KEY_SOURCES, s.key_source) + ")" : "");
  // Which key a spelling names, as keys.same_key compares them: the tonic's pitch class and the mode, so
  // "F# minor" and "Gb minor" are one key. It reads keys as keys.py writes them, and as typed: "f#m", "bb major".
  const PITCH = { c: 0, d: 2, e: 4, f: 5, g: 7, a: 9, b: 11 };
  const SHIFT = { "": 0, "#": 1, "♯": 1, b: -1, "♭": -1 };
  const MINOR = ["m", "min", "minor"];
  const KEY = /^([a-g])([#♯b♭]?)\s*(m|min|minor|maj|major)?$/i;
  const keyId = (text) => {
    const m = KEY.exec(String(text || "").trim());
    if (!m) return "";
    const pitch = (PITCH[m[1].toLowerCase()] + SHIFT[m[2].toLowerCase()] + 12) % 12;
    return pitch + (MINOR.indexOf((m[3] || "").toLowerCase()) >= 0 ? " minor" : " major");
  };
  // A key typed in the search box: a letter, maybe a sharp or a flat, then the mode ("a minor", "F# major",
  // "bbm"). Its words leave the text search, and it keeps the songs in that key, however they spell it.
  // Written as a chord ("am", "f#m"), it is a word too, so "am" also finds "I Am the Walrus".
  const TYPED_KEY = /(^|[^\p{L}\p{N}])([a-g][#♯b♭]?)(?:\s*(major|minor|maj|min)|(m))(?![\p{L}\p{N}#♯♭])/gu;
  const parseQuery = (query) => {
    const keys = [];
    const either = [];
    const rest = fold(query).replace(TYPED_KEY, (all, before, tonic, mode, chord) => {
      if (chord) either.push({ key: keyId(tonic + chord), word: term(tonic + chord) });
      else keys.push(keyId(tonic + " " + mode));
      return before + " ";
    });
    const words = terms(rest);
    // A query whose every word trims to nothing ("!!!", "🎸🎸", a band's whole name) is its text as typed, folded and
    // trimmed, matched against the names as written (typedMatch); spaces alone are no query.
    const typed = !words.length && !keys.length && !either.length ? fold(query).trim().replace(/\s+/g, " ") : "";
    return { keys, either, words, typed };
  };
  // Whether a key alone is typed ("a minor", not "am"): it filters your songs alone, as the sites' indexes know no
  // keys. With other words beside it ("canon in d major") it is a title's words too, and the sites are searched.
  const keyed = (text) => {
    const query = parseQuery(text);
    return query.keys.length > 0 && !query.words.length && !query.either.length;
  };
  const normal = (text) => String(text).trim().replace(/\s+/g, " ");
  // Whether the sites can be searched for what is typed: words, and no key. Served, they are searched as you type
  // once there is enough to search: three letters or digits, two with a Chinese character, as /api/search looks
  // nowhere for fewer.
  const sitesCan = (text) => Boolean(normal(text)) && !keyed(text);
  const HAN = /\p{Script=Han}/u;
  const typedEnough = (text) => (normal(text).match(/[\p{L}\p{N}]/gu) || []).length >= (HAN.test(text) ? 2 : 3);
  const searchesAsYouType = (text) => Boolean(server) && sitesCan(text) && typedEnough(text);
  // The id of the YouTube video a link names, as youtube_urls.video_id_from_url reads one (watch?v=, youtu.be/,
  // /shorts/, /embed/, /live/, /v/, on www, m or music, with or without its scheme; its other parameters, pp= or si=,
  // don't matter); "" for anything else. A pasted link is a song to add, not words to search (linkMode).
  const YT_HOST = /^(?:(?:www|m|music)\.)?youtube\.com$/;
  const YT_ID = /^[A-Za-z0-9_-]{11}$/;
  const youtubeVideo = (text) => {
    const t = String(text || "").trim();
    if (!t || /\s/.test(t) || (/^[a-z][a-z0-9+.-]*:/i.test(t) && !/^https?:\/{2}/i.test(t))) return "";
    const bare = t.replace(/^https?:\/{2}/i, "").split("#")[0];
    const cut = bare.search(/[/?]/);
    const host = (cut < 0 ? bare : bare.slice(0, cut)).toLowerCase();
    const rest = cut < 0 ? "" : bare.slice(cut);
    const ask = rest.indexOf("?");
    const raw = ask < 0 ? rest : rest.slice(0, ask);
    const path = raw.replace(/\/+$/, "");
    let id = "";
    if (host === "youtu.be") id = raw.replace(/^\/+|\/+$/g, "");
    else if (YT_HOST.test(host)) {
      const m = path.match(/^\/(?:shorts|embed|live|v)\/([A-Za-z0-9_-]{11})$/);
      id = m ? m[1] : path === "/watch" && ask >= 0 ? new URLSearchParams(rest.slice(ask + 1)).get("v") || "" : "";
    }
    return YT_ID.test(id) ? id : "";
  };
  // The Ultimate Guitar page a link names, as ug_urls.read_link reads one (a tab's page, /tab/{id} or
  // /tab/{artist}/{song}-{type}-{id}, or an artist's, /artist/{name}_{id} or /artist/{id}, on www, tabs, the bare domain
  // or a language edition's, with or without its scheme; its query and fragment don't matter): its kind, the page's
  // path (caracole asks for a tab's on tabs, an artist's on www: the server's ``url``) and the type a slugged tab names;
  // null for anything else, a link with words or spaces around it among them (UG_SPACE, ug_urls.SPACES: neither trim's
  // nor \s's). A pasted link is no query (linkMode).
  const UG_SPACE = "\\u0000-\\u0020\\u007f-\\u00a0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000\\ufeff";
  const UG_EDGES = new RegExp("^[" + UG_SPACE + "]+|[" + UG_SPACE + "]+$", "gu");
  const UG_SPACED = new RegExp("[" + UG_SPACE + "]", "u");
  const UG_HOST = /^(?:(?:www|tabs|[a-z]{2})\.)?ultimate-guitar\.com$/;
  const UG_TAB = /^\/tab\/(?:[^/]+\/)?(?:[^/]*-)?\p{Nd}+$/u;
  const UG_SLUGGED = /^\/tab\/[^/]+\/([^/]+)-\p{Nd}+$/u;
  const UG_ARTIST = /^\/artist\/(?:[^/?#]+_)?\p{Nd}+$/u;
  const UG_TYPES = ["guitar-pro", "chords", "tabs", "bass", "ukulele", "power", "official", "video", "musescore", "drums"];
  const ugLink = (text) => {
    const t = String(text || "").replace(UG_EDGES, "");
    if (!t || UG_SPACED.test(t)) return null;
    const scheme = /^[a-z][a-z0-9+.-]*:\/{2}/i.exec(t);
    if (scheme && !/^https?:\/{2}$/i.test(scheme[0])) return null;
    const bare = (scheme ? t.slice(scheme[0].length) : t).split("#")[0];
    const cut = bare.search(/[/?]/);
    const host = (cut < 0 ? bare : bare.slice(0, cut)).toLowerCase();
    const rest = cut < 0 ? "" : bare.slice(cut);
    const ask = rest.indexOf("?");
    const path = (ask < 0 ? rest : rest.slice(0, ask)).replace(/\/+$/, "");
    if (!UG_HOST.test(host)) return null;
    if (UG_TAB.test(path)) {
      const slug = UG_SLUGGED.exec(path);
      const type = slug ? UG_TYPES.find((x) => slug[1] === x || slug[1].endsWith("-" + x)) || null : null;
      return { kind: "tab", path, type };
    }
    return UG_ARTIST.test(path) ? { kind: "artist", path, type: null } : null;
  };
  // A link pasted, a video's or a UG page's: its own panel, served (linkMode), and no search.
  const linked = (text) => Boolean(youtubeVideo(text)) || ugLink(text) !== null;
  const songKeys = songs.map((s) => keyId(s.key));
  const writtenNames = songs.map((s) => fold(s.artist || "").replace(/\s+/g, " ") + "\n" +
    fold(s.title || "").replace(/\s+/g, " "));
  // Whether song i matches what is typed: each word in its search text, or its title's initials whole, and
  // each key typed; a query of no letter or digit (``typed``), in its artist or title as written.
  const typedMatch = (query) => (i) =>
    (!query.typed || writtenNames[i].indexOf(query.typed) >= 0) &&
    query.keys.every((k) => songKeys[i] === k) &&
    query.either.every((e) => songKeys[i] === e.key || (e.word && hay[i].indexOf(e.word) >= 0)) &&
    query.words.every((w) => hay[i].indexOf(w) >= 0 || (w.length > 1 && inits[i] === w));
  // Each song's progressions (progressions.py: a section's cycle in numerals, its key the same in every key and
  // rotation, "I V vi IV"), and the catalogue's names by key: a progression the catalogue names stands for every
  // progression of that name (the pop progression read in C major, and in A minor), as caracole search reads it.
  const CATALOGUE = data.catalogue && typeof data.catalogue === "object" ? data.catalogue : {};
  const progName = (key) => (own.call(CATALOGUE, key) ? String(CATALOGUE[key]) : "");
  const progsOf = (s) => listOf(s && s.progressions).filter((p) => p && typeof p.key === "string" && p.key);
  const progFits = (key) => {
    const name = progName(key);
    return (p) => p.key === key || (name !== "" && progName(p.key) === name);
  };
  const playsProg = (s, key) => progsOf(s).some(progFits(key));
  const progLabel = (key) => String(key).trim().split(/\s+/).join("–");
  // An address's progression as its key, as harmony.progression_key makes one of numerals given by their roots: "vi IV
  // I V", "vi–IV–I–V" and "IV I V vi IV I V vi" are all "I V vi IV", "bVII" is "♭VII".
  const progKeyOf = (text) => {
    const cycle = String(text).split(/[\s,–—-]+/).filter(Boolean).map((n) => n.replace(/^b/, "♭").replace(/^#/, "♯"))
      .filter((n, i, all) => i === 0 || n !== all[i - 1]);
    while (cycle.length > 1 && cycle[0] === cycle[cycle.length - 1]) cycle.pop();
    const n = cycle.length;
    let period = n;
    for (let p = 1; p < n; p++) {
      if (n % p === 0 && cycle.every((x, i) => x === cycle[i % p])) {
        period = p;
        break;
      }
    }
    const once = cycle.slice(0, period);
    let best = once;
    for (let i = 1; i < once.length; i++) {
      const turned = once.slice(i).concat(once.slice(0, i));
      const at = turned.findIndex((x, j) => x !== best[j]);
      if (at >= 0 && turned[at] < best[at]) best = turned;
    }
    return best.join(" ");
  };
  // A progression in numerals: its name when that is numerals ("ii–V–I", whose key is "I ii V"), else its key's.
  const progNumerals = (key) => {
    const name = progName(key);
    return name && progKeyOf(name) === key ? name : progLabel(key);
  };
  // "I–V–vi–IV, the pop progression"; "ii–V–I", whose name is its numerals.
  const progSaid = (key) => {
    const said = progNumerals(key);
    const name = progName(key);
    return name && name !== said ? said + ", " + name : said;
  };

  const compare = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
  // Each key the library has, its spellings together ("F# / Gb minor"), with how many songs it has. Its commonest
  // spelling stands for it in the address (``key=``), and its tonic for the tonic in the Filter panel.
  const keyGroups = new Map();
  songs.forEach((s, i) => {
    if (!songKeys[i]) return;
    const group = keyGroups.get(songKeys[i]) || { spellings: new Map(), n: 0 };
    group.spellings.set(String(s.key), (group.spellings.get(String(s.key)) || 0) + 1);
    group.n += 1;
    keyGroups.set(songKeys[i], group);
  });
  for (const [id, group] of keyGroups) {
    const spelled = Array.from(group.spellings.keys())
      .sort((a, b) => group.spellings.get(b) - group.spellings.get(a) || compare(a, b));
    group.value = spelled[0];
    group.name = spelled.map((k) => k.replace(/ minor$/, "")).join(" / ") + id.replace(/^\d+/, "");
  }
  const keyGroup = (spelling) => keyGroups.get(keyId(spelling));
  // The Filter panel's Key: a mode (major or minor), a tonic (a pitch class, 0 for C), or both, an exact key. Its
  // twelve tonics in circle-of-fifths order, each named as the page names keys: as the library spells the key in the
  // mode chosen (in either, with none chosen), else as the circle does, in a minor key the way minor keys are spelt.
  const MODES = ["major", "minor"];
  const CIRCLE = [0, 7, 2, 9, 4, 11, 6, 1, 8, 3, 10, 5];
  const NAMED = { major: ["C", "D♭", "D", "E♭", "E", "F", "F♯", "G", "A♭", "A", "B♭", "B"],
    minor: ["C", "C♯", "D", "E♭", "E", "F", "F♯", "G", "G♯", "A", "B♭", "B"] };
  const signed = (text) => String(text).replace(/([A-G])#/g, "$1♯").replace(/([A-G])b/g, "$1♭");
  const tonicName = (pc, mode) => {
    const groups = (mode ? [mode] : ["major", "minor"]).map((m) => keyGroups.get(pc + " " + m)).filter(Boolean)
      .sort((a, b) => b.n - a.n);
    return groups.length ? signed(groups[0].value.replace(/ minor$/, "")) : NAMED[mode || "major"][pc];
  };
  // A key's name in words: "A minor", "F♯ / G♭ minor", "G major".
  const keyNamed = (pc, mode) => (keyGroups.has(pc + " " + mode) ? signed(keyGroups.get(pc + " " + mode).name)
    : tonicName(pc, mode) + " " + mode);
  const pitchOf = (i) => (songKeys[i] ? Number(songKeys[i].split(" ")[0]) : -1);
  const modeOf = (i) => (songKeys[i] ? songKeys[i].split(" ")[1] : "");
  const order = songs.map((_, i) => i);
  const sortedBy = (first, second) => order.slice().sort((i, j) =>
    compare(String(songs[i][first]), String(songs[j][first])) ||
    compare(String(songs[i][second]), String(songs[j][second])) || i - j);
  const ORDERS = {
    artist: sortedBy("sortArtist", "sortTitle"),
    title: sortedBy("sortTitle", "sortArtist"),
    recent: order.slice().sort((i, j) =>
      compare(String(songs[j].added || ""), String(songs[i].added || "")) || (songs[j].id || 0) - (songs[i].id || 0)),
  };
  // The colours the page offers as chips (progressions.colours_table: each one's name and "often heard as"), each
  // song's among them (its ``colours``, base ids), and every other colour's name and why it is no chip (``noChip``),
  // which #colour= typed by hand says.
  const tableOf = (value) => (value && typeof value === "object" && !Array.isArray(value) ? value : {});
  const COLOUR_CHIPS = tableOf(data.colours);
  const NO_CHIP = tableOf(data.noChip);
  const entryOf = (table, id) => (own.call(table, id) && table[id] && typeof table[id] === "object" ? table[id] : null);
  const chipOf = (id) => entryOf(COLOUR_CHIPS, id);
  const colourName = (id) => {
    const c = chipOf(id) || entryOf(NO_CHIP, id);
    return c && typeof c.name === "string" ? c.name : String(id);
  };
  const coloursOf = (s) => listOf(s && s.colours).filter((c) => typeof c === "string" && chipOf(c));
  // Where in a song the progression or colour searched for plays (the spec's 1A): its parts, ``[at, name]``, in the
  // song's order, each place once. Under ``state.prog``, those of every item playsProg matches (``parts``, each item's
  // places); under ``state.colour``, the song's ``colourParts`` of it; under a likeness or none, none. A place that is
  // no whole number, or a name no text, is none (a record of an older caracole has no part: Review Focus 1).
  const lensPartsOf = (s) => {
    let found = [];
    if (state.prog) {
      for (const p of progsOf(s).filter(progFits(state.prog))) found = found.concat(listOf(p.parts));
    } else if (state.colour) {
      const by = tableOf(s && s.colourParts);
      found = own.call(by, state.colour) ? listOf(by[state.colour]) : [];
    }
    const at = new Map();
    for (const p of found) {
      if (Array.isArray(p) && Number.isInteger(p[0]) && p[0] >= 0 && typeof p[1] === "string" && !at.has(p[0])) {
        at.set(p[0], [p[0], p[1]]);
      }
    }
    return Array.from(at.values()).sort((a, b) => a[0] - b[0]);
  };
  // The parts in words: "Every part" where they are all the song's (``count``, its partCount); up to three names
  // ("Verse 1 · Verse 2 · Outro"); more, the first two and how many else ("Verse 1 · Chorus +2").
  const partsWords = (parts, count) => {
    const names = parts.map((p) => p[1]);
    if (names.length && names.length === count) return "Every part";
    return names.length > 3 ? names.slice(0, 2).join(" · ") + " +" + (names.length - 2) : names.join(" · ");
  };
  // What was found, as the sheet's address says it (``lens``): a colour's name, or the progression filter's own
  // numerals, never its catalogue name.
  const lensWords = () => (state.colour ? colourName(state.colour) : state.prog ? progNumerals(state.prog) : "");
  // The sheet's page at its parts (``places``, in the song's order), opened at ``at``, one of them (the first is left
  // unsaid), and what was found: "sheet.html#parts=0,1,3&part=1&lens=Axis".
  const sheetAddress = (href, places, at, words) => href + "#parts=" + places.join(",") +
    (at === places[0] ? "" : "&part=" + at) + "&lens=" + encodeURIComponent(words);
  // Similar songs (the spec's "similar to this song", its first step alone): each song's grams, the cyclic runs of 2
  // and 3 steps of each of its progressions' ``steps`` (the key-free intervals, "2m 8M 7M 7M") of two steps or more
  // (a one-chord section's one step makes no song like another), a song with fewer than 2 none; a gram's weight
  // log(N / the songs that have it), N the songs with grams; a song's likeness to another the sum of the weights of
  // the grams they share. similar(i): the 12 likest, each above 0, ties by title. Worked out here, never stored: once
  // until a job's card data or a removal changes the songs (forgetLikeness).
  let gramsAll = null;
  const weights = new Map();
  const gramsOf = (s) => {
    const grams = new Set();
    for (const p of progsOf(s)) {
      const t = typeof p.steps === "string" ? p.steps.trim().split(/\s+/).filter(Boolean) : [];
      if (t.length < 2) continue;
      for (let k = 0; k < t.length; k++) {
        const two = t[k] + " " + t[(k + 1) % t.length];
        grams.add(two);
        grams.add(two + " " + t[(k + 2) % t.length]);
      }
    }
    return grams.size >= 2 ? grams : null;
  };
  const gramsAt = (i) => {
    if (!gramsAll) {
      gramsAll = songs.map(gramsOf);
      const df = new Map();
      const n = gramsAll.filter(Boolean).length;
      for (const grams of gramsAll) if (grams) for (const g of grams) df.set(g, (df.get(g) || 0) + 1);
      for (const [g, d] of df) weights.set(g, Math.log(n / d));
    }
    return gramsAll[i] || null;
  };
  const SIMILAR_SHOWN = 12;
  // Whether a card offers its Similar songs: not since the bug hunt of 2026-12-09, which judged them poor on the
  // owner's songs (a few long sheets, sharing many common grams, fill most songs' top five: the sum is not
  // normalised for a song's length). The weights are left as they are; #like= typed by hand still shows them. Off,
  // a card works out no likeness as it is drawn.
  const SIMILAR_OFFERED = false;
  const likeness = new Map();  // song index -> its similar songs, worked out once
  const similar = (i) => {
    if (likeness.has(i)) return likeness.get(i);
    const mine = i >= 0 ? gramsAt(i) : null;
    const scored = [];
    if (mine) {
      songs.forEach((s, j) => {
        const theirs = j === i ? null : gramsAt(j);
        if (!theirs || s.status === "removed") return;
        let score = 0;
        for (const g of theirs) if (mine.has(g)) score += weights.get(g);
        score = Math.round(score * 1e9) / 1e9;  // a tie stays one, whatever order the weights were summed in
        if (score > 0) scored.push({ j, score });
      });
    }
    scored.sort((a, b) => b.score - a.score || compare(String(songs[a.j].sortTitle || ""),
      String(songs[b.j].sortTitle || "")) || a.j - b.j);
    const found = scored.slice(0, SIMILAR_SHOWN).map((x) => x.j);
    likeness.set(i, found);
    return found;
  };
  // The songs changed (a job's card data, a removal): every song's grams, the weights and the likeness worked out
  // again when next asked for, and the #like= song's set with them (likeShown).
  const forgetLikeness = () => {
    gramsAll = null;
    weights.clear();
    likeness.clear();
    likeShown = null;
  };
  const songByIdentity = (identity) => (identity ? songs.findIndex((s) => String(s.identity || "") === identity) : -1);

  // Where each file came from (icons.py): its site's own icon, inlined as a data: URI, else its lettered
  // badge; a glyph for the audio model and the inbox. Each is named for a screen reader: "from LaCuerda".
  const ICONS = data.icons && typeof data.icons === "object" ? data.icons : {};
  // ROWS_SCRIPT's (a site's song's artist searches for them, as a line's name does); and a song's card (card.js), drawn
  // with them.
  const rowKit = caracoleRows(ICONS, { searchArtist: (name) => searchFor(name) });
  const { sourceMark, glyph, link, resultRow, artistSearch, button, softButton, fetchIcon, searchTile, many, dayLong,
    shortKey, indexLine, titleLine,
    readArtistPage, lacuerdaSearcher, readOutcome, songsOn, meantName, nothingFound, whyUnseen, drawCountMarks,
    countsSaid } = rowKit;
  const card = caracoleCard(ICONS, rowKit);

  // The song has no human sheet, and caracole takes its audio from YouTube (youtube_fetch.py): where
  // that stands, and on a line of its own the video its audio came from, named by its title (the owner's pick of
  // 2026-12-04), which a finger held on copies (viewer/hold.js).
  // The video its auto sheet's chords were heard from, a line of the card's About; none: null.
  // ``heard`` (library_page.py): a newer video's audio, its chords still to work out, is the note's to say.
  const chordsVideo = (s) => (s.auto === true && s.youtube && s.youtube.heard === true && s.youtube.video &&
    typeof s.youtube.video === "object" ? s.youtube.video : null);
  const youtubeNote = (s) => {
    if (!s.youtube || typeof s.youtube.text !== "string" || chordsVideo(s)) return null;
    const note = el("p", "youtube", s.youtube.text);
    if (s.youtube.video && typeof s.youtube.video === "object") {
      note.appendChild(document.createElement("br"));
      note.appendChild(link(s.youtube.video, null, true));
    }
    return note;
  };
  // A wanted song whose sheet you picked on LaCuerda, not fetched yet: a link to its page (said alike on a phone, which
  // has no nightly run).
  const lacuerdaNote = (s) => {
    if (!s.lacuerda || typeof s.lacuerda !== "object" || !/^https:[/][/]/i.test(String(s.lacuerda.href || ""))) return null;
    const note = el("p", "note lacuerda-pick", "Your pick, not fetched yet: ");
    note.appendChild(link(s.lacuerda, null, true));
    note.appendChild(document.createTextNode("."));
    return note;
  };
  const hidden = (name, value) => {
    const field = el("input");
    field.setAttribute("type", "hidden");
    field.setAttribute("name", name);
    field.setAttribute("value", String(value));
    return field;
  };
  // A song's form for caracole serve: it posts to ``action`` with the server's token, the song's id and its identity
  // key, so that an id the library gave another song since the page was made does nothing to that one (the server
  // answers 409: web/app.py ``same_song``). Without JavaScript it posts as a form.
  const songForm = (cls, action, s) => {
    const form = el("form", cls);
    form.setAttribute("method", "post");
    form.setAttribute("action", action);
    form.appendChild(hidden("csrf", String(server.csrf || "")));
    form.appendChild(hidden("song", Number(s.id)));
    if (s.identity) form.appendChild(hidden("identity", String(s.identity)));
    return form;
  };
  // Sent by the page's script, the form leaves the page where it is: "Sending" on the song's own line (the
  // focus on it, as ``go``, its button, waits), then the request's line, which takes the form's place (``track``);
  // a refusal, or a server that doesn't answer, says so there, and ``go`` can be pressed again. ``viewOf``: the
  // job in the server's answer (its ``job``; a lookup's is its ``view``). ``holder``: what holds the form and its
  // opener (the card's Make a sheet, whose dialog it is in), where the focus counts as the form's; ``before``, what
  // goes first as it is sent (that dialog closed, so the line can take the focus).
  const postInPlace = (form, go, s, viewOf, holder, before) => {
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const had = (holder || form).contains(document.activeElement);
      if (before) before();
      const item = itemOf(form);  // its line, the card in the pane or not
      const line = progressIn(item);  // in the page before its first words, so they are read out
      showLine(line, { line: { tone: "queued", text: "Sending" } });
      if (had) focusOn(line);  // a disabled button would drop it
      go.disabled = true;
      send(form).then((answer) => {
        const view = answer.ok && answer.body && (viewOf ? viewOf(answer.body) : answer.body.job);
        if (!view || typeof view !== "object") {
          go.disabled = false;
          showLine(progressIn(item), failure(answer));
          return;
        }
        if (item && !isOwn(s, item)) spots.set(Number(view.id), item);
        track(view);  // its line takes the form's place
      }, () => {
        go.disabled = false;
        showLine(progressIn(item), UNREACHABLE);
      });
    });
  };
  // A wanted song's Fetch now, the download icon on its line (rows.js fetchIcon): caracole serve queues a fetch of this
  // song alone. Nothing is sent before it is pressed.
  const fetchForm = (s) => {
    const form = songForm("fetch", "/fetch", s);
    const go = fetchIcon("Fetch " + String(s.title) + " by " + String(s.artist));
    go.title = "Fetch: ask UG for this song";
    form.appendChild(go);
    postInPlace(form, go, s);
    return form;
  };
  // A song you have, looked up again now (POST /lookup with its id: one caracole get, its sheet first), as the lookup
  // page's Fetch again and its LaCuerda row's Get it again post it: with ``lacuerda``, that LaCuerda sheet kept, as
  // caracole get --lacuerda keeps it. Under its line's chevron, served alone; a refusal says why on the line. ``icon``:
  // a glyph before its words.
  const lookupForm = (s, label, aria, title, lacuerda, icon) => {
    const form = songForm("again", "/lookup", s);
    if (lacuerda) form.appendChild(hidden("lacuerda", lacuerda));
    const go = el("button", "btn small", label);
    if (icon) go.prepend(glyph(icon));
    go.type = "submit";
    go.setAttribute("aria-label", aria);
    go.title = title;
    form.appendChild(go);
    postInPlace(form, go, s, (body) => body.view);
    return form;
  };
  // A sheet from a YouTube video (web/youtube_routes.py), in a song's Make a sheet (``makeSheet``), served: for a song
  // not ignored and with no purchase linked (the data's ``youtubeSheet``; a human sheet no matter since the owner's
  // choice of 2026-12-04, the auto sheet made beside it), the video's address and Make sheet, or Make auto chords
  // beside a sheet (POST /youtube with the song: caracole youtube --sheet, its audio, its lyrics, its chords, its PDF),
  // which posts in place, the song's line then saying how it goes; none while a request of the song waits or runs.
  // Where this caracole makes none (``server.youtube``: no auto-chords, no model files, no yt-dlp, or YouTube off),
  // none: the request form says why, once, rather than every card of a song with no sheet. ``row``: its Make a sheet,
  // which holds its dialog; ``before``, that dialog closed as the form is sent.
  const YOUTUBE = server && server.youtube && typeof server.youtube === "object" ? server.youtube : null;
  const offersVideo = (s) => Boolean(YOUTUBE && YOUTUBE.ok === true && s.youtubeSheet === true && idle(s));
  // A song not ignored, with no request of its own waiting or running and no removal: what its card can ask for.
  const idle = (s) => {
    const id = Number(s.id);
    const asked = jobOfSong(id);
    return s.status !== "ignored" && !(removing.has(id) || busy.has(id) || (asked && isActive(asked)));
  };
  const youtubeSheet = (s, row, before, beside) => {
    const form = songForm("youtube-sheet", "/youtube", s);
    const label = el("label", "f");
    label.appendChild(el("span", null, "From a YouTube video"));
    const field = el("input");
    field.name = "youtube";
    field.required = true;
    field.maxLength = 600;
    field.autocomplete = "off";
    field.spellcheck = false;
    field.setAttribute("inputmode", "url");
    field.placeholder = "Paste a YouTube link";
    label.appendChild(field);
    const go = el("button", "btn primary", beside ? "Make auto chords" : "Make sheet");
    go.type = "submit";
    go.setAttribute("aria-label", (beside ? "Make auto chords of " : "Make the sheet of ") + String(s.title) +
      " by " + String(s.artist) + " from this video");
    form.append(label, go);
    postInPlace(form, go, s, null, row, before);
    return form;
  };
  // A sheet from an audio file of yours (web/audio_routes.py), served where this caracole makes chords
  // (``server.audio.ok``): the bar's "+" and a dropped file (below, ``openAudio``), and in a song's Make a sheet,
  // under From a YouTube video, Choose an audio file for a song not ignored, read from what its card carries (a purchase
  // or YouTube's audio is no matter: the file replaces it; nor a human sheet, the auto sheet made beside it, the owner's
  // choice of 2026-12-04). It closes Make a sheet's dialog
  // (``before``, which gives the opener back) and opens the file chooser for that song, then the "+"'s dialog, the
  // song's names shown and not to edit; its Make sheet posts this form (POST /audio with the song, its identity and the
  // upload's id) in place, the song's line then saying how it goes. Its Only keep it posts it too, with ``keep``: the
  // file is the song's recording from then on, and nothing is made. A caracole that makes no chords still takes one so
  // (``server.audio.limit`` over 0: ``keepRecording``).
  const AUDIO = server && server.audio && typeof server.audio === "object" &&
    (server.audio.ok === true || Number(server.audio.limit) > 0) ? server.audio : null;
  const MAKES = Boolean(AUDIO && AUDIO.ok === true);
  // A video's sound too, where it can be taken out (``video_limit``: none on a computer with no ffmpeg).
  const VIDEOS = Boolean(AUDIO && Number(AUDIO.video_limit) > 0);
  const A_FILE = VIDEOS ? "an audio or video file" : "an audio file";
  let openAudio = null;  // (song, form): the chooser for a song's card; set once the dialog is made
  const HUMAN = ["sheet.txt", "sheet.pdf"];
  const hasSheet = (s) => listOf(s.files).some((f) => f && HUMAN.indexOf(f.name) >= 0);  // a human sheet of its own
  const offersFile = (s) => Boolean(AUDIO && openAudio && idle(s));
  const audioSheet = (s, row, before, beside) => {
    const form = songForm("audio-sheet", "/audio", s);
    form.append(hidden("upload", ""), hidden("keep", ""));
    const go = el("button", "btn", "Choose " + A_FILE);
    go.prepend(glyph("score"));
    go.type = "button";
    go.setAttribute("aria-label", (beside ? "Make auto chords of " : "Make the sheet of ") + String(s.title) +
      " by " + String(s.artist) + " from " + A_FILE);
    go.addEventListener("click", () => openAudio(s, form, before()));
    form.appendChild(go);
    postInPlace(form, go, s, null, row);
    return form;
  };
  // The sheet from the recording the song has (its card's ``recording``: POST /audio with ``linked``), first in its Make
  // a sheet, until its auto chords were heard in it (``heard``); never from the app's copy of the computer's (``on``).
  const offersOwn = (s) => Boolean(MAKES && s.recording && s.recording.here === true &&
    typeof s.recording.on !== "string" && typeof s.recording.heard !== "string" && idle(s));
  const ownSheet = (s, row, before, beside) => {
    const form = songForm("own-sheet", "/audio", s);
    form.appendChild(hidden("linked", "1"));
    const go = el("button", "btn", "Use its recording");
    go.prepend(glyph("play"));
    go.type = "submit";
    go.title = String(s.recording.name);
    go.setAttribute("aria-label", (beside ? "Make auto chords of " : "Make the sheet of ") + String(s.title) +
      " by " + String(s.artist) + " from its recording");
    form.appendChild(go);
    postInPlace(form, go, s, null, row, before);
    return form;
  };
  // Where this caracole makes no chords, a file is a song's recording alone, to play along with its sheet.
  const keepRecording = (s) => {
    const form = songForm("audio-sheet", "/audio", s);
    form.append(hidden("upload", ""), hidden("keep", ""));
    const go = cardRow(el("button"), "play", s.recording ? "Another recording" : "Add a recording");
    go.type = "button";
    go.title = "A recording of " + String(s.title) + " by " + String(s.artist) + ", from " + A_FILE;
    go.setAttribute("aria-label", go.title);
    go.addEventListener("click", () => openAudio(s, form, go));
    form.appendChild(go);
    postInPlace(form, go, s);
    return form;
  };
  // A song's card makes a sheet by one row (the owner's pick of 2026-12-04, option C): Make a sheet, the line under it
  // naming what it offers: its own recording (``offersOwn``), a video (``offersVideo``), an audio file (``offersFile``);
  // pressed, a dialog (``dialog.audio-sheet.make-sheet``: a sheet from the bottom on a phone, a box from 720 px, as the
  // "+"'s) holding Use its recording, "or", the video's field and Make sheet, "or", Choose an audio file, those there
  // are, and what the sheet is made of. It is a step of
  // the page's history while it is open (``{ make: 1 }``, with search's marker in search mode), so Back closes it, as
  // ×, Escape and a form sent do. In the card, so that each form's line is its song's (``itemOf``). A song that has a
  // sheet (``hasSheet``) gets its auto chords beside it (the owner's choice of 2026-12-04): the row Make auto chords,
  // its line "Beside its sheet, from …", the dialog "Auto chords for <title>", its button Make auto chords; after the
  // song's own tiles, as every song's row is (cardFor).
  let makingSheet = null;  // the dialog open, {dialog, close}: popstate closes it
  const sheetWords = () => {
    // The lyrics heard from the audio only where a sheet hears them (``server.transcribe.hears``: this caracole
    // transcribes and [autochords] transcribe is on, never the phone); on a CPU alone, the time says so
    // (``server.transcribe.time``).
    const hears = Boolean(server && server.transcribe && server.transcribe.hears === true);
    const slow = hears && String(server.transcribe.time || "").indexOf("half an hour") >= 0;
    return "Chords from the audio, lyrics from the lyrics sites" + (hears ? ", else heard from the audio" : "") +
      ". A few minutes." + (slow ? " (up to half an hour when they're heard)" : "");
  };
  const makeSheet = (s) => {
    const ways = [offersOwn(s) && ["its recording", ownSheet], offersVideo(s) && ["YouTube", youtubeSheet],
      offersFile(s) && ["a file", audioSheet]].filter(Boolean);
    if (!ways.length) return null;
    if (!MAKES && ways[0][1] === audioSheet) return keepRecording(s);
    const beside = hasSheet(s);
    const from = ways.map(([name]) => name).join(", ").replace(/, ([^,]*)$/, " or $1");
    const row = el("div", "make-sheet");
    const open = el("button", "make-open");
    open.type = "button";
    open.setAttribute("aria-haspopup", "dialog");
    const plus = el("span", "make-plus");
    plus.setAttribute("aria-hidden", "true");
    plus.appendChild(glyph("plus"));
    const words = el("span", "make-words");
    words.append(el("span", "make-name", beside ? "Make auto chords" : "Make a sheet"),
      el("span", "make-from", beside ? "Beside its sheet, from " + from : "From " + from));
    open.append(plus, words);
    const dialog = el("dialog", "audio-sheet make-sheet");
    const head = el("h2", "audio-head", (beside ? "Auto chords for " : "Make the sheet of ") + String(s.title));
    head.id = "make-head-" + Number(s.id);
    dialog.setAttribute("aria-labelledby", head.id);
    const shut = el("button", "make-close");
    shut.type = "button";
    shut.setAttribute("aria-label", "Close");
    shut.appendChild(glyph("close"));
    const top = el("div", "make-top");
    top.append(head, shut);
    const body = el("div", "make-body");
    dialog.append(el("div", "grab"), top, body);
    row.append(open, dialog);
    let stepped = false;  // its history entry, taken back as it closes by itself
    const close = (fromBack) => {
      if (makingSheet && makingSheet.dialog === dialog) makingSheet = null;
      if (dialog.open) dialog.close();
      document.documentElement.classList.remove("sheet-open");
      const back = stepped && !fromBack;
      stepped = false;
      if (back) history.back();
      return open;
    };
    ways.forEach(([, way], n) => {
      if (n) body.appendChild(el("p", "make-or", "or"));
      body.appendChild(way(s, row, () => close(false), beside));
    });
    body.appendChild(el("p", "hint make-hint", sheetWords()));
    open.addEventListener("click", () => {
      if (dialog.open || !dialog.isConnected) return;
      if (!window.matchMedia("(min-width: 720px)").matches) document.documentElement.classList.add("sheet-open");
      dialog.showModal();
      makingSheet = { dialog, close };
      try {
        const entry = { make: 1 };
        if (document.body.classList.contains("search-mode")) {
          entry.search = (Number(history.state && history.state.search) || 0) + 1;
        }
        history.pushState(entry, "", location.href);
        stepped = true;
      } catch (err) {
        stepped = false;  // no step: × and Escape close it, Back leaves as it would
      }
      const field = dialog.querySelector("input[name=youtube]");
      (field || dialog.querySelector(".make-body button") || shut).focus({ preventScroll: true });
    });
    shut.addEventListener("click", () => close(false));
    dialog.addEventListener("cancel", (e) => {  // Escape
      e.preventDefault();
      close(false);
    });
    return row;
  };
  // Its card moved between the pane and its line (the window crossed 1200 px) while it was open: a dialog taken out of
  // the page is modal no more, so it is opened again where it is now, its field as it was; closed where its card is.
  const keepSheetModal = () => {
    const sheet = makingSheet && makingSheet.dialog;
    if (!sheet || !sheet.open || sheet.matches(":modal")) return;
    if (!sheet.isConnected || !sheet.parentElement.checkVisibility()) {
      makingSheet.close(false);
      return;
    }
    sheet.removeAttribute("open");
    sheet.showModal();
  };
  window.addEventListener("popstate", () => {
    if (makingSheet && !(history.state && history.state.make)) makingSheet.close(true);
  });
  // The bar's "+" (``#add-audio``, before Filter; where this caracole makes chords) and its hidden chooser
  // (``#audio-file``), made here alone, so the file on disk shows neither; and the dialog
  // (``dialog#audio-sheet``, a sheet from the bottom on a phone). A file chosen, or dropped on the Library, is sent at
  // once (POST /audio/upload, its bytes as application/octet-stream, the form token in its header; a card's with its
  // song and identity, so the answer's song is that one: XHR, for its progress, "Uploading “…” · 3.1 of 8.4 MB", the
  // count for the eye alone, the live region saying only that it begins and how it ends; Cancel aborting it); then
  // what it is and the song it names, Artist and Title filled with that guess (a card's song: its names, not to edit),
  // the library's song, and what the file replaces as its audio; Make sheet, through ``sendRequest`` as the request
  // form (POST /audio with the upload's id and the names), or the card's form in place; Only keep it, for a song of the
  // library's (``keep``: the song's recording, no sheet made); Cancel, or Escape, drops the
  // file (POST /audio/drop). A refusal says the server's words, with Choose another file; a file dropped on the dialog
  // is a new choice. A file past ``server.audio.limit`` is refused unsent, in the route's words (``too_big``). Of
  // several files only the first is sent, and the dialog says so.
  const holdsFiles = (e) => Boolean(e.dataTransfer) && Array.from(e.dataTransfer.types || []).indexOf("Files") >= 0;
  // The served page never lets a drop load another page in its place: a file dropped where nothing takes it (another
  // tab's panel, the bar), which the browser would open in the tab, the library page gone, is taken and nothing done
  // with it; and so is a link or text dropped outside a field, which a browser loads as an address. Into a field (the
  // search box, the request form's) a drop is the browser's own, which inserts its text. Who takes a drop (the
  // Library, the "+"'s dialog) prevents it first; this one hears it last, on the document.
  const editable = (node) => Boolean(node && node.closest && node.closest("input, textarea, [contenteditable]"));
  const keepDrops = () => {
    document.addEventListener("dragover", (e) => {
      if (e.defaultPrevented || (!holdsFiles(e) && editable(e.target))) return;
      e.preventDefault();
      if (e.dataTransfer) e.dataTransfer.dropEffect = "none";
    });
    document.addEventListener("drop", (e) => {
      if (e.defaultPrevented || (!holdsFiles(e) && editable(e.target))) return;
      e.preventDefault();
    });
  };
  function audioDialog(sendRequest) {
    const tools = byId("tools");
    const filter = byId("filter");
    const plus = el("button", "tool", "+");
    plus.type = "button";
    plus.id = "add-audio";
    plus.setAttribute("aria-label", "Make a sheet from " + A_FILE);
    plus.title = "Make a sheet from " + A_FILE;
    plus.setAttribute("aria-haspopup", "dialog");
    if (MAKES) tools.insertBefore(plus, filter);
    const chooser = el("input");
    chooser.type = "file";
    chooser.id = "audio-file";
    chooser.hidden = true;
    chooser.accept = "audio/*,.mp3,.m4a,.flac,.wav,.ogg,.aif,.aiff" +
      (VIDEOS ? ",video/*,.mp4,.m4v,.mov,.mkv,.webm" : "");
    chooser.tabIndex = -1;
    tools.appendChild(chooser);
    const dialog = el("dialog", "audio-sheet");
    dialog.id = "audio-sheet";
    dialog.setAttribute("aria-labelledby", "audio-head");
    const head = el("h2", "audio-head", MAKES ? "Sheet from " + A_FILE : "A recording to play");
    head.id = "audio-head";
    const line = el("p", "audio-line");
    const said = el("span", "audio-said");  // the live region: an upload's start, its answer or its refusal
    said.setAttribute("aria-live", "polite");
    const count = el("span", "audio-count");  // how far it has gone, for the eye alone
    count.setAttribute("aria-hidden", "true");
    line.append(said, count);
    const note = el("p", "audio-note");
    note.hidden = true;
    const body = el("div", "audio-body");
    const acts = el("div", "audio-acts");
    dialog.append(el("div", "grab"), head, line, note, body, acts);
    document.body.appendChild(dialog);
    const MB = (n) => (n / 1e6).toFixed(1);
    const mins = (seconds) => {
      const t = Math.round(Number(seconds) || 0);
      return Math.floor(t / 60) + ":" + String(t % 60).padStart(2, "0");
    };
    let xhr = null;  // the upload on its way
    let staged = null;  // the upload's id, once the server staged it, until it is made a sheet or dropped
    let target = null;  // a card's song and its form, or null for the "+"
    let opener = plus;
    const button = (text, cls) => {
      const b = el("button", cls || "btn", text);
      b.type = "button";
      return b;
    };
    const drop = () => {
      if (xhr) {
        xhr.abort();
        xhr = null;
      }
      if (staged) {
        fetch("audio/drop", { method: "POST", body: JSON.stringify({ upload: staged }), headers: {
          Accept: "application/json", "Content-Type": "application/json",
          "X-Caracole-Form-Token": String(server.csrf || "") } }).catch(() => null);
        staged = null;
      }
    };
    const close = () => {
      if (dialog.open) dialog.close();
      document.documentElement.classList.remove("sheet-open");
      if (opener && opener.isConnected) opener.focus({ preventScroll: true });
    };
    const cancel = () => {
      drop();
      close();
    };
    const choose = () => chooser.click();
    // Refused: the server's words (or the page's, for a file past the limit), and Choose another file.
    const refuse = (words) => {
      xhr = null;
      said.textContent = words;
      count.textContent = "";
      said.classList.add("refused");
      body.replaceChildren();
      const again = button("Choose another file", "btn primary");
      again.addEventListener("click", choose);
      const no = button("Cancel");
      no.addEventListener("click", cancel);
      acts.replaceChildren(again, no);
      again.focus({ preventScroll: true });
    };
    const field = (label, name, value) => {
      const wrap = el("label", "f");
      wrap.appendChild(el("span", null, label));
      const input = el("input");
      input.name = name;
      input.required = true;
      input.maxLength = 200;
      input.autocomplete = "off";
      input.value = value;
      wrap.appendChild(input);
      return [wrap, input];
    };
    // The upload's answer: what the file is, the song it names, and Make sheet.
    const shown = (answer) => {
      staged = String(answer.upload);
      said.classList.remove("refused");
      said.textContent = String(answer.name) + " · " + String(answer.format) + " · " + mins(answer.duration);
      count.textContent = "";
      const guess = answer.guess && typeof answer.guess === "object" ? answer.guess : {};
      const form = el("form", "audio-form");
      const make = MAKES ? el("button", "btn primary", "Make sheet") : null;
      if (make) make.type = "submit";
      let names = null;
      if (target) {
        form.appendChild(el("p", "audio-names", String(target.s.display)));
      } else {
        const [artistBox, artist] = field("Artist", "artist", String(guess.artist || ""));
        const [titleBox, title] = field("Title", "title", String(guess.title || ""));
        form.append(artistBox, titleBox);
        names = [artist, title];
      }
      // The song the file is for: a card's own (the route answers for the song it was sent with), else the guess's.
      const song = answer.song && typeof answer.song === "object" ? answer.song : null;
      // The file only kept as that song's recording (``keep``): nothing made of it, its sheets as they are.
      const keep = song ? el("button", make ? "btn" : "btn primary", make ? "Only keep it" : "Keep it") : null;
      if (song) {
        keep.type = "submit";
        keep.title = "The recording " + String(song.display) + " plays; no sheet is made now";
        const lib = el("p", "audio-song", "In your library: " + String(song.display));
        if (song.has_sheet) {
          lib.append(" · it has a sheet ");
          if (song.sheet) {
            const open = el("a", null, "Open");
            open.href = String(song.sheet);
            lib.appendChild(open);
          }
        }
        const replaces = { purchase: "This file will replace its bought audio (the file in Music/ stays).",
          youtube: "This file will replace its audio from YouTube.",
          upload: "This file will replace the file you gave it before." }[song.audio];
        form.appendChild(lib);
        if (replaces) form.appendChild(el("p", "audio-replaces", replaces));
        // Its sheet the song's own: nothing to make while the names are its, and nothing to keep once they aren't.
        if (names) {
          const as = names.map((n) => n.value);
          const fit = () => {
            const same = names.every((n, k) => n.value === as[k]);
            make.disabled = Boolean(song.has_sheet) && same;
            keep.disabled = !same;
          };
          fit();
          for (const n of names) n.addEventListener("input", fit);
        }
      }
      // The lyrics heard from the file only where a sheet hears them (``server.transcribe.hears``, never the phone);
      // on a CPU alone, the time says so (``server.transcribe.time``).
      const hears = Boolean(TRANSCRIBE && TRANSCRIBE.hears === true);
      const slow = hears && String(TRANSCRIBE.time || "").indexOf("half an hour") >= 0;
      form.appendChild(el("p", "hint", !make ? "To play along with, on its sheet." :
        "Chords from the file; lyrics from the lyrics sites" + (hears ? ", else heard from it" : "") + ". " +
        (slow ? "A few minutes, up to half an hour when they're heard." : "A few minutes.") +
        (keep ? " Or only keep it, to play along with." : "")));
      const no = button("Cancel");
      no.addEventListener("click", cancel);
      const bar = el("div", "audio-acts");
      bar.append(...[make, keep, no].filter(Boolean));
      form.appendChild(bar);
      acts.replaceChildren();
      body.replaceChildren(form);
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        const upload = staged;
        staged = null;  // the job's now: no drop as the dialog closes
        const was = target;
        const only = keep !== null && e.submitter === keep;
        close();
        if (was && was.form.isConnected) {
          was.form.elements.namedItem("upload").value = upload;
          was.form.elements.namedItem("keep").value = only ? "1" : "";
          was.form.requestSubmit();
          return;
        }
        const fields = new URLSearchParams({ csrf: String(server.csrf || ""), upload });
        const [artist, title] = names ? names.map((n) => String(n.value || "").trim().replace(/\s+/g, " "))
          : [String(was.s.artist), String(was.s.title)];
        const of = was ? was.s : only ? song : null;  // the library's song it is for, else the names typed
        if (only) fields.set("keep", "1");
        if (of) {
          fields.set("song", String(Number(of.id)));
          if (of.identity) fields.set("identity", String(of.identity));
        } else {
          fields.set("artist", artist);
          fields.set("title", title);
        }
        sendRequest(artist, title, () => postTo("audio", fields));
      });
      (names ? names[1] : make || keep).focus({ preventScroll: true });
    };
    // A file to send: the dialog opened (or kept open: Choose another file), the one before let go.
    const begin = (file, of = 1) => {
      drop();
      said.classList.remove("refused");
      count.textContent = "";
      body.replaceChildren();
      note.hidden = of < 2;
      note.textContent = of < 2 ? "" : "Only the first file is used: " + String(file.name || "audio") + ".";
      if (!dialog.open) {
        if (!window.matchMedia("(min-width: 720px)").matches) document.documentElement.classList.add("sheet-open");
        dialog.showModal();
      }
      const no = button("Cancel");
      no.addEventListener("click", cancel);
      acts.replaceChildren(no);
      const video = VIDEOS && (/^video\//.test(file.type) || /\.(mp4|m4v|mov|mkv|webm)$/i.test(String(file.name)));
      const limit = Number(video ? AUDIO.video_limit : AUDIO.limit) || 0;
      if (limit && file.size > limit) {
        refuse(String((video ? AUDIO.video_too_big : AUDIO.too_big) || "That file is too big."));
        return;
      }
      const name = String(file.name || "audio");
      said.textContent = "Uploading “" + name + "”";
      count.textContent = " · 0.0 of " + MB(file.size) + " MB";
      no.focus({ preventScroll: true });
      const sending = new XMLHttpRequest();
      xhr = sending;
      const asked = new URLSearchParams({ name });
      if (target) {  // a card's: the answer says that song's audio, whatever the file names
        asked.set("song", String(Number(target.s.id)));
        if (target.s.identity) asked.set("identity", String(target.s.identity));
      }
      sending.open("POST", "audio/upload?" + asked.toString());
      // A browser sends a File as its own type (audio/mpeg), which a bytes route refuses: the bytes, as bytes.
      sending.setRequestHeader("Content-Type", "application/octet-stream");
      sending.setRequestHeader("Accept", "application/json");
      sending.setRequestHeader("X-Caracole-Form-Token", String(server.csrf || ""));
      // A video's bytes are all sent: its sound is taken out of it before the answer. Its last progress says so, as
      // Firefox gives the upload's load only with the answer.
      let sent = false;
      const allSent = () => {
        if (xhr !== sending || sent) return;
        sent = true;
        said.textContent = "Taking the sound out of “" + name + "”";
        count.textContent = "";
      };
      sending.upload.onprogress = (e) => {
        if (xhr !== sending || sent) return;
        if (video && e.lengthComputable && e.loaded >= e.total) {
          allSent();
          return;
        }
        count.textContent = " · " + MB(e.loaded) + " of " + MB(e.lengthComputable ? e.total : file.size) + " MB";
      };
      if (video) sending.upload.onload = allSent;
      sending.onload = () => {
        if (xhr !== sending) return;
        xhr = null;
        let answer = null;
        try {
          answer = JSON.parse(sending.responseText);
        } catch (err) {
          answer = null;
        }
        if (sending.status === 200 && answer && typeof answer.upload === "string") {
          if (dialog.open) shown(answer);
          else {  // closed meanwhile: let go of it
            staged = answer.upload;
            drop();
          }
        } else {
          refuse((answer && answer.error) || "caracole serve answered " + sending.status + ".");
        }
      };
      sending.onerror = () => {
        if (xhr === sending) refuse("No answer from caracole serve. Is it running?");
      };
      sending.send(file);
    };
    chooser.addEventListener("change", () => {
      const file = chooser.files && chooser.files[0];
      const of = chooser.files ? chooser.files.length : 0;
      chooser.value = "";  // the same file chosen again is a change too
      if (file) begin(file, of);
    });
    plus.addEventListener("click", () => {
      target = null;
      opener = plus;
      choose();
    });
    openAudio = (s, form, go) => {
      target = { s, form };
      opener = go;
      choose();
    };
    dialog.addEventListener("cancel", (e) => {  // Escape: Cancel
      e.preventDefault();
      cancel();
    });
    // A file dropped on the Library, while it shows: the dialog, with it, for the "+"; on the dialog open, a new
    // choice for whom it is open. Anywhere else the page's guard (``keepDrops``) keeps the browser from opening it.
    const dropped = (e) => (e.dataTransfer && e.dataTransfer.files ? e.dataTransfer.files : []);
    const takes = (where, ok, fresh) => {
      where.addEventListener("dragover", (e) => {
        if (!holdsFiles(e) || !ok()) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = "copy";
      });
      where.addEventListener("drop", (e) => {
        const files = dropped(e);
        if (!files.length || !ok()) return;
        e.preventDefault();
        if (fresh) {
          target = null;
          opener = plus;
        }
        begin(files[0], files.length);
      });
    };
    if (MAKES) takes(libraryView, () => !dialog.open && libraryView.checkVisibility(), true);
    takes(dialog, () => dialog.open, false);
  }
  // Lyrics transcribed from a song's audio (web/transcribe_routes.py), on a song's card, served: for a song offered
  // one (``server.transcribe.songs``: its audio from YouTube, every lyrics site missed) where this caracole transcribes
  // (``server.transcribe.ok``), Transcribe the lyrics and how long it takes here (POST /transcribe with the song:
  // caracole transcribe, its words heard, its chords made again over them), which posts in place, the song's line then
  // saying how it goes; none while a request of the song waits or runs, and none once asked for from this page, here
  // or in the Requests tab (``transcribing``, requests.js's form). The songs offered are read again once a song's job
  // is over (``offerAfter``, ``readTranscriptions``: GET /transcribe), so a sheet from a video that found no lyrics
  // offers it at once, a transcription that failed offers it again, and one made meanwhile offers it no more.
  // The owner's word over caracole's, the same way (``overrideOffer``): a song heard to have nothing sung
  // (``server.transcribe.nothing``), or said not sung by you (``unsung``, its hint your word), has Transcribe anyway
  // (``force=1``), one with a transcript kept (``server.transcribe.transcribed``) Not sung: chords only (``none=1``).
  const TRANSCRIBE = server && server.transcribe && typeof server.transcribe === "object" ? server.transcribe : null;
  const TRANSCRIBES = Boolean(TRANSCRIBE && TRANSCRIBE.ok === true);  // only then is the offer read again
  const offeredIn = (body, name) => new Set(body && body.ok === true ? listOf(body[name]).map(Number) : []);
  let transcribable = offeredIn(TRANSCRIBE, "songs");
  let nothingHeard = offeredIn(TRANSCRIBE, "nothing");
  let saidUnsung = offeredIn(TRANSCRIBE, "unsung");
  let unsung = offeredIn(TRANSCRIBE, "transcribed");
  const transcribeHint = () => "From the audio, " + String(TRANSCRIBE.time || "") + ".";
  // No request of the song waits or runs, and it isn't going.
  const freeToAsk = (id) => {
    const asked = jobOfSong(id);
    return !removing.has(Number(id)) && !busy.has(Number(id)) && !(asked && isActive(asked));
  };
  const offersTranscription = (id) => transcribable.has(Number(id)) && freeToAsk(id);
  const transcribing = (id) => transcribable.delete(Number(id));
  const offeredAny = (id) => transcribable.has(id) || nothingHeard.has(id) || saidUnsung.has(id) || unsung.has(id);
  // A song that may be offered one once its job is over: its lyrics missing, and a sheet from YouTube for it (not
  // ignored, no purchase: its card's ``youtubeSheet``), or an auto sheet (a purchase's), as a sheet from a video or a
  // transcription leaves it.
  const mayBeOffered = (s) => Boolean(s) && typeof s === "object" && s.lyrics === "missing" &&
    (s.youtubeSheet === true || s.auto === true);
  const songById = (id) => (byIndex.has(Number(id)) ? songs[byIndex.get(Number(id))] : arrived.get(Number(id)) || null);
  // A song's card made again where it was made already (open, or opened once), its offer as it is now; one never opened
  // is made with it when it opens.
  const cardAgain = (id) => {
    const i = byIndex.get(Number(id));
    if (i === undefined || !lines.has(i)) return;
    const made = cardOf(lines.get(i));
    if (made && made.childElementCount) lines.set(i, refill(lines.get(i), lineFor(songs[i])));
  };
  // GET /transcribe: the songs offered one as the served page would have them now (library_page.transcribe_member),
  // where this caracole transcribes; one read at a time, one more after it when asked meanwhile. Each song whose offer
  // changed has its card made again, and the Requests tab hears it ("caracole:transcribe"), for its requests.
  let transcribeAsking = false;
  let transcribeAgain = false;
  const readTranscriptions = () => {
    if (!TRANSCRIBES) return;
    if (transcribeAsking) {
      transcribeAgain = true;
      return;
    }
    transcribeAsking = true;
    fetch("transcribe", {
      cache: "no-store",
      headers: { Accept: "application/json", "X-Caracole-Form-Token": String(server.csrf || "") },
    }).then((r) => (r.ok ? r.json() : null)).catch(() => null).then((body) => {
      transcribeAsking = false;
      if (body && typeof body === "object") {
        const changed = new Set();
        const differ = (was, now) => {
          for (const id of now) if (!was.has(id)) changed.add(id);
          for (const id of was) if (!now.has(id)) changed.add(id);
          return now;
        };
        transcribable = differ(transcribable, offeredIn(body, "songs"));
        nothingHeard = differ(nothingHeard, offeredIn(body, "nothing"));
        saidUnsung = differ(saidUnsung, offeredIn(body, "unsung"));
        unsung = differ(unsung, offeredIn(body, "transcribed"));
        for (const id of changed) cardAgain(id);
        if (changed.size) document.dispatchEvent(new CustomEvent("caracole:transcribe"));
      }
      if (transcribeAgain) {
        transcribeAgain = false;
        readTranscriptions();
      }
    });
  };
  // A song's job over (``view``, its card as it is now): the offer read again when it may have changed for the song.
  const offerAfter = (view) => {
    const id = view.songId === null || view.songId === undefined ? null : Number(view.songId);
    if (!TRANSCRIBES || view.kind !== "song" || id === null) return;
    const s = view.card && typeof view.card === "object" ? view.card : songById(id);
    if (offeredAny(id) || mayBeOffered(s)) readTranscriptions();
  };
  // The Requests tab's request of a song over, one this page may not follow (asked on another device): by its name.
  const requestOver = (display) => {
    if (!TRANSCRIBES) return;
    const s = songs.find((x) => x && String(x.display) === String(display)) ||
      Array.from(arrived.values()).find((x) => x && String(x.display) === String(display));
    if (s && (offeredAny(Number(s.id)) || mayBeOffered(s))) readTranscriptions();
  };
  // The song a request of the Requests tab names (``display``) when it is offered one now, its card; else null.
  const offeredSong = (display) => {
    for (const id of transcribable) {
      const s = songById(id);
      if (s && String(s.display) === String(display) && offersTranscription(id)) return s;
    }
    return null;
  };
  // Where this caracole hears no words (``server.transcribe.ok`` false: the phone's page), a song with a chords-only
  // auto sheet and no lyrics found has one hint line in its place, ``server.transcribe.why`` as it is, no button: the
  // phone's says where they can be heard (the computer, from its own audio of the song).
  const heardElsewhere = (s) => {
    const why = TRANSCRIBE && !TRANSCRIBES && typeof TRANSCRIBE.why === "string" ? TRANSCRIBE.why : "";
    if (!why || s.auto !== true || s.lyrics !== "missing" || s.status === "ignored") return null;
    return el("p", "hint transcribe-elsewhere", why);
  };
  const transcribeOffer = (s) => {
    if (!TRANSCRIBES) return heardElsewhere(s);
    if (!offersTranscription(s.id)) return null;
    const form = songForm("transcribe", "/transcribe", s);
    const go = el("button", "btn small", "Transcribe the lyrics");
    go.type = "submit";
    go.setAttribute("aria-label", "Transcribe the lyrics of " + String(s.title) + " by " + String(s.artist) +
      " from its audio");
    go.title = "Whisper hears the words, and the auto sheet is made again with its chords over them.";
    form.append(go, el("p", "hint", transcribeHint()));
    postInPlace(form, go, s, (body) => {
      transcribing(s.id);
      return body.job;
    });
    return form;
  };
  // The owner's word over caracole's on a song's card, served: Transcribe anyway for a song heard to have nothing
  // sung (caracole transcribe --force: its words heard whatever the singing found), Not sung: chords only for one
  // with a transcript kept (--none: the transcript dropped, its sheet made again of its chords alone, that audio never
  // heard again); a song you said isn't sung says so, with Transcribe anyway; posted in place as Transcribe the
  // lyrics is, and gone once asked for.
  const overrideOffer = (s) => {
    const id = Number(s.id);
    const said = saidUnsung.has(id);  // your word, not what was heard
    const anyway = said || nothingHeard.has(id);
    if (!(anyway || unsung.has(id)) || !freeToAsk(id)) return null;
    const form = songForm(anyway ? "transcribe-anyway" : "not-sung", "/transcribe", s);
    form.appendChild(hidden(anyway ? "force" : "none", "1"));
    const hint = el("p", "hint", said ? "You said it isn't sung." : anyway ? "Nothing sung was heard in its audio." :
      "Its words were heard from the audio, unverified.");
    const go = el("button", "btn small", anyway ? "Transcribe anyway" : "Not sung: chords only");
    go.type = "submit";
    go.setAttribute("aria-label", (anyway ? "Transcribe the lyrics of " : "Not sung: make the chords alone of ") +
      String(s.title) + " by " + String(s.artist) + (anyway ? " anyway" : ""));
    go.title = anyway ? "Whisper hears it all the same, and the auto sheet is made again over its words." :
      "Its transcript is dropped, the auto sheet made again of its chords alone, and this audio is never heard again.";
    form.append(hint, go);
    postInPlace(form, go, s, (body) => {
      nothingHeard.delete(id);
      saidUnsung.delete(id);
      unsung.delete(id);
      return body.job;
    });
    return form;
  };
  // A song's lyrics looked up under another name (web/lyrics_routes.py), on its card, served where the data says so
  // (``server.lyricsSearch``: caracole serve's alone): ``lyricsPanel``, for a song not ignored with no request of it
  // waiting or running, in what needs you, above Transcribe the lyrics (the lyrics sites before Whisper), for a song
  // with no lyrics found (a row, "Lyrics not found" and Search manually, which opens it), else folded right under its
  // foot. Opened, it reads GET /api/lyrics/search once (no site asked):
  // its Artist and Title are the name last asked (``[lyrics]``' ``as``), else the song's own, and the song's last
  // search is listed, a row a record. Only its Search, pressed (or Enter in its fields), sends POST /lyrics/search:
  // never as the card opens, as you type, or by a timer. While the search waits and runs (a job of no song's, followed
  // on /api/jobs) its line says the sites are asked, the button waits, and once it is over the panel reads the GET
  // again and draws its answer, its words the route's (the page's own are its controls' and the search's progress):
  // the search's last line, the name it asked under (``asked``), its rows (the best fit first, "Best fit"; the record you picked
  // "In use"), what each site that listed nothing said (a site that failed or waited, never "nothing found"). Each row
  // of a search still pickable has Use these lyrics (POST /lyrics/pick with its record), the record in use Clear the
  // pick (POST /lyrics/clear), as has a record picked that gave no lyrics (``picked_why``); both posted in place, the
  // panel then gone and the song's line following the job, a refusal said in the panel; once that job is over the card
  // is drawn again from the song, and the transcription offers read again. A search it followed over, the GET is read
  // with the song's card (``card=1``): a song the search asked anew (missing, pending now under the name, said in the
  // route's ``lyrics_note``) has its card drawn again, the focus where it was in the panel, and the offers read again.
  const LYRICS_SEARCH = Boolean(server && server.lyricsSearch === true);
  const lyricsSite = (site) => String(own.call(ICONS, site) && ICONS[site] && ICONS[site].name || site);
  const whose = (name) => name + (/s$/.test(name) ? "'" : "'s");
  const lyricsSearches = new Map();  // song id -> the search this page asked for, until it is over: {url, named, said}
  const lyricsPanels = new Map();  // song id -> its panel drawn last (each card made again draws another)
  const lyricsJobs = new Set();  // the picks and clears the panels queued: the offers read again once one is over
  // Each search this page asked for followed on /api/jobs until it is over, whatever panel shows it meanwhile.
  const followSearch = (id) => {
    const asked = lyricsSearches.get(id);
    if (!asked || asked.following) return;
    asked.following = true;
    let misses = 0;
    const ended = (job) => {
      lyricsSearches.delete(id);
      const panel = lyricsPanels.get(id);
      if (panel) panel.searched(job);
    };
    const tick = () => fetch(asked.url, { cache: "no-store", headers: { Accept: "application/json" } })
      .then((r) => (r.ok ? r.json() : null))
      .then((job) => {
        if (!job || typeof job !== "object" || !job.active) {
          ended(job && typeof job === "object" ? job : null);
          return;
        }
        misses = 0;
        const panel = lyricsPanels.get(id);
        if (panel) panel.searching(asked, job.state);
        setTimeout(tick, POLL);
      }, () => {
        misses += 1;
        if (misses >= MISSES) ended(null);
        else setTimeout(tick, POLL);
      });
    tick();
  };
  // A button that waits (a search on its way, a pick being sent) stays focusable, so a press from the keyboard leaves
  // the focus where it was: aria-disabled, and its handler refusing the press.
  const busyWith = (b, on) => {
    if (on) b.setAttribute("aria-disabled", "true");
    else b.removeAttribute("aria-disabled");
  };
  const isBusy = (b) => b.getAttribute("aria-disabled") === "true";
  const lyricsPanel = (s, missing) => {
    const id = Number(s.id);
    if (!LYRICS_SEARCH || s.status === "ignored" || s.status === "removed" || !freeToAsk(id)) return null;
    const panel = el("details", "lyrics-search" + (missing ? " lyrics-missing" : ""));
    // A song with no lyrics: a row, "Lyrics not found" muted and Search manually at its right (the owner's pick of
    // 2026-12-04, option B), the fields under it once pressed; a song with lyrics, its fold.
    const summary = el("summary");
    if (!missing) {
      const ico = el("span", "row-ico");
      ico.appendChild(glyph("lyrics"));
      summary.append(ico, el("span", "row-name", "Lyrics under another name"));
    }
    if (missing) {
      const manual = el("span", "lyrics-manual");
      manual.append(glyph("search"), document.createTextNode("Search manually"));
      summary.append(el("span", "lyrics-none", "Lyrics not found"), document.createTextNode(" "), manual);
    }
    const why = el("div", "actions");
    why.hidden = true;
    const again = el("p", "hint lyrics-note");  // the route's words for a song asked anew under the name
    again.hidden = true;
    const form = songForm("link-form", "/lyrics/search", s);
    let typed = false;  // a field you typed in keeps what you typed, whatever the GET answers
    const field = (name, label, value) => {
      const box = el("label", "f");
      box.appendChild(el("span", null, label));
      const input = el("input");
      input.name = name;
      input.required = true;
      input.maxLength = 200;
      input.autocomplete = "off";
      input.spellcheck = false;
      input.value = String(value || "");
      input.addEventListener("input", () => { typed = true; });
      box.appendChild(input);
      form.appendChild(box);
      return input;
    };
    const artist = field("artist", "Artist", s.artist);
    const title = field("title", "Title", s.title);
    const go = el("button", "btn small", "Search");
    go.type = "submit";
    go.setAttribute("aria-label", "Search LRCLIB, Megalobiz and AZLyrics for the lyrics under this name");
    go.title = "Asks the three lyrics sites now, a few requests; nothing changes until you take one of them.";
    form.appendChild(go);
    const said = el("p", "lyrics-said");  // a live region, in the page empty: each change read out once
    said.setAttribute("role", "status");
    const asked = el("p", "hint");
    asked.hidden = true;
    const list = el("ol", "vrows");
    list.setAttribute("aria-label", "What the lyrics sites list under that name");
    list.hidden = true;
    const notes = el("div");  // the search's own lines of the sites that listed none, each a muted line
    notes.hidden = true;
    panel.append(summary, why, form, said, asked, again, list, notes);
    const say = (text) => {
      if (said.textContent !== text) said.textContent = text;
    };
    // A pick or a clear, posted in place: the panel goes, the song's line follows the job (the focus on it, from a
    // control of the panel); refused, it says why, the focus where it was.
    const postHere = (one, button) => {
      one.addEventListener("submit", (e) => {
        e.preventDefault();
        if (isBusy(button)) return;
        busyWith(button, true);
        say("Sending");
        send(one).then((answer) => {
          busyWith(button, false);
          const view = answer.ok && answer.body && answer.body.job;
          if (!view || typeof view !== "object") {
            say(failure(answer).line.text);
            return;
          }
          lyricsJobs.add(Number(view.id));
          const item = itemOf(panel);
          const had = panel.contains(document.activeElement);
          if (item && !isOwn(s, item)) spots.set(Number(view.id), item);
          const line = item ? progressIn(item) : null;
          if (had && line) focusOn(line);  // before the panel goes, so the focus is never on nothing
          panel.hidden = true;
          track(view);
        }, () => {
          busyWith(button, false);
          say(UNREACHABLE.line.text);
        });
      });
    };
    const clearForm = (label) => {
      const one = songForm("lyrics-clear", "/lyrics/clear", s);
      const b = el("button", "btn small", "Clear the pick");
      b.type = "submit";
      b.setAttribute("aria-label", label);
      b.title = "The record you picked is let go, and the sites are asked under the name again.";
      one.appendChild(b);
      postHere(one, b);
      return one;
    };
    // A record as the drawer's version rows show a version (card.css .vrow): its site, Best fit or In use, then its
    // line as the route words it (``facts``: "Artist - Title · album · 4:31, audio 3:45 · timed"), then its button.
    const rowOf = (row, search, picked) => {
      const inUse = picked !== null && String(row.record) === picked;
      const li = el("li", "vrow" + (inUse ? " cur" : ""));
      li.dataset.record = String(row.record);
      const site = lyricsSite(String(row.site));
      const where = li.appendChild(el("span", "ver"));
      const mark = sourceMark(String(row.site));
      if (mark) where.appendChild(mark);
      where.appendChild(document.createTextNode(site));
      const marks = li.appendChild(el("span", "stars"));
      if (row.best) marks.appendChild(el("b", null, "Best fit"));
      if (inUse) {
        const used = marks.appendChild(el("span", "inuse"));
        used.append(glyph("check"), document.createTextNode("In use"));
      }
      const by = String(row.artist || "");
      li.appendChild(el("span", "note", String(row.facts || "")));  // the route's words, the command's line
      const acts = li.appendChild(el("span", "vbtns"));
      const of = String(row.title || "") + (by ? " by " + by : "");
      if (inUse) {
        acts.appendChild(clearForm("Clear the pick of " + whose(site) + " lyrics for " + String(s.title)));
      } else if (search.pickable === true) {
        const one = songForm("lyrics-pick", "/lyrics/pick", s);
        one.appendChild(hidden("record", String(row.record)));
        const b = el("button", "btn small", "Use these lyrics");
        b.type = "submit";
        b.setAttribute("aria-label", "Use " + whose(site) + " " + (row.timed ? "timed" : "plain") + " lyrics of " + of);
        b.title = "They become the song's lyrics, and its auto sheet is made again over them.";
        one.appendChild(b);
        postHere(one, b);
        acts.appendChild(one);
      }
      return li;
    };
    // What GET /api/lyrics/search answered, drawn with its words as given; ``ended``, the state of the search this
    // panel just followed, if any.
    const draw = (body, ended) => {
      if (!typed && body.as && typeof body.as === "object") {
        artist.value = String(body.as.artist || "");
        title.value = String(body.as.title || "");
      }
      const picked = typeof body.picked === "string" && body.picked ? body.picked : null;
      const note = typeof body.picked_note === "string" ? body.picked_note : "";
      why.replaceChildren();
      why.hidden = !note;
      if (note) {
        why.appendChild(el("p", "note", note));
        why.appendChild(clearForm("Clear the pick of the record " + picked + " for " + String(s.title)));
      }
      const search = body.search && typeof body.search === "object" ? body.search : null;
      const rows = search ? listOf(search.rows).filter((r) => r && typeof r === "object") : [];
      list.replaceChildren(...rows.map((row) => rowOf(row, search, picked)));
      list.hidden = !rows.length;
      notes.replaceChildren(...(search ? listOf(search.notes) : []).filter((n) => n && typeof n.line === "string")
        .map((n) => {
          const line = el("p", "hint", n.line);
          line.dataset.state = String(n.state || "");
          return line;
        }));
      notes.hidden = !notes.childNodes.length;
      asked.textContent = search && typeof search.asked === "string" ? search.asked : "";
      asked.hidden = !asked.textContent;
      again.textContent = typeof body.lyrics_note === "string" ? body.lyrics_note : "";
      again.hidden = !again.textContent;
      if (ended !== undefined) {
        say(ended === "done" && search && typeof search.line === "string" ? String(search.line) :
          "The search didn't run to its end: the Journal says why.");
      } else if (search && typeof search.line === "string" && !lyricsSearches.has(id)) {
        say(String(search.line));
      }
      panel.dataset.read = "1";
      // A search over may have asked the song anew (its lyrics missing, now pending under the name): the card drawn
      // again from the song as it is now, the focus where it was in the panel, and the offers read again.
      if (ended !== undefined && body.card && typeof body.card === "object") {
        if (String(body.card.lyrics) !== String(s.lyrics)) {
          songAgain(body.card);
          summarize();
          tallyChips();
        }
        readTranscriptions();
      }
    };
    let read = false;
    const readIt = (ended) => {
      read = true;
      const q = new URLSearchParams({ song: String(id) });
      if (s.identity) q.set("identity", String(s.identity));
      if (ended !== undefined) q.set("card", "1");
      fetch("api/lyrics/search?" + q.toString(), { cache: "no-store", headers: { Accept: "application/json" } })
        .then((r) => r.json().catch(() => null).then((body) => ({ ok: r.ok, status: r.status, body })))
        .then(({ ok, status, body }) => {
          if (ok && body && typeof body === "object") draw(body, ended);
          else say(failure({ status, body }).line.text);
        }, () => say(UNREACHABLE.line.text));
    };
    const api = {
      searching: (on, state) => {
        busyWith(go, true);
        const doing = state === "running" ? "Asking" : "Waiting to ask";
        say(on.said || doing + " LRCLIB, Megalobiz and AZLyrics under “" + on.named + "”");
      },
      searched: (job) => {
        busyWith(go, false);
        if (panel.isConnected) readIt(job && typeof job.state === "string" ? job.state : "gone");
      },
    };
    lyricsPanels.set(id, api);
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      if (lyricsSearches.has(id) || isBusy(go)) return;
      busyWith(go, true);
      say("Sending");
      send(form).then((answer) => {
        const b = answer.body;
        if (!answer.ok || !b || typeof b.url !== "string" || !/^[/]api[/]jobs[/]\d+$/.test(b.url)) {
          busyWith(go, false);
          say(failure(answer).line.text);
          return;
        }
        const as = b.as && typeof b.as === "object" ? String(b.as.artist || "") + " - " + String(b.as.title || "") :
          "";
        const on = { url: b.url, named: as, said: typeof b.said === "string" ? b.said : "" };
        lyricsSearches.set(id, on);
        api.searching(on, "queued");
        followSearch(id);
      }, () => {
        busyWith(go, false);
        say(UNREACHABLE.line.text);
      });
    });
    if (lyricsSearches.has(id)) {  // drawn again while its search goes: it says so, and follows it
      api.searching(lyricsSearches.get(id), "running");
      followSearch(id);
    }
    panel.addEventListener("toggle", () => {
      if (panel.open && !read) readIt();
    });
    return panel;
  };
  // The control of a card's lyrics panel that holds the focus (its field, Search, a row's button, its summary), as a
  // selector of the same one in the card drawn again in its place (refill); null for a node out of any panel.
  const lyricsFocus = (node) => {
    const panel = node && node.closest ? node.closest("details.lyrics-search") : null;
    if (!panel) return null;
    if (node.name === "artist" || node.name === "title") return "input[name=" + node.name + "]";
    const row = node.closest("li[data-record]");
    if (row) return "li[data-record=\"" + CSS.escape(row.dataset.record) + "\"] button";
    if (node.closest("form.link-form")) return "form.link-form button";
    return "summary";
  };
  // The focus given back there once the card is drawn again (its panel opened for a control inside it, folded now),
  // else to the panel's summary, else to the line's chevron: never left on nothing.
  const lyricsRefocus = (item, at) => {
    if (!at) return;
    const shown = cardOf(item);
    const panel = shown ? shown.querySelector("details.lyrics-search:not([hidden])") : null;
    if (panel && panel.contains(document.activeElement)) return;
    const node = panel ? panel.querySelector(at) : null;
    if (node && at !== "summary" && !panel.open) panel.open = true;
    for (const next of [node, panel && panel.querySelector("summary"), chevronOf(item)]) {
      if (!next) continue;
      next.focus({ preventScroll: true });
      if (document.activeElement === next) return;
    }
  };
  // The LaCuerda sheet of each song of yours that the bar's search found (a LaCuerda row of it with chords, which
  // mergeSites folds into its line), by song id: its line offers it until the page is loaded again.
  const lacuerdaFound = new Map();
  // The LaCuerda sheet a song could be looked up with: your pick on LaCuerda, else the best one caracole met for it
  // (the data's ``lacuerdaSheet``), else the one the search found; none when its sheet is LaCuerda's already.
  const lacuerdaOf = (s) => {
    if (listOf(s.files).some((f) => f && f.name === "sheet.txt" && f.source === "lacuerda")) return "";
    const url = String(s.lacuerdaSheet || lacuerdaFound.get(Number(s.id)) || "");
    return /^https:[/][/]/i.test(url) ? url : "";
  };
  // Under a song's chevron, served: Look everything up again, for a song with its sheet (a wanted one has Fetch now), and Use
  // LaCuerda's sheet, when LaCuerda has one of it that its sheet tile's drawer doesn't list with its own Use
  // (card.js lacuerdaInDrawer: one way each); neither for an ignored song, nor while a request of it waits or runs
  // (its line says how that goes, and the line is drawn again once it is over).
  // A row of a card's sections: ``go``, a button, as wide as the card, its glyph (``icon``) and its name.
  const cardRow = (go, icon, name) => {
    const ico = el("span", "row-ico");
    ico.appendChild(glyph(icon));
    go.className = "card-row";
    go.replaceChildren(ico, el("span", "row-name", name));
    return go;
  };
  // Look everything up again, a row of Find or make; Use LaCuerda's sheet a row of the sheet tile's drawer
  // (``lacuerda``: { href, from }, the card pass of 2026-12-01).
  const againActions = (s) => {
    if (s.status === "ignored") return null;
    const names = String(s.title) + " by " + String(s.artist);
    const box = el("div", "actions again");
    if (s.status === "found") {
      const form = lookupForm(s, "", "Look everything up again for " + names, "Ask the sites again", "");
      cardRow(form.querySelector("button"), "refresh", "Look everything up again");
      box.appendChild(form);
    }
    // A UG version you chose (a [pin]) outranks a LaCuerda sheet: none here then, the default row's Use the way.
    const lacuerda = s.versions && s.versions.pinned ? "" : lacuerdaOf(s);
    const extra = lacuerda && !card.lacuerdaInDrawer(s, lacuerda)
      ? { href: lacuerda, from: s.lacuerdaSheet === lacuerda ? "your pick" : "found by your search" } : null;
    return { again: box.childNodes.length ? box : null, lacuerda: extra };
  };
  // A wanted song caracole fetch would refuse until its match is settled: a button that says so, and does nothing.
  const reviewFirst = (cls) => {
    const held = el("button", cls, "Review first");
    held.type = "button";
    held.disabled = true;
    held.title = "Settle the match with caracole review, then fetch.";
    return held;
  };
  // Every line's "Remove", under its chevron: one tap counts down REMOVE_WAIT seconds on the song's own line,
  // "Removing in 5 s · Undo", with what goes (the server's answer to the question, ``removal.brief``), and sends
  // nothing else meanwhile; then the removal, whose line the song's follows to Removed, never leaving the page.
  // Undo stops it. Without JavaScript the form posts, and caracole serve asks on a page of its own, whose answers
  // go back to the library as you left it (`back`: the address after #, its search, filters and sort).
  // What moves the page under a finger (a removal's card closing as it is sent, its line leaving) waits while a
  // pointer is down and 400 ms after the last let go (its click, a second tap), while a finger is on the screen (a
  // touch that pans the list fires pointercancel at once: its touches are counted apart) and while the page scrolls
  // (a fling goes on after the finger leaves: SCROLL_SETTLE ms with no scroll, or its scrollend), PRESS_MOST at most
  // from when the move fell due. A pointer or a touch the page never hears end (the system took it, the app sent
  // away, a mouse held as the window lost the focus) is let go of on blur, a hidden page and lostpointercapture, and
  // the wait has its bound all the same.
  const PRESS_MOST = paced("press", 3000);
  const SCROLL_SETTLE = 180;  // ms
  const pressing = new Set();  // the pointers down on the page
  const touching = new Set();  // the touches on the screen, by identifier
  let pressedLast = 0;  // when the last of them was let go (performance.now())
  let scrolledLast = 0;  // when the page last scrolled, 0 once its scroll ended
  const pointerUp = (e) => {
    if (e && e.pointerId !== undefined) pressing.delete(e.pointerId);
    else pressing.clear();
    pressedLast = performance.now();
  };
  const touches = (e, on) => {
    for (const t of Array.from(e.changedTouches || [])) {
      if (on) touching.add(t.identifier);
      else touching.delete(t.identifier);
    }
    if (!on) pressedLast = performance.now();
  };
  const quietly = { capture: true, passive: true };
  addEventListener("pointerdown", (e) => pressing.add(e.pointerId), true);
  for (const name of ["pointerup", "pointercancel", "lostpointercapture"]) addEventListener(name, pointerUp, true);
  addEventListener("touchstart", (e) => touches(e, true), quietly);
  for (const name of ["touchend", "touchcancel"]) addEventListener(name, (e) => touches(e, false), quietly);
  addEventListener("scroll", () => { scrolledLast = performance.now(); }, quietly);
  addEventListener("scrollend", () => { scrolledLast = 0; }, quietly);
  const letAllGo = () => {
    pointerUp(null);
    touching.clear();
  };
  addEventListener("blur", letAllGo);
  document.addEventListener("visibilitychange", () => { if (document.hidden) letAllGo(); });
  const whenFree = (fn) => {
    const since = performance.now();
    const go = () => {
      const now = performance.now();
      const busy = pressing.size || touching.size || now - pressedLast < 400 || now - scrolledLast < SCROLL_SETTLE;
      if (busy && now - since < PRESS_MOST) {
        setTimeout(go, 100);
        return;
      }
      fn();
    };
    go();
  };
  const REMOVE_WAIT = 5;  // seconds
  const REMOVE_SECOND = paced("undo", REMOVE_WAIT * 1000) / REMOVE_WAIT;  // ms each of them lasts
  const removals = new Map();  // song id -> its removal counting down (startRemoval)
  const shownSongs = new WeakMap();  // a song's line -> the song's data it shows (lineFor; refill carries it over)
  const removeForm = (s) => {
    const form = songForm("remove", "/remove", s);
    const back = form.appendChild(hidden("back", ""));
    form.addEventListener("submit", (e) => {
      back.value = location.hash.slice(1);
      e.preventDefault();
      startRemoval(s, itemOf(form));
    });
    // A red row under Your library, below Add to a songbook (the owner's card sections of 2026-12-19).
    const go = cardRow(el("button"), "trash", "Remove");
    go.classList.add("remove");
    go.type = "submit";
    go.setAttribute("aria-label", "Remove " + String(s.title));
    go.title = "Remove " + String(s.title);
    form.appendChild(go);
    return form;
  };
  // The song's line, and the one that showed it elsewhere (#requested's), if any: where its removal shows.
  const removalItems = (id, r) => {
    const i = byIndex.get(id);
    const own = i === undefined ? [] : [lines.get(i)];
    return own.concat([r.spot]).filter((item, n, all) => item && all.indexOf(item) === n);
  };
  // The buttons of ``node``'s forms wait while a removal (``r``) counts down: each disabled, and given back when it is
  // undone or refused (stopRemoval); one disabled already is left as it is.
  const holdForms = (node, r) => {
    for (const b of node.querySelectorAll("form button, button.make-open")) {
      if (!b.disabled) {
        b.disabled = true;
        r.held.add(b);
      }
    }
  };
  // A removal's line while it counts down: a screen reader hears it once ("Removing Creep in 5 seconds."), the
  // seconds left are for the eye; then Undo, and what goes. The item's other buttons wait meanwhile, and those of its
  // card (wherever it is: partsOf), made the first time it opens, once it is (cardFor).
  const countdownIn = (item, r) => {
    const s = r.song;
    const p = progressIn(item);
    drawSteps(p, null);  // what the line says now is the removal, not a lookup
    p.dataset.key = "";  // drawn here: the next showLine draws its own
    p.dataset.tone = "waiting";
    p.textContent = "";
    const shown = el("span");
    shown.setAttribute("aria-hidden", "true");
    shown.append("Removing in ", el("span", "left", r.left), " s");
    const dot = el("span", "dot", "·");
    dot.setAttribute("aria-hidden", "true");
    const undo = softButton("undo", "Undo", "undo", () => undoRemoval(Number(s.id)),
      "Undo: keep " + String(s.title) + " by " + String(s.artist));
    p.append(shown, el("span", "visually-hidden", "Removing " + String(s.title) + " in " + REMOVE_WAIT +
      " seconds."), dot, undo, el("span", "goes", r.brief));
    for (const part of partsOf(item)) holdForms(part, r);
    return undo;
  };
  const eachLine = (id, r, part, text) => {
    for (const item of removalItems(id, r)) {
      const node = item.querySelector(".progress " + part);
      if (node) node.textContent = text;
    }
  };
  // The removal over before it was sent: undone, or refused (``view``'s line says why). Its buttons are back.
  const stopRemoval = (id, view, focusBack) => {
    const r = removals.get(id);
    if (!r) return;
    removals.delete(id);
    clearTimeout(r.timer);
    const items = removalItems(id, r);
    const from = items.find((item) => partsOf(item).some((part) => part.contains(document.activeElement)));
    for (const item of items) {
      const p = progressIn(item);
      p.style.minHeight = "";
      showLine(p, view);
    }
    for (const b of r.held) b.disabled = false;
    // Remove, in the card, takes the focus back.
    const go = focusBack && from ? inItem(from, "form.remove button") : null;
    if (go && go.checkVisibility()) go.focus();
  };
  const NOT_REMOVED = { line: { tone: "kept", text: "Not removed" } };
  const undoRemoval = (id) => stopRemoval(id, NOT_REMOVED, true);
  // A page left with removals counting down undoes them, each line saying so: no removal is sent minutes later from a
  // page nobody looks at, nor dropped without a word by a catch-up's reload (reloadOnce). Whether any was.
  const undoneLeaving = () => {
    let any = false;
    for (const [id, r] of [...removals]) {
      if (r.sent) continue;
      stopRemoval(id, NOT_REMOVED, false);
      any = true;
    }
    return any;
  };
  const startRemoval = (s, item) => {
    const id = Number(s.id);
    if (removals.has(id)) return;
    const r = { song: s, left: REMOVE_WAIT, timer: 0, brief: "Checking what goes", key: null, ready: null,
                spot: item && !isOwn(s, item) ? item : null, held: new Set() };
    removals.set(id, r);
    let undo = null;
    for (const at of removalItems(id, r)) {
      const made = countdownIn(at, r);
      if (at === item) undo = made;
    }
    if (undo) undo.focus();
    // The question alone: what goes. It changes nothing; the removal is sent once the seconds are over. Both name
    // the song by the line's identity too, never by what the server answers: an id another song has since the page
    // was made removes nothing (409).
    r.ready = postTo("/remove", new URLSearchParams({ csrf: String(server.csrf || ""), song: String(id),
                                                      identity: String(s.identity || "") }))
      .then((answer) => {
        const plan = answer.ok && answer.body && answer.body.removal;
        if (!plan || typeof plan !== "object") throw failure(answer);
        r.key = String(s.identity || plan.key || "");
        r.brief = String(plan.brief || "");
        eachLine(id, r, ".goes", r.brief);
      }, () => { throw UNREACHABLE; });
    r.ready.catch((said) => {
      if (removals.get(id) === r) stopRemoval(id, said && said.line ? said : UNREACHABLE, false);
    });
    const tick = () => {
      if (removals.get(id) !== r) return;
      r.left -= 1;
      if (r.left > 0) {
        eachLine(id, r, ".left", String(r.left));
        r.timer = setTimeout(tick, REMOVE_SECOND);
      } else {
        sendRemoval(id, r);
      }
    };
    r.timer = setTimeout(tick, REMOVE_SECOND);
  };
  // The seconds are over, Undo gone: the removal, sent with the line's key (an id the library gave another song
  // since removes nothing). Its card closes (from 1200 px the pane let go), once no pointer is down, so that only its line waits, one line tall, "Removing" then Removed (the
  // owner's ruling of 2026-11-26).
  const closeForGood = (item) => {
    if (item === selected) {
      unselect();
      return;
    }
    const more = chevronOf(item);
    if (more && more.getAttribute("aria-expanded") === "true") shut(more);
    const card = cardOf(item);
    if (card && card.parentNode !== pane) card.hidden = true;
  };
  const sendRemoval = (id, r) => {
    r.sent = true;  // Undo gone: the page's going no longer undoes it (undoneLeaving)
    for (const item of removalItems(id, r)) {
      const p = progressIn(item);
      const tall = p.getBoundingClientRect().height;
      if (tall) p.style.minHeight = tall + "px";  // the countdown's height until it moves (whenFree)
      showLine(p, { line: { tone: "running", text: "Removing" } });
      whenFree(() => {
        p.style.minHeight = "";
        if (item.isConnected || item === selected) closeForGood(item);
        placePlaysSoon();
      });
    }
    r.ready.then(() => {
      if (removals.get(id) !== r) return;
      const body = new URLSearchParams({ csrf: String(server.csrf || ""), song: String(id), key: r.key || "",
                                         confirm: "1" });
      postTo("/remove", body).then((answer) => {
        const view = answer.ok && answer.body && answer.body.job;
        if (!view || typeof view !== "object") {
          stopRemoval(id, failure(answer), false);
          return;
        }
        removals.delete(id);
        removing.add(id);
        if (r.spot) spots.set(Number(view.id), r.spot);
        track(view);
      }, () => stopRemoval(id, UNREACHABLE, false));
    }, () => {});  // refused already: its line says why
  };

  // --- caracole serve: requests answered on the page ------------------------------------------
  // The forms post with fetch(), so the page stays where it is, and each song's line says on a line of its own how
  // its request goes. /jobs.json gives each request's line, and its song's data once it is over; the page asks
  // it every POLL ms while one it shows waits or runs. Without JavaScript the forms post as forms, and the
  // server sends the browser to the request in the Requests tab (requests.js).
  const POLL = paced("poll", 1500);
  const BACKGROUND_POLL = 6000;  // a page in a background tab asks less often
  const UNREACHABLE = { line: { tone: "failed", text: "No answer from caracole serve. Is it running?" } };
  const UNREACHABLE_NOW = "No answer from caracole serve. Trying again.";
  const MISSES = 3;  // asked in vain this many times in a row, the lines say so
  const views = new Map();  // job id -> what the server last said of it
  const songJob = new Map();  // song id -> the newest job of the song this page shows
  const watched = new Set();  // the jobs this page shows: asked for here, or waiting or running when it loaded
  const settled = new Set();  // watched jobs that are over, their lines drawn again
  const spots = new Map();  // job id -> what shows it outside the list (a result's row, #requested's line)
  const byIndex = new Map(songs.map((s, i) => [Number(s.id), i]));  // song id -> its place in songs
  const isActive = (view) => view.state === "queued" || view.state === "running";
  const jobOfSong = (id) => (songJob.has(Number(id)) ? views.get(songJob.get(Number(id))) : null);
  // Whether node is the song's own line in the list, which the page draws again itself; any other (#requested's,
  // a result's row) is a spot of the job's.
  const isOwn = (s, node) => {
    const i = byIndex.get(Number(s.id));
    return i !== undefined && lines.get(i) === node;
  };
  // A request's line, written into p only when it changed, so a screen reader hears each change once.
  // Its link says where to go next; details, the request's output in the Requests tab, follows it. ``onLine``: a
  // song's line or a result's row (showRequest), where a lookup that runs, with its steps (the view's ``steps``, none
  // for its first second, outcome.py's BAR_AFTER), is a bar of them in place of its words (p ``barred``): a segment a
  // step, then the step in hand, its site and its place, "Sheet · Ultimate Guitar · 3 of 7" (``at``, ``count``),
  // which is what a screen reader hears, and, for the eye alone, what a long step says it does while it runs,
  // "Words · 3 of 5 · 1:20 of 3:45" (``doing``); while a nightly run holds the library (``waits``), "Waiting for the
  // book · 1 of 7", the step drawn waiting. Anywhere else (the tray, a set list) and once it is over, its words.
  // A request that waits, on a served page (the view's id): Cancel beside its place takes it out of the queue
  // (POST /jobs/cancel, the Journal's), never one that runs. Answered, the line says Cancelled, as the next view does;
  // refused or unanswered, what went wrong, and the next view draws the line again.
  const cancelButton = (p, view) => {
    const b = softButton("close", "Cancel", "cancel", () => {
      b.disabled = true;
      postTo("/jobs/cancel", new URLSearchParams({ csrf: String(server.csrf || ""), job: String(view.id) })).then(
        (answer) => showLine(p, answer.ok ? { line: { tone: "cancelled", text: "Cancelled" } } : failure(answer), true),
        () => showLine(p, UNREACHABLE, true));
    }, "Cancel " + String(view.display || "request"));
    return b;
  };
  const showLine = (p, view, onLine) => {
    const line = view && view.line && typeof view.line === "object" ? view.line : {};
    const to = line.link && typeof line.link === "object" ? line.link : null;
    const more = typeof line.details === "string" ? line.details : "";
    const chips = chipsOf(view);
    const barred = Boolean(onLine && line.tone === "running" && view && isActive(view) && chips.length);
    const cancels = Boolean(onLine && server && line.tone === "queued" && view && view.state === "queued"
      && Number.isInteger(view.id));
    const key = (barred ? ["bar", JSON.stringify(chips.map((c) => [c.name, c.site, c.state])), view.at, view.count,
      view.waits === true] : [line.tone, line.text, to ? to.href : "", more, cancels ? view.id : ""])
      .map(String).join("|");
    if (p.dataset.key === key) {  // the same bar: what its step does, changed in place, unheard (``doingSpan``)
      if (barred) sayDoing(p, doingOf(view));
      return;
    }
    const focused = p !== document.activeElement && p.contains(document.activeElement);
    p.dataset.key = key;
    p.dataset.tone = String(line.tone || "");
    p.classList.toggle("barred", barred);
    if (barred) {
      const shown = waitsIn(chips, view);
      p.replaceChildren(segsOf(shown), ...stepWords(shown, view));
      if (focused) focusOn(p);
      return;
    }
    p.textContent = "";
    p.appendChild(el("span", null, line.text || ""));
    for (const go of [to, more ? { label: "Details", href: more } : null]) {
      if (!go) continue;
      const dot = el("span", "dot", "·");
      dot.setAttribute("aria-hidden", "true");
      p.appendChild(dot);
      const a = link(go, null, false);
      if (go === to) a.addEventListener("click", (e) => pickHere(e, p));
      p.appendChild(a);
    }
    if (cancels) {
      const dot = el("span", "dot", "·");
      dot.setAttribute("aria-hidden", "true");
      p.append(dot, cancelButton(p, view));
    }
    if (focused) focusOn(p);  // its link is gone: the focus stays on the line
  };
  // A request's steps (the view's ``steps``: outcome.py's, each its name, the site it names in full, ``site``, its
  // state and what it found), those that are steps at all.
  const STEP_STATES = ["waiting", "running", "done", "failed", "plain", "skipped"];
  const stepState = (c) => (STEP_STATES.indexOf(c.state) >= 0 ? String(c.state) : "waiting");
  const chipsOf = (view) => listOf(view && view.steps).filter((c) => c && typeof c === "object" && c.name);
  // The bar's segments (steps.css's), one a step in its state, a failed one with its "!": for the eye alone, as the
  // words beside them say how it goes.
  const segsOf = (chips) => {
    const segs = el("span", "step-segs");
    segs.setAttribute("aria-hidden", "true");
    for (const c of chips) {
      const state = stepState(c);
      segs.appendChild(el("i", "seg " + state, state === "failed" ? "!" : null));
    }
    return segs;
  };
  // The words beside the bar: the step in hand (the view's ``at``), its site, its place among them all (``count``,
  // "3 of 7"), and what it says it does, a long step running (``doing``: "1:20 of 3:45", outcome.py's); none when
  // the view names no step in hand. While it waits for the library (``waits``), the wait in place of the step's name.
  const WAITS = "Waiting for the library";
  const doingOf = (view) => (view && typeof view.doing === "string" && view.waits !== true ? view.doing : "");
  // What a long step does, for the eye alone (``aria-hidden``): the line is a live region, and a screen reader hears
  // the step and its place change, never each of Whisper's windows; changed in place on the same bar (``sayDoing``).
  // Its " · " is a span of its own (``.step-sep``), which a phone's bar leaves out with the step's place (steps.css).
  const doingParts = (said) => [el("span", "step-sep", " · "), document.createTextNode(said)];
  const doingSpan = (said) => {
    const span = el("span", "step-doing");
    span.setAttribute("aria-hidden", "true");
    span.append(...doingParts(said));
    return span;
  };
  const sayDoing = (p, said) => {
    const span = p.querySelector(":scope > .step-doing");
    if (!said) {
      if (span) span.remove();
    } else if (span) {
      if (span.textContent !== " · " + said) span.replaceChildren(...doingParts(said));
    } else if (p.querySelector(":scope > .step-count")) {
      p.appendChild(doingSpan(said));
    }
  };
  const stepWords = (chips, view) => {
    const at = view ? view.at : null;
    if (!Number.isInteger(at) || at < 0 || at >= chips.length || typeof view.count !== "string") return [];
    const c = chips[at];
    const words = el("span", "step-at");
    words.appendChild(el("b", null, view.waits === true ? WAITS : String(c.name)));
    if (c.site) words.append(" · " + String(c.site));
    const parts = [words, el("span", "step-count", " · " + view.count)];
    if (doingOf(view)) parts.push(doingSpan(doingOf(view)));
    return parts;
  };
  // The steps as the bar draws them: while a nightly run holds the library (the view's ``waits``, outcome.py's), the step
  // in hand waiting, unlit and steady, as nothing moves.
  const waitsIn = (chips, view) => (view && view.waits === true && Number.isInteger(view.at) && chips[view.at]
    ? chips.map((c, i) => (i === view.at ? Object.assign({}, c, { state: "waiting" }) : c)) : chips);
  // A lookup's steps under its request line ``p`` (steps.css's ``div.steps``, the one sibling right after it, which
  // refill keeps): once ``p`` is no longer the bar (the request ended otherwise than Ready, or its line says something
  // else), the bar as it left them, frozen (``.step-bar``: its segments, and the step that failed first and its place,
  // "Sheet · LaCuerda · 3 of 7"), for a screen reader a picture its name says ("Steps: Song: done; …"); then always the
  // list of them (stepList), which shows while the line's card is open, in the frozen bar's place. No live region: the
  // line says how it goes; these are to look at and read. None in the view (a request that runs no lookup, or ended
  // Ready, its steps folded away): none drawn. A line with no steps is no bar either (a removal counting down draws its
  // own words in p).
  const stepsAfter = (p) => (p && p.nextElementSibling && p.nextElementSibling.classList.contains("steps")
    ? p.nextElementSibling : null);
  const stepSaid = (c) => {
    const state = stepState(c);
    return String(c.name) + (c.site ? ", " + String(c.site) : "") + ": " + (state === "plain" ? "done" : state);
  };
  const drawSteps = (p, view) => {
    const chips = chipsOf(view);
    let box = stepsAfter(p);
    if (!chips.length) {
      p.classList.remove("barred");
      if (box) box.remove();
      if (selected && p.parentNode === selected) showSteps();
      return;
    }
    const barred = p.classList.contains("barred");
    const over = !isActive(view);
    const shown = waitsIn(chips, view);
    const key = JSON.stringify([shown.map((c) => [c.name, c.site, c.state, c.found]), barred, over, view.at,
      view.count, view.waits === true, doingOf(view)]);
    if (box && box.dataset.key === key) return;
    if (!box) {
      box = el("div", "steps");
      p.after(box);
    }
    box.dataset.key = key;
    const parts = [];
    if (!barred) {
      const bar = el("div", "step-bar");
      bar.setAttribute("role", "img");
      bar.setAttribute("aria-label", "Steps: " + shown.map(stepSaid).join("; "));
      bar.append(segsOf(shown), ...stepWords(shown, view));
      parts.push(bar);
    }
    parts.push(stepList(shown, over));
    box.replaceChildren(...parts);
    if (selected && p.parentNode === selected) showSteps();  // its card in the pane: listed there
  };
  // A request's steps as a list (``ol.step-list``, steps.css's), one line a step in its place: its mark, for the eye
  // alone (done and plain ✓, the one that runs ◐ and the current step, those to come ○, a skipped one –, a failed one
  // !), its name and the site it names, its state for a screen reader right after them (a plain one, "Match · not on
  // UG", done), and what it found. ``over``: the request is over, and its skipped steps, which had nothing to do for the
  // song, leave their places for one last line, "Skipped: PDF, Songbooks". The one function that draws a list of
  // steps: the open card's (drawSteps) and the Journal's (requests.js, through window.caracoleLibrary).
  const STEP_GLYPHS = { done: "✓", plain: "✓", running: "◐", waiting: "○", skipped: "–", failed: "!" };
  const stepList = (chips, over) => {
    const steps = el("ol", "step-list");
    steps.setAttribute("aria-label", "Steps");
    const skipped = [];
    for (const c of listOf(chips).filter((x) => x && typeof x === "object" && x.name)) {
      const state = stepState(c);
      if (over && state === "skipped") {
        skipped.push(String(c.name));
        continue;
      }
      const item = steps.appendChild(el("li", "step " + state));
      if (state === "running") item.setAttribute("aria-current", "step");
      item.appendChild(el("span", "step-glyph", STEP_GLYPHS[state])).setAttribute("aria-hidden", "true");
      const name = item.appendChild(el("span", "step-name"));
      name.appendChild(el("b", null, String(c.name)));
      if (c.site) name.append(" · " + String(c.site));
      item.appendChild(el("span", "visually-hidden", ": " + (state === "plain" ? "done" : state)));
      if (c.found) item.appendChild(el("span", "step-found", String(c.found)));
    }
    if (skipped.length) {
      const item = steps.appendChild(el("li", "step skipped-all"));
      item.appendChild(el("span", "step-glyph", STEP_GLYPHS.skipped)).setAttribute("aria-hidden", "true");
      item.append("Skipped: " + skipped.join(", "));
    }
    return steps;
  };
  // How a song's request goes on its line, a result's row or #requested's line under the search box: its request
  // line, a bar of its lookup's steps while it runs, and the steps under it once it ended otherwise than Ready. Ended
  // Ready, the steps fold away and the line's words are for a screen reader alone (rows.css), which hears the request
  // end: the line is the song's, its buttons opening what it holds now. The focus, if the request line had it (Fetch
  // now hands it there), goes to the first of them (a row's, a line's action that is a link: its Open).
  // A song asked for by name, its line under "Just requested" before the library has it (``pending``): the step in
  // hand and its place, "Chords · 3 of 6", at its title's right, over its bar (``span.line-step``, for the eye
  // alone: the request line under it, which a screen reader hears, says the same).
  const stepTwin = (item, p, view) => {
    const chips = chipsOf(view);
    const at = view ? view.at : null;
    const said = item.classList.contains("pending") && p.classList.contains("barred") && Number.isInteger(at)
      && chips[at] && typeof view.count === "string"
      ? (view.waits === true ? WAITS : String(chips[at].name)) + " · " + view.count : "";
    let twin = item.querySelector(":scope > .line-step");
    if (!said) {
      if (twin) twin.remove();
      return;
    }
    if (!twin) {
      twin = el("span", "line-step");
      twin.setAttribute("aria-hidden", "true");
      item.appendChild(twin);
    }
    if (twin.textContent !== said) twin.textContent = said;
  };
  const showRequest = (item, view) => {
    const p = progressIn(item);
    showLine(p, view, true);
    stepTwin(item, p, view);
    drawSteps(p, view);
    if (p.dataset.tone === "ready" && p === document.activeElement) {
      const open = item.querySelector(".line-plays a") || item.querySelector(".line-action a");
      if (open) open.focus({ preventScroll: true });
    }
    return p;
  };
  // A song in review's line sends you to its picker (review?song=ID): on a line whose card has the picker (canPick),
  // it opens that one, where you are, rather than the picker's own page. The list of requests has none: it goes there.
  const pickHere = (e, p) => {
    const item = itemOf(p);
    const s = item ? shownSongs.get(item) : null;
    const href = e.currentTarget.getAttribute("href") || "";
    if (!s || !canPick(s) || !/^review\?song=\d+$/.test(href)) return;
    if (showPicker(item)) e.preventDefault();
  };
  // A line's card (its chevron's panel, wherever the page puts it: under the line, or in the laptop's pane; its
  // chevron's ``aria-controls`` names it), opened or closed by its chevron, as a hand would, unless it is so already:
  // opened the first time, it is made (cardFor). None for an item with no chevron.
  const chevronOf = (item) => (item ? item.querySelector(":scope > .line-more") : null);
  const pane = byId("card-pane");  // from 1200 px, beside the list: the card of the line selected (selectLine)
  let selected = null;  // the line whose card the pane holds
  const cardOf = (item) => {
    const more = chevronOf(item);
    if (!more) return null;
    const id = more.getAttribute("aria-controls");
    const near = (box) => (box ? Array.from(box.children).find((c) => c.id === id) || null : null);
    return near(item) || near(pane) || (item.isConnected && document.getElementById(id)) || null;
  };
  // The line a node is part of: its own, or, for a node in the pane, the line whose card it holds.
  const itemOf = (node) => (node && node.closest ? node.closest("article") : null)
    || (pane && node && pane.contains(node) ? selected : null);
  // A line and, when it is elsewhere (in the pane), its card: where the line's forms and buttons are.
  const partsOf = (item) => {
    if (!item) return [];
    const card = cardOf(item);
    return card && !item.contains(card) ? [item, card] : [item];
  };
  // The first node ``selector`` finds in the line or its card, wherever that is.
  const inItem = (item, selector) => {
    for (const part of partsOf(item)) {
      const found = part.querySelector(selector);
      if (found) return found;
    }
    return null;
  };
  const openCard = (item) => {
    const more = chevronOf(item);
    if (more && more.getAttribute("aria-expanded") !== "true") more.click();
    return cardOf(item);
  };
  const closeCard = (item) => {
    const more = chevronOf(item);
    if (more && more.getAttribute("aria-expanded") === "true") more.click();
  };
  // Opens a line's picker where it is, in its card, which opens first (made, the first time). Opened, the picker
  // takes the focus to its first candidate (its toggle); open already, the focus goes there. Whether its card has a
  // picker to pick with.
  const showPicker = (item) => {
    const shown = openCard(item);
    const box = shown && shown.querySelector("details.picker");
    if (!box || !box.querySelector("form")) return false;
    if (!box.open) {
      box.open = true;
      return true;
    }
    const first = box.querySelector("input[name=pick]:checked") || box.querySelector("input[name=pick]");
    if (first) first.focus();
    return true;
  };
  const focusOn = (p) => {
    p.tabIndex = -1;
    p.focus({ preventScroll: true });
  };
  // A song's request line, made the first time: role="status" has it read out when it changes. A live region
  // put in the page with its text already in it is not read out, so a song's line (or a result's row) keeps its
  // request line from the first text to the last (refill), and only that text changes.
  const progressIn = (item) => {
    let p = item.querySelector(".progress");
    if (!p) {
      p = el("p", "progress");
      p.setAttribute("role", "status");
      // A line of its own across the song's line, under its status.
      const after = item.querySelector(":scope > .line-meta");
      if (after) after.after(p);
      else item.appendChild(p);
    }
    return p;
  };
  // The line old, drawn again as fresh (lineFor's) where it is, around its own request line, which never leaves
  // the page, and its steps under it, which the request's next view draws again; returns the line. The focus, if it was
  // on something of old's that goes, moves to that line. Opened, it stays open (its card made again, from fresh's song),
  // a drawer of its card closed; closed, its card waits to be made until it opens. Its card in the pane (old selected),
  // fresh's takes its place there, opened; a line with no card (a song gone) leaves the pane empty (placeAgain).
  const refill = (old, fresh) => {
    // A control of this song's lyrics panel holding the focus: the redrawn card's same one. Another song's line
    // drawn again touches no focus.
    const at = document.activeElement;
    const back = partsOf(old).some((part) => part.contains(at)) ? lyricsFocus(at) : null;
    const done = refilled(old, fresh);
    if (back) lyricsRefocus(done, back);
    return done;
  };
  const refilled = (old, fresh) => {
    const was = chevronOf(old);
    const shown = old === selected ? cardOf(old) : null;  // read before the merge: in the pane, outside old
    if (was && was.getAttribute("aria-expanded") === "true") openCard(fresh);
    if (was) awayGone(was);  // it leaves the page: fresh's is watched in its place
    if (shownSongs.has(fresh)) shownSongs.set(old, shownSongs.get(fresh));
    else shownSongs.delete(old);
    const kept = old.querySelector(".progress");
    placedAt.delete(old);  // its buttons placed again, as it is now
    if (!kept) {
      if (old.parentNode) old.replaceWith(fresh);
      if (shown) placeAgain(old, fresh, shown);
      placePlaysSoon();
      return fresh;
    }
    const at = document.activeElement;
    const focused = at !== old && old.contains(at) && !kept.contains(at);  // on something that goes
    const steps = stepsAfter(kept);
    const drawn = progressIn(fresh);  // where fresh has its line
    const freshSteps = stepsAfter(drawn);
    for (const child of Array.from(old.childNodes)) if (child !== kept && child !== steps) child.remove();
    let before = true;
    for (const child of Array.from(fresh.childNodes)) {
      if (child === drawn) before = false;
      else if (child === freshSteps) continue;  // old's stay where they are
      else if (before) old.insertBefore(child, kept);
      else old.appendChild(child);
    }
    old.className = fresh.className;
    old.tabIndex = fresh.tabIndex;
    for (const name of Object.keys(old.dataset)) delete old.dataset[name];
    Object.assign(old.dataset, fresh.dataset);
    if (shown) placeAgain(old, old, shown);
    if (focused && old.isConnected) focusOn(kept);
    placePlaysSoon();
    return old;
  };
  const failure = (answer) => ({ line: { tone: "failed", text: (answer.body && answer.body.error) ||
    "caracole serve answered " + answer.status + ". Reload the page." } });
  // A form, posted as the page's script: the answer is the job, or {error}, never a page.
  const postTo = (path, body) => fetch(path, {
    method: "POST", body, headers: { Accept: "application/json" },
  }).then((r) => r.json().catch(() => null).then((answer) => ({ ok: r.ok, status: r.status, body: answer })));
  const send = (form) => postTo(form.getAttribute("action"), new URLSearchParams(new FormData(form)));
  let track = () => {};

  // A song not found: caracole serve's picker page shows what `caracole search` finds for it.
  const lookLink = (s, cls) => {
    const look = el("a", cls || "btn", "Look in the catalogue");
    look.href = "/review?song=" + Number(s.id);
    look.setAttribute("aria-label", "Look for " + String(s.title) + " by " + String(s.artist) + " in the catalogue");
    look.title = "Our copy of UG's catalogue, to pick from";
    return look;
  };

  // A song not found, on the file, which can't search: the line that lists its search hits, numbered as
  // `caracole review --song … --pick N` takes them.
  const notFoundHint = (s) => {
    const hint = el("p", "pick-hint", "Not in our copy of UG's catalogue under this name. ");
    hint.appendChild(el("code", null, "caracole review --song " + shellQuote(String(s.display))));
    hint.appendChild(document.createTextNode(" lists what it finds, to pick one."));
    return hint;
  };

  // The picker: a song in review's candidates, numbered as `caracole review` numbers them. The file shows
  // them with the line that picks one; caracole serve, with a form whose answer `caracole review --song`
  // writes (web/app.py). makePicker(song) builds it from a song of the data that has `candidates`.
  const choiceRow = (c, pickable) => {
    const row = el(pickable ? "div" : "li", "choice");
    const pick = el(pickable ? "label" : "div", "choice-pick");
    if (pickable) {
      const radio = el("input");
      radio.setAttribute("type", "radio");
      radio.setAttribute("name", "pick");
      radio.setAttribute("value", String(c.ref));
      radio.setAttribute("required", "");
      pick.appendChild(radio);
    }
    const text = el("span", "choice-text");
    text.appendChild(el("span", "choice-name", c.n + ". " + String(c.artist) + " – " + String(c.title)));
    const why = [c.why, "score " + (Number(c.score) || 0), c.tabs].filter(Boolean).map(String).join(" · ");
    text.appendChild(el("span", "choice-why", why));
    pick.appendChild(text);
    row.appendChild(pick);
    if (c.href) {
      const page = link({ label: "UG", href: c.href }, "choice-link", true);
      page.setAttribute("aria-label", String(c.artist) + " – " + String(c.title) + " on UG, new tab");
      row.appendChild(page);
    }
    return row;
  };
  const noneRow = () => {
    const row = el("div", "choice none");
    const pick = el("label", "choice-pick");
    const radio = el("input");
    radio.setAttribute("type", "radio");
    radio.setAttribute("name", "pick");
    radio.setAttribute("value", "none");
    radio.setAttribute("required", "");
    pick.appendChild(radio);
    const text = el("span", "choice-text");
    text.appendChild(el("span", "choice-name", "None of these"));
    text.appendChild(el("span", "choice-why", "Dropped for good. We keep looking for the song."));
    pick.appendChild(text);
    row.appendChild(pick);
    return row;
  };
  // The picker's last row: no match, and the song is never in review again (`caracole review --drop`, [no_review]).
  const dropRow = () => {
    const row = el("div", "choice drop");
    const pick = el("label", "choice-pick");
    const radio = el("input");
    radio.setAttribute("type", "radio");
    radio.setAttribute("name", "pick");
    radio.setAttribute("value", "drop");
    radio.setAttribute("required", "");
    pick.appendChild(radio);
    const text = el("span", "choice-text");
    text.appendChild(el("span", "choice-name", "Drop the review"));
    text.appendChild(el("span", "choice-why", "No match. Stop asking."));
    pick.appendChild(text);
    row.appendChild(pick);
    return row;
  };
  // What a line shows under its chevron of a song with no picker: why its match waits (a review with no candidates
  // to pick from) and, served, its Drop the review (POST /review's pick=drop, which needs no candidates), or, on the
  // file, the command that drops it; or, on the file, the line that lists a song not found's search hits; else
  // nothing (null).
  const unpicked = (s) => {
    if (SHOWS.review(s)) {
      const note = el("p", "note", "Unsure of this match. See the ");
      const todo = el("a", null, "to-do page");
      todo.href = "_todo.md";
      note.appendChild(todo);
      if (!server) {
        note.appendChild(document.createTextNode(", or drop the review: "));
        note.appendChild(el("code", null, "caracole review --song " + shellQuote(String(s.display)) + " --drop"));
        note.appendChild(document.createTextNode("."));
        return note;
      }
      // Served, what the page offers (its Drop the review, below, once the song is free), never a command: the phone,
      // which serves this same card, has none (`caracole review` is in docs/usage.md).
      if (!reviewFree(s)) {
        note.appendChild(document.createTextNode("."));
        return note;
      }
      note.appendChild(document.createTextNode(". Drop the review below if nothing fits."));
      const box = el("div", "review-none");
      box.appendChild(note);
      const form = songForm("drop-review", "/review", s);
      form.appendChild(hidden("pick", "drop"));
      form.appendChild(hidden("shown", ""));
      const go = el("button", "btn small", "Drop the review");
      go.type = "submit";
      go.setAttribute("aria-label", "Drop the review of " + String(s.title) +
        (s.artist ? " by " + String(s.artist) : ""));
      go.title = "No match. Stop asking.";
      form.append(go, el("p", "hint", "No match. Stop asking."));  // the title a phone never shows
      postInPlace(form, go, s);
      box.appendChild(form);
      return box;
    }
    return !server && s.notFound && s.status === "wanted" ? notFoundHint(s) : null;
  };
  // Whether no request of a song waits or runs (POST /review would refuse an answer then), nor its removal counts
  // down.
  const reviewFree = (s) => {
    const job = jobOfSong(s.id);
    return !removing.has(Number(s.id)) && !busy.has(Number(s.id)) && !(job && isActive(job));
  };
  // Whether a song's picker picks (what makes makePicker draw a form, and its line's Pick the match): served, a song
  // in review with candidates, and no request of it waiting or running.
  const canPick = (s) => Boolean(server) && Boolean(SHOWS.review(s)) && listOf(s.candidates).length > 0 &&
    reviewFree(s);
  const makePicker = (s) => {
    const cands = listOf(s.candidates).filter((c) => c && c.ref);
    const box = el("details", "picker");
    const question = "Which UG song is “" + String(s.title) + "” by " + String(s.artist) + "?";
    const pickable = canPick(s);
    const many = plural(cands.length, "candidate");
    const summary = el("summary", pickable ? "btn picker-open" : "picker-open", pickable ? "Pick the match" : many);
    if (pickable) summary.appendChild(el("span", "picker-n", "· " + many));
    box.appendChild(summary);
    if (!pickable) {
      const list = el("ol", "choices");
      list.setAttribute("aria-label", question);
      for (const c of cands) list.appendChild(choiceRow(c, false));
      box.appendChild(list);
      if (server) {
        box.appendChild(el("p", "pick-hint", "This song is being fetched. Pick once it ends."));
      } else {
        const hint = el("p", "pick-hint", "Pick with ");
        hint.appendChild(el("code", null, "caracole review --song " + shellQuote(String(s.display))));
        hint.appendChild(document.createTextNode(": its number, or "));
        hint.appendChild(el("code", null, "n"));
        hint.appendChild(document.createTextNode(" for none, or "));
        hint.appendChild(el("code", null, "d"));
        hint.appendChild(document.createTextNode(" to drop the review."));
        box.appendChild(hint);
      }
      return box;
    }
    const form = songForm("pick-form", "/review", s);
    form.appendChild(hidden("shown", cands.map((c) => String(c.ref)).join(" ")));
    const group = el("fieldset", "choices");
    group.appendChild(el("legend", null, question));
    for (const c of cands) group.appendChild(choiceRow(c, true));
    group.appendChild(noneRow());
    group.appendChild(dropRow());
    form.appendChild(group);
    const row = el("div", "pick-row");
    const now = el("label", "pick-check");
    const fetch = el("input");
    fetch.setAttribute("type", "checkbox");
    fetch.setAttribute("name", "fetch");
    fetch.setAttribute("value", "1");
    fetch.setAttribute("checked", "");
    now.appendChild(fetch);
    now.appendChild(document.createTextNode("Fetch at once"));
    row.appendChild(now);
    const go = el("button", "btn primary", "Pick");
    go.type = "submit";
    row.appendChild(go);
    form.appendChild(row);
    form.appendChild(el("p", "pick-hint", "Saved in overrides.toml. " +
      "Fetch at once asks UG for the song picked; None of these and Drop the review fetch nothing."));
    box.appendChild(form);
    postInPlace(form, go, s);
    // Opened, the picker takes the focus to its candidates: the arrow keys then move between them.
    box.addEventListener("toggle", () => {
      if (!box.open) return;
      const first = form.querySelector("input[name=pick]:checked") || form.querySelector("input[name=pick]");
      if (first) first.focus();
    });
    return box;
  };

  let searchFor = () => {};
  let setProg = () => {};
  let setLens = () => {};
  // The line over the list while it shows a progression's songs alone: "Songs with I–V–vi–IV, the pop progression ·
  // Show all".
  // So for a colour, a chip's with what it is often heard as ("Songs with Axis · often heard as hovers between major
  // and relative minor · Show all"), and a song's likeness ("Songs like Hotel California").
  const drawProg = () => {
    const lens = state.prog ? "prog " + state.prog : state.colour ? "colour " + state.colour
      : state.like ? "like " + state.like : "";
    progLine.hidden = !lens;
    if (progLine.dataset.prog === lens) return;
    progLine.dataset.prog = lens;
    progLine.replaceChildren();
    if (!lens) return;
    const said = state.prog ? "Songs with " + progSaid(state.prog) : state.colour ? "Songs with " +
      colourName(state.colour) : "Songs like " + likeTitle();
    const only = state.prog ? progNumerals(state.prog) : state.colour ? colourName(state.colour)
      : "the songs like " + likeTitle();
    const heard = state.colour && chipOf(state.colour) ? String(chipOf(state.colour).heard_as || "") : "";
    progLine.append(said + " · " + (heard ? heard + " · " : ""), button("Show all", "small", () => {
      lensOff();
      render();
      save();
      focusList();
    }, "Show every song, not only " + only));
  };
  // The song's harmony, one box for its card (card.js harmony, the spec's 2A): its progressions as it plays them,
  // each showing the songs that play it too, and its colours that are chips (the item's ``colours``), each a tag of
  // the progression that plays it whole, showing the songs with it; a colour no item carries (a record of an older
  // caracole) a chip of its own, as before. A song heard from audio alone (no human sheet: its ``auto``) says so in
  // each colour's tooltip and name, never in its words (the spec's call 4). Then its Similar songs, where similar
  // finds any (while SIMILAR_OFFERED).
  const harmonyOf = (s) => {
    const heard = s.auto === true;
    const colourChip = (id, text) => {
      const name = colourName(id);
      const as = String(chipOf(id).heard_as || "");
      return { text,
        title: (as || name) + (heard ? " · heard from the recording: no sheet a person wrote has it" : ""),
        said: "Songs with " + name + (as ? ": " + as : "") + (heard ? ", heard from the recording" : ""),
        go: () => setLens("colour", id) };
    };
    const carried = new Set();
    const progs = progsOf(s).map((p) => {
      const tags = listOf(p.colours).filter((c, i, all) => typeof c === "string" && chipOf(c) && all.indexOf(c) === i);
      for (const c of tags) carried.add(c);
      return { text: String(p.plays || progLabel(p.key)), said: "Songs with " + progSaid(p.key),
        go: () => setProg(p.key), tags: tags.map((id) => colourChip(id, colourName(id))) };
    });
    const colours = coloursOf(s).filter((id) => !carried.has(id))
      .map((id) => colourChip(id, colourName(id)));
    const identity = String(s.identity || "");
    const like = SIMILAR_OFFERED && identity && similar(songs.indexOf(s)).length
      ? { said: "Similar songs to " + String(shownName(s, s.title)), go: () => setLens("like", identity) } : null;
    return card.harmony({ progs, colours, similar: like });
  };
  // Under a progression's or a colour's filter, the band at the top of the song's card (the spec's 2A): its parts are
  // exactly its line's (lensPartsOf), each a part chip that opens the sheet's page there, every part of the band
  // marked (sheetAddress), named as text where the song has no sheet page (card.js sheetPage). Under a colour, "Axis in
  // this song", a line a progression of its ``colourParts`` (their ``key``, in the order of their first part); under a
  // progression, "In this song", a line an item it matches. A line's words: the item's numerals as the song plays them,
  // and its catalogue name. No filter, or no parts: none.
  const bandOf = (s) => {
    const parts = lensPartsOf(s);
    if (!parts.length) return null;
    const named = new Map(parts);
    const places = parts.map((p) => p[0]);
    const href = card.sheetPage(s, { guitar: Boolean(server && server.guitar) });
    const words = lensWords();
    const partOf = (at) => ({ name: named.get(at), href: href ? sheetAddress(href, places, at, words) : null,
      said: "Open the sheet at " + named.get(at) });
    const wordsOf = (key) => {
      if (!key) return "";
      const item = progsOf(s).find((p) => p.key === key);
      const name = progName(key);
      return String(item && item.plays ? item.plays : progLabel(key)) + (name ? " · " + name : "");
    };
    const lines = [];  // { key, at: [places] }, in the order of their first part
    const add = (key, at) => {
      if (!named.has(at)) return;
      let line = lines.find((l) => l.key === key);
      if (!line) lines.push(line = { key, at: [] });
      if (line.at.indexOf(at) < 0) line.at.push(at);
    };
    if (state.colour) {
      for (const p of listOf(tableOf(s.colourParts)[state.colour])) {
        if (Array.isArray(p)) add(typeof p[2] === "string" ? p[2] : "", p[0]);  // no key: a line of no words
      }
    } else {
      for (const item of progsOf(s).filter(progFits(state.prog))) {
        for (const p of listOf(item.parts)) if (Array.isArray(p)) add(item.key, p[0]);
      }
    }
    const first = (l) => Math.min(...l.at);
    lines.sort((a, b) => first(a) - first(b));
    return card.band({ label: state.colour ? colourName(state.colour) + " in this song" : "In this song",
      lines: lines.map((l) => ({ text: wordsOf(l.key), parts: l.at.sort((a, b) => a - b).map(partOf) })) });
  };
  // A card's band drawn again as the lens is now (lensLine: the card made already, wherever it is), right under its
  // head.
  const placeBand = (panel, s) => {
    const head = panel.querySelector(":scope > .card-head");
    if (!head) return;  // not made yet: cardFor draws it
    const was = panel.querySelector(":scope > .band");
    const now = bandOf(s);
    if (was) was.remove();
    if (now) head.after(now);
  };

  // Lines: a song a line (resultRow, from ROWS_SCRIPT: the seam the module docstring describes), in
  // its artist's group. A line is an article titled by its h3.
  // A song's main action on its line when the server's control holds the line's button (``held``): a wanted
  // song's fetch (Fetch now's download icon), or the button that opens its picker; Removing… while caracole removes
  // it; no button at all (``action`` null) while its request, or its removal, waits or runs, as the line's request
  // line then says how it goes. Not held, none: what the song holds has a button each after its title (card.js
  // plays), on the file too. ``pickable``: its card's picker picks (canPick).
  const serverAction = (s, pickable) => {
    const held = (action) => ({ held: true, action });
    if (server && removing.has(Number(s.id))) {
      const job = jobOfSong(s.id);
      if (job && job.kind === "remove") return held(null);
      const going = el("a", "line-busy", "Removing");
      going.href = "#tab=requests";
      going.title = "See it in the Journal";
      return held(going);
    }
    if (server && s.status === "wanted") {
      const job = jobOfSong(s.id);
      if ((job && isActive(job)) || busy.has(Number(s.id))) return held(null);
      if (s.fetchable === false && pickable) {
        // caracole fetch would refuse it until the match is picked: this opens the line's card, then its picker.
        const pick = softButton("check", "Pick the match", "line-pick", () => showPicker(pick.closest("article")),
          "Pick the match for " + String(s.title) + " by " + String(s.artist));
        pick.title = "Which UG song is this";
        return held(pick);
      }
      if (s.fetchable === false) return held(reviewFirst("btn small"));
      return held(fetchForm(s));
    }
    return { held: false, action: null };
  };
  // A line's one word for where its song stands, when it needs something or isn't plainly yours: Needs review, Wanted
  // or Ignored. A song found, nearly every one, says nothing: null; nor does one UG's index has nothing for, whose
  // sites' marks say which site has what (``sites``).
  const statusOf = (s) => (SHOWS.review(s) ? { kind: "review", text: "Needs review" }
    : s.notFound && s.status === "wanted" ? null
    : s.status === "found" ? null
    : { kind: s.status, text: label(STATUS_TEXT, s.status) || s.status });
  // What a song holds, for its line's glyphs (rows.js ``holds``), read from its files and its instruments: its sheet
  // (the auto one, when it has no other; UG's Ukulele Chords), a Guitar Pro file or else a text tab, a harmonica tab,
  // its lyrics and a score you filed.
  const holdingsOf = (s) => {
    const names = listOf(s.files).map((f) => String((f && f.name) || ""));
    const has = (pattern) => names.some((n) => pattern.test(n));
    const plays = (x) => listOf(s.instruments).indexOf(x) >= 0;
    const holds = [];
    if (s.auto === true) holds.push("auto");
    else if (has(/^sheet[.](html|pdf|txt|cho)$/)) holds.push(plays("ukulele") ? "ukulele" : "sheet");
    if (has(/^guitar-\d+[.]/)) holds.push("guitar");
    else if (names.indexOf("tab.txt") >= 0 || has(/^gametab-\d+[.]txt$/)) holds.push("tab");
    if (plays("harmonica")) holds.push("harmonica");
    if (has(/^lyrics[.](txt|lrc)$/)) holds.push("lyrics");
    if (plays("score")) holds.push("score");
    return holds;
  };
  // What a song has something for, as the Filter panel's Type asks it (``inst=``, any of them): its closed line's
  // holds, read the same way: a chord sheet (the auto one, UG's Ukulele Chords), a tab (``guitar``: a Guitar Pro file
  // or a text tab), its lyrics, and, from its instruments, UG's Ukulele Chords, a harmonica tab and a score you filed.
  const INSTRUMENTS = ["sheet", "guitar", "lyrics", "ukulele", "harmonica", "score"];
  const instruments = new WeakMap();  // a song's data -> what it has something for, until the data changes
  const instOf = (s) => {
    if (!instruments.has(s)) {
      const holds = holdingsOf(s);
      const plays = listOf(s.instruments);
      const has = new Set();
      if (holds.some((h) => h === "sheet" || h === "auto" || h === "ukulele")) has.add("sheet");
      if (holds.indexOf("guitar") >= 0 || holds.indexOf("tab") >= 0) has.add("guitar");
      if (holds.indexOf("lyrics") >= 0) has.add("lyrics");
      for (const x of ["ukulele", "harmonica", "score"]) if (plays.indexOf(x) >= 0) has.add(x);
      instruments.set(s, has);
    }
    return instruments.get(s);
  };
  const noneOfAny = () => Object.fromEntries(INSTRUMENTS.map((x) => [x, 0]));  // a count of each, to add to
  // A list of them as the address writes it: the known ones, in the panel's order, each once.
  const instList = (names) => INSTRUMENTS.filter((x) => names.indexOf(x) >= 0).join(",");
  // Each as a tag names it, and as a sentence does ("with a harmonica tab or a score"); and the glyph of each, its own
  // name's but the tab's, which is no guitar but a tab.
  const INST_TAG = { sheet: "Chord sheet", guitar: "Guitar tab", lyrics: "Lyrics", ukulele: "Ukulele",
    harmonica: "Harmonica", score: "Score" };
  const INST_SAID = { sheet: "chord sheet", guitar: "guitar tab", lyrics: "lyrics", ukulele: "ukulele chords",
    harmonica: "harmonica tab", score: "score" };
  const instGlyph = (x) => (x === "guitar" ? "tab" : x);
  // A song's facts, its card's last section, About (the owner's card sections of 2026-12-19): a line each, its name and
  // its value: the PDF's transposition, the lyrics' state where it needs one, its other artists, the day it came ("22
  // Oct", its year when not this one; its whole date a tap tip's, rows.js tapTip), the video its auto sheet's chords
  // were heard from, and every site's mark (card.js sites). None: null.
  const LYRICS_STATE = { pending: "Pending", missing: "Not found", instrumental: "Instrumental" };
  const aboutOf = (s, sites) => {
    const shift = Number(s.transpose) || 0;
    const video = chordsVideo(s);
    return factsOf([["With", listOf(s.artists).slice(1).map(String).join(", ")],
      ["PDF transposed", shift && (shift > 0 ? "up " : "down ") + plural(Math.abs(shift), "semitone")],
      ["Lyrics", label(LYRICS_STATE, s.lyrics)],
      ["Added", s.added && rowKit.tapTip(caracoleDay(s.added), "Added " + dayLong(s.added), "added")],
      ["Chords from", video && link(video, null, true)], ["Sites", sites]]);
  };
  // Facts, a row each, its name at the left and its value, words or a node, at the right (tiles.css .about): those that
  // have a value; none: null.
  const factsOf = (facts) => {
    const box = el("dl", "about");
    for (const [name, value] of facts) {
      if (!value) continue;
      const dd = el("dd");
      dd.append(value);
      box.append(el("dt", null, name), dd);
    }
    return box.childNodes.length ? box : null;
  };
  // A card's section: its heading (tiles.css .card-label) over its parts, those there are; none: null.
  const section = (name, parts) => {
    const shown = listOf(parts).filter(Boolean);
    if (!shown.length) return null;
    const box = el("section", "card-sect");
    box.append(el("p", "card-label", name), ...shown);
    return box;
  };
  // What a section does, a row each, in one box; none: null.
  const rowsOf = (parts, beside = false) => {  // ``beside``: side by side, on one line
    const shown = listOf(parts).filter(Boolean);
    if (!shown.length) return null;
    const box = el("div", beside ? "card-rows beside" : "card-rows");
    box.append(...shown);
    return box;
  };
  // Under a line's chevron: Select, the song picked, and its bar to put it in a songbook there is or a new one
  // (select.js, which hears "caracole:pick"). Select knows the songs the page was loaded with: a song new to the
  // library since (Get it, a request) has none until the page is loaded again, as it would do nothing.
  const bookButton = (s) => {
    return cardRow(button("", "", () => {
      document.dispatchEvent(new CustomEvent("caracole:pick", { detail: { id: Number(s.id) } }));
    }, "Add to a songbook: " + String(s.title) + " by " + String(s.artist)), "book", "Songbook");
  };
  // A post of caracole serve's versions routes for a song, by its id (``action``: /versions/choose, /clear or
  // /keep-more), ``fields`` beside it; sent by the page's script, its request followed on the song's line.
  const versionsForm = (s, action, label, aria, title, fields) => {
    const form = songForm("versions-post", action, s);
    for (const [name, value] of Object.entries(fields || {})) form.appendChild(hidden(name, value));
    const go = el("button", "btn small", label);
    go.type = "submit";
    go.setAttribute("aria-label", aria);
    go.title = title;
    form.appendChild(go);
    postInPlace(form, go, s);
    return form;
  };
  // A song's recording (its card's ``recording``), played from its tile (card.js), whose body is ``go`` and its glyph
  // in ``ico``: ▶, and ❚❚ while it plays. One <audio> for the page, its source caracole serve's GET /audio/song
  // (web/audio_routes.py: the song's file by its record, never a path; media-src 'self'), asked for at the first press.
  // In the app one of the computer's (``rec.on``, its name) comes from there first, and is on the phone from then on.
  let player = null;
  // One that failed isn't playing, whatever ``paused`` says (Firefox leaves it false).
  const isPlaying = (rec) => Boolean(player) && player.getAttribute("src") === rec.src && !player.paused && !player.error;
  const playRecording = (s, rec, go, ico) => {
    if (!player) {
      player = document.createElement("audio");
      player.preload = "none";
      player.hidden = true;
      document.body.appendChild(player);
      // Told to the tiles in the page then: a card is made again as its song changes, and its old tile goes.
      const tell = () => document.querySelectorAll(".tile-recording .tile-open").forEach((tile) => {
        tile.dispatchEvent(new Event("recording"));
      });
      for (const kind of ["play", "pause", "ended", "emptied", "error"]) player.addEventListener(kind, tell);
    }
    const from = go.querySelector(".tile-from");
    from.setAttribute("aria-live", "polite");
    const show = () => {
      const on = isPlaying(rec);
      ico.replaceChildren(glyph(on ? "pause" : "play"));
      go.setAttribute("aria-label", (on ? "Pause" : "Play") + " the recording of " + String(s.title));
    };
    go.addEventListener("recording", show);
    go.addEventListener("click", () => {
      if (isPlaying(rec)) {
        player.pause();
        return;
      }
      if (player.error || player.getAttribute("src") !== rec.src) player.src = rec.src;
      const far = rec.here !== true;
      from.classList.remove("whole");
      from.textContent = far ? "Getting it from " + rec.on : card.recordingSays(rec);
      player.play().then(() => {
        rec.here = true;
        from.textContent = card.recordingSays(rec);
      }, (e) => {
        from.classList.toggle("whole", e.name !== "AbortError");
        from.textContent = e.name === "AbortError" ? card.recordingSays(rec)
          : far ? "Can't get it from " + rec.on + ". Is it on, and on this network?"
          : "Can't reach it. Reload the page and try again";
        show();
      });
    });
    show();  // it may be playing already
  };
  // What a card's drawers do with a song's versions (card.js ``acts``), each made when its drawer opens. Served,
  // while no request of the song waits or runs (its line says how that goes) and it isn't ignored: Use
  // (``caracole versions --choose``, a [pin]), the default row's Use while you chose another (``--clear``), Fetch
  // them (``--keep-more``, "Fetch 10 more" when more are left than one lookup keeps), and a LaCuerda row's Use, the
  // lookup that keeps that LaCuerda sheet. From the file, which can ask nothing, the command that fetches the versions not kept.
  const drawerActs = (s) => {
    if (!server) return { keepMoreCommand: "caracole versions --keep-more " + shellNames(String(s.display)) };
    const title = String(s.title);
    const names = title + " by " + String(s.artist);
    const free = () => idle(s);
    return {
      choose: (v, ver) => (free() ? versionsForm(s, "/versions/choose", "Use", "Use " + ver + " of " + names,
        "Makes it the sheet the title opens: a [pin] in overrides.toml",
        { tab: String(v.tab) }) : null),
      // The default row's Default while you chose another ("Use caracole's pick for …"), or, where your choice is
      // caracole's own pick or that pick isn't kept, the ✓ row's "✓ Default" or "✓ Unpin" ("Unpin the sheet of …"):
      // your choice taken out of [pin] (no Back to our pick: the card pass of 2026-12-01).
      clear: (word) => {
        if (!free()) return null;
        const unpin = Boolean(word) && word.startsWith("✓");
        return versionsForm(s, "/versions/clear", word || "Default",
          (unpin ? "Unpin the sheet of " : "Use caracole's pick for ") + names,
          unpin ? "Takes your choice out of [pin]: caracole picks the sheet again"
            : "Use caracole's pick: the best rated version with the most of the lyrics");
      },
      keepMore: (rest, n) => {
        if (!free() || !(n > 0)) return null;
        const some = n < rest;
        return versionsForm(s, "/versions/keep-more", some ? "Fetch " + n + " more" : "Fetch them",
          "Fetch " + (some ? n + " more versions" : rest === 1 ? "the version" : "the " + rest + " versions") + " of " +
          title + " from UG",
          "Keeps them beside the sheet, 1 request each");
      },
      play: (rec, go, ico) => playRecording(s, rec, go, ico),
      // Its recording let go of (caracole audio --remove): the copy of a file you gave, or a video's sound; in the app
      // the phone's copy of the computer's.
      unrecord: (rec) => {
        const copy = typeof rec.on === "string";
        if (!free() || rec.here !== true || (rec.kind === "bought" && !copy)) return null;
        const form = versionsForm(s, "/audio/remove", "Remove", "Remove the recording of " + names,
          "Deletes " + (copy ? "this phone's copy; it stays on " + rec.on : (rec.kind === "youtube" ? "the video's sound"
            : "caracole's copy of the file") + "; its sheets stay"));
        form.addEventListener("submit", () => {
          if (isPlaying(rec)) player.pause();
        });
        return form;
      },
      useLaCuerda: (x, ver) => (free() ? lookupForm(s, "Use", "Use LaCuerda's " + ver + " of " + names,
        "Fetches the song and keeps this LaCuerda sheet", String(x.href)) : null),
    };
  };
  // A song's card (card.js), under its line's chevron, which its title opens too, in sections, a heading each (the
  // owner's pick of 2026-12-19, "B", its Add or fix split by what its rows do): its head (cardHead); Play, what you play
  // from it as tiles and their versions' drawer; what needs you, with no heading (its picker or what to do about its
  // match, where its audio stands, a LaCuerda pick, Look in the index); Find or make (Make a sheet, Lyrics under another
  // name, the transcription offers, Look everything up again; LaCuerda's sheet a row of its sheet's drawer); Elsewhere;
  // Your library (Add to a songbook, Remove); Harmony; its other files; About (aboutOf). Made the first time the chevron
  // opens it (rows.js foldMore), once a line, from the song and its request as they are then: a card first opened while
  // the song's request waits or runs has no Look everything up again and a picker that only lists; one first opened while
  // its removal counts down has its forms' buttons waiting with the line's (countdownIn). ``chevron``: its line's, which
  // its head's close presses.
  const cardFor = (s, chevron) => {
    const id = Number(s.id);
    const more = [cardHead(s, chevron)];
    const band = bandOf(s);  // under a filter, the parts that play it, at its top
    if (band) more.push(band);
    // What you play from it first, what a card is opened for, and every file a tile shows: the rest, any, a group of
    // their own.
    const claimed = new Set();
    const asked = server ? jobOfSong(id) : null;
    const again = server && !removing.has(id) && !busy.has(id) && !(asked && isActive(asked)) ? againActions(s) : null;
    const shown = card.tiles(s, { guitar: Boolean(server && server.guitar), acts: drawerActs(s), claimed,
      lacuerdaExtra: again && again.lacuerda });
    if (shown) more.push(section("Play", [shown]));
    // The picker, or the note that says why there is none.
    const picker = SHOWS.review(s) && listOf(s.candidates).length > 0 ? makePicker(s) : null;
    if (picker) {
      // The line's button says Pick the match: its picker folds as a read-only one does, "3 candidates".
      const summary = picker.querySelector("summary");
      summary.className = "picker-open";
      summary.textContent = plural(listOf(s.candidates).filter((c) => c && c.ref).length, "candidate");
      more.push(picker);
    } else {
      const why = unpicked(s);
      if (why) more.push(why);
    }
    const fromYouTube = youtubeNote(s);
    if (fromYouTube) more.push(fromYouTube);
    const picked = lacuerdaNote(s);
    if (picked) more.push(picked);
    if (server && s.notFound && s.status === "wanted" && !removing.has(id)) {
      const look = el("div", "actions");
      look.appendChild(lookLink(s, "btn small"));
      more.push(look);
    }
    // Find or make: the lyrics sites before Whisper, their search above Transcribe the lyrics.
    const finding = section("Find or make", [rowsOf([
      server ? makeSheet(s) : null,  // from a video or an audio file: one row, its dialog
      server ? lyricsPanel(s, s.lyrics === "missing") : null,
      again && again.again]), server ? transcribeOffer(s) : null, server ? overrideOffer(s) : null]);
    if (finding) more.push(finding);
    const elsewhere = card.findElsewhere([{ heading: "Find the chords", links: s.links },
      { heading: "Buy the track, for an auto sheet", links: s.buy }]);
    if (elsewhere) more.push(elsewhere);
    const yours = section("Your library", [rowsOf([byIndex.has(id) ? bookButton(s) : null,
      server && !removing.has(id) ? removeForm(s) : null], true)]);  // removing: its action says so
    if (yours) more.push(yours);
    const harmony = harmonyOf(s);
    if (harmony) more.push(harmony);
    const info = listOf(s.files).find((f) => f && f.name === "info.json") || null;  // no link of the card's
    const others = listOf(s.files).filter((f) => f && !claimed.has(f) && f !== info);
    if (others.length) {
      const files = el("div", "actions");
      for (const f of others) files.appendChild(link(f, "btn small"));
      more.push(section("Files", [files]));
    }
    if (server && !server.guitar && listOf(s.files).some((f) => f && typeof f.guitarPage === "string" && f.guitarPage)) {
      more.push(el("p", "note", "Guitar Pro files are downloads until caracole serve has alphaTab " +
        "(CARACOLE_ALPHATAB_DIR)."));
    }
    const about = section("About", [aboutOf(s, card.sites(listOf(s.sites)))]);
    if (about) more.push(about);
    const r = removals.get(id);  // counting down: its buttons wait as the line's do, until it is undone
    if (r) for (const part of more) if (part instanceof Element) holdForms(part, r);
    return more;
  };
  // A card's head: the song's name and artist, as the line shows them, and a close button. In place it shows only
  // once the whole of its line is under the bar kept at the top (watchAway), and a screen reader never hears it there
  // (the line says the same, so it hears it once), the chevron the keyboard's way to close; the pane's heading, its
  // button closing the card. Its close presses the chevron of the line it is on now (refill moves it into the line
  // drawn before), and gives that chevron the focus.
  const cardHead = (s, chevron) => {
    const head = el("div", "card-head");
    head.setAttribute("aria-hidden", "true");
    const inner = head.appendChild(el("div", "card-head-in"));
    const title = shownName(s, s.title);
    const name = inner.appendChild(el("h2", "card-name", title));
    name.id = "card-name-" + s.id;
    const artists = listOf(s.artists);
    const by = artists.length > 1 ? artists.join(", ") : shownName(s, s.artist);
    if (by) name.appendChild(el("span", "card-by", " \u00b7 " + by));
    // The key at the line's right end (the owner's card pass of 2026-12-01), its source its tooltip, a tap's on a
    // touch screen; in place, as the close, out of Tab's way (the line says the key).
    if (typeof s.key === "string" && s.key) {
      const key = inner.appendChild(rowKit.tapTip(shortKey(s.key), keyText(s), "card-key"));
      key.querySelector("button").setAttribute("tabindex", "-1");
    }
    const close = inner.appendChild(el("button", "card-close"));
    close.type = "button";
    close.setAttribute("aria-label", "Close " + String(title));
    close.setAttribute("tabindex", "-1");
    close.appendChild(glyphFor("close"));
    close.addEventListener("click", () => {
      if (!chevron) return;
      const fromPane = Boolean(pane && pane.contains(close));
      closeCard(chevron.parentNode);
      chevron.focus({ preventScroll: !fromPane });  // the line's own close, where the head's was; from the pane, in view
    });
    return head;
  };
  // While a card open in place is on the screen, and its line, all of it (the title's row, the request's line and its
  // steps), is under the bar kept at the top, its head shows, stuck under the bar (``head-away`` on the card,
  // library.css), so that it never lies over a part of the line still showing. One IntersectionObserver, whose screen
  // begins under the bar (its height, which the bar's ResizeObserver gives it), watches each card open in place and the
  // mark at the top of it (``.card-top``, library.css: where the card begins, under the line): the head shows while the
  // mark is above that screen and the card still in it. It reads no layout. A card closed in place, however it was,
  // brings its line back into view, under the bar (its scroll-margin-top, library-screens.css), with no motion where
  // less is asked for.
  const awayCards = new Map();  // a chevron -> its card open in place: { card, top, above, on }
  const awayOf = new Map();  // a card, or the mark at its top -> its chevron
  let awayWatch = null;
  const awayGone = (chevron) => {
    const away = awayCards.get(chevron);
    if (!away) return;
    away.card.classList.remove("head-away");
    awayCards.delete(chevron);
    for (const target of [away.card, away.top]) {
      awayOf.delete(target);
      if (awayWatch) awayWatch.unobserve(target);
    }
  };
  // A line a search leaves out keeps its card open, and its card watched for when it shows again.
  const awaySeen = (seen) => {
    for (const entry of seen) {
      const away = awayCards.get(awayOf.get(entry.target));
      if (!away) continue;
      if (entry.target === away.card) away.on = entry.isIntersecting;
      else away.above = !entry.isIntersecting && Boolean(entry.rootBounds)
        && entry.boundingClientRect.top < entry.rootBounds.top;
      away.card.classList.toggle("head-away", away.card.isConnected && away.above && away.on);
    }
  };
  const watchAway = (barHeight) => {
    if (!("IntersectionObserver" in window)) return;
    if (awayWatch) awayWatch.disconnect();
    awayWatch = new IntersectionObserver(awaySeen, { rootMargin: "-" + Math.round(barHeight) + "px 0px 0px 0px" });
    for (const target of awayOf.keys()) awayWatch.observe(target);
  };
  // A card open in place, watched for its head (above).
  const watchInPlace = (card, chevron) => {
    let top = card.querySelector(":scope > .card-top");
    if (!top) {
      top = card.appendChild(el("span", "card-top"));
      top.setAttribute("aria-hidden", "true");
    }
    awayGone(chevron);
    awayCards.set(chevron, { card, top, above: false, on: false });
    for (const target of [card, top]) {
      awayOf.set(target, chevron);
      if (awayWatch) awayWatch.observe(target);
    }
  };
  // --- the laptop's pane (body.html #card-pane, library.css) --------------------------------------------------------
  // From 1200 px a song's line opened (its chevron, its title) is selected: its card leaves the line for the pane
  // beside the list (selectLine), the line marked (.selected, aria-current), the card's head the pane's heading, heard,
  // its close a stop of Tab's, the pane named by it; opened by the keyboard (Enter or Space on the chevron), the focus
  // goes to the song's name there. Closed (its chevron again, the head's close, another line's opened, its line gone
  // from the list), the card goes back under its line's chevron, closed, and the pane says what it is for (unselect).
  // Narrower than 1200 px the card in the pane goes back under its line, open; wider, the card opened last of those
  // open under their lines goes to the pane, and the others close. Escape in the pane, one the card's own parts left,
  // gives the focus back to the line's chevron, the card staying where it is. A card, opened or closed, is no step of
  // the browser's history, at any width.
  const paneEmpty = pane ? pane.querySelector(".pane-empty") : null;
  const paneWide = pane && window.matchMedia ? window.matchMedia("(min-width: 1200px)") : null;
  const paneSteps = el("div", "steps pane-steps");
  const headOf = (card) => card.querySelector(":scope > .card-head");
  // The card's head: the pane's heading (``on``: heard, its close a stop of Tab's, its name where the keyboard lands),
  // or, in place, the screen reader's never.
  const asHeading = (card, on) => {
    const head = headOf(card);
    if (!head) return;
    if (on) head.removeAttribute("aria-hidden");
    else head.setAttribute("aria-hidden", "true");
    for (const stop of head.querySelectorAll(".card-close, .card-key button")) {
      if (on) stop.removeAttribute("tabindex");
      else stop.setAttribute("tabindex", "-1");
    }
    const name = head.querySelector(".card-name");
    if (name && on) name.tabIndex = -1;
    else if (name) name.removeAttribute("tabindex");
  };
  // The selected line's steps, listed under its card's head in the pane: a copy of the list drawSteps keeps under the
  // line (steps.css shows it there while the card is open in place; the selected line shows its frozen bar instead).
  const showSteps = () => {
    const card = selected ? cardOf(selected) : null;
    const list = selected ? selected.querySelector(":scope > .steps > .step-list") : null;
    if (!card || !list || card.parentNode !== pane) {
      paneSteps.remove();
      paneSteps.replaceChildren();
      return;
    }
    paneSteps.replaceChildren(list.cloneNode(true));
    const head = headOf(card);
    if (head) head.after(paneSteps);
    else card.prepend(paneSteps);
  };
  // ``line`` selected, its ``card`` in the pane already.
  const toPane = (line, card) => {
    selected = line;
    pane.style.minHeight = "";
    const more = chevronOf(line);
    if (more) awayGone(more);  // no more in place
    line.classList.add("selected");
    line.setAttribute("aria-current", "true");
    asHeading(card, true);
    const name = card.querySelector(".card-name");
    if (name) pane.setAttribute("aria-labelledby", name.id);
    paneEmpty.hidden = true;
    showSteps();
  };
  // The focus on a node of a card that moves (crossing 1200 px: a node moved loses it) given back to it, else (one that
  // can't take it there: the head's close, hidden in place) to ``instead``. Crossing down, the pane is hidden, and the
  // browser blurs its node, before the media query's change is heard: a node of a card that lost the focus to nothing
  // is remembered for two frames (``blurred``), which a deliberate click elsewhere then outlasts.
  let blurred = null;
  document.addEventListener("focusout", (e) => {
    const node = e.target instanceof Element && !e.relatedTarget && e.target.closest(".song-card") ? e.target : null;
    blurred = node;
    if (node) requestAnimationFrame(() => requestAnimationFrame(() => { if (blurred === node) blurred = null; }));
  });
  document.addEventListener("focusin", () => { blurred = null; });
  const focusIn = (card) => (!card ? null : card.contains(document.activeElement) ? document.activeElement
    : blurred && card.contains(blurred) ? blurred : null);
  const focusAgain = (node, instead) => {
    if (!node || document.activeElement === node) return;
    node.focus({ preventScroll: true });
    if (document.activeElement !== node && instead && instead.isConnected) instead.focus({ preventScroll: true });
  };
  const selectLine = (line, card, byKeyboard) => {
    if (selected && selected !== line) closeCard(selected);  // its chevron's click puts its card back (unselect)
    if (selected && selected !== line) unselect();
    const focused = focusIn(card);  // open in place before
    pane.appendChild(card);
    pane.scrollTop = 0;
    toPane(line, card);
    const name = card.querySelector(".card-name");
    if (byKeyboard && name) name.focus();
    else focusAgain(focused, name);
  };
  const unselect = (how) => {
    const line = selected;
    if (!line) return;
    const keepOpen = Boolean(how && how.keepOpen);
    const card = cardOf(line);
    const more = chevronOf(line);
    const focused = focusIn(card);
    selected = null;
    showSteps();  // out of the card
    line.classList.remove("selected");
    line.removeAttribute("aria-current");
    if (card && card.parentNode === pane) {
      asHeading(card, false);
      if (more) more.after(card);
      else line.appendChild(card);
      card.hidden = !keepOpen;
    }
    if (more && !keepOpen) more.setAttribute("aria-expanded", "false");
    if (more && keepOpen && card) watchInPlace(card, more);
    pane.removeAttribute("aria-labelledby");
    paneEmpty.hidden = false;
    if (focused && keepOpen) focusAgain(focused, more);  // open under its line now
    else if (focused && more && more.isConnected) more.focus({ preventScroll: true });
  };
  // A selected line drawn again (refill): ``line``, old or fresh, with its new card, opened, in the old one's place in
  // the pane (``shown``); with none (a song gone, seconds after Remove), the pane empty, as tall as it was until it
  // holds another card, so that nothing on the screen moves but the line.
  const placeAgain = (old, line, shown) => {
    const had = shown.contains(document.activeElement);
    const more = chevronOf(line);
    const card = more && more.getAttribute("aria-expanded") === "true" ? cardOf(line) : null;
    if (old !== line) {
      old.classList.remove("selected");
      old.removeAttribute("aria-current");
    }
    if (!card) {
      const tall = pane.getBoundingClientRect().height;
      if (tall) pane.style.minHeight = tall + "px";
      selected = null;
      showSteps();
      shown.remove();
      line.classList.remove("selected");
      line.removeAttribute("aria-current");
      pane.removeAttribute("aria-labelledby");
      paneEmpty.hidden = false;
      const p = line.querySelector(".progress");
      if (had && p && line.isConnected) focusOn(p);
      return;
    }
    shown.replaceWith(card);
    toPane(line, card);
    const name = card.querySelector(".card-name");
    if (had && name) name.focus({ preventScroll: true });
  };
  // A card closed where it is, quietly (no scroll back to its line), as the pane takes another.
  const shut = (more) => {
    const away = awayCards.get(more);
    const had = Boolean(away && away.card.contains(document.activeElement));
    more.setAttribute("aria-expanded", "false");
    if (away) away.card.hidden = true;
    awayGone(more);
    if (had && more.isConnected) more.focus({ preventScroll: true });
  };
  // From 1200 px the card opened last of those open under their lines goes to the pane, and the others close; while
  // another tab shows (no line to see), they stay open where they are until the Library shows again.
  const toWide = () => {
    if (!libraryView.checkVisibility() || selected) return;
    const open = Array.from(awayCards.keys()).reverse();  // the cards open in place, the last opened first
    const last = open.find((more) => more.parentNode && more.parentNode.checkVisibility());
    for (const more of open) if (more !== last) shut(more);
    if (last) selectLine(last.parentNode, awayCards.get(last).card, false);
  };
  // The selected line gone from the list (a search, a filter, the sites' results): its card back under it, closed.
  const keepSelected = () => {
    if (selected && !selected.checkVisibility()) unselect();
  };
  // A line's buttons stay on its row while they fit beside its title (and its artist), and go on a row of their own
  // under it where they don't (``plays-under``, library.css), at its end either way: from 720 px a band's line's,
  // where they wrap in their column (the last below the first: the title's column keeps its least, library.css, so
  // they wrap rather than cut it) and, from 1200 px, also where its title is cut short; from 1200 px, beside the pane,
  // a folded or flat line's, where they wrap. Measured in the one row, once a line, and again once the list's width,
  // the text's size, Select, the line itself (refill, an action gone) or its kind (its artist's band folded or
  // unfolded) changes; a line hidden is measured once it shows, and a line of a run off the screen (render's runs,
  // which content-visibility leaves unlaid) once its run comes near it, never by laying the run out to read it. Under
  // 720 px, none.
  const placedAt = new WeakMap();  // a line -> the list's width, the text's size, Select and its kind it was placed at
  const bandsWide = window.matchMedia ? window.matchMedia("(min-width: 720px)") : null;
  const wideAt = (query) => Boolean(query && query.matches);
  // The text's size: the root's font size and line height, the second what the Android app's pinch grows (the
  // WebView's text zoom leaves the font size at 16px), and what base.css's --sp, the tiles' size, reads.
  const textSize = () => {
    const root = getComputedStyle(document.documentElement);
    return root.fontSize + "/" + root.lineHeight;
  };
  const unplace = (line) => {  // placed again when it is a line of the list beside the pane next
    line.classList.remove("plays-under");
    placedAt.delete(line);
  };
  let playsFrame = 0;
  const PLACED = "section.artist .line, section.flat .line";
  const inBand = (line) => Boolean(line.closest("section.artist:not(.folded)"));
  const placeable = (line) => !line.matches(".hit, .miss") && line.querySelector(":scope > .line-title > .line-plays");
  const placesNow = (line) => wideAt(inBand(line) ? bandsWide : paneWide);  // at this width, of its kind
  // ``lines`` (placeable) placed where they are laid out, or in ``shown`` (runs on the screen), and weren't at this
  // width, text, Select and kind.
  const placeLines = (lines, shown) => {
    const main = libraryView.querySelector(".lib-main");
    const at = [main ? main.clientWidth : 0, textSize(), document.body.classList.contains("selecting")].join(" ");
    const kind = (line) => at + (inBand(line) ? " band" : "");
    const todo = lines.filter((line) => placedAt.get(line) !== kind(line)
      && (line.checkVisibility({ contentVisibilityAuto: true })
        || Boolean(shown && line.checkVisibility() && shown.has(line.closest(".cv")))));
    for (const line of todo) line.classList.remove("plays-under");
    const wraps = todo.filter((line) => {
      const chips = line.querySelectorAll(":scope > .line-title > .line-plays > .play");
      if (chips.length > 1 && chips[chips.length - 1].getBoundingClientRect().top
        > chips[0].getBoundingClientRect().top + 1) return true;
      if (!inBand(line) || !wideAt(paneWide)) return false;
      const title = line.querySelector(":scope > .line-title > h3");
      return Boolean(title) && title.scrollWidth > title.clientWidth;
    });
    for (const line of todo) placedAt.set(line, kind(line));
    for (const line of wraps) line.classList.add("plays-under");
  };
  const placePlays = () => {
    if (playsFrame) cancelAnimationFrame(playsFrame);
    playsFrame = 0;
    const under = Array.from(libraryView.querySelectorAll(".line.plays-under"));
    if (!wideAt(bandsWide)) {
      for (const line of under) unplace(line);
      return;
    }
    const lines = new Set(Array.from(libraryView.querySelectorAll(PLACED)).filter((l) => placeable(l) && placesNow(l)));
    for (const line of under) if (!lines.has(line)) unplace(line);  // a site's line now, none of the list's, or folded
    // A list just drawn has its runs laid out only as the next frame is made, so the lines that frame shows would be
    // placed a frame after it: the runs whose own box is on the screen (read without laying out what they hold) are
    // laid out now for their lines, as they would be in this frame anyway; never one off the screen.
    const shown = new Set(Array.from(list.querySelectorAll(".cv")).filter((cv) => {
      const box = cv.getBoundingClientRect();
      return box.bottom > 0 && box.top < innerHeight;
    }));
    placeLines(Array.from(lines), shown);
  };
  // Placed once a frame, however many lines a frame draws again (a poll's views, their refills), before it is painted.
  const placePlaysSoon = () => {
    if (!playsFrame) playsFrame = requestAnimationFrame(placePlays);
  };
  // A run come near the screen, laid out now (it isn't on the screen yet): its lines alone placed in the next frame,
  // not every line of the list again, as each frame of a scroll may bring one.
  const shownRuns = new Set();
  let runsFrame = 0;
  const placeRuns = () => {
    runsFrame = 0;
    const runs = Array.from(shownRuns).filter((run) => run.isConnected);
    shownRuns.clear();
    if (!wideAt(bandsWide) || playsFrame) return;  // every line is to be placed this frame anyway
    placeLines(runs.flatMap((run) => Array.from(run.querySelectorAll(PLACED))).filter((l) => placeable(l) &&
      placesNow(l)));
  };
  list.addEventListener("contentvisibilityautostatechange", (e) => {
    if (e.skipped || !wideAt(bandsWide)) return;
    shownRuns.add(e.target);
    if (!runsFrame) runsFrame = requestAnimationFrame(placeRuns);
  }, true);
  if (pane) {
    pane.addEventListener("keydown", (e) => {
      if (e.key !== "Escape" || e.defaultPrevented || e.isComposing || !selected) return;
      const more = chevronOf(selected);
      if (!more) return;
      e.stopPropagation();  // the page's own Escape (the search's) hears nothing
      more.focus();
    });
  }
  if (bandsWide && bandsWide.addEventListener) bandsWide.addEventListener("change", () => placePlays());
  if (paneWide) {
    paneWide.addEventListener("change", () => {
      placePlays();
      if (paneWide.matches) toWide(); else unselect({ keepOpen: true });
      keepSheetModal();
    });
  }
  if ("ResizeObserver" in window) {  // the list's width, or the text's size (its lines' height): placed again
    const main = libraryView.querySelector(".lib-main");
    let seen = "";
    if (main) {
      new ResizeObserver((entries) => {
        const now = entries[entries.length - 1].contentRect.width + " " + textSize();
        if (now === seen) return;
        seen = now;
        placePlaysSoon();
      }).observe(main);
    }
  }
  let wasSelecting = document.body.classList.contains("selecting");
  new MutationObserver(() => {  // Select on or off: a line's row has its box, and no Fetch
    const now = document.body.classList.contains("selecting");
    if (now !== wasSelecting) {
      wasSelecting = now;
      placePlaysSoon();
    }
  }).observe(document.body, { attributes: true, attributeFilter: ["class"] });
  document.addEventListener("caracole:tab", () => {  // the Library shown: its lines placed, an open card in the pane
    if (paneWide && paneWide.matches) toWide();
    placePlaysSoon();
  });
  // A song's card opened or closed (rows.js foldMore's ``onToggle``, ``e`` its click): from 1200 px in the pane;
  // under its line otherwise, where its head is watched while it is open and closing it brings its line back.
  const cardToggled = (open, card, chevron, e) => {
    const line = chevron && chevron.parentNode;
    if (!line) return;
    if (open && paneWide && paneWide.matches && line.isConnected) {
      selectLine(line, card, Boolean(e && e.isTrusted && e.detail === 0));
      return;
    }
    if (!open && line === selected) {
      unselect();
      return;
    }
    if (card.parentNode !== line) return;  // not in place
    if (open) {
      watchInPlace(card, chevron);
      return;
    }
    awayGone(chevron);
    if (line.isConnected) line.scrollIntoView({ block: "nearest", behavior: smooth() });
  };
  // A song's line: its title, then a button for each thing it holds to play from (card.js plays: its sheet, its Guitar
  // Pro file, its tab, its harmonica tab..., each opening it at once, none first), its status when it needs
  // something, its key, its main action (Fetch now's download icon, where it has one), how its request goes and its
  // removal's countdown; and its chevron, which its title opens too, whose card (``song-card``) cardFor makes the
  // first time it opens.
  const lineFor = (s) => {
    const id = Number(s.id);
    let chevron = null;  // its line's, once drawn
    const control = serverAction(s, canPick(s));
    const action = control.held ? control.action : null;
    const artists = listOf(s.artists);
    const keyed = typeof s.key === "string" && s.key;
    const status = statusOf(s);
    const line = resultRow({
      title: shownName(s, s.title),
      plays: card.plays(s, { guitar: Boolean(server && server.guitar) }),  // a button each, right after the title
      artist: artists.length > 1 ? artists.join(", ") : shownName(s, s.artist),  // shown where no group names it
      status: s.status,
      key: keyed ? s.key : "",
      keyText: keyed ? keyText(s) : "",
      badges: status ? [status] : [],
      action,
      more: () => cardFor(s, chevron),
      onToggle: (open, card, e) => cardToggled(open, card, chevron, e),
      onSearch: () => searchFor(String(s.artist)),  // the name searches for them, served or from a file
    });
    chevron = line.querySelector(":scope > .line-more");
    line.dataset.id = String(s.id);  // the Select mode finds the song's line by it
    shownSongs.set(line, s);
    line.querySelector(":scope > .line-panel").classList.add("song-card");
    // Its title, as its line's blank space, opens its card (rows.js foldMore: a click on the line's own row presses
    // its chevron, out of sight, the keyboard's); never one of its buttons, which open what they hold.
    line.querySelector(":scope > .line-title").classList.add("opens-card");
    if (s.status === "found") line.classList.add("have");  // set apart among a search's results (rows.css)
    // How the song's request goes, on a line of its own, and its lookup's steps under it.
    const job = server ? jobOfSong(id) : null;
    if (job) {
      showRequest(line, job);
    } else if (server && s.status === "wanted" && !removing.has(id) && busy.has(id)) {
      showLine(progressIn(line), { line: { tone: "running", text: "Fetching" } });
    }
    if (removals.has(id)) countdownIn(line, removals.get(id));  // drawn again while its removal counts down
    return lensLine(line, s);
  };
  // Under a progression's or a colour's filter (never a likeness), a line says under its title the parts that play it
  // (``p.line-parts``, partsWords), and its sheet button opens the sheet's page at the first of them (card.js aimSheet:
  // the sheet's own page alone, and not where every part plays it, which is no mark); its card, made already, its band
  // (placeBand); with no filter, none of them. Drawn for each lens once, kept by its title (lensDrawn: a line drawn
  // again has a title of its own).
  const lensDrawn = new WeakMap();
  const lensLine = (line, s) => {
    const title = line.querySelector(":scope > .line-title");
    const lens = state.prog ? "prog " + state.prog : state.colour ? "colour " + state.colour : "";
    if (!title || (lensDrawn.get(title) || "") === lens) return line;
    lensDrawn.set(title, lens);
    const was = line.querySelector(":scope > .line-parts");
    if (was) was.remove();
    const parts = lens ? lensPartsOf(s) : [];
    const said = partsWords(parts, Number(s.partCount));
    line.classList.toggle("lens-line", Boolean(said));  // its parts' row on a phone (rows.css), no :has() to scroll by
    if (said) {
      const named = el("p", "line-parts", said);
      named.dir = "auto";  // a right-to-left heading beside " · "
      title.after(named);
    }
    const places = parts.map((p) => p[0]);
    card.aimSheet(line, said && said !== "Every part" ? {
      address: (href) => sheetAddress(href, places, places[0], lensWords()),
      said: "Open the sheet at " + parts[0][1],
    } : null);
    const shown = cardOf(line);  // its card, made already: its band as the lens is now
    if (shown) placeBand(shown, s);
    return line;
  };
  const lines = new Map();  // song index -> its line, made the first time it shows
  const lineOf = (i) => {
    if (!lines.has(i)) lines.set(i, lineFor(songs[i]));
    return lensLine(lines.get(i), songs[i]);
  };
  // An artist's group: a header that names them and counts the songs of theirs you have, "Soda Stereo · you have
  // 2" (``counts.mine``: all of them, whatever the search or a filter leaves out), and, while the served page searches
  // the sites, the songs each site's index lists of theirs, "· UG 96 · LaCuerda 140 · Guitar Pro 12" (``counts.ug``,
  // ``counts.lacuerda``, ``counts.gtptabs``: gtptabs.com's; ``counts.note``, any other words); then their lines. The
  // name searches for them, served or from a file (searchFor; not a group that names no artist, ``artist.search``
  // false: a site's titles alone). An artist a search may have meant (``artist.meant``, a typo's "Did you mean") says so to a
  // screen reader, and their songs on the site that names them come first in the counts (``counts.theirs``: "7 songs
  // on UG"). Under the lines, the group's tail (``artist.tail``, tailOf's: "More by Estopa · 57"), if any.
  // An artist of one line and nothing else (no tail, no typo's, a group that names an artist) folds into it
  // (``folded``, library.css): no band, their name the line's overline, which searches for them; the heading stays, a
  // screen reader's alone, the name in it no button.
  let groupSerial = 0;
  const artistGroup = (artist, items, counts) => {
    const a = artist && typeof artist === "object" ? artist : { name: artist };
    const name = String(a.name || "");
    const c = counts && typeof counts === "object" ? counts : {};
    const mine = Number(c.mine) || 0;
    const tail = a.tail instanceof Node ? a.tail : null;
    const folds = listOf(items).length === 1 && !a.meant && !tail && a.search !== false;
    const section = el("section", a.meant ? "artist meant" : folds ? "artist folded" : "artist");
    section.dataset.artist = String(a.key || "");
    const heading = el("h2", "artist-title");
    groupSerial += 1;
    heading.id = "artist-" + groupSerial;
    section.setAttribute("aria-labelledby", heading.id);
    if (a.meant) heading.appendChild(el("span", "visually-hidden", "Did you mean "));
    heading.appendChild(name && a.search !== false && !folds ? artistSearch(name, () => searchFor(name))
      : el("span", "artist-name", name));
    const said = [c.theirs ? String(c.theirs) : "", mine ? "yours " + mine : "",
      Number(c.ug) ? "UG " + Number(c.ug).toLocaleString("en") : "",
      Number(c.lacuerda) ? "LaCuerda " + Number(c.lacuerda).toLocaleString("en") : "",
      Number(c.gtptabs) ? "Guitar Pro " + Number(c.gtptabs).toLocaleString("en") : "",
      Number(c.harptabs) ? "Harmonica " + Number(c.harptabs).toLocaleString("en") : "", c.note ? String(c.note) : ""]
      .filter(Boolean);
    if (said.length) {
      // The counts on the band's right: the separator for a screen reader alone, what shows in a span of its own
      // (yours alone: its number, with "yours" said in the hidden part).
      const counts = el("span", "artist-counts");
      const onlyMine = mine && said.length === 1;
      counts.appendChild(el("span", "visually-hidden", onlyMine ? " · yours " : " · "));
      counts.appendChild(el("span", "", onlyMine ? String(mine) : said.join(" · ")));
      heading.appendChild(counts);
    }
    section.appendChild(heading);
    const box = el("div", "lines");
    for (const item of listOf(items)) box.appendChild(item);
    section.appendChild(box);
    if (tail) section.appendChild(tail);
    return section;
  };
  // For lists the page doesn't make itself (the served page's type-ahead): the same rows and marks.
  window.caracole = Object.freeze({ resultRow, sourceMark, icons: ICONS });

  // mode, tonic: the songs in a mode, on a tonic (its pitch class, "9" for A), or both, in one key.
  // inst: the songs that have something for any of these (INSTRUMENTS, comma-separated), in the panel's order.
  // all: the search of the sites under the bar: served, as you type (searchesAsYouType); on the file, the line that
  // searches them, on Enter.
  // prog: the songs that play a progression alone, by its key (#prog=, from under a song's chevron, a viewer's Harmony
  // panel or the served search).
  // colour: the songs with a colour alone, by its id (#colour=, from a chip under a song's chevron); like: the songs
  // most like one (#like=, its identity, from its Similar songs), likest first. One of prog, colour and like at most.
  const state = { q: "", show: "all", sort: "artist", mode: "", tonic: "", inst: "", prog: "", colour: "", like: "",
    all: false };
  // The songs like state.like's, likest first (similar), and whether song i is one of them: worked out once for each
  // state.like (likeShown), until the songs change (forgetLikeness).
  let likeShown = null;
  const likeOrder = () => {
    if (!likeShown || likeShown.like !== state.like) {
      const order = similar(songByIdentity(state.like));
      likeShown = { like: state.like, order, set: new Set(order) };
    }
    return likeShown.order;
  };
  const likes = (i) => {
    likeOrder();
    return likeShown.set.has(i);
  };
  // Whether song i is among those the progression, the colour or the likeness shown leaves.
  const lensFits = (i) => (!state.prog || playsProg(songs[i], state.prog)) &&
    (!state.colour || coloursOf(songs[i]).indexOf(state.colour) >= 0) && (!state.like || likes(i));
  const lensOff = () => {
    state.prog = "";
    state.colour = "";
    state.like = "";
  };
  // The likeness shown's song's title; the colour's name; the progression's numerals, for what the list says.
  const likeTitle = () => {
    const i = songByIdentity(state.like);
    return i >= 0 ? String(shownName(songs[i], songs[i].title)) : "";
  };
  // Whether the owner asked for the sites' results in this search (Search the sites for…, Enter, More by…): typing on
  // stays there, the owner's choice of 2026-11-30 being your songs alone until they ask.
  let sitesAsked = false;
  // The name of the artist whose key (their sortArtist) is ``key``, as your songs write it; "" for none of yours.
  const artistName = (key) => {
    const s = key ? songs.find((song) => String(song.sortArtist || "") === key) : undefined;
    return s ? String(s.artist) : "";
  };
  // What the address says of the list (save() writes it): what the page opens on, and what Back brings again.
  const addressed = () => {
    const at = { q: "", show: "all", sort: "artist", mode: "", tonic: "", inst: "", prog: "", colour: "", like: "",
      all: false };
    try {
      const params = new URLSearchParams(location.hash.slice(1));
      at.q = params.get("q") || "";
      if (own.call(SHOWS, params.get("show"))) at.show = params.get("show");
      if (SORTS.indexOf(params.get("sort")) >= 0) at.sort = params.get("sort");
      // key: an exact key, as the Key menu wrote it once, in any spelling the library has; else a mode, a tonic.
      const exact = keyId(params.get("key"));
      const tonicAt = keyId(params.get("tonic"));
      if (keyGroups.has(exact)) {
        [at.tonic, at.mode] = exact.split(" ");
      } else {
        if (MODES.indexOf(params.get("mode")) >= 0) at.mode = params.get("mode");
        if (tonicAt) at.tonic = tonicAt.split(" ")[0];
      }
      at.inst = instList(String(params.get("inst") || "").split(","));
      at.prog = progKeyOf(String(params.get("prog") || "").slice(0, 200));
      // a colour's base id ("flat-seven" for "flat-seven/borrowed"), a chip or not (a colour no chip shows says why);
      // anything else none. A song's identity of the library's.
      const colour = String(params.get("colour") || "").slice(0, 100).split("/")[0];
      if (!at.prog && (chipOf(colour) || entryOf(NO_CHIP, colour))) at.colour = colour;
      const like = String(params.get("like") || "");
      if (!at.prog && !at.colour && songByIdentity(like) >= 0) at.like = like;
      // (never with On device: its songs are this device's, and the sites' are not; a way to them sets it back to All)
      at.all = params.get("all") === "1" && at.show !== "device" && sitesCan(at.q) && (!server || typedEnough(at.q));
      // by: an artist's name, as a sheet viewer's artist line links here (viewer/page.py artist_line); artist: an
      // artist's key (their sortArtist), as the one-artist view wrote it once (a bookmark, a link kept). Each is what
      // pressing their name here does, served or from a file and in the Android app's copy: the search for them
      // (searchFor's: their name in the box, your songs of theirs alone). Read once: the page
      // then writes its own address for it (``cameBy``, below).
      const by = normal(params.get("by") || "");
      const named = artistName(params.get("artist") || "");
      if ((by || named) && !at.q && !at.prog && !at.colour && !at.like) {
        at.q = by || named;
        at.all = false;  // your songs of theirs: More by… brings the sites'
      }
    } catch (err) {
      // A malformed address: the defaults.
    }
    return at;
  };
  Object.assign(state, addressed());
  sitesAsked = state.all;
  const tonicButtons = CIRCLE.map((pc) => {
    const b = el("button");
    b.type = "button";
    b.dataset.pc = String(pc);
    b.setAttribute("aria-pressed", "false");
    byId("tonics").appendChild(b);
    return b;
  });
  // The filters of the panel that are on, as Filter counts them: the status, each type, and the key.
  const instsChosen = () => (state.inst ? state.inst.split(",") : []);
  const keyChosen = () => Boolean(state.mode || state.tonic);
  const filtersOn = () => (state.show !== "all" ? 1 : 0) + instsChosen().length + (keyChosen() ? 1 : 0);
  // The key chosen in words: "A minor" (both), "a minor key" (the mode), "E major or minor" (the tonic).
  const keySaid = () => (state.mode && state.tonic ? keyNamed(Number(state.tonic), state.mode)
    : state.mode ? "a " + state.mode + " key" : tonicName(Number(state.tonic), "") + " major or minor");
  // The filters the songs list keeps to, the search aside: the panel's. Clear (the toolbar's), Clear all (the
  // panel's) and an empty list's Show all let every one go; the search stays.
  const filtered = () => filtersOn() > 0;
  const clearFilters = () => {
    state.show = "all";
    state.inst = "";
    state.mode = "";
    state.tonic = "";
  };
  // Them in words, for an empty list: "wanted songs with a harmonica tab in B minor", "songs needing review".
  const STATUS_SAID = { found: "found songs", device: "songs on this device", wanted: "wanted songs" };
  const filtersSaid = () => {
    const words = [label(STATUS_SAID, state.show) || "songs"];
    if (state.inst) words.push("with " + instsChosen().map((x) => INST_SAID[x]).join(" or "));
    if (keyChosen()) words.push("in " + keySaid());
    if (state.show === "review") words.push("needing review");  // after the filters: "songs in B minor needing review"
    return words.join(" ");
  };
  const filterCount = byId("filter-count");
  const filterLive = byId("filter-live");
  const showN = byId("show-n");
  const glyphFor = caracoleRows({}).glyph;
  filterButton.prepend(glyphFor("sliders"));
  for (const c of instChips) c.prepend(glyphFor(instGlyph(c.dataset.inst)));
  sort.before(glyphFor("sort"));
  const save = () => {
    const params = new URLSearchParams();
    let was = new URLSearchParams();
    try {
      was = new URLSearchParams(location.hash.slice(1));
    } catch (err) {
      // A malformed address: nothing of the Songbooks tab's to keep.
    }
    for (const name of ["tab", "book"]) if (was.get(name)) params.set(name, was.get(name));  // songbooks.js's
    if (state.q) params.set("q", state.q);
    if (state.show !== "all") params.set("show", state.show);
    if (state.sort !== "artist") params.set("sort", state.sort);
    // An exact key, as the address had it before (the library's commonest spelling); else its mode and its tonic.
    if (state.mode && state.tonic && keyGroups.has(state.tonic + " " + state.mode)) {
      params.set("key", keyGroups.get(state.tonic + " " + state.mode).value);
    } else {
      if (state.mode) params.set("mode", state.mode);
      if (state.tonic) params.set("tonic", tonicName(Number(state.tonic), state.mode));
    }
    if (state.inst) params.set("inst", state.inst);
    if (state.prog) params.set("prog", state.prog);
    if (state.colour) params.set("colour", state.colour);
    if (state.like) params.set("like", state.like);
    if (state.all) params.set("all", "1");
    try {
      history.replaceState(history.state, "", "#" + params.toString());
    } catch (err) {
      // Some browsers refuse this for local files; the page works the same, it just isn't remembered.
    }
  };

  const plural = (n, word) => n + " " + word + (n === 1 ? "" : "s");
  const arrived = new Map();  // song id -> the data of a song new to the library since the page loaded
  // A song removed since the page loaded counts nowhere, and its line leaves the list (leaveSoon).
  const counted = (s) => s.status !== "removed";
  const narrow = window.matchMedia ? window.matchMedia("(max-width: 719px)") : null;  // a phone: the placeholder is short
  // The library's songs as the foot line's "N songs" counts them: those the page has and those that arrived since
  // (drawn under the bar, never in the list), less the removed.
  const everySong = () => songs.concat(Array.from(arrived.values())).filter(counted);
  // The songs the list can show under a Status, which a count's link names: the page's own, less the removed.
  const listSongs = () => songs.filter(counted);
  // A count's link at the list's foot or in the Journal (requests.js): the Library tab shown, then the Filter's Status
  // set as the panel sets it (chooseShow), the list's top brought into view and the focus on its first line, as a lens
  // does (setLens). Where showing the library took the step out of it back (tabs.js's show answers true), the Status
  // waits for that Back to land, after this script's own popstate handler restores the library's entry. A press
  // while one waits replaces its Status: the last press wins (``pendingShow``, one listener). There the scroll and
  // the focus wait a frame more, past the scroll a browser may restore after popstate. A count leaves the sites'
  // search (``chooseShow``'s ``leaveSites``): its lines, never the sites' results.
  let pendingShow = "";
  const toTop = () => {
    window.scrollTo(0, 0);
    focusList();
  };
  const applyShow = (show) => {
    chooseShow(show, true);
    toTop();
  };
  const landed = () => {
    const show = pendingShow;
    pendingShow = "";
    if (!show) return;
    chooseShow(show, true);
    requestAnimationFrame(toTop);
  };
  const showStatus = (show) => {
    if (pendingShow) {
      pendingShow = show;
      return;
    }
    const tabs = window.caracoleTabs;
    const library = tabs && tabs.names[0];
    if (library && tabs.current() !== library && tabs.show(library)) {
      pendingShow = show;
      window.addEventListener("popstate", landed, { once: true });
      return;
    }
    applyShow(show);
  };
  const STATUS_LINKS = {
    wanted: { name: "Wanted", words: (n) => n + " wanted", title: "Show the wanted songs" },
    review: {
      name: "Need review",
      words: (n) => n + (n === 1 ? " needs review" : " need review"),
      title: "Show the songs that need review",
    },
  };
  // The links of the wanted songs and of those that need review, fresh ones each call, a count of zero left out: the
  // count alone where ``short`` (the page's About, whose row names it), else its words. Each a real link (#show=…,
  // the page's own address of that Status): a click with Ctrl, Meta, Shift or Alt held, or of another button, is left
  // to the browser, as tabs.js leaves one. The list's songs are counted (listSongs), so that a count pressed shows
  // that many lines.
  const statusLinks = (short) => {
    const links = [], every = listSongs();
    for (const show of Object.keys(STATUS_LINKS)) {
      const n = every.filter((s) => SHOWS[show](s)).length;
      if (!n) continue;
      const words = STATUS_LINKS[show].words(n);
      const link = el("a", "status-link", short ? String(n) : words);
      if (short) link.setAttribute("aria-label", words);
      link.href = "#show=" + show;
      link.dataset.status = show;
      link.title = STATUS_LINKS[show].title;
      link.addEventListener("click", (e) => {
        if (e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
        e.preventDefault();
        showStatus(show);
      });
      links.push(link);
    }
    return links;
  };
  // The page's foot, About this library (body.html #lib-about; the owner's ask of 2026-12-28), a row a fact as a song's
  // card has its own (factsOf): its Songs, those Wanted and those that Need review, each a link (statusLinks), the
  // Ignored, a count of zero left out; when caracole Updated the page, and which Version (none named by a page an older
  // one wrote). Its numbers are the Filter panel's predicates (SHOWS), library-wide: no query, Key or Type narrows
  // them. Songs counts the ignored, as the box's placeholder does, and the songs just asked for; the links, the list's
  // songs alone. Drawn again only when its words change, so a link the focus rests on keeps it.
  const summarize = () => {
    const every = everySong();
    const facts = factsOf([["Songs", every.length],
      ...statusLinks(true).map((link) => [STATUS_LINKS[link.dataset.status].name, link]),
      ["Ignored", every.filter((s) => s.status === "ignored").length], ["Updated", caracoleSaid(data.generated)],
      ["Version", typeof data.caracole === "string" ? data.caracole : ""]]);
    const about = byId("about");
    if (facts && about.textContent !== facts.textContent) about.replaceChildren(...facts.childNodes);
    byId("lib-about").hidden = !facts;
    // Served on a wide screen, the box says it takes a link too (a video's, a UG page's: youtubeVideo, ugLink); a
    // phone, and the file, which reads no link, count the songs it searches.
    input.placeholder = server && !every.length ? "Search or add a song"
      : server && !(narrow && narrow.matches) ? "Search, or paste a link"
        : "Search " + plural(every.length, "song");
    document.dispatchEvent(new CustomEvent("caracole:counts"));  // the Journal's line follows the foot
  };
  if (narrow && narrow.addEventListener) narrow.addEventListener("change", () => summarize());
  // Getting started (the spec's 4.4): a card first in the list on a first start, its steps the data's server.start
  // (caracole serve's library_page.start_member: song, phone; the phone's app writes catalogues, song, computer), each
  // a link where ``go`` names one (this page's #…, or the app's /app/…), the song's a button to the box. A step is done
  // as the data says, the song's once the page has a song, a sync's once one ends done here, or when the app says so
  // (window.caracoleStart.done). It shows where the page loaded with no songs, or showed it before and it wasn't put
  // away; Hide, or every step done, puts it away for good in this browser (localStorage caracole-start).
  const START = {
    catalogues: ["Download the site catalogues", "Search six sites offline"],
    song: ["Look up your first song", "Type its name in the box above"],
    computer: ["Sync with a computer", "Optional"],
    phone: ["Sync with your phone", "Optional"],
  };
  const START_KEY = "caracole-start";
  const start = server && server.start && typeof server.start === "object" ? server.start : null;
  const startStored = () => {
    try {
      return localStorage.getItem(START_KEY);
    } catch (err) {
      return null;
    }
  };
  const startKeep = (value) => {
    try {
      localStorage.setItem(START_KEY, value);
    } catch (err) { /* no storage: it shows again at the next first start */ }
  };
  let startOn = Boolean(start) && startStored() !== "hidden" && (!songs.length || startStored() === "shown");
  const startMarked = new Set();  // steps done since the page loaded: a sync ended here, or the app's word
  const startGo = (href) => (typeof href === "string" && (/^#/.test(href) || /^\/app\//.test(href)) ? href : null);
  const stepDone = (name) => (name === "song" ? songs.length > 0 || arrived.size > 0
    : startMarked.has(name) || Boolean(start.done && typeof start.done === "object" && start.done[name] === true));
  const putStartAway = (focus) => {
    startOn = false;
    startKeep("hidden");
    const card = byId("start");
    const had = Boolean(card) && card.contains(document.activeElement);
    if (card) card.remove();
    if (!focus && !had) return;
    // On a phone the box's focus is search mode, the keyboard and a step of history: the list's first thing takes it.
    const first = narrow && narrow.matches ? list.firstElementChild : null;
    if (!first) {
      input.focus();
      return;
    }
    if (!first.matches("a[href], button, input, [tabindex]")) first.tabIndex = -1;
    first.focus({ preventScroll: true });
  };
  const startCard = () => {
    const old = byId("start");
    if (!startOn) {
      if (old) old.remove();
      return;
    }
    const steps = listOf(start.steps).map(String).filter((name) => own.call(START, name));
    const done = steps.filter(stepDone);
    if (!steps.length || done.length === steps.length) {
      putStartAway(false);
      return;
    }
    startKeep("shown");
    const card = el("section", "start-card");
    card.id = "start";
    card.setAttribute("aria-labelledby", "start-head");
    const top = el("div", "start-top");
    const head = el("h2", null, "Getting started");
    head.id = "start-head";
    const count = el("p", "start-count");
    const hide = button("Hide", "small edge start-hide", () => putStartAway(true));
    count.append(el("span", null, done.length + " of " + steps.length), hide);
    top.append(head, count);
    const rows = el("ol", "start-steps");
    const go = start.go && typeof start.go === "object" ? start.go : {};
    for (const name of steps) {
      const finished = done.includes(name);
      const row = el("li", "start-step");
      row.dataset.step = name;
      row.dataset.done = String(finished);
      const href = own.call(go, name) ? startGo(go[name]) : null;
      let to;
      if (href) {
        to = el("a", "start-go");
        to.href = href;
      } else {
        to = el("button", "start-go");
        to.type = "button";
        to.addEventListener("click", () => input.focus());
      }
      const mark = el("span", "start-mark");
      mark.setAttribute("aria-hidden", "true");
      const size = name === "catalogues" && start.size ? " · " + String(start.size) : "";
      to.append(mark, el("span", "start-name", START[name][0]), el("span", "start-detail", START[name][1] + size));
      if (finished) to.appendChild(el("span", "visually-hidden", ", done"));
      row.appendChild(to);
      rows.appendChild(row);
    }
    card.append(top, rows);
    const focused = old && old.contains(document.activeElement)
      ? (document.activeElement.closest("li.start-step") || {}).dataset : null;
    if (old) old.replaceWith(card);
    else list.prepend(card);
    if (focused !== null) {
      const again = focused && focused.step ? card.querySelector('li[data-step="' + focused.step + '"] .start-go') : hide;
      (again || hide).focus();
    }
  };
  if (start) {
    window.caracoleStart = Object.freeze({
      done(name) {
        startMarked.add(String(name));
        startCard();
      },
    });
    // A sync this page followed, ended done: the step that syncs is done, as the server counts it once the page loads
    // again (a song's job that brought one is drawn). The computer's "phone" by any sync, a file's import too (its
    // kv sync:base:); the phone's "computer" by a sync with a computer alone (kv sync:peer:, Assembly.controls),
    // never a file's import ("Sync with a file from …", its report's kind "file").
    document.addEventListener("caracole:job", (e) => {
      const view = e.detail;
      if (view && view.kind === "sync" && view.state === "done") {
        const outcome = view.outcome && typeof view.outcome === "object" ? view.outcome : {};
        const report = outcome.report && typeof outcome.report === "object" ? outcome.report : {};
        const withWhom = report.with && typeof report.with === "object" ? report.with : {};
        const file = withWhom.kind ? withWhom.kind === "file" : /^Sync with a file from /.test(String(view.display || ""));
        startMarked.add("phone");
        if (!file) startMarked.add("computer");
      }
      startCard();
    });
  }
  const smooth = () => (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches
    ? "auto" : "smooth");

  // How many of the songs the search and filters match each option of the panel would show; a line drawn again
  // changes it. matchingNow: the songs the search and the progression leave, the panel's filters aside.
  let matchingNow = [];
  let shownNow = [];
  // While the sites' results show (drawGroups): how many lines they show, yours and the sites' songs, and what the
  // sites' songs among them have something for, the Types aside (each chip's count of them).
  let resultsShown = 0;
  let resultsHas = null;
  const keyFits = (i) => (!state.mode || modeOf(i) === state.mode) && (!state.tonic || pitchOf(i) === Number(state.tonic));
  const instFits = (i) => !state.inst || instsChosen().some((x) => instOf(songs[i]).has(x));
  // Whether no song of yours shows for ``text`` as the list would draw it (render's ``shown``: the Status, key,
  // Type and progression filters, a removed song none): then a search has nothing of yours to hide, and goes on
  // to the sites at once.
  const noneOfYours = (text) => {
    const fits = typedMatch(parseQuery(text));
    return !songs.some((s, i) => counted(s) && SHOWS[state.show](s) && fits(i) && keyFits(i) && instFits(i) &&
      lensFits(i));
  };
  // Whether what is typed goes to the sites' results by itself, served: a link (a video's, a UG page's), which is no
  // query of your songs, or a query none of yours match. Anything else lists your songs alone, the owner's choice
  // of 2026-11-30: the sites when asked (Search the sites for…, More by…, Enter).
  // Never while On device is on: a search then stays in your songs on this device, the list's own ways to the sites
  // (Search the sites for…, More by…, Enter) by hand alone, each of which sets Status back to All (toSitesByHand).
  const goesToSites = (text) => Boolean(server) && state.show !== "device" && (linked(normal(text)) ||
    (searchesAsYouType(text) && noneOfYours(text)));
  // The sites' results asked for by hand while On device is on: Status back to All, since the sites' songs are not on
  // this device, said at the foot (message.js, a status region).
  const toSitesByHand = () => {
    if (state.show !== "device") return;
    state.show = "all";
    if (window.caracoleMessage) window.caracoleMessage.say("Status: All. The sites' songs aren't on this device.");
  };
  // An option's count: the songs it would show chosen, the panel's other groups as they are.
  const tallyChips = () => {
    const tally = { all: 0, found: 0, device: 0, wanted: 0, review: 0 };
    const having = noneOfAny();
    const onTonic = CIRCLE.map(() => 0);  // by pitch class: the songs on it in the mode chosen
    for (const i of matchingNow) {
      if (!counted(songs[i])) continue;
      const keyed = keyFits(i);
      const held = instFits(i);
      const shows = SHOWS[state.show](songs[i]);
      if (keyed && held) {
        tally.all += 1;
        for (const k of ["found", "device", "wanted", "review"]) if (SHOWS[k](songs[i])) tally[k] += 1;
      }
      if (keyed && shows) for (const x of instOf(songs[i])) having[x] += 1;
      if (held && shows && pitchOf(i) >= 0 && (!state.mode || modeOf(i) === state.mode)) onTonic[pitchOf(i)] += 1;
    }
    // Searching the sites, a Type chip counts the results' songs of the sites it would show too: they have no
    // status and no key the indexes know, which keep to your songs.
    const sitesToo = Boolean(server) && state.all && resultsHas;
    if (sitesToo) for (const x of INSTRUMENTS) having[x] += resultsHas[x];
    // The Key, there once a song has one: the mode chosen, then each tonic, dashed and not to be pressed where no song
    // is on it in that mode (one chosen can always be let go).
    byId("keys").hidden = keyGroups.size === 0 && !keyChosen();
    for (const b of modeButtons) {
      const on = b.dataset.mode === state.mode;
      b.setAttribute("aria-checked", String(on));
      b.tabIndex = on ? 0 : -1;
    }
    for (const b of tonicButtons) {
      const pc = Number(b.dataset.pc);
      const on = state.tonic === b.dataset.pc;
      const n = onTonic[pc];
      b.textContent = tonicName(pc, state.mode);
      b.setAttribute("aria-pressed", String(on));
      b.setAttribute("aria-label", b.textContent + (state.mode ? " " + state.mode : "") + ": " +
        (n ? plural(n, "song") : "no songs"));
      b.disabled = !on && n === 0;
    }
    // A type no song has here is greyed and can't be pressed, unless it is on: pressed again, it goes. The group
    // shows once a song has something but a chord sheet, and each line's glyph of one that is on is lit.
    const chosen = instsChosen();
    for (const c of instChips) {
      const on = chosen.indexOf(c.dataset.inst) >= 0;
      c.setAttribute("aria-pressed", String(on));
      c.querySelector(".n").textContent = String(having[c.dataset.inst]);
      c.disabled = !on && having[c.dataset.inst] === 0;
    }
    byId("f-insts").hidden = !chosen.length && !songs.some((s) => counted(s) &&
      Array.from(instOf(s)).some((x) => x !== "sheet")) && !(sitesToo && INSTRUMENTS.some((x) => x !== "sheet" &&
      resultsHas[x] > 0));
    libraryView.dataset.lit = chosen.join(" ");
    // Review, only while a song needs it (or while it is the one chosen).
    const reviewing = songs.some((s) => SHOWS.review(s)) || Array.from(arrived.values()).some((s) => SHOWS.review(s));
    for (const b of statusButtons) {
      const on = b.dataset.show === state.show;
      b.setAttribute("aria-checked", String(on));
      b.tabIndex = on ? 0 : -1;
      b.querySelector(".n").textContent = String(tally[b.dataset.show]);
      b.hidden = b.dataset.show === "review" && !reviewing && !on;
    }
    // Filter says how many of its filters are on, in the accent.
    const on = filtersOn();
    filterButton.classList.toggle("on", on > 0);
    filterCount.hidden = !on;
    filterCount.textContent = on ? String(on) : "";
    filterButton.setAttribute("aria-label", on ? "Filter " + on : "Filter");
    filterButton.title = on ? "Filter " + on : "Filter";
  };
  // How many songs the list shows, of how many, inside the search box at its right ("1 / 140", the owner's pick 2.b of
  // 2026-12-01; "1 of 140 songs" for a screen reader), none while every one shows; and in the panel, "4 songs", or on
  // a phone "Show 4 songs": while the sites' results show, how many songs they show, yours and the sites'.
  const tell = () => {
    const total = songs.filter(counted).length;
    const n = shownNow.filter((i) => counted(songs[i])).length;
    count.hidden = n === total || (Boolean(server) && state.all);  // the sites' results say their own counts
    const said = n === total ? "" : n + " of " + plural(total, "song");
    if (count.dataset.said !== said) {  // a live region: said again only when it changes
      count.dataset.said = said;
      const shown = el("span", null, n === total ? "" : n + " / " + total);
      shown.setAttribute("aria-hidden", "true");
      count.replaceChildren(...(said ? [shown, el("span", "visually-hidden", said)] : []));
      // The words typed stop short of it by its own width (library.css), read once a change.
      count.parentElement.style.setProperty("--count-w", Math.ceil(shown.getBoundingClientRect().width) + "px");
    }
    const shows = server && state.all ? resultsShown : n;
    if (filterLive.textContent !== plural(shows, "song")) filterLive.textContent = plural(shows, "song");
    showN.textContent = "Show " + plural(shows, "song");
  };

  // Search mode (body.search-mode): on as the box takes the focus, or while it holds a query (typed, the address's,
  // an artist's name pressed), with the ← at its left; a blur leaves it on. It ends with the ←, Back, or Escape in
  // the empty box, and nothing else: the box empty, the sites' results closed, the focus out of the box.
  // The browser's history, the page's: entering search from the empty box is a step of its own, an entry marked
  // { search: 1 }, and every entry any script pushes while searching counts one more (search: the count under it
  // + 1: an artist's name pressed, searchFor's; tabs.js's step out of the library), so the ← takes them all back at
  // once (history.go(-n)) and Back one at a time; each script's popstate acts on its own marker alone, and every
  // address written in place keeps the entry's state. A browser that refuses a step (a local file's, in some
  // browsers): search comes all the same, and the ← leaves it in place.
  let leaving = false;  // the ← asked the browser to take search's steps back: popstate ends the search
  const inSearch = () => document.body.classList.contains("search-mode");
  const searchSteps = () => Number(history.state && history.state.search) || 0;
  const searchMode = (on) => {
    if (on && !inSearch()) masthead.style.setProperty("--mast-h", masthead.getBoundingClientRect().height + "px");
    document.body.classList.toggle("search-mode", on);
    leave.hidden = !on;
  };
  // The box focused, out of search: search begins, from the empty box a step of the browser's history (none when
  // this entry is search's already: a reload of it, Forward to it). A box that holds a query is search already.
  const enterSearch = () => {
    if (inSearch()) return;
    if (!input.value && !searchSteps()) {
      try {
        history.pushState({ search: 1 }, "", location.href);  // the address as it is: save() writes it in place
      } catch (err) {
        // A browser that refuses the step: search all the same, the ← leaving it in place.
      }
    }
    searchMode(true);
  };
  // Out of search, here: the box empty (the sites' results with it), the focus out of it, the address written again.
  const leaveSearch = () => {
    setQuery("");
    input.blur();
    searchMode(false);
  };
  // The ←: every step search took taken back at once (popstate then ends it), else, with none (a query the page
  // opened with, a browser that refused them), out of it in place.
  const backFromSearch = () => {
    const steps = searchSteps();
    if (steps > 0) {
      leaving = true;
      try {
        history.go(-steps);
        return;
      } catch (err) {
        leaving = false;  // no Back on its way: out of it here
      }
    }
    leaveSearch();
  };

  // A long list's groups and lines off the screen aren't laid out (``.cv``: content-visibility, library.css): each
  // band group of BIG_GROUP lines or fewer is one, a larger one's lines are in runs of RUN (``div.run``), each one;
  // folded artists in a row, and a flat list's lines, in runs of RUN too, the last of them RUN_MIN or more (a shorter
  // one goes with the run before it, which then holds up to RUN + RUN_MIN - 1), and a row shorter than RUN_MIN in
  // none. Each says what it holds, ``--bands``, ``--lines`` (under a band), ``--folds`` (folded artists, or a flat
  // list's lines, drawn as theirs) and ``--parts`` or ``--fold-parts`` (those of its lines with a row of parts:
  // partsRows), which library.css's heights make its estimate of until it has been laid out once.
  const RUN = 40;
  const RUN_MIN = 8;
  const BIG_GROUP = 50;
  // The first screen first (the page-transitions spec's D5): on a fresh open (a navigation whose address names no song
  // to go back to), render's first draw makes every group and run of the list, with what each holds (so the page's
  // height is whole from the first paint), but draws only the first FIRST_SCREEN lines shown and
  // the rest of the run the last of them is in; each other line is a stand-in (``div.line-later``, empty, hidden from
  // a screen reader, focusable by nothing) in its place, in a run of stand-ins alone off the screen, whose estimate is
  // its height until its lines are drawn. drawn.js shows the page, and fillRest draws the rest once it is painted
  // (``body[data-filled]`` then). A reload, a Back, a song in the address or a progression's or colour's filter (whose
  // estimates read the lines) draw whole before the page shows: the browser puts the reader back at their place on a
  // page as long as it was.
  const FIRST_SCREEN = 60;
  const standIns = new Map();  // a line's stand-in -> its song's index, until fillRest draws it
  const freshOpen = (() => {
    try {
      const nav = performance.getEntriesByType("navigation")[0];
      return Boolean(nav) && nav.type === "navigate" && !new URLSearchParams(location.hash.slice(1)).has("song");
    } catch (err) {
      return false;  // a browser that can't say, or a malformed address: whole
    }
  })();
  const fillRest = () => {
    const spots = Array.from(standIns);
    standIns.clear();
    for (const [spot, i] of spots) {
      if (!spot.isConnected) continue;  // drawn again since: whole
      spot.replaceWith(lineOf(i));
    }
    for (const section of list.querySelectorAll("section.artist[data-later]")) {  // in its short row again
      section.classList.remove("cv");
      section.style.removeProperty("--folds");
      if (!section.getAttribute("style")) section.removeAttribute("style");
      delete section.dataset.later;
    }
    if (spots.length) placePlays();
    document.body.dataset.filled = "1";
  };
  const unlaid = (node, holds) => {
    node.classList.add("cv");
    for (const [name, n] of Object.entries(holds)) node.style.setProperty("--" + name, String(n));
    return node;
  };
  // How many of ``nodes`` (lines, or folded artists' groups) are lines with a row of their parts under a progression's
  // or a colour's filter (lensLine's ``lens-line``), which library.css's ``--parts-h`` adds to an estimate: read from
  // the class lensLine set as the line was drawn, never measured.
  const partsRows = (nodes) => {
    if (!state.prog && !state.colour) return 0;
    let n = 0;
    for (const node of nodes) {
      if (node.classList.contains("line")) n += node.classList.contains("lens-line") ? 1 : 0;
      else n += node.querySelectorAll(".line.lens-line").length;
    }
    return n;
  };
  // ``nodes`` (a row of them, in order) cut into runs, each holding ``kind``; too few, as they are.
  const runsOf = (nodes, kind) => {
    if (nodes.length < RUN_MIN) return nodes;
    const sizes = [];
    for (let at = 0; at < nodes.length; at += RUN) sizes.push(Math.min(RUN, nodes.length - at));
    if (sizes.length > 1 && sizes[sizes.length - 1] < RUN_MIN) sizes[sizes.length - 2] += sizes.pop();
    let at = 0;
    return sizes.map((size) => {
      const run = unlaid(el("div", "run"), { [kind]: size,
        [kind === "folds" ? "fold-parts" : "parts"]: partsRows(nodes.slice(at, at + size)) });
      run.append(...nodes.slice(at, at + size));
      at += size;
      return run;
    });
  };

  // The list's letter slider (the owner's pick E of 2026-12-20), which takes no room of its own: at rest a faint short
  // line at the list's right edge, as far down the screen as the reader is down the page; while the page scrolls, a
  // small tab there that says the letter of the group at the top of the screen, a line again 1.2 s after. Dragged (the
  // tab, or the strip at the edge it rides in), the finger's height along the screen under the bar picks one of the
  // list's letters (those of the songs it shows, in its order, each once) and the list jumps to that letter's first
  // artist (by artist) or song (by title), the tab under the finger saying the letter (no bubble beside it: the owner's word). A
  // slider to the keyboard: Up and Down, Page Up and Page Down the letter before or after, Home and End the first and
  // the last. A letter is the sort key's first character upper-cased where it is a to z, else "#" (render's
  // ``sortLetter``). Shown for a list sorted by artist or by title, with no likeness, of two letters or more, more than
  // three screens long. As the page scrolls it reads no layout inside the list: the letter at the top is that of the
  // element there (elementFromPoint); a jump scrolls the letter's first element into view (its scroll-margin-top
  // leaves it under the bar), and again on the next two frames, once the runs around it are laid out in place of their
  // estimates.
  const sortLetter = (key) => {
    const c = String(key || "").charAt(0);
    return c >= "a" && c <= "z" ? c.toUpperCase() : "#";
  };
  const letterTab = (() => {
    const strip = el("div", "letter-tab");
    strip.setAttribute("role", "slider");
    strip.tabIndex = 0;
    strip.setAttribute("aria-label", "Jump to a letter");
    strip.setAttribute("aria-orientation", "vertical");
    strip.setAttribute("aria-valuemin", "0");
    strip.hidden = true;
    const thumb = strip.appendChild(el("span", "lt-thumb"));
    thumb.setAttribute("aria-hidden", "true");
    thumb.appendChild(el("span", "lt-line"));
    const tabLetter = thumb.appendChild(el("span", "lt-tab"));
    list.after(strip);
    const main = list.parentNode;
    const searchbar = document.querySelector(".searchbar");
    let marks = [];  // one a letter, in the list's order: { letter, node, i, byArtist }
    let byLetter = new Map();  // a letter -> its index in marks
    let current = 0;  // the letter shown
    let jumped = null;  // the last jump: { at, y }, the page where it left it
    let dragging = false;
    let top = 0;  // the strip's top: the bar's foot, or the window's top
    let rest = 0;
    let frame = 0;
    const clamp = (n, low, high) => Math.max(low, Math.min(high, n));
    // Where the strip goes: from the bar's foot to the window's, its right edge 8 px right of the list's.
    const place = () => {
      top = Math.max(0, searchbar ? searchbar.getBoundingClientRect().bottom : 0);
      const width = document.documentElement.clientWidth;
      strip.style.setProperty("--lt-top", top + "px");
      strip.style.setProperty("--lt-right", Math.max(0, width - Math.min(width, main.getBoundingClientRect().right + 8))
        + "px");
    };
    const thumbAt = (y) => strip.style.setProperty("--lt-y", Math.round(y) + "px");
    const show = (at) => {
      const mark = marks[at];
      if (!mark) return;
      current = at;
      strip.setAttribute("aria-valuenow", String(at));
      strip.setAttribute("aria-valuetext", mark.letter);
      tabLetter.textContent = mark.letter;
    };
    // The tab shown, and back to the line 1.2 s after the last move (not while a finger holds it).
    const wake = () => {
      strip.classList.add("moving");
      clearTimeout(rest);
      rest = setTimeout(() => {
        if (dragging) return;
        if (!strip.hidden) seen();  // the line where the reader is down the page, from where a finger left the tab
        strip.classList.remove("moving");
      }, 1200);
    };
    // The letter of the group (by artist) or the line (by title) at the top of the screen, under the bar; null where
    // nothing of the list is there.
    const letterAt = () => {
      const box = main.getBoundingClientRect();
      const x = box.left + box.width / 2;
      for (const dy of [2, 10, 22, 40]) {
        const hit = document.elementFromPoint(x, top + dy);
        if (!hit || !list.contains(hit)) continue;
        const section = hit.closest("section.artist");
        if (section && marks[0] && marks[0].byArtist) return byLetter.get(sortLetter(section.dataset.artist));
        const line = hit.closest("article.line, .line-later");
        const s = line ? (standIns.has(line) ? songs[standIns.get(line)] : shownSongs.get(line)) : null;
        if (s) return byLetter.get(sortLetter(s.sortTitle));
      }
      return null;
    };
    const seen = () => {
      place();
      if (!dragging) {
        const scroller = document.scrollingElement || document.documentElement;
        const most = scroller.scrollHeight - innerHeight;
        thumbAt((most > 0 ? clamp(scrollY / most, 0, 1) : 0) * Math.max(0, strip.clientHeight - thumb.offsetHeight));
        const at = jumped && Math.abs(scrollY - jumped.y) < 2 ? jumped.at : letterAt();
        if (at != null) show(at);
        else if (scrollY < 1) show(0);
        else return false;
      }
      return true;
    };
    // The library's view hidden (another tab shown): its list measures nothing and its slider answers no scroll.
    const away = () => libraryView.hidden;
    // A scroll's frame where the runs at the top of the screen aren't laid out yet (a jump of the whole page: Home,
    // End, a scroll place restored) finds no letter there: read again on the next two frames, as a jump places again.
    const scrolled = () => {
      if (strip.hidden || away()) return;
      wake();
      if (!frame) frame = requestAnimationFrame(() => {
        frame = 0;
        if (seen() || dragging) return;
        requestAnimationFrame(() => {
          if (!frame && !seen()) requestAnimationFrame(() => {
            if (!frame) seen();
          });
        });
      });
    };
    // A mark's element now: its group, or its line (drawn since in its stand-in's place).
    const nodeOf = (mark) => {
      if (mark.node.isConnected) return mark.node;
      const line = lines.get(mark.i);
      if (!line || !line.isConnected) return null;
      return mark.byArtist ? line.closest("section.artist") : line;
    };
    const jump = (at) => {
      const mark = marks[at];
      const node = mark && nodeOf(mark);
      if (!node) return;
      const to = () => {
        node.scrollIntoView({ block: "start", behavior: "instant" });
        jumped = { at, y: scrollY };
      };
      to();
      requestAnimationFrame(() => {
        if (!jumped || jumped.at !== at || !node.isConnected) return;
        to();
        requestAnimationFrame(() => {
          if (jumped && jumped.at === at && node.isConnected) to();
        });
      });
    };
    const dragTo = (y) => {
      place();
      const height = strip.clientHeight;
      const along = clamp(y - top, 0, height);
      const half = thumb.offsetHeight / 2;
      thumbAt(clamp(along - half, 0, Math.max(0, height - 2 * half)));
      const at = clamp(Math.floor((along / Math.max(1, height)) * marks.length), 0, marks.length - 1);
      if (at === current && jumped && jumped.at === at) return;
      show(at);
      jump(at);
    };
    strip.addEventListener("pointerdown", (e) => {
      if (!e.isPrimary || e.button > 0 || !marks.length) return;
      e.preventDefault();
      try {
        strip.setPointerCapture(e.pointerId);
      } catch (err) { /* the pointer gone already */ }
      dragging = true;
      jumped = null;
      strip.classList.add("dragging");
      wake();
      dragTo(e.clientY);
    });
    strip.addEventListener("pointermove", (e) => {
      if (dragging) dragTo(e.clientY);
    });
    const drop = () => {
      if (!dragging) return;
      dragging = false;
      strip.classList.remove("dragging");
      wake();
    };
    for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) strip.addEventListener(type, drop);
    strip.addEventListener("keydown", (e) => {
      if (e.altKey || e.ctrlKey || e.metaKey || !marks.length) return;
      const from = jumped && Math.abs(scrollY - jumped.y) < 2 ? jumped.at : current;
      const to = { ArrowDown: from + 1, PageDown: from + 1, ArrowRight: from + 1, ArrowUp: from - 1, PageUp: from - 1,
        ArrowLeft: from - 1, Home: 0, End: marks.length - 1 }[e.key];
      if (to === undefined) return;
      e.preventDefault();
      const at = clamp(to, 0, marks.length - 1);
      show(at);
      jump(at);
      wake();
    });
    strip.addEventListener("focus", () => {
      place();
      wake();
    });
    addEventListener("scroll", scrolled, { passive: true });
    // Shown where the list is long enough to need it: checked a frame after a draw, once it is laid out.
    let checking = 0;
    const check = () => {
      checking = 0;
      if (away()) return;  // measured again as the library is shown
      const scroller = document.scrollingElement || document.documentElement;
      strip.hidden = marks.length < 2 || scroller.scrollHeight <= 3 * innerHeight;
      if (!strip.hidden) seen();
    };
    const checkSoon = () => {
      if (!checking) checking = requestAnimationFrame(check);
    };
    addEventListener("resize", checkSoon, { passive: true });
    new ResizeObserver(checkSoon).observe(strip);  // Select's panel opened, folded or gone: the strip ends where it begins
    document.addEventListener("caracole:tab", () => {
      if (!away()) checkSoon();
    });
    return {
      // The list's letters as render drew them (none: no slider), each with its first element and what is under it.
      set: (made) => {
        marks = made || [];
        byLetter = new Map(marks.map((mark, k) => [mark.letter, k]));
        strip.setAttribute("aria-valuemax", String(Math.max(0, marks.length - 1)));
        jumped = null;
        if (current >= marks.length) current = 0;
        if (!marks.length) strip.hidden = true;
        else checkSoon();
      },
    };
  })();
  // The letters of the list render drew (``groups``: by artist, [their sort key, their group, their songs] in order;
  // by title, [song, its line or stand-in] in order), each once (a "#" after the z with the one before the a).
  const lettersOf = (groups, byArtist) => {
    const made = [];
    const at = new Map();
    for (const [first, node, items] of groups) {
      const s = byArtist ? songs[items[0]] : songs[first];
      const letter = sortLetter(byArtist ? first : s.sortTitle);
      if (at.has(letter)) continue;
      at.set(letter, made.length);
      made.push({ letter, node, i: byArtist ? items[0] : first, byArtist });
    }
    return made;
  };

  const render = () => {
    const query = parseQuery(state.q);
    const fits = typedMatch(query);
    matchingNow = (state.like ? likeOrder() : ORDERS[state.sort]).filter((i) => lensFits(i) && fits(i));
    tallyChips();
    const matching = matchingNow.filter((i) => keyFits(i) && instFits(i));
    const shown = matching.filter((i) => counted(songs[i]) && SHOWS[state.show](songs[i]));  // a removed one has left
    sort.value = state.sort;
    sort.title = "Sort: " + sort.selectedOptions[0].textContent;  // an icon: its order in its tooltip
    clear.hidden = !state.q;
    if (state.q) searchMode(true);  // a query in the box is search, however it came
    drawTags();
    drawProg();
    // Searching the sites, served: the results take the list's place, its tools with it, until Escape.
    const searchingAll = Boolean(server) && state.all;
    document.body.classList.toggle("searching-all", searchingAll);
    drawBar(!matching.some((i) => counted(songs[i])), keyed(state.q));  // a removed song matches nothing
    // (every draw before the page shows: a search in the address may draw it twice)
    const staged = freshOpen && document.body.classList.contains("drawing") && !state.prog && !state.colour;
    standIns.clear();
    let drawnLines = 0;
    // Song i's line, or, past the first screen of a fresh open, its stand-in.
    const lineAt = (i) => {
      if (!staged || drawnLines < FIRST_SCREEN) {
        drawnLines += 1;
        return lineOf(i);
      }
      const spot = el("div", "line-later");
      spot.setAttribute("aria-hidden", "true");
      standIns.set(spot, i);
      return spot;
    };
    let answerInList = false;  // the file's line that searches the sites, in the list's empty state
    if (searchingAll) {
      count.hidden = true;  // the sites' results say their own counts (tell)
      letterTab.set(null);
      drawResults(query, false);
      keepSelected();
      placePlays();
      return;
    }

    // By artist, a group of lines per artist, A to Z, each song's line under its artist's name. By title or by
    // when they came, the lines alone, each with its artist.
    list.textContent = "";
    let moreShown = false;  // an artist's More by… drawn: the one search button
    let lettered = null;  // what the letter slider takes the list to (lettersOf)
    if (state.sort === "artist" && !state.like) {
      const artists = [];  // ORDERS.artist has each artist's songs together
      for (const i of shown) {
        const key = String(songs[i].sortArtist || "");
        if (!artists.length || artists[artists.length - 1].key !== key) artists.push({ key, items: [] });
        artists[artists.length - 1].items.push(i);
      }
      // How many songs of each artist you have, the songs the search or a filter leaves out too.
      const yours = new Map();
      for (const s of songs.concat(Array.from(arrived.values())).filter(counted)) {
        const key = String(s.sortArtist || "");
        yours.set(key, (yours.get(key) || 0) + 1);
      }
      const groups = el("div", "groups");
      const drawn = [];  // [their key, their group, their songs], for the letter slider
      let folds = [];  // folded artists in a row, put in runs once the row ends
      const foldsEnd = () => {
        groups.append(...runsOf(folds, "folds"));
        folds = [];
      };
      // Searching, served, for an artist of yours by name: their group ends with the way to their songs on the sites
      // (More by…), the one search button then (sitesLine stands down: it would search the same). One button only,
      // the owner's ask of 2026-12-01.
      const moreBy = Boolean(state.q) && searchesAsYouType(state.q);
      for (const { key, items } of artists) {
        const head = songs[items[0]];
        const name = String(shownName(head, head.artist));
        // (a name the sites can't search, "U2", none: it would press nothing)
        const more = moreBy && sameName(String(head.artist), state.q) && searchesAsYouType(String(head.artist));
        if (more) moreShown = true;
        const group = artistGroup({ key, name, tail: more ? moreOnSites(String(head.artist), name) : null },
          items.map(lineAt), { mine: yours.get(key) || 0 });
        drawn.push([key, group, items]);
        if (group.classList.contains("folded")) {
          folds.push(group);
          continue;
        }
        foldsEnd();
        if (items.length <= BIG_GROUP) {
          unlaid(group, { bands: more ? 3 : 1, lines: items.length,  // More by…'s tile about two bands' height
            parts: partsRows(Array.from(group.querySelectorAll(":scope > .lines > .line"))) });
        } else {  // its band always laid out, its lines in runs
          const box = group.querySelector(":scope > .lines");
          box.replaceChildren(...runsOf(Array.from(box.children), "lines"));
        }
        groups.appendChild(group);
      }
      foldsEnd();
      if (artists.length) list.appendChild(groups);
      lettered = lettersOf(drawn, true);
    } else if (shown.length) {
      const flat = el("section", "flat");
      flat.appendChild(el("h2", "visually-hidden", state.like ? "Songs like " + likeTitle() + ", likest first"
        : state.sort === "title" ? "Songs by title" : "Newest first"));
      const box = el("div", "lines");
      const nodes = shown.map(lineAt);
      box.append(...runsOf(nodes, "folds"));
      if (state.sort === "title" && !state.like) lettered = lettersOf(shown.map((i, k) => [i, nodes[k]]), false);
      flat.appendChild(box);
      list.appendChild(flat);
    }
    // A stand-in is left only in a run (a .cv) that holds no line drawn, whose estimate is its height until it is
    // filled: one beside the first screen's lines is drawn now, so nothing laid out on the first paint changes its
    // height as the rest arrives. A folded artist in a short row (in no run, laid out always) is a run of its own
    // until then (``data-later``, its estimate a folded artist's), never laid out before its line is there.
    if (standIns.size) {
      const whole = new Map();  // a run -> whether it holds no line drawn
      for (const [spot, i] of Array.from(standIns)) {
        const loose = spot.closest(".cv") ? null : spot.closest("section.artist.folded");
        if (loose) unlaid(loose, { folds: 1 }).dataset.later = "1";
        const cv = spot.closest(".cv");
        if (cv && !whole.has(cv)) whole.set(cv, !cv.querySelector("article.line"));
        if (cv && whole.get(cv)) continue;
        standIns.delete(spot);
        spot.replaceWith(lineOf(i));
      }
    }
    if (!songs.length) {
      list.appendChild(el("p", "empty", "No songs yet"));
      if (!server) {  // the file: how a song comes (served, the box above adds one, and Getting started says so)
        const hint = el("p", "empty-hint", "Add a line to wanted.txt, or run ");
        hint.appendChild(el("code", null, "caracole add ARTIST TITLE"));
        hint.appendChild(document.createTextNode(". The next run lists it here."));
        list.appendChild(hint);
      }
    } else if (!shown.length && state.colour && entryOf(NO_CHIP, state.colour)) {
      // A colour typed by hand that is no chip: why, whatever filter or search is on.
      list.appendChild(el("p", "empty", colourName(state.colour) + " is no chip on this page: " +
        String(entryOf(NO_CHIP, state.colour).why || "not checked on your songs") + "."));
    } else if (!shown.length && filtered() && (loose(fits) || !state.q)) {
      // The filters hide what the search finds (or every song): say which, every one, and offer them all.
      list.appendChild(el("p", "empty", "No " + filtersSaid() + (state.q ? " match “" + state.q + "”." : ".")));
      const n = loose(fits);
      const all = el("button", "btn", state.q ? "Show all " + n + " match" + (n === 1 ? "" : "es") : "Show all");
      all.type = "button";
      all.addEventListener("click", () => {
        clearFilters();
        render();
        save();
      });
      list.appendChild(all);
      clearTags.hidden = true;  // one way to let them all go: this Show all, each tag's × still its own
    } else if (!shown.length && state.prog) {
      // The progression hides them: the line above says which, with Show all.
      list.appendChild(el("p", "empty", state.q ? "No songs with " + progNumerals(state.prog) + " match “" + state.q + "”."
        : "None of your songs play " + progNumerals(state.prog) + "."));
    } else if (!shown.length && state.colour) {
      // So does the colour (one that is no chip said why above).
      list.appendChild(el("p", "empty", state.q ? "No songs with " + colourName(state.colour) + " match “" + state.q +
        "”." : "None of your songs have " + colourName(state.colour) + "."));
    } else if (!shown.length && state.like) {
      list.appendChild(el("p", "empty", state.q ? "No songs like " + likeTitle() + " match “" + state.q + "”."
        : "No songs like " + likeTitle() + "."));
    } else if (!shown.length && state.q) {
      list.appendChild(el("p", "empty", "No songs match “" + state.q + "”."));
      if (!keyed(state.q) && server) {  // the offline indexes have no keys
        // Back from the sites' results with Escape: the way to them again.
        if (youtubeVideo(state.q)) list.appendChild(button("Add video as song", "primary", () => enterAll()));
        else if (typedEnough(state.q)) list.appendChild(button("Search the sites for “" + state.q.trim() + "”", "primary", () => enterAll()));
      } else if (!keyed(state.q)) {
        list.appendChild(youtubeVideo(state.q) ? fileVideoAnswer(state.q.trim()) : fileAnswer(state.q.trim()));
        answerInList = true;
      }
    } else if (!shown.length) {
      list.appendChild(el("p", "empty", state.show === "review" ? "Nothing needs review." : "No songs here."));
    }
    // Your songs that match, served: the way on to the sites' results for the query, under them all (Enter too),
    // unless an artist's More by… is that way already.
    if (shown.length && state.q && searchesAsYouType(state.q) && !moreShown) list.appendChild(sitesLine());
    startCard();
    letterTab.set(lettered);
    shownNow = shown;
    tell();
    drawResults(query, answerInList);
    rejoin();  // a line made since the page loaded, with its artist's songs
    keepSelected();  // its line gone from the list: the pane empties
    placePlays();
  };

  // Whether a query names an artist: the same words, case, accents and punctuation aside.
  const nameWords = (text) => fold(normal(text)).replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  const sameName = (artist, query) => Boolean(nameWords(query)) && nameWords(artist) === nameWords(query);
  // How many sites a search asks for (FOUND_SITES): the Sites tab's data says which of them are off.
  const sitesOn = () => {
    const off = new Set(objects(data.sites && data.sites.list).filter((s) => s.status && s.status.state === "off")
      .map((s) => s.key));
    return many(FOUND_SITES.filter((key) => !off.has(key)).length, "site");
  };
  // An artist of yours, searching: their group's tail, a tile (searchTile, the owner's pick 1B of 2026-12-28), the
  // sites' results for their name (searchFor's ``sites``), their songs of yours first.
  const moreOnSites = (artist, shown) => {
    const tail = el("div", "group-tail more-sites");
    tail.appendChild(searchTile("More by " + shown, "On " + sitesOn(), () => searchFor(artist, { sites: true })));
    return tail;
  };
  // The tile under your songs that match a query: the sites' results for it, as Enter in the box brings them.
  const sitesLine = () => {
    const line = el("div", "search-sites");
    line.appendChild(searchTile("Search the sites", "\u201c" + normal(state.q) + "\u201d \u00b7 " + sitesOn(), () => {
      enterAll();
      input.focus({ preventScroll: true });
    }));
    return line;
  };
  // How many songs the search and the progression find, the filters aside: an empty list's Show all brings them.
  const loose = (fits) => order.filter((i) => counted(songs[i]) && lensFits(i) && fits(i)).length;
  // The filters on, as tags before Filter: the status, each instrument (its glyph), the key, each a button that lets
  // it go, then Clear (hidden while they hide every song: the list's Show all is the way then). Drawn again only when
  // they change.
  const tags = byId("tags");
  const clearTags = byId("clear-filters");
  const tag = (text, drop, glyphName) => {
    const b = el("button", "tag");
    b.type = "button";
    b.dataset.filter = text;
    if (glyphName) b.appendChild(glyphFor(glyphName));
    b.append(el("span", null, text), cross());
    b.setAttribute("aria-label", "Remove the filter: " + text);
    b.addEventListener("click", () => letGo(b, drop));
    return b;
  };
  const cross = () => {
    const x = el("span", "x");
    x.appendChild(glyphFor("close"));
    return x;
  };
  // A tag pressed: its filter goes, and the focus to the tag that takes its place, else Clear's, else Filter.
  const letGo = (pressed, drop) => {
    const shown = () => Array.from(tags.querySelectorAll(".tag")).filter((t) => !t.hidden);
    const at = shown().indexOf(pressed);
    drop();
    render();
    save();
    const left = shown();
    (left[Math.min(at, left.length - 1)] || filterButton).focus({ preventScroll: true });
  };
  let tagsDrawn = "";
  const drawTags = () => {
    const on = [];
    if (state.show !== "all") on.push([state.show === "review" ? "Needs review" : label(STATUS_TEXT, state.show),
      () => { state.show = "all"; }]);
    for (const x of instsChosen()) on.push([INST_TAG[x], () => {
      state.inst = instList(instsChosen().filter((y) => y !== x));
    }, instGlyph(x)]);
    if (keyChosen()) on.push([state.mode && state.tonic ? keyNamed(Number(state.tonic), state.mode)
      : state.mode ? (state.mode === "major" ? "Major" : "Minor") : tonicName(Number(state.tonic), ""),
    () => { state.mode = ""; state.tonic = ""; }]);
    const drawn = JSON.stringify(on.map((t) => t[0]));
    clearTags.hidden = !filtered();  // and hidden again by render while an empty list's Show all is the way
    tags.hidden = !filtered();
    if (drawn === tagsDrawn) return;
    tagsDrawn = drawn;
    for (const old of tags.querySelectorAll(".tag[data-filter]")) old.remove();
    for (const [text, drop, glyphName] of on) clearTags.before(tag(text, drop, glyphName));
  };
  clearTags.addEventListener("click", () => {
    clearFilters();
    render();
    save();
    filterButton.focus({ preventScroll: true });
  });

  let frame = 0;
  const update = () => {
    if (frame) return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      render();
      save();
    });
  };
  const setQuery = (q) => {
    input.value = q;
    state.q = q;
    if (state.all && !q.trim()) {  // out of the sites' results as Escape goes, with what their rows asked for
      leaveAll(false);
      return;
    }
    render();
    save();
    drawRecent();
  };
  // An artist's name pressed (a header's, a line's, a site's row's): the search for them, as typing their name runs
  // it: your songs that match, and the sites' only where none of yours do (goesToSites). ``sites``: More by…'s, the
  // sites' results for them at once, their group first, as /api/search leads with an artist it is given whole, sent
  // at once, which asks no site: the indexes alone. The focus goes to the box, from which Enter goes on to the
  // sites' results and Escape back to your songs; the query before it is a step back in the browser's history
  // (Back), one more of search's (the ← takes it back with the rest). The query is in before the focus, so the focus
  // finds search on and takes no step of its own.
  searchFor = (name, opts) => {
    const q = String(name || "").trim();
    if (!q) return;
    // A step back to what showed before: another query, or the same one's songs of yours (More by… on a search for
    // that very name).
    if (q !== state.q || (opts && opts.sites && !state.all)) {
      try {
        history.pushState({ search: searchSteps() + 1 }, "", location.href);  // save() makes it this search's
      } catch (err) {
        // A browser that refuses it: the search runs all the same, with no step back.
      }
    }
    input.value = q;
    state.q = q;
    focusFirst = false;
    const sites = opts && opts.sites ? searchesAsYouType(q) : goesToSites(q);
    if (sites && opts && opts.sites) toSitesByHand();
    if (state.all && !sites) {
      leaveAll(false);
    } else {
      state.all = sites;
      if (sites && opts && opts.sites) sitesAsked = true;
      render();
      save();
      if (sites) askSources(true);
    }
    window.scrollTo(0, 0);
    input.focus({ preventScroll: true });
  };
  // Back (or Forward) to a step of the list's: the list as the address has it, its query, its results, its show,
  // sort, key and progression; an address that changes none of them (the Songbooks tab's, say) moves nothing.
  // A link to the page's own address goes there the same way (the Requests tab's Request by name, #q=…), and one to a
  // song's line (its Open in the library, #song=ID) brings that line into view, as when the page loads with it.
  // Back to an entry that is no step of search's (no ``search`` marker) with no query ends the search, as the ←'s
  // steps taken back do, whatever query was under them.
  // A song's card asked for from outside the page (#song=ID&open=1: a share's notification's Open the song, which the
  // app loads as a change of the address alone) loads the page again, so the card holds what was filed since it loaded.
  window.addEventListener("popstate", () => {
    if (openAsked()) {
      location.reload();
      return;
    }
    const at = addressed();
    requestAnimationFrame(toSong);
    const left = leaving;
    leaving = false;
    if (!Object.keys(at).every((name) => at[name] === state[name])) {
      const all = at.all;
      Object.assign(state, at, { all: state.all });
      input.value = state.q;
      focusFirst = false;
      if (state.all && !all) {
        leaveAll(false);
      } else {
        state.all = all;
        sitesAsked = all;
        render();
      }
    }
    if (left && state.q) {
      leaveSearch();
    } else if (left || (!at.q && !searchSteps())) {
      input.blur();
      searchMode(false);
    }
  });
  // One of prog, colour and like (the others let go), shown from the top with no query, the focus on its first line
  // (the chip pressed is gone with the card it was in).
  setLens = (what, value) => {
    lensOff();
    state[what] = value;
    setQuery("");
    window.scrollTo(0, 0);
    focusList();
  };
  setProg = (key) => setLens("prog", key);
  // The bar kept at the top gets its edge once the page scrolls under it.
  const edge = byId("bar-edge");
  const bar = document.querySelector(".searchbar");
  if (edge && bar && "IntersectionObserver" in window) {
    new IntersectionObserver((seen) => {
      bar.classList.toggle("stuck", !seen[seen.length - 1].isIntersecting);
    }).observe(edge);
  }
  // Its height, --bar-h, where a card's head sticks and what a jump leaves above a line; and the screen under it, where
  // the chevrons of the cards open in place are watched (watchAway).
  if (bar && "ResizeObserver" in window) {
    new ResizeObserver((seen) => {
      const box = seen[seen.length - 1].borderBoxSize;
      const height = box && box[0] ? box[0].blockSize : bar.offsetHeight;
      document.documentElement.style.setProperty("--bar-h", height + "px");
      watchAway(height);
    }).observe(bar, { box: "border-box" });
  } else {
    watchAway(0);
  }
  input.value = state.q;
  input.addEventListener("input", () => {
    state.q = input.value;
    focusFirst = false;  // an Enter before: what it waited for is typed over
    if (searcher) searcher.typed();
    ytKeyAt = performance.now();  // YouTube's search waits for the query to settle too
    // Served, typing searches the sites too, once there is enough to search; the file's Enter shows its line.
    // Served, in the sites' results already, typing stays there while the sites can search it; else only a link or
    // a query none of yours match goes there by itself.
    if (!normal(state.q)) sitesAsked = false;  // the box emptied: a new search
    const sites = server ? (state.all || sitesAsked ? Boolean(youtubeVideo(state.q)) || searchesAsYouType(state.q)
      : goesToSites(state.q)) : state.all && sitesCan(state.q);
    if (state.all && !sites) {  // nothing the sites can search: your songs again, till enough is typed again
      leaveAll(false, true);
      return;
    }
    state.all = sites;
    update();
  });
  clear.addEventListener("click", () => {  // the text gone, the box still yours: search goes on
    setQuery("");
    input.focus();
  });
  // Recently opened: the songs last opened to play from their line or card, kept in this browser's storage (a refusal
  // leaves the page as it is, listing none), shown under the empty box while it has the focus.
  const RECENT = "caracole-library-recent";
  const RECENT_MAX = 5;
  const readRecent = () => {
    try {
      const kept = JSON.parse(localStorage.getItem(RECENT));
      return Array.isArray(kept) ? kept.filter((e) => e && typeof e === "object" && typeof e.identity === "string"
        && typeof e.href === "string") : [];
    } catch (err) {
      return [];
    }
  };
  const rememberOpened = (line, link) => {
    const song = songs[byIndex.get(Number(line.dataset.id))];
    if (!song || !song.identity) return;
    const entry = { identity: String(song.identity), href: link.getAttribute("href") || "",
      said: link.getAttribute("aria-label") || link.textContent };
    const kept = [entry].concat(readRecent().filter((e) => e.identity !== entry.identity)).slice(0, RECENT_MAX);
    try {
      localStorage.setItem(RECENT, JSON.stringify(kept));
    } catch (err) { /* no storage: nothing remembered */ }
  };
  const recent = byId("recent");
  const recentList = byId("recent-list");
  const drawRecent = () => {
    const mine = document.activeElement === input || recent.contains(document.activeElement);
    const here = byId("library-view").checkVisibility();
    const byIdentity = new Map(songs.filter(counted).map((s) => [String(s.identity), s]));
    const items = mine && !input.value && here ? readRecent().filter((e) => byIdentity.has(e.identity)) : [];
    recentList.replaceChildren();
    for (const e of items) {
      const s = byIdentity.get(e.identity);
      const a = el("a", "recent-song");
      a.href = rowKit.safeHref(e.href, false);
      a.title = e.said;
      a.appendChild(el("span", "recent-title", shownName(s, s.title)));
      a.appendChild(el("span", "recent-artist", shownName(s, s.artist)));
      const li = el("li");
      li.appendChild(a);
      recentList.appendChild(li);
    }
    recent.hidden = !items.length;
  };
  // A tap on a recent song keeps the box's focus (and the keyboard); the link opens it as the line's own does.
  recent.addEventListener("mousedown", (e) => e.preventDefault());
  // What opens the song to play, alone (card.js's): its line's play button, its card's tile, a drawer's Open; never
  // another link on its line or in its card (its request's Details, Pick, the to-do page, Removing…), which would
  // make the song's one entry open that.
  const OPENS = ":is(a.play, a.tile-open, a.go)[href]:not([download]):not([target=_blank])";
  document.addEventListener("click", (e) => {
    const link = e.target.closest && e.target.closest(OPENS);
    const line = link ? itemOf(link) : null;  // a link in the pane is the selected line's
    if (line && line.matches("article.line[data-id]")) rememberOpened(line, link);
  });
  input.addEventListener("input", drawRecent);
  input.addEventListener("blur", () => setTimeout(drawRecent, 0));  // a Tab to a recent song's link keeps the list
  recent.addEventListener("focusout", () => setTimeout(drawRecent, 0));
  document.addEventListener("caracole:tab", drawRecent);
  input.addEventListener("focus", drawRecent);
  input.addEventListener("focus", enterSearch);
  // A finger dragging the results puts the keyboard away (a touch in the bar does not); search mode stays on.
  document.addEventListener("touchmove", (e) => {
    if (document.activeElement === input && !(e.target.closest && e.target.closest(".searchbar"))) input.blur();
  }, { passive: true });
  leave.addEventListener("click", backFromSearch);
  // The Filter's Status chosen: by its buttons in the panel, and by a count's link at the list's foot (showStatus).
  // ``leaveSites``: a count's link (showStatus), which shows its lines, never the sites' results.
  const chooseShow = (show, leaveSites) => {
    state.show = show;
    // The sites' songs aren't on this device, and a count names your songs: your songs again.
    if ((leaveSites || state.show === "device") && state.all) {
      leaveAll(false);
      return;
    }
    render();
    save();
  };
  for (const b of statusButtons) b.addEventListener("click", () => chooseShow(b.dataset.show, false));
  for (const c of instChips) {
    c.addEventListener("click", () => {
      const chosen = instsChosen();
      const name = c.dataset.inst;
      state.inst = instList(chosen.indexOf(name) >= 0 ? chosen.filter((x) => x !== name) : chosen.concat(name));
      render();
      save();
    });
  }
  sort.addEventListener("change", () => {
    state.sort = SORTS.indexOf(sort.value) >= 0 ? sort.value : "artist";
    if (state.like) lensOff();  // likest first is no sort: the one chosen orders every song, as it says
    render();
    save();
  });
  for (const b of modeButtons) {
    b.addEventListener("click", () => {
      state.mode = b.dataset.mode;
      render();
      save();
    });
  }
  for (const b of tonicButtons) {
    b.addEventListener("click", () => {  // the tonic chosen, pressed again, goes
      state.tonic = state.tonic === b.dataset.pc ? "" : b.dataset.pc;
      render();
      save();
    });
  }

  // --- Filter's panel: a popover under it from 720 px, a sheet from the bottom on a phone ------------------------
  // On a computer a dialog of its own (show(), not modal): the list behind it filters as you tap, with no Apply; a
  // click outside it, Escape or Filter again closes it. On a phone a modal one (showModal()), over the page dimmed,
  // which neither takes a tap nor scrolls behind it; Tab keeps to it, and Show N songs closes it; so too from 720 px
  // where less than POPOVER_LEAST of the text's pixels under Filter would show the popover (a landscape phone, a short
  // window), a sliver to scroll. Either way the focus goes to the status chosen, and back to Filter once it closes.
  const wide = window.matchMedia("(min-width: 720px)");
  const POPOVER_LEAST = 240;
  const panelBody = panel.querySelector(".fbody");  // what scrolls in the popover, its arrow outside it (filter.css)
  // The room under Filter once the bar sticks at the window's top, where it is wherever the page has scrolled to: the
  // same window gets the same kind of panel at the page's top (the masthead over the bar) as further down.
  const underFilter = () => window.innerHeight - 8 -
    Math.round(filterButton.getBoundingClientRect().bottom - bar.getBoundingClientRect().top + 8);
  // The text's pixel (base.css --sp) from 720 px: the root's line height, which the Android app's pinch grows.
  const textPixel = () => parseFloat(getComputedStyle(document.documentElement).lineHeight) / 16 || 1;
  const asPopover = () => wide.matches && underFilter() >= POPOVER_LEAST * textPixel();
  // The popover under Filter, its right edge with Filter's, kept within the window; its arrow at Filter's middle. It is
  // the search bar's (body.html), so it sticks with the bar, and what the list or the sites' results under it do moves
  // it nowhere: a Type chip pressed while they show leaves it under Filter. On a window too short for it, it ends
  // 8 px above the window's foot and its body scrolls, the page under it scrolling it nowhere; placed again as the
  // window resizes and as the page scrolls (the bar comes to stick at the window's top, or leaves it).
  const placePanel = () => {
    if (!panel.open || panel.matches(":modal")) return;
    const box = bar.getBoundingClientRect();
    const at = filterButton.getBoundingClientRect();
    const width = panel.offsetWidth;
    const room = document.documentElement.clientWidth;
    const left = Math.max(16, Math.min(at.right - width, room - 16 - width));
    panel.style.left = Math.round(left - box.left) + "px";
    panel.style.top = Math.round(at.bottom - box.top + 8) + "px";
    const under = window.innerHeight - 8 - Math.round(at.bottom + 8);
    // What it holds, its body's padding the popover's own (--filter-pad, filter.css), and the popover's borders.
    const fits = panelBody.scrollHeight + panel.offsetHeight - panel.clientHeight <= under;
    panel.style.maxHeight = fits ? "" : Math.max(160, under) + "px";
    panelBody.style.overflowY = fits ? "" : "auto";
    panel.style.setProperty("--arrow", Math.round(at.left + at.width / 2 - left) + "px");
  };
  // The sheet keeps none of the popover's places: it is the window's foot, across it.
  const unplacePanel = () => {
    for (const name of ["left", "top", "max-height"]) panel.style.removeProperty(name);
    panelBody.style.removeProperty("overflow-y");
  };
  const openPanel = () => {
    if (panel.open) return;
    if (asPopover()) {
      panel.show();
      placePanel();
    } else {
      unplacePanel();
      document.documentElement.classList.add("sheet-open");
      panel.showModal();
    }
    filterButton.setAttribute("aria-expanded", "true");
    const chosen = statusButtons.find((b) => b.tabIndex === 0 && !b.hidden) || statusButtons[0];
    chosen.focus({ preventScroll: true });
  };
  // ``refocus``: the focus back to Filter, unless it went somewhere of its own (a click on another control).
  const closePanel = (refocus = true) => {
    if (!panel.open) return;
    const at = document.activeElement;
    const back = refocus && (!at || at === document.body || panel.contains(at));
    panel.close();
    closed();
    if (back) filterButton.focus({ preventScroll: true });
  };
  const closed = () => {
    filterButton.setAttribute("aria-expanded", "false");
    document.documentElement.classList.remove("sheet-open");
  };
  // Its event comes a task later: closePanel says so at once, and a panel opened again meanwhile (reopen) stays so.
  panel.addEventListener("close", () => {
    if (!panel.open) closed();
  });
  filterButton.addEventListener("click", () => (panel.open ? closePanel() : openPanel()));
  showN.addEventListener("click", () => closePanel());
  byId("clear-all").addEventListener("click", () => {
    clearFilters();
    render();
    save();
  });
  panel.addEventListener("cancel", (e) => {  // Escape, on the modal sheet
    e.preventDefault();
    closePanel();
  });
  // Escape closes it wherever the focus is, before the page's own Escape (the search box's) hears it.
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || !panel.open || composing(e)) return;
    e.preventDefault();
    e.stopPropagation();
    closePanel();
  }, true);
  // A click outside the popover closes it; on the sheet, a tap on the page dimmed behind it.
  document.addEventListener("click", (e) => {
    if (!panel.open) return;
    const path = e.composedPath();  // as the click found it: what it pressed may be drawn again since
    if (panel.matches(":modal")) {
      const box = panel.getBoundingClientRect();
      const outside = e.clientY < box.top || e.clientY > box.bottom || e.clientX < box.left || e.clientX > box.right;
      if (e.target === panel && outside) closePanel();
    } else if (path.indexOf(panel) < 0 && path.indexOf(filterButton) < 0) {
      closePanel();
    }
  });
  // Tab and Shift+Tab go round the sheet's controls.
  panel.addEventListener("keydown", (e) => {
    if (e.key !== "Tab" || !panel.matches(":modal")) return;
    const stops = Array.from(panel.querySelectorAll("button, select")).filter((n) => !n.disabled && n.tabIndex >= 0 &&
      n.checkVisibility());
    if (!stops.length) return;
    const at = stops.indexOf(document.activeElement);
    if (e.shiftKey && at <= 0) {
      e.preventDefault();
      stops[stops.length - 1].focus();
    } else if (!e.shiftKey && at === stops.length - 1) {
      e.preventDefault();
      stops[0].focus();
    }
  });
  // A segmented control's options, one of them chosen: the arrow keys move between them, choosing as they go.
  for (const group of panel.querySelectorAll('[role="radiogroup"]')) {
    group.addEventListener("keydown", (e) => {
      const options = Array.from(group.querySelectorAll('[role="radio"]')).filter((b) => !b.hidden && !b.disabled);
      const at = options.indexOf(document.activeElement);
      const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      const to = at < 0 ? -1 : step ? (at + step + options.length) % options.length
        : e.key === "Home" ? 0 : e.key === "End" ? options.length - 1 : -1;
      if (to < 0) return;
      e.preventDefault();
      options[to].focus();
      options[to].click();
    });
  }
  window.addEventListener("resize", placePanel);
  window.addEventListener("scroll", placePanel, { passive: true });
  const reopen = () => {  // past 720 px either way: the other kind of panel
    if (!panel.open) return;
    const inside = panel.contains(document.activeElement);
    panel.close();
    closed();
    openPanel();
    if (!inside) filterButton.focus({ preventScroll: true });
  };
  if (wide.addEventListener) wide.addEventListener("change", reopen);

  // --- the bar: your songs and every index as you type ------------------------------------------
  // Typing filters your songs, here, asking nothing. Served, it searches the sites too (searchesAsYouType), a moment
  // after the last key: one list under the bar, in the list's place, its tools with it, until Escape: your songs that
  // match, then what caracole's offline indexes hold of Ultimate Guitar, LaCuerda, gtptabs.com and the other sites
  // (/api/search), under the same artist headers (mergeSites), the newest query's answer alone, the older one staying
  // until it comes. Enter moves the focus to the first result: it never asks for a song, only a result's Get it
  // does. LaCuerda is asked too, at every search, for a query its catalogue doesn't answer (``lacuerda_search``): by
  // itself once the query has settled, or at once by Enter; a line under the results says how it goes (rows.js
  // lacuerdaSearcher, lcBox), and its rows come in a new answer once it is over. On the file, which can ask nothing,
  // Enter shows the line that searches the sites.
  // The line under the box: words, a live region, which the box is described by. ``marks``: the marks beside them
  // say it (the counts, "Searching sites" while an answer's marks show), so the words are a screen reader's, as they
  // are where every count is 0 and no mark shows (the list's line says so); anything else shows, after the marks
  // ("Estopa: 60 songs on Ultimate Guitar", an error) or alone.
  // ``hint``: what typing and Enter do in your songs, the box's description alone, never a line under the bar (the
  // owner's pick 2.b of 2026-12-01: the one search button under your songs says what Enter does).
  const say = (text, marks, hint) => {
    barSaid.classList.toggle("counted", Boolean(marks));
    barSaid.classList.toggle("hinted", Boolean(hint));
    if (barStatus.textContent === text) return;
    barStatus.textContent = text;
    barStatus.title = text;  // one line on a phone: the whole of it on hovering
  };
  // What each site found, as marks under the box (rows.js drawCountMarks: none where every count is 0), your songs
  // the results show (``mine``) first, drawn by drawGroups: the answer on the screen's, while the sites' results show
  // and the box holds no link, and dimmed while the next answer comes (searching); each site's count its songs as the
  // lines show them (foundNow), those More by… and Their songs listed since too. The same in words, and the artist
  // or the song it may have meant, said again once they change, unless what follows the answer is said ("Estopa: 60
  // songs on Ultimate Guitar"), which stays until the next. Called with nothing, it only takes them away where they
  // can't show.
  let countsFor = null;  // the answer's data the marks are drawn from, and what they counted
  let countsKey = "";
  const drawCounts = (mine) => {
    const q = normal(state.q);
    if (!(server && state.all && q && answer && answer.model && !linked(q))) {
      countsFor = null;
      barCounts.hidden = true;
      barCounts.replaceChildren();
      return;
    }
    if (mine === undefined) return;
    const found = foundNow(answer.model);
    const key = mine + " " + JSON.stringify(found) + " " + state.inst;
    if (countsFor === answer.data && countsKey === key) return;
    const fresh = countsFor !== answer.data;
    countsFor = answer.data;
    countsKey = key;
    drawCountMarks(barCounts, answer.data, mine, found);
    if (!fresh && !barSaid.classList.contains("counted")) return;  // what followed the answer stays said
    const meant = objects(answer.data.suggest).filter((x) => x.artist);
    // With a Type chosen, the counts are of what they keep: "With harmonica tab: 1 of your songs · 3 on
    // harptabs.com", or "Nothing with harmonica tab".
    const any = Number(mine) > 0 || Object.values(found).some((n) => n > 0);
    const words = !state.inst ? countsSaid(answer.data, mine, found)
      : any ? "With " + instsSaid() + ": " + countsSaid(answer.data, mine, found) : "Nothing with " + instsSaid();
    say(words + (meant.length ? " · did you mean " + meantName(meant[0]) + "?" : ""), true);
  };
  const searching = (on) => {
    if (on) found.setAttribute("aria-busy", "true");
    else found.removeAttribute("aria-busy");
    barSaid.classList.toggle("busy", on);
  };
  const drawBar = (none, key) => {
    const q = normal(state.q);
    drawCounts();
    if (server && state.all) return;  // the search of the sites says how it goes
    else if (!q) say("");  // before anything is typed the placeholder says what the bar searches
    else if (key) say(none ? "No local or remote matches" : "Filter your songs", false, true);
    else if (server && !typedEnough(q)) say(none ? "No matches" : "3 letters or more search the sites too", false, true);
    else if (server) say(none ? "None of yours match · Enter searches the sites"
      : "Your songs only · Enter searches the sites too", false, true);
    else if (none) say("None of yours match · see the line below", false, true);
    else if (state.all) say("The sites need caracole serve · run the line below", false, true);
    else say("Search sites", false, true);
  };
  // Each word in single quotes, as Select's panel copies its command: on the file, Copy selects it too.
  const copyText = (code, copy) => {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(code.textContent).then(() => { copy.textContent = "Copied"; }, () => {});
    }
    const range = document.createRange();
    range.selectNodeContents(code);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
  };
  // The file's answer to Enter: what to run where caracole runs, since searching the sites needs caracole serve.
  const fileAnswer = (q) => {
    const box = el("div", "file-answer");
    box.appendChild(el("p", null, "Searching UG, LaCuerda, gtptabs and the other sites needs caracole serve."));
    const line = el("div", "command");
    const code = el("code", null, "caracole search " + shellNames(q));
    const copy = button("Copy", "small", () => copyText(code, copy), "Copy line");
    line.appendChild(code);
    line.appendChild(copy);
    box.appendChild(line);
    const then = el("p", "hint", "Each hit comes with the line that adds it. ");
    then.appendChild(el("code", null, "caracole get 'Artist - Title'"));
    then.appendChild(document.createTextNode(" fetches one."));
    box.appendChild(then);
    return box;
  };

  // The file's answer to a YouTube video's link: the command that adds its song and makes its sheet.
  const fileVideoAnswer = (link) => {
    const box = el("div", "file-answer");
    box.appendChild(el("p", null, "A YouTube video. Where caracole runs, this adds its song and makes its sheet:"));
    const line = el("div", "command");
    const code = el("code", null, "caracole youtube --song 'Artist - Title' --url " + shellQuote(link) + " --sheet");
    const copy = button("Copy", "small", () => copyText(code, copy), "Copy line");
    line.append(code, copy);
    box.appendChild(line);
    return box;
  };

  const SEARCH_PAUSE = 150;  // ms after the last key before the sites are searched
  // The bar's id, sent with each search: a search typed on stops the older ones of this bar alone, never another
  // page's (another person searching at once is answered too: web/search_routes.py).
  const SEARCH_BOX = Math.random().toString(36).slice(2, 12) || "bar";
  const groupsBox = el("div", "groups");
  const lcBox = el("div", "lacuerda-search-box");  // LaCuerda asked for the query: how it goes, under the results
  const notesBox = el("div", "notes");
  notesBox.appendChild(lcBox);  // in the page all along: a live region
  let asking = null;  // the search of the sites on its way, to abort
  let asked = 0;  // the newest search sent: an older one's answer is dropped
  let askTimer = 0;
  let askedFor = null;  // the query the newest search was sent for
  let answer = null;  // the answer on the screen: { data, q, model } (mergeSites)
  let focusFirst = false;  // Enter before the query's answer: the focus goes to its first result once it is drawn
  // Until the first answer since the results opened, what goes under them (the request form, the footer) waits too:
  // shown at once, the answer would only push it down.
  let waiting = true;
  const heard = () => {
    waiting = false;
    document.body.classList.remove("waiting-sites");
  };
  let settleSpots = () => {};
  let prefill = () => {};
  // The video picked in the request form, of those YouTube has for the search: { video, q, auto: by itself }, or null;
  // a row of it pressed; and the videos of an answer, none to let go of it. Each the form's own (below).
  let picked = null;
  let pressVideo = () => {};
  let offerVideos = () => {};
  let getIt = () => {};
  let addAgain = () => {};
  const objects = (value) => listOf(value).filter((x) => x && typeof x === "object");
  // The artist part of a song's identity key: the header its line shares with the sites' rows of its artist.
  const artistKeyOf = (s) => String((s && s.identity) || "").split("/")[0] || "~" + String((s && s.sortArtist) || "");
  const titleKeyOf = (s) => String((s && s.identity) || "").split("/").slice(1).join("/");

  // What a site's row of a song has something for, as the Filter panel's Type asks it (``inst=``) and a song of
  // yours is read (instOf): a chord sheet (Ultimate Guitar's chords or Ukulele Chords, LaCuerda's chords, iReal Pro's
  // chart), a guitar's (UG's tabs, gtptabs.com's Guitar Pro file, gametabs.net's text tab, whatever it is for but the
  // ukulele), the ukulele's (UG's Ukulele Chords, gametabs.net's ukulele tab) and a harmonica tab (harptabs.com's);
  // a removed song's, nothing. A site's whole (SITE_HAS) where nothing more is known: an artist's
  // songs there, a page of a title alone.
  const SITE_HAS = { ug: ["sheet", "guitar", "ukulele"], lacuerda: ["sheet"], gtptabs: ["guitar"],
    harptabs: ["harmonica"], gametabs: ["guitar", "ukulele"], ireal: ["sheet"] };
  const ROW_SITES = ["ug", "lacuerda", "gtptabs", "harptabs", "gametabs", "ireal"];
  const https = (url) => /^https:[/][/]/i.test(String(url || ""));
  const rowHas = (source, row) => {
    if (source === "ug") {
      const c = row.counts && typeof row.counts === "object" ? row.counts : {};
      return [Number(c.chords) > 0 || Number(c.ukulele) > 0 ? "sheet" : "", Number(c.tabs) > 0 ? "guitar" : "",
        Number(c.ukulele) > 0 ? "ukulele" : ""].filter(Boolean);
    }
    if (source === "lacuerda") return https(row.sheet) && https(row.url) ? ["sheet"] : [];
    if (source === "gametabs") {
      const named = listOf(row.instruments).map((x) => String(x).toLowerCase());
      return [named.length === 0 || named.some((x) => x !== "ukulele") ? "guitar" : "",
        named.indexOf("ukulele") >= 0 ? "ukulele" : ""].filter(Boolean);
    }
    return own.call(SITE_HAS, source) ? SITE_HAS[source] : [];
  };
  // A site's song (an item of mergeSites's model): what its rows have, together.
  const itemHas = (item) => new Set(ROW_SITES.flatMap((source) => (item[source] ? rowHas(source, item[source]) : [])));
  // Whether the Types chosen keep what has something for ``has`` (a set), any of them; none chosen, everything.
  const instKeeps = (has) => !state.inst || instsChosen().some((x) => has.has(x));
  const siteKeeps = (source) => instKeeps(new Set(own.call(SITE_HAS, source) ? SITE_HAS[source] : []));

  // The sites a suggested song's rows are of, in the order its line takes them.
  const SUGGESTED_SITES = ["ug", "lacuerda", "gtptabs", "harptabs"];
  // The answer's artists and songs, put together by artist and by song, in the order the answer ranks them: the
  // removed songs it matches first (songs you had), then LaCuerda's artists and songs when it alone has the artist the
  // query names (``lacuerda_leads``), the artists the query names when one leads, Ultimate Guitar's songs, its
  // artists otherwise, LaCuerda's, gtptabs.com's songs, harptabs.com's artists and songs (by an artist whose page
  // caracole read), iReal Pro's charts and threads; harptabs.com's tabs whose artist no page names and iReal Pro's
  // threads of no by-line, titles alone, apart. An artist's group is
  // keyed by the artist part of its rows' identity keys (``artist_key``; an artist's ``group_key``), a row of a song of
  // yours by your song's artist (``song``, ``same_artist``) putting its artist's rows under your artist (UG's "Song
  // Dongye (宋冬野)" is your 宋冬野); within it, a song (``title_key``) is one item, which each site's row of it is on.
  const mergeSites = (data) => {
    const alone = (h) => h.read === false && !h.artist;
    const ireal = objects(data.ireal).filter((h) => !alone(h));
    const model = { groups: new Map(), order: [], items: new Map(), lines: new Map(), alias: new Map(),
      harps: objects(data.harptabs).filter((h) => !h.artist),
      threads: objects(data.ireal).filter(alone), meant: [], card: undefined, why: undefined };
    const ugArtists = objects(data.artists);
    const lcArtists = objects(data.lacuerda_artists);
    const htArtists = objects(data.harptabs_artists);
    const htSongs = objects(data.harptabs).filter((h) => h.artist);
    const meant = objects(data.suggest).filter((x) => x.artist && x.group_key);
    // A song a suggestion is: its row on each site, as the search's rows are.
    const meantRows = (x) => (x.title && x.song && typeof x.song === "object"
      ? SUGGESTED_SITES.map((source) => [source, x.song[source]]).filter(([, row]) => row && typeof row === "object")
      : []);
    for (const row of [...objects(data.index), ...objects(data.gtptabs), ...objects(data.lacuerda), ...htSongs,
      ...objects(data.gametabs), ...ireal,
      ...ugArtists.flatMap((a) => objects(a.top)), ...lcArtists.flatMap((a) => objects(a.top)),
      ...htArtists.flatMap((a) => objects(a.top)), ...meant.flatMap((x) => meantRows(x).map(([, r]) => r))]) {
      const i = yourSong(row);
      if (i !== undefined && row.same_artist === true && row.artist_key && !model.alias.has(String(row.artist_key))) {
        model.alias.set(String(row.artist_key), artistKeyOf(songs[i]));
      }
    }
    const leads = data.lacuerda_leads === true;
    const lacuerda = [...lcArtists.map((a) => ["artist", "lacuerda", a]),
      ...objects(data.lacuerda).map((h) => ["song", "lacuerda", h])];
    const named = ugArtists.map((a) => ["artist", "ug", a]);
    for (const [kind, source, row] of [
      ...objects(data.removed).map((r) => ["song", "removed", r]),
      ...(leads ? lacuerda : []),
      ...(data.lead === "artist" ? named : []),
      ...objects(data.index).map((h) => ["song", "ug", h]),
      ...(data.lead === "artist" ? [] : named),
      ...(leads ? [] : lacuerda),
      ...objects(data.gtptabs).map((h) => ["song", "gtptabs", h]),
      ...htArtists.map((a) => ["artist", "harptabs", a]),
      ...htSongs.map((h) => ["song", "harptabs", h]),
      ...objects(data.gametabs).map((h) => ["song", "gametabs", h]),  // gametabs.net's tracks, the game the artist
      ...ireal.map((h) => ["song", "ireal", h]),  // iReal Pro's forum's charts, the composer the artist
    ]) {
      if (kind === "artist") addArtist(model, source, row);
      else addSong(model, source, row);
    }
    // The artists UG's artist directory names whose page caracole hasn't read (``ug_directory``): a group of no line,
    // its tail the offer to read their page (tailOf, ugOffer), never the index's artist twice.
    for (const d of objects(data.ug_directory)) {
      const g = groupOf(model, model.alias.get(String(d.group_key)) || String(d.group_key || ""), d.artist);
      if (!g.ug && !g.directory) g.directory = d;
    }
    // The artists and the songs the query may have meant (``suggest``, a typo's), each artist's group first: an
    // artist's band that says so, whose foot lists their songs (tailOf); a song a line in its artist's band, as the
    // search's lines are (indexLine: Get it; your own line, a song of yours); the songs of yours by them under it, as
    // an artist's are.
    for (const x of meant) {
      const g = groupOf(model, model.alias.get(String(x.group_key)) || String(x.group_key), x.artist);
      if (!g.meant) g.meant = x;
      if (model.meant.indexOf(g.key) < 0) model.meant.push(g.key);
      for (const [source, row] of meantRows(x)) {
        const had = model.items.size;
        const item = addSong(model, source, row, g);
        if (model.items.size > had) item.meant = true;  // the suggestion's alone: no song the search found
      }
    }
    return model;
  };
  // How many songs of each site the results show (the marks under the box count them: drawCounts): a line each that
  // has the site's row, but a song it may have meant, and one the filters show (kept, a song of yours; a site's, what
  // the Types chosen keep); an artist the query names there none of whose songs is listed, one; a title alone
  // (harptabs.com's tabs by their title, iReal Pro's threads), one; each while the Types chosen
  // keep what its site has.
  const FOUND_SITES = ["ug", "gtptabs", "lacuerda", "harptabs", "gametabs", "ireal"];
  const foundNow = (model) => {
    const n = { ug: 0, gtptabs: 0, lacuerda: 0, harptabs: siteKeeps("harptabs") ? model.harps.length : 0, gametabs: 0,
      ireal: siteKeeps("ireal") ? model.threads.length : 0 };
    for (const item of model.items.values()) {
      const shows = item.mine !== undefined ? kept(item.mine) : instKeeps(itemHas(item));
      if (!item.meant && shows) for (const source of FOUND_SITES) if (item[source]) n[source] += 1;
    }
    for (const g of model.groups.values()) {
      for (const source of ["ug", "lacuerda", "harptabs"]) {
        if (g[source] && siteKeeps(source) && !g.items.some((item) => item[source] && !item.meant)) n[source] += 1;
      }
      if (g.directory && !g.ug && siteKeeps("ug")) n.ug += 1;  // an artist UG's listings name, their page not read yet
    }
    return n;
  };
  // Whether an answer's model holds nothing of the sites (an artist, a song, a title, a song you removed): its search
  // found nothing there, and says so as a line of the list (nothingFound). An artist it may have meant, once listed,
  // or a name LaCuerda's page was read for, is something; a song it may have meant is not.
  const foundNothing = (model) => Boolean(model) && !Array.from(model.items.values()).some((item) => !item.meant) &&
    !model.harps.length && !model.threads.length &&
    !Array.from(model.groups.values()).some((g) => g.ug || g.lacuerda || g.harptabs || g.directory);
  const yourSong = (row) => (row.song === null || row.song === undefined ? undefined : byIndex.get(Number(row.song)));
  const groupOf = (model, key, name) => {
    let g = model.groups.get(key);
    if (!g) {
      g = { key, name: String(name || ""), ug: null, lacuerda: null, harptabs: null, items: [], ugListed: 0, ugOffset: 0,
        lcListed: false, htListed: false, tail: null, meant: null, directory: null };
      model.groups.set(key, g);
      model.order.push(key);
    }
    return g;
  };
  // An artist the query names (``source``'s): their group's header counts their songs there, and their most tabbed (or
  // most popular) songs are its first lines.
  const addArtist = (model, source, a) => {
    const g = groupOf(model, model.alias.get(String(a.group_key)) || String(a.group_key || ""), a.artist);
    if (!g[source]) g[source] = a;
    for (const t of objects(a.top)) addSong(model, source, t, g);
    if (source === "ug") g.ugListed = Math.max(g.ugListed, objects(a.top).length);
  };
  // A site's row of a song, on the song's item in its artist's group (``into``, for an artist's songs), made the first
  // time; an item drawn already is drawn again with it, unless its line shows a request.
  const addSong = (model, source, row, into) => {
    const i = yourSong(row);
    const g = i !== undefined ? groupOf(model, artistKeyOf(songs[i]), songs[i].artist)
      : into || groupOf(model, model.alias.get(String(row.artist_key)) || String(row.artist_key || ""), row.artist);
    const key = g.key + "/" + (i !== undefined ? titleKeyOf(songs[i]) : String(row.title_key || ""));
    let item = model.items.get(key);
    if (!item) {
      item = { key, mine: undefined, ug: null, lacuerda: null, gtptabs: null, harptabs: null, gametabs: null,
        ireal: null, removed: null };
      model.items.set(key, item);
      g.items.push(item);
    }
    if (i !== undefined) item.mine = i;
    if (i !== undefined && source === "lacuerda") offerLaCuerda(i, row);
    if (!item[source]) {
      item[source] = row;
      const drawn = model.lines.get(key);
      if (drawn && !drawn.querySelector(".progress")) model.lines.delete(key);
    }
    return item;
  };
  // A LaCuerda row of a song of yours, with chords: its line offers that sheet (Use LaCuerda's sheet), drawn again
  // now if it is drawn already and had none. Its chevron open, it stays open, and the focus on its button stays there.
  const offerLaCuerda = (i, row) => {
    const id = Number(songs[i].id);
    const https = (url) => /^https:[/][/]/i.test(String(url || ""));
    if (lacuerdaFound.has(id) || !https(row.sheet) || !https(row.url)) return;
    const before = lacuerdaOf(songs[i]);
    lacuerdaFound.set(id, String(row.url));
    if (!lines.has(i) || lacuerdaOf(songs[i]) === before) return;
    const old = lines.get(i);
    const more = old.querySelector(":scope > .line-more");
    const focused = Boolean(more && more === document.activeElement);
    const drawn = refill(old, lineFor(songs[i]));
    lines.set(i, drawn);
    const fresh = drawn.querySelector(":scope > .line-more");
    if (focused && fresh && fresh.isConnected) fresh.focus();
  };
  const lineOfItem = (model, item) => {
    if (!model.lines.has(item.key)) model.lines.set(item.key, indexLine(item, { get: getIt, again: addAgain, tiles: card.siteTiles }));
    return model.lines.get(item.key);
  };
  // A newer answer to the query on the screen (``now``; the end of LaCuerda's search brings one, seconds after the
  // first): the songs listed by hand since the older one (``old``: More by…, an artist's page read, a suggestion
  // opened) stay listed, and a line stays the one it was, its card open or shut, drawn again only where the newer
  // answer says something else of its song.
  const keepListed = (old, now) => {
    const rows = [...ROW_SITES, "removed"];
    for (const g of old.groups.values()) {
      if (!g.ugOffset && !g.lcListed && !g.htListed) continue;
      const to = groupOf(now, now.alias.get(g.key) || g.key, g.name);
      for (const source of ["ug", "lacuerda", "harptabs"]) if (!to[source]) to[source] = g[source];
      for (const item of g.items) {
        for (const source of ROW_SITES) {
          if (!item[source]) continue;
          const kept = addSong(now, source, item[source], to);
          if (!item.meant) kept.meant = false;
        }
      }
      to.ugOffset = g.ugOffset;
      to.ugListed = Math.max(to.ugListed, g.ugListed);
      to.lcListed = to.lcListed || g.lcListed;
      to.htListed = to.htListed || g.htListed;
    }
    for (const [key, line] of old.lines) {
      const item = now.items.get(key), was = old.items.get(key);
      if (!item || !was || item.mine !== undefined || now.lines.has(key)) continue;
      const same = rows.every((source) => JSON.stringify(item[source]) === JSON.stringify(was[source]));
      const held = !same && line.contains(document.activeElement);
      now.lines.set(key, same ? line : refill(line, lineOfItem(now, item)));
      if (held) now.lines.get(key).focus({ preventScroll: true });  // the song's line, as drawGroups does
    }
  };
  // The line at the top of the screen, for it to stay there as the results are drawn again: what this gives puts it back.
  const holdLine = () => {
    const bar = document.querySelector(".searchbar");
    const top = bar ? bar.getBoundingClientRect().bottom : 0;
    const line = scrollY > 0 ? Array.from(groupsBox.querySelectorAll("article")).find((a) =>
      a.getBoundingClientRect().bottom > top) : null;
    const at = line ? line.getBoundingClientRect().top : 0;
    return () => {
      const now = !line || line.isConnected ? line : answer.model && answer.model.lines.get(hitKey(line));
      if (now && now.isConnected) window.scrollBy(0, now.getBoundingClientRect().top - at);
    };
  };
  // The group of ``m``'s artist in the answer on the screen, as the songs asked for it come: a newer answer to the same
  // query has made it anew. Null once another query's answer is there, or the results are left.
  const groupNow = (was, m) => (state.all && answer && answer.model && answer.q === was.q
    ? answer.model.groups.get(m.key) || null : null);

  // An artist's group's foot, made once: a box of rows, each what it lists and how many at its end (footRow; the
  // owner's pick 2C, with 2D's icons, of 2026-12-28), "More by Estopa · 57" (the rest of their songs on Ultimate Guitar,
  // fifty at a time, from /api/artist), "More on LaCuerda · 3" (the rest the index holds of theirs), the same on
  // harptabs.com, and, for an artist the query may have meant, until their songs are listed, "Their songs on UG · 7"
  // (openSuggested); then the offers to read their page: on harptabs.com where caracole never has, on UG for an artist
  // its artist directory names (ugOffer). LaCuerda's row reads a page caracole never has (readLaCuerda). A group with a foot never folds; each shows while the Types chosen
  // keep what its site has (SITE_HAS: no "More by Estopa" on UG with Harmonica on). None when there is nothing more: null.
  const footRow = (icon, name, onclick) => {
    const go = cardRow(el("button"), icon, name);
    go.type = "button";
    go.classList.add("more-by");
    go.appendChild(el("span", "row-count"));
    go.addEventListener("click", onclick);
    return go;
  };
  const tailOf = (m) => {
    if (!m.tail) {
      const rows = el("div", "card-rows");
      m.tail = { box: el("div", "group-tail"), ug: null, lc: null, ht: null, htOffer: null, ugOffer: null };
      m.tail.box.appendChild(rows);
      if (m.directory && !m.ug) {
        m.tail.ugOffer = ugOffer(m);
        m.tail.box.appendChild(m.tail.ugOffer);
      }
      if (m.meant && !m.ug && !m.lacuerda && !m.harptabs) {
        const s = m.meant;
        const go = footRow("search", "Their " + songsOn({ source: s.source }), (e) => openSuggested(s, e.currentTarget));
        go.classList.add("their-songs");
        go.lastChild.textContent = Number(s.songs) ? Number(s.songs).toLocaleString("en") : "";
        go.setAttribute("aria-label", "List their " + songsOn(s));
        rows.appendChild(go);
        m.tail.their = go;
      }
      if (m.ug) {
        m.tail.ug = footRow("plus", "More by " + m.name, () => moreOf(m, "ug"));
        rows.appendChild(m.tail.ug);
      }
      if (m.lacuerda) {
        m.tail.lc = footRow("plus", "More on LaCuerda", () => (Number(m.lacuerda.known) > 0 ? moreOf(m, "lacuerda")
          : readLaCuerda(m)));
        rows.appendChild(m.tail.lc);
      }
      if (m.harptabs && Number(m.harptabs.known) > 0) {
        m.tail.ht = footRow("plus", "More on harptabs.com", () => moreOf(m, "harptabs"));
        rows.appendChild(m.tail.ht);
      } else if (m.harptabs && !m.harptabs.read) {  // a page read that lists no tab is offered no read again
        m.tail.htOffer = harpOffer(m);
        m.tail.box.appendChild(m.tail.htOffer);
      }
    }
    const listed = (source) => m.items.filter((item) => item[source]).length;
    const more = (go, left, site) => {  // ``left`` null: how many more, only the site knows
      if (!go) return;
      if (left !== null && left <= 0) {
        go.remove();
        return;
      }
      go.lastChild.textContent = left === null ? "" : left.toLocaleString("en");
      go.setAttribute("aria-label", "List " + (left === null ? "more songs" : many(left, "more song")) + " by " + m.name +
        " on " + site);
    };
    const onLaCuerda = m.lacuerda ? Number(m.lacuerda.known) || Number(m.lacuerda.songs) || null : 0;
    more(m.tail.ug, Number(m.ug && m.ug.songs) - m.ugListed, "UG");
    more(m.tail.lc, m.lcListed ? 0 : onLaCuerda && onLaCuerda - listed("lacuerda"), "LaCuerda");
    more(m.tail.ht, m.htListed ? 0 : Number(m.harptabs && m.harptabs.held) - listed("harptabs"), "harptabs");
    const their = m.meant && (m.meant.source === "lacuerda" || m.meant.source === "harptabs") ? m.meant.source : "ug";
    for (const [go, source] of [[m.tail.ugOffer, "ug"], [m.tail.their, their], [m.tail.ug, "ug"], [m.tail.lc, "lacuerda"],
      [m.tail.ht, "harptabs"], [m.tail.htOffer, "harptabs"]]) {
      if (go) go.hidden = !siteKeeps(source);
    }
    return m.tail.box.querySelector(".more-by:not([hidden]), .read-page:not([hidden])") ? m.tail.box : null;
  };
  // More by…: the artist's next songs, in their group, each a line as the others are; the focus stays on the row,
  // or, once it is gone, goes to the first song it listed.
  const moreOf = (m, source) => {
    const was = answer;
    const go = source === "ug" ? m.tail.ug : source === "harptabs" ? m.tail.ht : m.tail.lc;
    const before = new Set(m.items.map((item) => item.key));
    go.disabled = true;
    say(m.name + " songs");
    const listing = source === "ug" ? artistPage(String(m.ug.artist_key || ""), m.ugOffset)
      : source === "harptabs" ? sitePage({ harptabs: String(m.harptabs.path || "") })
      : sitePage({ slug: String(m.lacuerda.slug || "") });
    listing.then((page) => {
      go.disabled = false;
      const g = groupNow(was, m);
      if (!page || !g) return;
      const got = objects(page.songs);
      if (source === "ug") {
        for (const h of got) addSong(answer.model, "ug", h, g).meant = false;  // listed now: found, no guess
        g.ug = g.ug || m.ug;
        g.ugOffset = m.ugOffset + got.length;
        g.ugListed = got.length ? Math.max(g.ugListed, g.ugOffset) : Number(g.ug.songs);
        say(g.name + ": " + many(page.total, "song") + " on UG");
      } else if (source === "harptabs") {
        listHarptabs(g, page);
      } else {
        listLaCuerda(g, page);
      }
      drawGroups();
      const first = g.items.find((item) => !before.has(item.key));
      const line = first ? (first.mine !== undefined ? lines.get(first.mine) : answer.model.lines.get(first.key)) : null;
      if (go.isConnected) go.focus();
      else if (line && line.isConnected) line.focus();
    });
  };
  // A LaCuerda artist's songs the index holds (/api/artist?lacuerda=), all of them, in their group.
  const listLaCuerda = (m, page) => {
    for (const h of objects(page.songs)) addSong(answer.model, "lacuerda", h, m).meant = false;
    m.lcListed = true;
    say(String(page.artist) + ": " + many(page.total, "song") + " on LaCuerda");
  };
  // A harptabs.com artist's songs the index holds (/api/artist?harptabs=), all of them, in their group.
  const listHarptabs = (m, page) => {
    for (const h of objects(page.songs)) addSong(answer.model, "harptabs", h, m).meant = false;
    m.htListed = true;
    if (m.tail && m.tail.htOffer) {
      m.tail.htOffer.remove();
      m.tail.htOffer = null;
    }
    say(String(page.artist) + ": " + many(objects(page.songs).length, "song") + " on harptabs");
  };
  // An artist UG's artist directory names whose page caracole hasn't read: how many tabs UG counts of theirs, and Read
  // their page on UG, pressed by hand alone (POST ug/link: caracole ug --link, a job of its own, at the lookup pace),
  // then their songs listed in their group (/api/artist), as an artist's are once read; a read that lists none says
  // what UG answered, under the offer. Not now (UG's cooldown, the hour's lookups spent): why, and no button.
  const ugOffer = (m) => {
    const d = m.directory;
    const name = String(d.artist || m.name);
    const box = el("div", "read-page");
    box.appendChild(el("p", null, name + ": " + many(d.tabs, "tab") + " on UG, their page not read yet. Reading it " +
      "costs up to " + many(d.requests, "request") + "."));
    if (d.state && d.state !== "auto") {
      box.appendChild(el("p", "hint read-outcome", String(d.why || "")));
      return box;
    }
    box.appendChild(button("Read their page on UG", "small primary", (e) => readUgPage(m, e.currentTarget, box),
      "Read " + name + "'s page on UG"));
    return box;
  };
  const readUgPage = (m, go, box) => {
    const was = answer;
    go.disabled = true;
    readArtistPage(server.csrf, { ugPage: String(m.directory.url || "") }, say).then((read) => {
      if (!groupNow(was, m)) return;
      if (read.error) {
        go.disabled = false;
        say(read.error);
        return;
      }
      artistPage(String(m.directory.artist_key || ""), 0).then((page) => {
        const g = groupNow(was, m);
        if (!g) return;
        const got = page ? objects(page.songs) : [];
        if (got.length) {
          g.ug = { artist_key: page.artist_key, artist: page.artist, songs: page.total, tabs: page.tabs,
            group_key: g.key, top: [] };
          for (const h of got) addSong(answer.model, "ug", h, g).meant = false;  // listed now: found, no guess
          g.ugOffset = got.length;
          g.ugListed = got.length;
          g.tail = null;  // made again: the rest of their songs, More by…
          drawGroups();
          say(String(page.artist) + ": " + many(page.total, "song") + " on UG");
          return;
        }
        const line = read.job && read.job.line && typeof read.job.line === "object" ? read.job.line : {};
        go.disabled = line.tone === "missing";  // no such page: asking again finds none either
        box.querySelectorAll(".read-outcome").forEach((x) => x.remove());
        const said = readOutcome(read.job, "ug");
        box.appendChild(said);
        say(said.firstChild.textContent.trim());
      });
    });
  };
  // A harptabs.com artist whose page caracole has never read: the button that reads it (a request, a job of its own),
  // then lists their songs in their group.
  const harpOffer = (m) => {
    const name = String(m.harptabs.artist || m.name);
    const box = el("div", "read-page");
    box.appendChild(el("p", null, name + "'s page on harptabs not read yet. Reading it costs 1 request."));
    box.appendChild(button("Read page", "small primary", (e) => readThenShow(
      { harptabs: String(m.harptabs.path || "") }, e.currentTarget, box, m, (g, page) => {
        listHarptabs(g, page);
        drawGroups();
      }), "Read " + name + "'s page on harptabs"));
    return box;
  };
  // The songs of a LaCuerda artist whose page caracole has never read: the page read now (one request, a job of its own),
  // then listed in their group.
  const readLaCuerda = (m) => readThenShow({ slug: String(m.lacuerda.slug || "") }, m.tail.lc, m.tail.box, m, (g, page) => {
    listLaCuerda(g, page);
    drawGroups();
  });
  // An artist the answer suggests ("Did you mean Lynyrd Skynyrd?"), or the artist of a song it does, opened: their
  // songs (/api/artist, fifty, or those LaCuerda's or harptabs.com's index holds, or the offer to read their page), in
  // their group, first, as an artist the query names is; the focus to it. It reads the indexes alone, but for an artist
  // of LaCuerda's whose page caracole hasn't read, read now.
  const openSuggested = (s, go) => {
    const was = answer;
    const ug = s.source !== "lacuerda" && s.source !== "harptabs";
    go.disabled = true;
    say(String(s.artist || "") + " songs");
    const listing = ug ? artistPage(String(s.artist_key || ""), 0)
      : sitePage(s.source === "harptabs" ? { harptabs: String(s.path || "") } : { slug: String(s.slug || "") });
    listing.then((page) => {
      go.disabled = false;
      if (!page || !state.all || !answer || !answer.model || answer.q !== was.q) return;
      const model = answer.model;  // the same query's newer answer, if one came meanwhile
      const g = groupOf(model, model.alias.get(String(s.group_key)) || String(s.group_key || ""), page.artist);
      g.tail = null;  // made again, with what this group has now
      if (ug) {
        const got = objects(page.songs);
        g.ug = { artist_key: page.artist_key, artist: page.artist, songs: page.total, tabs: page.tabs,
          group_key: s.group_key, top: [] };
        for (const h of got) addSong(model, "ug", h, g).meant = false;  // listed now: found, no guess
        g.ugOffset = got.length;
        g.ugListed = got.length;
        say(String(page.artist) + ": " + many(page.total, "song") + " on UG");
      } else if (s.source === "harptabs") {
        g.harptabs = { artist: page.artist, path: page.path, songs: page.listed, known: page.total,
          held: objects(page.songs).length, read: page.read };
        if (page.read) listHarptabs(g, page);
      } else {
        g.lacuerda = { artist: page.artist, slug: page.slug, songs: page.listed, known: page.total, gtptabs: page.gtptabs };
        if (page.read) listLaCuerda(g, page);
      }
      model.order.splice(model.order.indexOf(g.key), 1);
      model.order.unshift(g.key);
      drawGroups();
      const section = Array.from(groupsBox.querySelectorAll("section.artist")).find((x) => x.dataset.artist === g.key);
      if (section) section.focus();
      if (s.source === "lacuerda" && !page.read && g.tail && g.tail.lc) readLaCuerda(g);
    });
  };

  // Of your songs, those the Filter panel's filters show, in the list as in the results; of the sites' songs among the
  // results, those its Types keep (what their rows have something for: itemHas), as a site's song has no status and
  // no key the indexes know, nor a progression read. And that in words, for the results' head, which hides the
  // toolbar: "With harmonica tab · yours here: wanted · in A minor", "Yours here: wanted", or nothing when they show
  // every song.
  const kept = (i) => keyFits(i) && lensFits(i) && instFits(i) && SHOWS[state.show](songs[i]);
  const SHOW_WORD = { found: "found", device: "on this device", wanted: "wanted", review: "needing review" };
  const instsSaid = () => instsChosen().map((x) => INST_SAID[x]).join(" or ");
  const keptSaid = () => {
    const yours = [label(SHOW_WORD, state.show), keyChosen() ? "in " + keySaid() : "",
      state.prog ? "with " + progNumerals(state.prog) : "", state.colour ? "with " + colourName(state.colour) : "",
      state.like ? "like " + likeTitle() : ""].filter(Boolean);
    const every = state.inst ? "With " + instsSaid() : "";
    return [every, yours.length ? (every ? "yours here: " : "Yours here: ") + yours.join(" · ") : ""]
      .filter(Boolean).join(" · ");
  };
  // Show all of yours, or Show all while the Types keep the sites' songs too: every status, instrument, key and
  // progression, here and in the list; the focus to the first line it shows (focusList), as the button goes with its
  // note.
  const showAll = (go) => {
    const words = state.inst ? "Show all" : "Show all of yours";
    if (go.textContent === words) return;
    go.textContent = words;
    go.setAttribute("aria-label", state.inst ? "Show all: the sites' songs and yours, every status, instrument, key " +
      "and progression" : "Show all of yours: every status, instrument, key and progression");
  };
  const keptNote = el("p", "filtered");
  keptNote.append(el("span"), button("Show all of yours", "small", () => {
    clearFilters();
    lensOff();
    render();
    save();
    focusList();
  }, "Show all of yours: every status, instrument, key and progression"));
  keptNote.hidden = true;
  // What the sites' answer and your songs had, all hidden by the Types chosen: said, with Show all, as the list's
  // empty state says it; the focus to the first result it shows, as the button goes with what it said.
  const filteredOut = () => {
    const box = el("section", "filtered-out");
    box.appendChild(el("p", "empty", "Nothing with " + instsSaid() + " for “" + state.q.trim() + "”."));
    box.appendChild(button("Show all", "small", () => {
      clearFilters();
      render();
      save();
      focusList();
    }, "Show all: the sites' songs and yours, every status, instrument and key"));
    return box;
  };
  // A progression typed or named (/api/search's ``progression``: "vi IV I V", "andalusian"): how many of your songs
  // play it, and Show them, the list of those songs alone (#prog=). The first few are among the results already.
  const progNote = el("p", "filtered prog-found");
  progNote.hidden = true;
  const drawProgFound = () => {
    const p = answer && answer.q === normal(state.q) && answer.data.progression &&
      typeof answer.data.progression === "object" ? answer.data.progression : null;
    const key = p && typeof p.key === "string" ? p.key : "";
    const said = key ? String(p.label || progLabel(key)) + (p.name && p.name !== p.label ? ", " + String(p.name) : "") : "";
    progNote.hidden = !key;
    if (progNote.dataset.said === said + "|" + String(p && p.songs)) return;
    progNote.dataset.said = said + "|" + String(p && p.songs);
    progNote.replaceChildren();
    if (!key) return;
    const n = Number(p.songs) || 0;
    if (!n) {
      progNote.append("None of your songs play " + said + " yet");
      return;
    }
    progNote.append(el("span", null, "Your songs with " + said + ": " + n),
      button("Show them", "small", () => setProg(key), "Show your " + plural(n, "song") + " with " + said));
  };

  // What the results show now: your songs that match what is typed and that the buttons show (not one removed since
  // the page loaded: the answer has it as removed, with Add again), then the server's close matches the filter missed
  // (every one of them, the owner's ask of 2026-11-30: none cut before the sites' come), and the answer's groups,
  // under one header
  // an artist: yours first, A to Z, then the answer's, in its order. A song of yours is its own line, with all it
  // offers, wherever the answer has it, unless the buttons hide it; a song of the sites, an index line (indexLine),
  // the same node from one draw to the next while the answer stands, so that what it shows stays. The focus stays
  // where it was as they are drawn again, a newer answer's too (LaCuerda's search's end brings one): on the same
  // node; else, from a line (Enter's, or Tab's), on the line of the same song, else on the first line.
  const drawGroups = () => {
    const had = [groupsBox, notesBox].some((b) => b.contains(document.activeElement)) ? document.activeElement : null;
    const hadLine = had ? had.closest("article") : null;
    const hadHit = hadLine ? String(hadLine.dataset.hit || "") : "";
    const model = answer && answer.model;
    const q = normal(state.q);
    const fits = typedMatch(parseQuery(state.q));
    const local = ORDERS.artist.filter((i) => counted(songs[i]) && fits(i) && kept(i));
    const close = answer && answer.q === q ? listOf(answer.data.library).map((h) => byIndex.get(Number(h && h.id)))
      .filter((i) => i !== undefined && kept(i) && local.indexOf(i) < 0) : [];
    const mine = local.concat(close);
    const shown = mine;
    const groups = new Map();
    const at = (key) => {
      if (!groups.has(key)) groups.set(key, { mine: [], model: null });
      return groups.get(key);
    };
    if (model) for (const key of model.meant) at(key);  // the artists it may have meant, first
    for (const i of shown) at(artistKeyOf(songs[i])).mine.push(i);
    if (model) for (const key of model.order) at(key).model = model.groups.get(key);
    const yours = new Map();  // how many songs of each artist you have, the songs the search leaves out too
    const named = new Map();  // a song of each artist you have, which names them
    for (const s of songs.concat(Array.from(arrived.values())).filter(counted)) {
      yours.set(artistKeyOf(s), (yours.get(artistKeyOf(s)) || 0) + 1);
      if (!named.has(artistKeyOf(s))) named.set(artistKeyOf(s), s);
    }
    const drawn = new Set(shown);
    const keys = new Set(shown.map((i) => String(songs[i].identity || "")));
    const box = document.createDocumentFragment();
    const has = noneOfAny();  // the sites' songs', the Types aside
    let lines = 0;  // the sites' songs drawn
    let yoursDrawn = 0;  // your songs drawn, and the first group that holds one
    let firstYours = null;
    for (const [key, g] of groups) {
      const items = [];
      const theirs = g.mine.slice();
      for (const item of g.model ? g.model.items : []) {
        if (item.mine !== undefined) {
          if (!drawn.has(item.mine) && kept(item.mine)) {
            drawn.add(item.mine);
            theirs.push(item.mine);
          }
        } else if (!keys.has(item.key)) {
          const its = itemHas(item);
          for (const x of its) has[x] += 1;
          if (instKeeps(its)) items.push(lineOfItem(model, item));
        }
      }
      lines += items.length;
      const tail = g.model ? tailOf(g.model) : null;
      if (!theirs.length && !items.length && !tail) continue;
      const you = theirs.length ? songs[theirs[0]] : named.get(key) || null;
      const ug = (g.model && g.model.ug) || {};  // the artists the query names there, if any
      const lc = (g.model && g.model.lacuerda) || {};
      const ht = (g.model && g.model.harptabs) || {};
      const meant = (g.model && g.model.meant) || null;  // an artist it may have meant: their songs counted till listed
      const section = artistGroup({ key, name: you ? shownName(you, you.artist) : g.model.name, meant: Boolean(meant),
        tail }, [...theirs.map(lineOf), ...items], { mine: yours.get(key) || 0, ug: ug.songs, lacuerda: lc.songs,
          gtptabs: Math.max(Number(ug.gtptabs) || 0, Number(lc.gtptabs) || 0), harptabs: ht.songs,
          theirs: meant && !g.model.ug && !g.model.lacuerda && !g.model.harptabs && Number(meant.songs)
            ? songsOn(meant) : "" });
      box.appendChild(section);
      yoursDrawn += theirs.length;
      if (theirs.length && !firstYours) firstYours = section;
    }
    // Titles alone, each group while the Types chosen keep what its site has: a harmonica tab, a chart.
    const titled = (n, source) => {
      for (const x of SITE_HAS[source]) has[x] += n;
      if (siteKeeps(source)) lines += n;
      return n > 0 && siteKeeps(source);
    };
    if (model && titled(model.harps.length, "harptabs")) {  // harptabs.com's harmonica tabs: a title alone
      if (!model.harpLines) model.harpLines = model.harps.map(titleLine);
      box.appendChild(artistGroup({ name: "harptabs", search: false }, model.harpLines,
        { note: many(model.harps.length, "harmonica tab") + " by that title" }));
    }
    if (model && titled(model.threads.length, "ireal")) {  // iReal Pro's threads of no by-line: a title alone too
      if (!model.threadLines) model.threadLines = model.threads.map(titleLine);
      box.appendChild(artistGroup({ name: "iReal Pro", search: false }, model.threadLines,
        { note: many(model.threads.length, "thread") + " by that name" }));
    }
    const missed = foundNothing(model);
    let yoursNow = 0;
    if (missed) {
      // Nothing on the sites: your songs that match under "In your songs · N", then, apart, "Nothing found", last.
      // Yours: those the answer found, and a song made here since, which rejoin puts under its artist after them.
      yoursNow = yoursDrawn + madeInResults();
      if (yoursNow) {
        box.insertBefore(el("p", "card-label yours-head", "In your songs · " + yoursNow), firstYours || box.firstChild);
      }
      if (!model.card || model.cardYours !== yoursNow) model.card = nothingFound(answer.q, yoursNow);
      model.cardYours = yoursNow;
      box.appendChild(model.card);
    } else if (model && state.inst && !box.childNodes.length) box.appendChild(filteredOut());  // the Types hid it all
    groupsBox.replaceChildren(box);
    groupsBox.hidden = !groupsBox.childNodes.length;  // no empty box: nothing matches yet
    rejoin();  // a line made since the page loaded, with its artist's songs here
    if (model) openRequest(missed && !yoursNow);
    drawNotes(model);
    if (had && had !== document.activeElement) {
      const lines = Array.from(groupsBox.querySelectorAll("article"));
      const same = hadLine ? null  // the same control of the notes, drawn again: the fold's
        : Array.from(notesBox.querySelectorAll(had.tagName)).find((x) => x.className === had.className);
      const back = found.contains(had) ? had : same ? same
        : hadLine ? (hadHit && lines.find((a) => String(a.dataset.hit || "") === hadHit)) || lines[0] : null;
      if (back) back.focus({ preventScroll: true });
    }
    drawCounts(mine.length);
    const said = keptSaid();
    if (keptNote.firstChild.textContent !== said) keptNote.firstChild.textContent = said;
    keptNote.hidden = !said;
    showAll(keptNote.lastChild);
    drawProgFound();
    // The panel's counts, of what the results show now, as they change with each answer.
    resultsHas = model ? has : null;
    resultsShown = mine.length + lines;
    tallyChips();
    tell();
    keepSelected();
    placePlays();
  };
  // Under the results and the request form: LaCuerda's answer (lcBox), then why caracole may not see an artist (rows.js
  // whyUnseen), made once an answer; open for this query, it stays so, drawn again.
  const drawNotes = (model) => {
    if (model && model.why === undefined) {
      const was = notesBox.querySelector("details.why-unseen[open]");
      model.why = whyUnseen(answer.data.unseen, answer.q);
      if (model.why) model.why.open = Boolean(was && notesBox.dataset.query === answer.q);
      notesBox.dataset.query = answer.q;
    }
    const why = (model && model.why) || null;
    for (const old of Array.from(notesBox.children)) if (old !== why && old !== lcBox) old.remove();
    if (why && why.parentNode !== notesBox) notesBox.appendChild(why);
  };
  // The request form under the results: open by itself, once a query, where a search found nothing at all (the one
  // Request on the screen), filled in from the query (prefill), the focus left in the box; folded again once a search
  // finds something, unless you are in it, typed in it or pressed a video for it.
  const requestBox = byId("request-box");
  let openedFor = null;  // the query it opened by itself for
  let requestTyped = () => false;
  const openRequest = (nothing) => {
    if (!requestBox) return;
    if (nothing) {
      if (openedFor !== answer.q) requestBox.open = true;
      openedFor = answer.q;
    } else if (openedFor !== null) {
      openedFor = null;
      if (!requestBox.contains(document.activeElement) && !requestTyped() &&
        !(picked && !picked.auto)) requestBox.open = false;
    }
  };
  const drawResults = (query, answerInList) => {
    const q = normal(state.q);
    const open = state.all && Boolean(q);
    if (!server) {  // the file: the line to run, above your songs, unless their empty list shows it already
      found.hidden = !open || answerInList;
      results.hidden = found.hidden;
      if (!found.hidden && found.dataset.query !== q) {
        found.replaceChildren(youtubeVideo(q) ? fileVideoAnswer(q) : fileAnswer(q));
        found.dataset.query = q;
      }
      return;
    }
    results.hidden = !open;
    found.hidden = !open;
    document.body.classList.toggle("waiting-sites", open && waiting);
    if (!open) return;
    drawGroups();
    askSources(false);
  };

  // LaCuerda asked by itself (rows.js): ``current()`` the query the box holds, ``done`` searches again once it is over,
  // for the rows it put into LaCuerda's index.
  // Offline, as the browser says it (navigator.onLine, its online and offline events; the phone's WebView follows the
  // phone's network): the sites' results still list, from the indexes caracole keeps, but what asks a site waits for
  // a network: a line's Fetch, said "needs a network" and pressing nothing; and neither LaCuerda nor YouTube is asked
  // (rows.js's settle, ytSend), nor a pasted link read. The network back, what the box holds is searched again, whose
  // answer lets go what waited; a link's panel asks again whether to read it.
  const NEEDS_NET = "#found .line-action button";
  const offline = () => navigator.onLine === false;
  const markOffline = () => {
    const off = offline();
    document.body.classList.toggle("offline", off);
    for (const b of document.querySelectorAll(NEEDS_NET)) {
      if (off && b.dataset.net === undefined) {
        b.dataset.net = b.title;
        b.title = "needs a network";
        b.setAttribute("aria-disabled", "true");
      } else if (!off && b.dataset.net !== undefined) {
        b.title = b.dataset.net;
        delete b.dataset.net;
        b.removeAttribute("aria-disabled");
      }
    }
  };
  window.addEventListener("online", () => {
    markOffline();
    if (!server || !state.all) return;
    if (results.classList.contains("link-mode")) linkAsk();
    else askSources(true);
  });
  window.addEventListener("offline", markOffline);
  new MutationObserver(() => { if (offline()) markOffline(); }).observe(found, { childList: true, subtree: true });
  found.addEventListener("click", (e) => {
    if (!offline() || !(e.target instanceof Element) || !e.target.closest(NEEDS_NET)) return;
    e.preventDefault();
    e.stopImmediatePropagation();
  }, true);
  markOffline();
  const searcher = server ? lacuerdaSearcher(server.csrf, () => normal(state.q), (q) => {
    if (state.all && normal(state.q) === q) askSources(true);
  }, (line) => lcBox.replaceChildren(line), state.all) : null;
  // YouTube's first three videos for the song searched for, whatever the sites have of it (web/youtube_routes.py; the
  // owner's "search for the top 3 YouTube videos" and their pick A, 2027-01-01): /api/search's ``youtube``. "auto": sent
  // by itself (POST youtube/search: one yt-dlp run, then the thumbnails) once the query has settled, the box unchanged
  // for YT_SETTLE ms, or at once by Enter; followed on /api/jobs, the sites searched again once the videos are known
  // and once it is over. Once a query a page. "found": a row a video under the sites' results (``ytBox``), its picture,
  // title, channel and length, a button that picks it in the request form (``pressVideo``), and a way out to watch it.
  // Rows of their height keep their place while YouTube is asked. Where it can't be asked now, why, one quiet line
  // under the form (``ytNote``); nothing found says nothing.
  const YT_SETTLE = 1500;
  const YT_THUMB = /^[/]youtube[/]thumb[/][A-Za-z0-9_-]{11}[.]jpg$/;
  const ytBox = el("div", "youtube-box");
  const ytNote = el("p", "hint youtube-note");
  ytNote.setAttribute("role", "status");
  const ytSent = new Set();  // the keys this page asked YouTube for
  const ytShownAt = new Map();  // when each query's first answer showed
  let ytRunning = "";  // the key whose search is on its way
  let ytTimer = 0;
  let ytKeyAt = 0;
  let ytWaiting = null;  // { gate, q }
  let ytRows = null;  // the videos shown: { q, ids, section, rows: a video's id -> { video, button, picture } }
  const ytLength = (seconds) => {
    const s = Math.round(Number(seconds));
    const two = (n) => String(n).padStart(2, "0");
    return s >= 3600 ? Math.floor(s / 3600) + ":" + two(Math.floor(s / 60) % 60) + ":" + two(s % 60)
      : s > 0 ? Math.floor(s / 60) + ":" + two(s % 60) : "";
  };
  // One section: its heading, ``note`` beside it, and its rows.
  const ytSection = (note, rows) => {
    const section = el("section", "yt");
    const head = el("h2", "card-label miss-said", "On YouTube");
    head.append(" ", note);
    const list = el("ul", "yt-rows");
    list.append(...rows);
    section.append(head, list);
    return section;
  };
  const ytLooking = (() => {
    const note = el("em", null, "looking");
    note.setAttribute("role", "status");
    const section = ytSection(note, [0, 1, 2].map(() => {
      const row = el("li", "yt-row");
      const words = el("span", "yt-words");
      words.append(el("span", "yt-name"), el("span", "yt-from"));
      const blank = el("span", "yt-pick");
      blank.append(el("span", "yt-pic"), words);
      row.appendChild(blank);
      row.setAttribute("aria-hidden", "true");
      return row;
    }));
    section.classList.add("looking");
    return section;
  })();
  const ytPlace = (section, why) => {
    if (section !== ytBox.firstChild) ytBox.replaceChildren(...(section ? [section] : []));
    if (!ytRows || section !== ytRows.section) ytRows = null;
    const said = why ? "YouTube not searched: " + why : "";
    if (ytNote.textContent !== said) ytNote.textContent = said;
  };
  const ytRow = (video, q) => {
    const row = el("li", "yt-row");
    const pick = el("button", "yt-pick");
    pick.type = "button";
    pick.setAttribute("aria-pressed", "false");
    const picture = el("span", "yt-pic");
    const length = ytLength(video.duration);
    if (length) picture.appendChild(el("span", "yt-len", length));
    const words = el("span", "yt-words");
    const title = String(video.title || "A video");
    words.append(el("span", "yt-name", title), " ", el("span", "yt-from", String(video.channel || "")));
    pick.append(picture, " ", words);
    const made = { video, button: pick, picture };
    pick.addEventListener("click", () => pressVideo(made.video, q));
    const watch = link({ label: "", href: video.url }, "yt-watch", true);
    watch.replaceChildren(glyph("away"));
    watch.title = "Watch on YouTube";
    watch.setAttribute("aria-label", "Watch on YouTube: " + title);
    row.append(pick, watch);
    return [row, made];
  };
  // The videos' rows, the very ones shown while the answer's are the same (the focus stays on one): what a newer answer
  // knows of them, a thumbnail come since, goes into them.
  const ytShowVideos = (videos, q) => {
    const ids = videos.map((v) => String(v.id)).join(" ");
    if (!ytRows || ytRows.q !== q || ytRows.ids !== ids) {
      const made = videos.map((v) => ytRow(v, q));
      ytRows = { q, ids, rows: new Map(made.map(([, r]) => [r.video.id, r])),
        section: ytSection(el("em", null, "pick one to make its sheet"), made.map(([row]) => row)) };
    }
    for (const video of videos) {
      const shown = ytRows.rows.get(video.id);
      shown.video = video;
      if (typeof video.thumb !== "string" || !YT_THUMB.test(video.thumb) || shown.picture.querySelector("img")) continue;
      const img = el("img");
      img.src = video.thumb;
      img.alt = "";
      img.decoding = "async";
      shown.picture.prepend(img);
    }
    ytPlace(ytRows.section, "");
  };
  const ytSend = (gate, q) => {
    if (offline()) {  // a network's: nothing sent while the browser says there is none
      ytPlace(null, "");
      return;
    }
    const key = String(gate.key);
    ytSent.add(key);
    ytRunning = key;
    ytPlace(ytLooking, "");
    const again = () => {
      if (state.all && normal(state.q) === q) askSources(true);
    };
    const over = () => {
      if (ytRunning === key) ytRunning = "";
      again();  // whose answer takes the place of the rows that wait
    };
    let early = false;
    fetch("youtube/search", { method: "POST", headers: { Accept: "application/json" },
      body: new URLSearchParams({ csrf: String(server.csrf || ""), q }) })
      .then((r) => r.json().catch(() => null).then((data) => ({ ok: r.ok, data })))
      .then(({ ok, data }) => {
        if (!ok || !data || typeof data.url !== "string" || !/^[/]api[/]jobs[/]\d+$/.test(data.url)) {
          over();
          return;
        }
        const follow = () => fetch(data.url, { cache: "no-store", headers: { Accept: "application/json" } })
          .then((r) => (r.ok ? r.json() : null))
          .then((job) => {
            if (!job || typeof job !== "object" || !job.active) {
              over();
              return;
            }
            if (!early && listOf(job.steps).some((s) => s && s.name === "video" && s.state === "done")) {
              early = true;  // the videos are known: their rows now, their thumbnails once it is over
              again();
            }
            setTimeout(follow, 700);
          }, over);
        follow();
      }, over);
  };
  const ytFire = () => {
    ytTimer = 0;
    const w = ytWaiting;
    if (!w) return;
    if (!state.all || normal(state.q) !== w.q || ytSent.has(String(w.gate.key))) {
      ytWaiting = null;
      return;
    }
    const wait = Math.max(ytKeyAt, ytShownAt.get(w.q) || 0) + YT_SETTLE - performance.now();
    if (wait > 0) {
      ytTimer = setTimeout(ytFire, wait);
      return;
    }
    ytWaiting = null;
    ytSend(w.gate, w.q);
  };
  // What an answer says of YouTube (``gate``: its ``youtube``), shown; the videos it has, for the request form.
  const ytShow = (gate, q) => {
    if (!ytShownAt.has(q)) ytShownAt.set(q, performance.now());
    const g = gate && typeof gate === "object" && typeof gate.key === "string" && gate.key ? gate : null;
    const videos = g && g.state === "found" ? objects(g.videos).filter((v) => v.id && v.url) : [];
    // Only where the request form takes a video (its field: none where no sheet is made from one).
    if (videos.length && document.querySelector("form.request-form [name=youtube]")) {
      ytShowVideos(videos, q);
      return videos;
    }
    const waits = Boolean(g && g.state === "auto" && !ytSent.has(g.key) && !offline());
    if (waits) {
      ytWaiting = { gate: g, q };
      clearTimeout(ytTimer);
      ytTimer = setTimeout(ytFire, YT_SETTLE);
    }
    const looking = waits || Boolean(g && ytRunning === g.key);
    ytPlace(looking ? ytLooking : null, looking || !g ? "" : String(g.why || ""));
    return [];
  };
  // Enter, the query's answer on the screen: its YouTube search at once, when the answer says it may go.
  const ytEnter = (q) => {
    const g = answer && answer.q === q && answer.data ? answer.data.youtube : null;
    if (!server || !g || typeof g !== "object" || g.state !== "auto" || ytSent.has(String(g.key)) || ytRunning) return;
    clearTimeout(ytTimer);
    ytWaiting = null;
    ytSend(g, q);
  };
  // --- a YouTube video's link pasted into the box: a song to add (web/youtube_routes.py) ------------------------
  // No site is searched for it, nor LaCuerda or YouTube by themselves: its own panel takes the results' place. It asks
  // /api/youtube/video, which reads what caracole knows of the video with no request; a video not read yet is read
  // once (POST youtube/video: one yt-dlp run, no download, then its thumbnail), its name guessed from its title and
  // channel. The panel shows the video, its Artist and Title for you to check, and Add and make the sheet, which sends
  // the request form (POST /request with the video: caracole youtube --sheet); nothing is downloaded before you
  // press it. A song of the library's with a sheet says so instead; where no sheet can be made, why.
  const linkBox = el("div", "link-box");
  const linkRead = new Set();  // the videos this page asked YouTube about
  let linkFor = "";  // the video the panel is for
  let linkPanel = null;
  let linkAsk = null;  // asks what caracole knows of the panel's link, and reads its page when it may
  const linkMode = (on) => {
    for (const node of [progNote, groupsBox, ytBox, ytNote, notesBox]) node.classList.toggle("link-off", on);
    if (on) offerVideos([], "");  // a link is no query: no video of a search stays picked in the form
    results.classList.toggle("link-mode", on);
    linkBox.hidden = !on;
  };
  const panelFor = (vid, pasted) => {
    const box = el("div", "link-panel");
    const media = el("div", "link-media");
    const note = el("p", "hint link-note", "Reading the video");
    note.setAttribute("role", "status");
    const form = el("form", "link-form");
    const field = (name, label) => {
      const wrap = el("label", "f");
      wrap.appendChild(el("span", null, label));
      const input = el("input");
      input.name = name;
      input.required = true;
      input.maxLength = name === "artist" ? 200 : 300;
      input.autocomplete = "off";
      input.addEventListener("input", () => { input.dataset.typed = "1"; });
      wrap.appendChild(input);
      form.appendChild(wrap);
      return input;
    };
    const artist = field("artist", "Artist");
    const title = field("title", "Title");
    const go = el("button", "btn primary", "Add and make sheet");
    go.type = "submit";
    go.title = "Adds the song, takes the audio, works out the chords. A few minutes.";
    form.appendChild(go);
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const request = document.querySelector("form.request-form");
      if (!request) return;
      const set = (name, value) => {
        const f = request.elements.namedItem(name);
        if (f) f.value = value;
      };
      set("artist", artist.value.trim());
      set("title", title.value.trim());
      set("album", "");
      set("duration", "");
      set("youtube", pasted);  // as pasted: the server reads its video, and keeps its plain address
      request.requestSubmit();
      form.replaceChildren(el("p", "hint", "Added. Its line above says how it goes."));
    });
    box.append(media, note, form);
    const fill = (data) => {
      const d = data && typeof data === "object" ? data : {};
      const song = d.song && typeof d.song === "object" ? d.song : null;
      if (d.state === "off") {
        note.textContent = "No sheets from YouTube here: " + String(d.why || "") + ".";
        form.hidden = true;
        return;
      }
      if (song && song.has_sheet === true) {
        note.textContent = String(song.display || "") + " already has a sheet.";
        if (typeof song.sheet === "string" && song.sheet) {
          note.append(" ", link({ label: "Open", href: song.sheet }, null, false));
        }
        form.hidden = true;
        return;
      }
      const v = d.video && typeof d.video === "object" ? d.video : null;
      if (v) {
        const shown = [];
        if (typeof v.thumb === "string" && YT_THUMB.test(v.thumb)) {
          const img = el("img", "yt-thumb");
          img.src = v.thumb;
          img.alt = "";
          img.width = 120;
          img.height = 90;
          img.decoding = "async";
          shown.push(img);
        }
        const text = el("div", "yt-text");
        const name = el("h3", "yt-title");
        name.appendChild(link({ label: String(v.title || "A video"), href: String(d.url || "") }, null, true));
        text.appendChild(name);
        const meta = [String(v.channel || ""), ytLength(v.duration)].filter(Boolean).join(" · ");
        if (meta) text.appendChild(el("p", "yt-meta", meta));
        shown.push(text);
        media.replaceChildren(...shown);
      }
      const g = d.guess && typeof d.guess === "object" ? d.guess : {};
      if (!artist.dataset.typed && g.artist) artist.value = String(g.artist);
      if (!title.dataset.typed && g.title) title.value = String(g.title);
      note.textContent = d.state === "auto" ? "Reading the video"
        : d.state === "found" ? (song ? "In your library as " + String(song.display || "") + "." : "Check the name, then add it.")
        : "Couldn't read the video" + (d.why ? " (" + String(d.why) + ")" : "") + ". Name it, then add it.";
    };
    return { box, fill, focus: () => (artist.value ? go : artist).focus() };
  };
  const askVideo = (vid, read) => fetch("api/youtube/video?id=" + encodeURIComponent(vid),
    { cache: "no-store", headers: { Accept: "application/json" } })
    .then((r) => r.json().catch(() => null).then((body) => ({ ok: r.ok, body })))
    .then(({ ok, body }) => {
      if (linkFor !== vid || !linkPanel) return;
      linkPanel.fill(ok ? body : { state: "failed", why: body && body.error ? String(body.error) : "" });
      if (ok && body && body.state === "auto" && read && !linkRead.has(vid)) readVideo(vid);
    }, () => {
      if (linkFor === vid && linkPanel) linkPanel.fill({ state: "failed", why: "no answer from caracole serve" });
    });
  // The video read now (POST youtube/video, a job), then followed: the panel asks again once its title is known
  // (its name), and once the job is over (its thumbnail).
  const readVideo = (vid) => {
    if (offline()) return;  // a read sent offline only fails: the panel waits for a network
    linkRead.add(vid);
    let early = false;
    fetch("youtube/video", { method: "POST", headers: { Accept: "application/json" },
      body: new URLSearchParams({ csrf: String(server.csrf || ""), id: vid }) })
      .then((r) => r.json().catch(() => null).then((data) => ({ ok: r.ok, data })))
      .then(({ ok, data }) => {
        if (!ok || !data || typeof data.url !== "string" || !/^[/]api[/]jobs[/]\d+$/.test(data.url)) {
          askVideo(vid, false);
          return;
        }
        const follow = () => fetch(data.url, { cache: "no-store", headers: { Accept: "application/json" } })
          .then((r) => (r.ok ? r.json() : null))
          .then((job) => {
            if (!job || typeof job !== "object" || !job.active) {
              askVideo(vid, false);
              return;
            }
            if (!early && listOf(job.steps).some((x) => x && x.name === "video" && x.state === "done")) {
              early = true;
              askVideo(vid, false);
            }
            setTimeout(follow, 700);
          }, () => askVideo(vid, false));
        follow();
      }, () => askVideo(vid, false));
  };
  const showLink = (vid, pasted) => {
    linkMode(true);
    say("Extract from YouTube video");
    if (linkFor === vid && linkPanel) return;
    linkFor = vid;
    linkPanel = panelFor(vid, pasted);
    linkBox.replaceChildren(linkPanel.box);
    linkAsk = () => askVideo(vid, true);
    linkAsk();
  };
  // --- an Ultimate Guitar link pasted into the box: a page to read, a version to fetch (web/ug_link_routes.py) --------
  // No site is searched for it either: its panel takes the results' place. It asks /api/ug/link, which reads what
  // caracole knows of the page with no request; a page caracole hasn't read is read once (POST ug/link: caracole ug
  // --link, a tab's page then its artist's lists, at the lookup pace), followed on /api/jobs, the panel asking again
  // once the tab's names are known and once the job is over. A tab: UG's names, its type, version and rating, the
  // Artist and Title it guesses for you to check, and Fetch this version, the lookup a search's row posts with the tab
  // (POST /lookup, caracole get --tab), so the version pasted is the one kept; a song of yours with it says so. An
  // artist: their songs, each a search's line (indexLine). A page it can't read says why.
  const UG_KINDS = { chords: "Chords", tabs: "Tab", ukulele: "Ukulele chords" };
  const ugPanelFor = (ug) => {
    const box = el("div", "link-panel ug-panel");
    box.dataset.ugKind = ug.kind;
    box.dataset.ugPath = ug.path;
    box.dataset.ugType = ug.type || "";
    let address = "";  // the page's address as caracole asks for it, once the server said it
    const media = el("div", "link-media");
    const reading = ug.kind === "tab" ? "Reading the tab page" : "Reading the artist's page";
    const note = el("p", "hint link-note", reading);
    note.setAttribute("role", "status");
    const form = el("form", "link-form");
    const field = (name, label) => {
      const wrap = el("label", "f");
      wrap.appendChild(el("span", null, label));
      const input = el("input");
      input.name = name;
      input.required = true;
      input.maxLength = name === "artist" ? 200 : 300;
      input.autocomplete = "off";
      input.addEventListener("input", () => { input.dataset.typed = "1"; });
      wrap.appendChild(input);
      form.appendChild(wrap);
      return input;
    };
    const artist = field("artist", "Artist");
    const title = field("title", "Title");
    const go = el("button", "btn primary", "Fetch this version");
    go.type = "submit";
    go.title = "Fetches the song now and keeps this version of it as its sheet";
    form.appendChild(go);
    form.hidden = ug.kind !== "tab";
    const line = el("div", "link-line hit");  // its request's line, as a search's row has one (askFrom)
    const hits = el("div", "link-hits");
    let mine = null;  // the library's song of the tab, while its names are the ones shown
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const a = artist.value.trim();
      const t = title.value.trim();
      const ours = mine && !artist.dataset.typed && !title.dataset.typed ? mine : null;
      const tab = address || ug.text;
      const pick = ours ? { song: ours.id, identity: ours.identity, tab } : { artist: a, title: t, tab };
      getIt(pick, ours ? String(ours.display || "") : a + " - " + t, line, go);
    });
    box.append(media, note, form, line, hits);
    const fill = (data) => {
      const d = data && typeof data === "object" ? data : {};
      const song = d.song && typeof d.song === "object" ? d.song : null;
      const tab = d.tab && typeof d.tab === "object" ? d.tab : null;
      const g = d.guess && typeof d.guess === "object" ? d.guess : {};
      if (typeof d.url === "string" && d.url) address = d.url;
      const shown = el("div", "yt-text");
      const name = el("h3", "yt-title");
      const label = tab ? String(tab.title || "") : ug.kind === "tab" ? "A tab on Ultimate Guitar"
        : String(g.artist || "") || "An artist on Ultimate Guitar";
      name.appendChild(address ? link({ label, href: address }, null, true) : el("span", null, label));
      shown.appendChild(name);
      if (tab) {
        const facts = [String(tab.artist || ""), own.call(UG_KINDS, String(tab.type)) ? UG_KINDS[tab.type] : "",
          typeof tab.version === "number" ? "version " + tab.version : "",
          typeof tab.rating === "number" ? tab.rating.toFixed(1) + "★ (" + many(tab.votes, "vote") + ")" : ""];
        shown.appendChild(el("p", "yt-meta", facts.filter(Boolean).join(" · ")));
      } else if (ug.kind === "artist" && d.state === "found") {
        shown.appendChild(el("p", "yt-meta", many(listOf(d.hits).length, "song") + " on Ultimate Guitar"));
      }
      media.replaceChildren(shown);
      mine = song;
      if (!artist.dataset.typed && g.artist) artist.value = String(g.artist);
      if (!title.dataset.typed && g.title) title.value = String(g.title);
      const opens = song && typeof song.sheet === "string" && song.sheet ? song.sheet : "";
      const said = d.state === "auto" ? (tab ? "Reading the artist's page" : reading)  // a tab's page in the cache
        : d.state === "found" && ug.kind === "artist" ? (listOf(d.hits).length ? "Their songs, from their page on UG."
          : "Their page lists no chords or tabs caracole keeps.")
        : d.state === "found" && song && song.this_tab && song.has_sheet
          ? "In your library as " + String(song.display || "") + ": this version is its sheet."
        : d.state === "found" && song ? "In your library as " + String(song.display || "") + "."
        : d.state === "found" ? "Check the name, then fetch this version."
        : d.state === "other" || d.state === "gone" ? "Nothing to fetch: " + String(d.why || "") + "."
        : "Not read now" + (d.why ? " (" + String(d.why) + ")" : "") + ". " +
          (ug.kind === "tab" ? "Name it, then fetch this version." : "Try again later.");
      note.replaceChildren(said);
      if (opens) note.append(" ", link({ label: "Open", href: opens }, null, false));
      form.hidden = ug.kind !== "tab" || d.state === "other" || d.state === "gone" ||
        Boolean(song && song.this_tab && song.has_sheet);
      const items = ug.kind === "artist" ? listOf(d.hits).filter((h) => h && typeof h === "object") : [];
      hits.replaceChildren(...items.map((h) => indexLine({ key: String(h.artist_key || "") + "/" +
        String(h.title_key || ""), ug: h }, { get: getIt, again: addAgain, tiles: card.siteTiles })));
    };
    return { box, fill, focus: () => (form.hidden ? (hits.querySelector("button") || note) : artist.value ? go : artist).focus() };
  };
  const askUg = (ug, read) => fetch("api/ug/link?url=" + encodeURIComponent(ug.text),
    { cache: "no-store", headers: { Accept: "application/json" } })
    .then((r) => r.json().catch(() => null).then((body) => ({ ok: r.ok, body })))
    .then(({ ok, body }) => {
      if (linkFor !== ug.key || !linkPanel) return;
      linkPanel.fill(ok ? body : { state: "failed", why: body && body.error ? String(body.error) : "" });
      if (ok && body && body.state === "auto" && read && !linkRead.has(ug.key)) readUg(ug);
    }, () => {
      if (linkFor === ug.key && linkPanel) linkPanel.fill({ state: "failed", why: "no answer from caracole serve" });
    });
  // The page read now (POST ug/link, a job), then followed: the panel asks again once the tab's names are known (its
  // tab stage done), and once the job is over (its artist's songs).
  const readUg = (ug) => {
    if (offline()) return;  // as readVideo: a failed UG link would wait the hour
    linkRead.add(ug.key);
    let early = false;
    fetch("ug/link", { method: "POST", headers: { Accept: "application/json" },
      body: new URLSearchParams({ csrf: String(server.csrf || ""), url: ug.text }) })
      .then((r) => r.json().catch(() => null).then((data) => ({ ok: r.ok, data })))
      .then(({ ok, data }) => {
        if (!ok || !data || typeof data.url !== "string" || !/^[/]api[/]jobs[/]\d+$/.test(data.url)) {
          askUg(ug, false);
          return;
        }
        const follow = () => fetch(data.url, { cache: "no-store", headers: { Accept: "application/json" } })
          .then((r) => (r.ok ? r.json() : null))
          .then((job) => {
            if (!job || typeof job !== "object" || !job.active) {
              askUg(ug, false);
              return;
            }
            if (!early && listOf(job.steps).some((x) => x && x.name === "tab" && x.state === "done")) {
              early = true;
              askUg(ug, false);
            }
            setTimeout(follow, 700);
          }, () => askUg(ug, false));
        follow();
      }, () => askUg(ug, false));
  };
  const showUgLink = (found, pasted) => {
    const ug = Object.assign({ key: "ug:" + found.kind + ":" + found.path, text: pasted }, found);
    linkMode(true);
    say(ug.kind === "tab" ? "A tab on Ultimate Guitar" : "An artist on Ultimate Guitar");
    if (linkFor === ug.key && linkPanel) return;
    linkFor = ug.key;
    linkPanel = ugPanelFor(ug);
    linkBox.replaceChildren(linkPanel.box);
    linkAsk = () => askUg(ug, true);
    linkAsk();
  };
  const askSources = (now) => {
    const q = normal(state.q);
    const vid = server ? youtubeVideo(q) : "";
    const ug = server && !vid ? ugLink(q) : null;
    if (vid || ug) {  // a link: its panel, and no search of the sites
      clearTimeout(askTimer);
      if (asking) asking.abort();
      askedFor = q;
      if (vid) showLink(vid, q);
      else showUgLink(ug, q);
      return;
    }
    if (results.classList.contains("link-mode")) {
      linkMode(false);
      linkFor = "";
    }
    if (!now && q === askedFor) return;
    clearTimeout(askTimer);
    askTimer = setTimeout(() => sendAsk(q), now ? 0 : SEARCH_PAUSE);
  };
  const sendAsk = (q) => {
    if (!state.all || !q) return;
    askedFor = q;
    asked += 1;
    const mine = asked;
    if (asking) asking.abort();
    asking = new AbortController();
    say("Searching sites", !barCounts.hidden);  // in words until an answer's marks show
    searching(true);
    fetch("api/search?q=" + encodeURIComponent(q) + "&box=" + SEARCH_BOX, {
      signal: asking.signal, cache: "no-store", headers: { Accept: "application/json" },
    }).then((r) => r.json().catch(() => null).then((body) => ({ ok: r.ok, status: r.status, body })))
      .then((reply) => {
        if (mine !== asked || !state.all) return;
        const data = reply.body && typeof reply.body === "object" ? reply.body : null;
        if (data && data.superseded) {  // another search went first: ask again, still the newest
          askTimer = setTimeout(() => sendAsk(q), SEARCH_PAUSE);
          return;
        }
        searching(false);
        heard();
        if (!reply.ok || !data || data.error) {
          say(failure(reply).line.text);
          return;
        }
        showSites(data, q);
      }, (e) => {
        if (mine !== asked || (e && e.name === "AbortError")) return;
        searching(false);
        heard();
        say(UNREACHABLE.line.text);
      });
  };
  // What a result's line stands for, the same in an older answer and a newer one: its song's identity.
  const hitKey = (row) => String(row.dataset.hit || "");
  // The answer of the newest search, in one go: the old one stays until then, so nothing flashes. A line whose
  // request is on its way stays, its request line in it, where the newer answer has its song, and so does the line of a
  // song made here since the page loaded, to play it from; one on its way the newer answer lacks becomes its line under
  // the bar (settleSpots), its request line going on there.
  const showSites = (data, q) => {
    const going = new Map(), came = new Map();
    for (const [id, node] of spots) {
      if (!found.contains(node) || !hitKey(node)) continue;
      if (!node.classList.contains("hit")) {
        if (arrived.has(Number(node.dataset.id))) came.set(hitKey(node), node);
      } else if (views.has(id) && isActive(views.get(id))) going.set(hitKey(node), node);
    }
    const was = answer;
    const again = Boolean(was && was.model && was.q === q);  // the same query's: what you did here since stays
    const hold = again ? holdLine() : null;
    answer = { data, q, model: data.short ? null : mergeSites(data) };
    found.dataset.query = q;
    for (const [key, node] of answer.model ? [...going, ...came] : []) {
      if (!answer.model.items.has(key)) continue;
      answer.model.lines.set(key, node);
      going.delete(key);
    }
    if (answer.model && again) keepListed(was.model, answer.model);
    drawGroups();
    if (hold) hold();
    if (going.size) settleSpots(true);
    // Asked now, if Enter came first.
    const lcLine = searcher && !data.short ? searcher.show(data.lacuerda_search, q) : null;
    lcBox.replaceChildren(...(lcLine ? [lcLine] : []));
    // YouTube's: its videos for this query, under the results; the form's let go of where none is this answer's.
    const videos = server && !data.short ? ytShow(data.youtube, q) : [];
    if (data.short) ytPlace(null, "");
    offerVideos(q === normal(state.q) ? videos : [], q);
    if (data.short) {
      say("3 letters or more to search the sites");
      return;
    }
    // What each site found is the marks under the box, drawn with the groups (drawCounts).
    const lcArtists = objects(data.lacuerda_artists);
    const lc = objects(data.lacuerda);
    prefill(data.lead || (lcArtists.length && !lc.length ? "artist" : null),  // an artist LaCuerda alone knows
      q === normal(state.q) ? data.names : null);
    if (focusFirst && q === normal(state.q)) {
      focusFirst = false;
      toFirstResult();
    }
  };
  // Enter: on to the first result's line, from which Tab goes on to its name (which gets it, as its button does),
  // then its button. Enter itself never asks for a song (LaCuerda's search, the keydown's, asks for none).
  const toFirstResult = () => {
    const first = groupsBox.querySelector("article");
    if (first) first.focus();
  };

  // An artist's songs on Ultimate Guitar, fifty from ``offset`` (/api/artist), for their group's "More by …".
  const artistPage = (key, offset) => fetch("api/artist?key=" + encodeURIComponent(key) + "&offset=" + offset,
    { headers: { Accept: "application/json" } })
    .then((r) => r.json().catch(() => null).then((body) => ({ ok: r.ok, status: r.status, body })))
    .then((reply) => {
      if (!reply.ok || !reply.body || reply.body.error) {
        say(failure(reply).line.text);
        return null;
      }
      return reply.body;
    }, () => {
      say(UNREACHABLE.line.text);
      return null;
    });
  // A LaCuerda artist's songs the index holds (/api/artist?lacuerda=): ``who`` names them by the slug of their page
  // ({ slug }); a harptabs.com artist's (?harptabs=), by their page's path ({ harptabs }); ``quiet``, a 404 isn't said.
  const sitePage = (who) => fetch("api/artist?" + (who.harptabs ? "harptabs=" + encodeURIComponent(String(who.harptabs))
    : "lacuerda=" + encodeURIComponent(String(who.slug || ""))),
    { headers: { Accept: "application/json" } })
    .then((r) => r.json().catch(() => null).then((body) => ({ ok: r.ok, status: r.status, body })))
    .then((reply) => {
      if (!reply.ok || !reply.body || reply.body.error) {
        if (!(who.quiet && reply.status === 404)) say(failure(reply).line.text);
        return null;
      }
      return reply.body;
    }, () => {
      say(UNREACHABLE.line.text);
      return null;
    });
  // Read a LaCuerda page (``who``: { slug }), or a harptabs.com one ({ harptabs }), from the button ``go`` in ``offer``,
  // the foot of the group ``m``, then ``done(group, page)`` with the artist's songs and their group as it is by then
  // (groupNow); a read that leaves none to list says what the site answered, under the offer.
  const readThenShow = (who, go, offer, m, done) => {
    const was = answer;
    go.disabled = true;
    readArtistPage(server.csrf, who, say).then((read) => {
      if (!groupNow(was, m)) return;
      if (read.error) {
        go.disabled = false;
        say(read.error);
        return;
      }
      sitePage(Object.assign({ quiet: true }, who)).then((page) => {
        const g = groupNow(was, m);
        if (!g) return;
        if (page && page.read) {
          done(g, page);
          return;
        }
        const line = read.job && read.job.line && typeof read.job.line === "object" ? read.job.line : {};
        go.disabled = line.tone === "missing";  // no such page: asking again finds none either
        offer.querySelectorAll(".read-outcome").forEach((x) => x.remove());
        const said = readOutcome(read.job, Boolean(who.harptabs));
        offer.appendChild(said);
        say(said.firstChild.textContent.trim());
      });
    });
  };

  // Into the sites' results: as you type, served (the input's listener), the address (#all=1), or Enter once you left
  // them; on the file, Enter shows the line that searches them.
  const enterAll = () => {
    if (!sitesCan(state.q) || (server && !typedEnough(state.q))) {  // the line under the box says why not
      input.focus();
      return;
    }
    toSitesByHand();
    sitesAsked = true;
    state.all = true;
    render();
    save();
    if (server) {
      const read = answer && answer.q === normal(state.q) ? answer.data : {};
      prefill(read.lead, read.names);
      askSources(true);
    }
  };
  // ``typing``: left as what is typed is too short to search, the sites still asked for once it is long enough again
  // (sitesAsked); any other way out (Escape, ←, Back) is the owner's, which ends the asking.
  const leaveAll = (focus, typing) => {
    if (!typing) sitesAsked = false;
    if (!state.all) return;
    state.all = false;
    focusFirst = false;
    if (searcher) searcher.leave();  // an Enter waiting for the answer: LaCuerda's search with it too
    clearTimeout(ytTimer);  // and YouTube's, waiting for the query to settle
    ytWaiting = null;
    offerVideos([], "");  // the video of the search left: picked in the request form no more
    clearTimeout(askTimer);
    if (asking) asking.abort();
    asked += 1;
    askedFor = null;
    searching(false);
    waiting = true;
    document.body.classList.remove("waiting-sites");
    settleSpots();
    render();
    save();
    if (focus) input.focus();
  };
  if (server) {
    const head = el("div", "results-head");  // what of yours the filters keep here (the way back is the box's ←)
    head.appendChild(keptNote);
    linkBox.hidden = true;
    found.append(head, linkBox, progNote, groupsBox, ytBox, ...(requestBox ? [requestBox] : []), ytNote, notesBox);
  }
  // A key that ends an input method's word (pinyin, kana) is still typing, never a command.
  const composing = (e) => e.isComposing || e.keyCode === 229;
  input.addEventListener("keydown", (e) => {
    if (composing(e)) return;
    if (e.key === "Enter") {
      e.preventDefault();
      const q = normal(state.q);
      if (server && linked(q)) {  // a link: on to its panel, nothing searched
        if (!state.all) enterAll();
        if (linkPanel) linkPanel.focus();
        return;
      }
      if (!server || !state.all) {
        enterAll();
        if (searcher && state.all) searcher.enter(q, false);  // LaCuerda's search too, with the sites' answer
      } else if (answer && answer.q === q) {  // the query's answer is in: its first result
        const line = searcher && searcher.enter(q, true);  // and LaCuerda's search now, when its gate sends one
        if (line) lcBox.replaceChildren(line);
        ytEnter(q);  // and YouTube's, when the answer says it may go
        toFirstResult();
      } else {  // on its way: its first result once it is drawn, the search sent now, LaCuerda's with its answer
        focusFirst = true;
        if (searcher) searcher.enter(q, false);
        askSources(true);
      }
    } else if (e.key === "ArrowDown" && state.all && server) {  // on to the first result's button
      const first = found.querySelector(".line-action button, .line-action a");
      if (first) {
        e.preventDefault();
        first.focus();
      }
    }
  });
  // The page takes no key from the browser (or from Vimium), the owner's choice of 2026-11-22: the search box keeps its
  // own. Escape there leaves the sites' results, what you typed kept (a search field clears itself on Escape); else
  // clears it; else, empty, leaves the search, as the ← does.
  input.addEventListener("keydown", (e) => {
    if (composing(e) || e.key !== "Escape") return;
    if (state.all) {
      e.preventDefault();
      leaveAll(false);
    } else if (input.value) {
      setQuery("");
    } else if (inSearch()) {
      e.preventDefault();
      backFromSearch();
    }
  });
  // --- caracole serve: what the page does with a request's answers ----------------------------
  const tray = byId("tray");
  const trayList = byId("tray-list");
  const traySum = byId("tray-sum");
  const trayToggle = byId("tray-toggle");
  const trayItems = new Map();  // job id -> its line in the list of requests
  const quiet = new Set();  // the lookups the Songbooks tab asked for: its set list says how they go
  let trayClosed = false;
  // The list of requests, once there are two or more: one line each, not read out (the songs' lines are), with no
  // steps (the songs' lines have them); a song's name opens its sheet once it is Ready. A songbook's change, or a
  // removal, is left out: its songbook or line, where it was asked for, says how it goes; so are a Redraw and a newer
  // file's download, whose rows over the search box say it (after.js), even found running as the page loads.
  // While the tray shows, the lines of "Just requested" it lists are out of sight (library.css) but keep speaking:
  // their controls leave the tab order meanwhile (each one's tabindex kept in data-tray-tab, put back as the tray
  // goes), so the keyboard never lands on what no one sees. A line drawn again is seen to by the observer.
  const TABBABLE = "a[href], button, input, select, textarea, summary, [tabindex]:not([tabindex='-1'])";
  // ``line``'s controls back in the tab order: the tray gone, or the line gone from "Just requested" (underArtist).
  const trayBack = (line) => {
    for (const c of line.querySelectorAll("[data-tray-tab]")) {
      if (c.dataset.trayTab === "") c.removeAttribute("tabindex");
      else c.setAttribute("tabindex", c.dataset.trayTab);
      delete c.dataset.trayTab;
    }
  };
  const trayTabs = () => {
    const box = byId("requested-list");
    if (!box) return;
    const away = document.body.classList.contains("with-tray");
    for (const line of box.children) {
      if (!away || line.classList.contains("untaken")) {
        trayBack(line);
        continue;
      }
      for (const c of line.querySelectorAll(TABBABLE)) {
        if (c.dataset.trayTab === undefined) {
          c.dataset.trayTab = c.getAttribute("tabindex") === null ? "" : c.getAttribute("tabindex");
          c.setAttribute("tabindex", "-1");
        }
      }
    }
  };
  if (byId("requested-list")) {
    new MutationObserver(trayTabs).observe(byId("requested-list"), { childList: true, subtree: true,
      attributes: true, attributeFilter: ["class"] });
  }
  const trayShow = (view) => {
    if (!tray || view.kind === "songbook" || view.kind === "remove" || view.kind === "redraw"
        || (view.kind === "catalogues" && server.catalogues) || quiet.has(Number(view.id))) return;
    const id = Number(view.id);
    let item = trayItems.get(id);
    if (!item) {
      item = el("li");
      item.appendChild(el("span", "tray-song", view.display || ""));
      item.appendChild(el("p", "progress"));
      trayItems.set(id, item);
      trayList.prepend(item);
    }
    // Ready: the song's name opens its sheet (the view's ``sheet``), as its line's title does.
    const name = item.querySelector(".tray-song");
    if (typeof view.sheet === "string" && view.sheet && name.tagName !== "A") {
      const opens = link({ label: view.display || "", href: view.sheet }, "tray-song", false);
      opens.title = "Open sheet";
      name.replaceWith(opens);
    }
    // One Details link, the list's own: a line here says how its request goes, and its song's links the rest.
    const line = view.line && typeof view.line === "object" ? view.line : {};
    showLine(item.querySelector(".progress"), { line: Object.assign({}, line, { details: null }) });
    const shown = Array.from(trayItems.keys()).map((n) => views.get(n)).filter(Boolean);
    const going = shown.filter(isActive).length;
    traySum.textContent = going ? going + " of " + plural(shown.length, "request") + " to go"
      : plural(shown.length, "request") + " · done";
    tray.hidden = trayClosed || shown.length < 2;
    document.body.classList.toggle("with-tray", !tray.hidden);
    trayTabs();
  };
  // The lines drawn again from what the library has now: a request is over. Each keeps its request line. A
  // removal done leaves its song's line saying so. Each brings the songbooks as they are now (a songbook's change,
  // a lookup that made the songbooks its song is in again, a removal), which the Songbooks tab (songbooks.js) and
  // Select's panel (select.js) draw again ("caracole:songbooks").
  const redraw = (view) => {
    if (view.songbooks && typeof view.songbooks === "object") {
      document.dispatchEvent(new CustomEvent("caracole:songbooks", { detail: { songbooks: view.songbooks, view } }));
    }
    if (view.kind === "remove" && songOf(view) !== null) {
      removing.delete(songOf(view));
      if (view.state === "done") {
        removed(songOf(view));
        return;
      }
    }
    if (view.kind === "songbook") return;
    const data = view.card && typeof view.card === "object" ? view.card : null;
    if (!data) return;
    const answered = reviewAnswered(data);
    songAgain(data);
    const spot = spots.get(Number(view.id));  // a result's row, or a line under the bar: the song's line, now
    if (spot) {
      const key = hitKey(spot), made = refill(spot, lineFor(data));
      if (key) made.dataset.hit = key;  // the answer's row it was, whose place it takes in a newer answer (showSites)
      spots.set(Number(view.id), made);
    }
    const now = spots.get(Number(view.id));
    if (now && now.closest("#requested-list") && view.state === "done" && view.line && view.line.tone === "ready") {
      madeNow(Number(view.id), data, now);  // its sheet is made: the tick, the wash, then its artist's songs
    }
    summarize();
    tallyChips();  // the list stays as it is, a line the filter now hides there until the next search, but one:
    if (answered) leavesReview(Number(data.id));
  };
  // A song the Status "Needs review" shows whose review is answered now (a pick, None of these, Drop the review):
  // its line leaves the list at once, the owner's decision of 2026-12-10 ("when needs review something is chosen,
  // that the needs review mark disappears immediately"), so that the list and its counts agree. Under any other
  // Status its line stays where it is, its Needs review gone.
  const reviewAnswered = (data) => {
    const i = byIndex.get(Number(data.id));
    return i !== undefined && state.show === "review" && SHOWS.review(songs[i]) && !SHOWS.review(data);
  };
  // Its line leaves as a removed song's does (leaveNow: the list drawn again, the lines above it where they were, the
  // focus on it to the next line, else the one before, else the list's empty words), its card closed first (from
  // 1200 px the pane let go), once no pointer is down (whenFree). The sites' results in the list's place: it is
  // drawn again without it as they go.
  const leavesReview = (id) => whenFree(() => {
    const i = byIndex.get(id);
    const node = i === undefined ? null : lines.get(i);
    if (!node || !node.isConnected || !list.contains(node) || state.show !== "review" || SHOWS.review(songs[i])
        || document.body.classList.contains("searching-all")) return;
    const focused = partsOf(node).some((part) => part.contains(document.activeElement));
    closeForGood(node);
    leaveNow(node, focused, () => {
      const empty = list.querySelector(".empty");
      if (empty) focusOn(empty);
      else focusList();
    });
  });
  // A song's card data as it is now (a job's view's, or the lyrics panel's after a search): kept, its line drawn
  // again where it is (refill: an open card made again, the focus on its same control).
  const songAgain = (data) => {
    lostTo(Number(data.id), data.identity);
    const i = byIndex.get(Number(data.id));
    if (i !== undefined) {
      songs[i] = data;
      forgetLikeness();
      songKeys[i] = keyId(data.key);
      hay[i] = String(data.search || "");
      if (lines.has(i)) lines.set(i, refill(lines.get(i), lineFor(data)));  // else drawn when shown
    } else {
      arrived.set(Number(data.id), data);  // counted, and shown under the form until the next load
    }
  };
  // A request by name whose sheet is made (the owner's pick 3B of 2026-12-18), its line under "Just requested" drawn
  // as the song's (redraw): a tick after its title and an orange wash with the accent's edge (``made``, steps.css's);
  // then, MADE_AFTER ms on and once no pointer is down, the line joins its artist's songs, by title: their band in
  // the list, or their group in the sites' results while those show, a folded artist's band unfolded for it; where
  // its artist has none, a band is made for it there (``makeBand``), so the song is always under its artist, never
  // left under "Just requested" (the owner's word of 2026-12-18). A song the page has in its list already has its own line
  // there: that one takes the wash, and this one goes. The wash lasts until the next search (``madeAt``: the query,
  // the sites' results, the Status). The list and the results are drawn from the songs the page was loaded with, so
  // this line is put back under its artist each time either is drawn (``rejoin``, after render and drawGroups), and
  // the results that found nothing count it as yours (``madeInResults``): "In your songs · 1", and "Nothing found
  // in the site catalogues", the song being yours now. Results of the sites count it and show it only where it was
  // asked for (``asked``: the moment its request was sent) or where the query finds it (``inResults``): a song made
  // while the next one is searched for is none of that search's.
  const MADE_AFTER = paced("made", 1400);
  const made = new Map();  // job id -> { song, at, asked, own, joined }
  const askedIn = new Map();  // job id -> the moment (madeAt) a request by name was sent in (sendRequest)
  const madeAt = () => [normal(state.q), state.all, state.show].map(String).join("|");
  const tinted = (node, on) => {
    node.classList.toggle("made", on);
    if (!on) node.classList.remove("joined");
  };
  const madeBandOf = (data) => {
    const keys = [String(data.sortArtist || ""), artistKeyOf(data)].filter(Boolean);
    return Array.from((state.all ? groupsBox : list).querySelectorAll("section.artist")).find((band) =>
      !band.classList.contains("meant") && keys.indexOf(String(band.dataset.artist || "")) >= 0) || null;
  };
  const intoBand = (band, node, data) => {
    const title = String(data.sortTitle || "");
    const titleOf = (line) => {
      const i = byIndex.get(Number(line.dataset.id));
      const s = i !== undefined ? songs[i] : arrived.get(Number(line.dataset.id));
      return s ? String(s.sortTitle || "") : null;
    };
    const there = Array.from(band.querySelectorAll(":scope > .lines > article.line, :scope > .lines > .run > article.line"))
      .filter((line) => line !== node && line.dataset.id);  // yours: a site's song has no id
    const next = there.find((line) => titleOf(line) !== null && compare(titleOf(line), title) > 0);
    if (next) next.before(node);
    else if (there.length) there[there.length - 1].after(node);
    else band.querySelector(":scope > .lines").prepend(node);
    band.classList.remove("folded");  // two songs now: their band
  };
  const requestedShown = () => {
    const box = byId("requested");
    if (box) box.hidden = !box.querySelector("article");
  };
  // A band for an artist who has none here, their first song its one line (artistGroup folds it into the line, as
  // the list does a one-song artist): among the list's artists in their order, or, in the sites' results, after
  // your songs that match and before what found nothing. False where the list has no place for one (its empty words
  // show: a query none of yours match).
  const makeBand = (node, data) => {
    const name = String(shownName(data, data.artist) || data.artist || "");
    if (state.all) {
      const band = artistGroup({ key: artistKeyOf(data), name }, [node], { mine: 1 });
      const miss = groupsBox.querySelector(":scope > section.nothing");
      if (miss) miss.before(band);
      else groupsBox.prepend(band);  // yours come first
      groupsBox.hidden = false;
      return true;
    }
    const flat = list.querySelector(":scope > section.flat > .lines");
    if (flat) {  // sorted by title or newest: no bands, its line among them
      flat.prepend(node);
      return true;
    }
    let groups = list.querySelector(":scope > .groups");
    if (!groups) {
      if (list.childNodes.length) return false;
      groups = list.appendChild(el("div", "groups"));
    }
    const key = String(data.sortArtist || "");
    const band = artistGroup({ key, name }, [node], { mine: 1 });
    const after = Array.from(groups.querySelectorAll("section.artist")).find((other) =>
      compare(String(other.dataset.artist || ""), key) > 0);
    if (after) after.before(band);
    else groups.appendChild(band);
    return true;
  };
  // ``node`` under its artist here: among their songs, or in a band made for it. False where neither can be.
  const underArtist = (node, data) => {
    trayBack(node);  // out of "Just requested", where the tray took its controls out of the tab order
    const band = madeBandOf(data);
    if (!band) return makeBand(node, data);
    if (!band.contains(node)) intoBand(band, node, data);
    return true;
  };
  // Whether the query typed finds the song among yours: each of its words in what the song is searched by.
  const queryFinds = (data) => {
    const words = (text) => fold(normal(text)).replace(/[^\p{L}\p{N}]+/gu, " ").trim();
    const hay = " " + words(String(data.search || "")) + " ";
    return words(state.q).split(" ").filter(Boolean).every((word) => hay.indexOf(word) >= 0);
  };
  // The lines made here that the sites' results show under their artists, which the results count as yours: the
  // words of what found nothing, and "In your songs · N" (drawGroups).
  const inResults = (entry, data) => !state.all || entry.asked === madeAt() || queryFinds(data);
  const madeInResults = () => (state.all ? Array.from(made.values()).filter((entry) => !entry.own && entry.joined
    && entry.at === madeAt() && arrived.has(entry.song) && arrived.get(entry.song).status !== "removed"
    && inResults(entry, arrived.get(entry.song))).length : 0);
  const madeNow = (job, data, node) => {
    const song = Number(data.id);
    const at = madeAt();
    made.set(job, { song, at, asked: askedIn.has(job) ? askedIn.get(job) : at, own: byIndex.has(song), joined: false });
    askedIn.delete(job);
    tinted(node, true);
    setTimeout(() => whenFree(() => joinArtist(job)), MADE_AFTER);
  };
  const joinArtist = (job) => {
    const entry = made.get(job);
    const node = spots.get(job);
    if (!entry || entry.joined || !node || !node.isConnected) return;
    const at = node.contains(document.activeElement) ? document.activeElement : null;
    let landed = node;
    if (entry.own) {
      const i = byIndex.get(entry.song);
      const own = i === undefined ? null : lines.get(i);
      if (!own || !own.isConnected || state.all) return;  // its own line isn't shown: this one stays, washed
      spots.delete(job);
      node.remove();
      tinted(own, node.classList.contains("made"));
      landed = own;
      entry.joined = true;
    } else {
      if (!arrived.has(entry.song)) return;
      entry.joined = true;
      // The sites' results are drawn again with it: their words and their count of yours are of a library that has
      // the song now (drawGroups, which ends in rejoin); the list takes it as it is.
      if (state.all && server && answer && answer.model) drawGroups();
      else rejoin();
      landed = spots.get(job) || node;
    }
    if (landed.classList.contains("made")) landed.classList.add("joined");
    requestedShown();
    if (landed.isConnected) landed.scrollIntoView({ block: "nearest", behavior: smooth() });
    if (at && at.isConnected) at.focus({ preventScroll: true });
    else if (at && landed.isConnected) focusLine(landed);
    placePlaysSoon();
  };
  // The list, or the sites' groups, drawn again: each line made is where it belongs now. One that has joined its
  // artist is under them wherever the page shows it: in the search it was made in and in the whole list, always (a
  // band made where they have none); under another query of your songs, where the query finds it; in other results
  // of the sites, nowhere, as a song of yours they don't find. Never under "Just requested" again, but where the
  // list has no place for a band.
  const rejoin = () => {
    // A line the results kept while its song got another under "Just requested" (settleSpots, as the search is
    // left): gone, the other is the song's.
    const spotted = new Set(Array.from(made.keys()).map((job) => spots.get(job)));
    for (const line of groupsBox.querySelectorAll("article.line.made")) if (!spotted.has(line)) line.remove();
    for (const [job, entry] of Array.from(made)) {
      const same = entry.at === madeAt();
      if (entry.own) {
        if (same) continue;
        const i = byIndex.get(entry.song);
        if (i !== undefined && lines.has(i)) tinted(lines.get(i), false);
        if (spots.has(job)) tinted(spots.get(job), false);
        made.delete(job);
        continue;
      }
      const node = spots.get(job);
      const data = arrived.get(entry.song);
      if (!node || !data || data.status === "removed") {
        made.delete(job);
        continue;
      }
      if (!same) tinted(node, false);
      if (!entry.joined) continue;  // under "Just requested" still: its moment there (joinArtist)
      const here = same && inResults(entry, data);  // under its artist in these results, washed
      const plain = !state.all && !normal(state.q) && !filtered();  // the whole list
      const shown = here || plain || (!state.all && !filtered() && queryFinds(data));
      if (!shown) node.remove();
      else if (!underArtist(node, data) && byId("requested-list")) byId("requested-list").prepend(node);
      requestedShown();
    }
  };
  const songOf = (view) => (view.songId === null || view.songId === undefined ? null : Number(view.songId));
  // Whether a job that is over brings what the page draws again: its song's line (none for a song the library
  // hasn't got), or the songbooks, for a songbook's change; a removal's song is gone, or as it was.
  const drawable = (view) => (view.kind === "songbook" ? Boolean(view.songbooks)
    : view.kind === "remove" || Boolean(view.card) || songOf(view) === null);
  const apply = (view) => {
    const id = Number(view.id);
    views.set(id, view);
    const song = songOf(view);
    if (song !== null) lostTo(song, view.identity);  // before anything shows the view on the line of another song
    if (song !== null) {
      if (!songJob.has(song) || songJob.get(song) <= id) songJob.set(song, id);
      if (!isActive(view)) busy.delete(song);
    }
    if (!isActive(view) && !settled.has(id) && drawable(view)) {
      settled.add(id);
      redraw(view);
      offerAfter(view);
      if (lyricsJobs.delete(id)) readTranscriptions();  // a pick or a clear over: the offers as they are now
    }
    paint(view);
    // A removal done, its line saying so: the id names that song no more.
    if (view.kind === "remove" && view.state === "done" && song !== null && byIndex.has(song)
        && songs[byIndex.get(song)].status === "removed") forget(song);
  };
  // The job's line on the song's line, and wherever else it shows (a result's row, #requested), and in the list
  // of requests.
  const paint = (view) => {
    const id = Number(view.id);
    const song = songOf(view);
    const i = song !== null && songJob.get(song) === id ? byIndex.get(song) : undefined;
    for (const item of [i === undefined ? null : lines.get(i), spots.get(id)]) {
      if (!item || (song !== null && removals.has(song))) continue;  // its line counts down to its removal
      const p = showRequest(item, view);
      if (view.kind === "remove") continue;  // its buttons wait where they are: the song is gone once it is done
      const button = inItem(item, "form.fetch");
      if (button && isActive(view)) {
        if (button.contains(document.activeElement)) focusOn(p);  // the line takes the button's place
        button.remove();
        placedAt.delete(item);  // its row has the action's room now
        placePlaysSoon();
      }
      for (const which of [".actions.again", ".vrow.lc-extra form.again"]) {  // Look everything up again; the drawer's LaCuerda row's
        const again = inItem(item, which);
        if (again && isActive(view)) {  // asked for already: the line is drawn again once it is over
          if (again.contains(document.activeElement)) focusOn(p);
          again.remove();
        }
      }
      const making = inItem(item, "div.make-sheet");
      if (making && isActive(view)) {  // so too Make a sheet, its dialog closed if open
        if (makingSheet && making.contains(makingSheet.dialog)) makingSheet.close(false);
        if (making.contains(document.activeElement)) focusOn(p);
        making.remove();
      }
      for (const offer of ["form.transcribe", "form.transcribe-anyway", "form.not-sung"]) {
        const transcribe = inItem(item, offer);
        if (transcribe && isActive(view)) {  // and its lyrics transcribed, or said not sung
          if (transcribe.contains(document.activeElement)) focusOn(p);
          transcribe.remove();
        }
      }
      const picker = inItem(item, "form.pick-form");
      if (picker && isActive(view)) {  // POST /review would refuse a pick now: the line is drawn again after
        const box = picker.closest("details.picker");
        if (box.contains(document.activeElement)) focusOn(p);
        box.remove();
        const pick = inItem(item, ".line-pick");  // the line's button that opened it
        if (pick) {
          if (pick.contains(document.activeElement)) focusOn(p);
          pick.remove();
          placedAt.delete(item);  // its row has the action's room now
          placePlaysSoon();
        }
      }
    }
    trayShow(view);
    // The Songbooks tab shows a songbook's change on its songbook, and a lookup on its song's set list lines.
    document.dispatchEvent(new CustomEvent("caracole:job", { detail: view }));
  };
  // The Requests tab's count: the requests that wait or run, none when none do.
  const requestsCount = (n) => {
    const badge = document.querySelector("#tab-requests .n");
    if (badge) badge.textContent = n ? String(n) : "";
  };

  // A song caracole removed: its line says so where it was, with nothing left to open, fetch or pick (its files are
  // gone, and so is its data-id, which the Select mode finds songs by), then leaves the list (leaveSoon).
  const goneItem = (s) => {
    const artist = listOf(s.artists).length > 1 ? listOf(s.artists).join(", ") : String(s.artist);
    const line = resultRow({ title: s.title, artist, status: "removed" });
    line.classList.add("gone");
    return line;
  };
  const removed = (id) => {
    const i = byIndex.get(id);
    if (i === undefined) {
      if (arrived.has(id)) removedArrival(id);
      return;
    }
    songs[i] = Object.assign({}, songs[i], { status: "removed" });
    forgetLikeness();
    // Drawn again where it is, as tall as it was, its line where it was: nothing on the screen moves as its job
    // ends; then it leaves the list (leaveSoon).
    const gone = (old) => {
      const fresh = goneItem(songs[i]);
      if (!old) return fresh;
      // Its card closed as the removal was sent: the line alone, as tall as it is (one opened again meanwhile goes).
      const open = old !== selected && old.matches('.line:not(.hit):has(> .line-more[aria-expanded="true"])');
      const tall = old.isConnected && !open ? old.getBoundingClientRect().height : 0;
      const line = old.querySelector(".progress");
      const top = line && old.isConnected ? line.getBoundingClientRect().top : null;
      const kept = refill(old, fresh);
      if (tall) kept.style.minHeight = tall + "px";
      if (line) line.style.minHeight = "";  // the last thing on the line, which keeps the height: as tall as it says
      if (top !== null && line.isConnected) {  // measured before a frame is drawn: it never moves
        const drop = top - line.getBoundingClientRect().top;
        if (drop > 0) line.style.marginTop = drop + "px";
      }
      return kept;
    };
    lines.set(i, gone(lines.get(i)));
    leaveSoon(lines.get(i));
    summarize();
    tallyChips();
    tell();
  };
  // A removed song's line says Removed where it was for GONE_AFTER ms, its card closed when the removal was sent
  // (sendRemoval), then leaves the list (the owner's ask of 2026-11-26: "the tile should dissapear"), once no pointer
  // is down (whenFree). The list is drawn again as render draws it (its bands, folds, runs, counts),
  // the lines above it where they were on the screen (``steady``); the focus on it goes to the next line of its list,
  // else the one before, else the search box. A line under "Just requested" (a spot) just goes.
  const GONE_AFTER = paced("gone", 2000);
  // The lines of the list ``node`` is in that stay: #list's, the results' (#found) or #requested's.
  const linesBeside = (node) => {
    const box = node.closest("#list, #found, #requested");
    return box ? Array.from(box.querySelectorAll("article.line")).filter((l) => l === node || !l.classList.contains("gone"))
      : [node];
  };
  const focusLine = (line) => {
    const more = line.querySelector(".line-more");
    if (more) more.focus({ preventScroll: true });
    else focusOn(line);
  };
  // ``fn`` (which takes ``node`` out of the page), with what is on the screen kept where it was: anchored to the line
  // before ``node`` when ``node`` is on the screen or under it, so the lines under it move up into its place, else (it
  // is over the screen's top) to the first line on the screen, so nothing moves under the reader.
  const steady = (node, fn) => {
    const listed = linesBeside(node);
    const at = listed.indexOf(node);
    const bar = document.querySelector(".searchbar");
    const top = bar ? Math.max(0, bar.getBoundingClientRect().bottom) : 0;
    const nodeTop = node.getBoundingClientRect().top;
    const anchor = nodeTop >= top ? listed[at - 1]
      : listed.find((l, n) => n !== at && l.getBoundingClientRect().top >= top);
    const was = anchor ? anchor.getBoundingClientRect().top : null;
    fn();
    const keep = () => {
      if (!anchor || !anchor.isConnected || was === null) return;
      const moved = anchor.getBoundingClientRect().top - was;
      if (Math.abs(moved) >= 0.5) window.scrollBy(0, moved);
    };
    keep();
    requestAnimationFrame(() => { keep(); requestAnimationFrame(keep); });  // once the runs on the screen are laid out
  };
  const leaveSoon = (node) => {
    setTimeout(() => whenFree(() => {
      if (!node.isConnected || !node.classList.contains("gone")) return;
      leaveNow(node, node.contains(document.activeElement), () => input.focus({ preventScroll: true }));
    }), GONE_AFTER);
  };
  // ``node`` out of its list now, the list drawn again (a spot of "Just requested" just goes); ``focused``: the focus
  // was on it, and goes to the next line, else the one before, else where ``alone`` puts it.
  const leaveNow = (node, focused, alone) => {
    const listed = linesBeside(node);
    const at = listed.indexOf(node);
    const next = listed[at + 1] || listed[at - 1] || null;
    const had = focused ? null : document.activeElement;
    const spot = Boolean(node.closest("#requested"));
    steady(node, () => {
      if (spot) {
        const box = node.closest("#requested");
        node.remove();
        if (box && !box.querySelector("article")) box.hidden = true;
      } else {
        node.remove();
        render();  // the list as a fresh page would draw it: the removed song isn't
      }
    });
    if (focused) {
      if (next && next.isConnected) focusLine(next);
      else alone();
    } else if (had && had !== document.activeElement && had.isConnected) {
      had.focus({ preventScroll: true });  // render took it from where it was
    }
    placePlaysSoon();
    keepSelected();
  };
  // A song new to the page since it loaded (``arrived``: its line under the bar, or a result's row), removed: drawn
  // as gone where it shows, as a song the page was loaded with is, and counted no more.
  const removedArrival = (id) => {
    const s = Object.assign({}, arrived.get(id), { status: "removed" });
    arrived.set(id, s);
    const drawn = new Map();  // a line shown for two jobs (its lookup's and its removal's) is drawn again once
    for (const [job, node] of Array.from(spots)) {
      const view = views.get(job);
      if (!view || songOf(view) !== id) continue;
      if (!drawn.has(node)) {
        drawn.set(node, refill(node, goneItem(s)));
        leaveSoon(drawn.get(node));
      }
      spots.set(job, drawn.get(node));
    }
    summarize();
    tallyChips();
    tell();
  };
  // A song of the page's gone from the library: its id names it no more, nor does what the page knew of it by that id
  // (fetched or removed when the page loaded). songs.id has no AUTOINCREMENT, so the next song added may get the id
  // again, and comes as a song new to the page (``arrived``), never in the gone one's line; select.js and
  // songbooks.js, which know the page's songs by id too, let it go ("caracole:gone").
  const forget = (id) => {
    if (!byIndex.has(id)) return;
    byIndex.delete(id);
    busy.delete(id);
    removing.delete(id);
    document.dispatchEvent(new CustomEvent("caracole:gone", { detail: { id } }));
  };
  // A view or a card that names by ``identity`` another song than the one the page knows by its id ``id``: that song
  // left the library where the page never saw it (removed in another tab, on another device or by caracole remove;
  // merged into another), and the newest song since got its id. Its line says Removed, as one removed here does.
  const REMOVED = { line: { tone: "removed", text: "Removed" } };
  const lostTo = (id, identity) => {
    const i = byIndex.get(id);
    if (i === undefined || !identity || String(songs[i].identity || "") === String(identity)) return;
    stopRemoval(id, REMOVED, false);  // counting down to its removal: nothing left to remove
    removed(id);
    showRequest(lines.get(i), REMOVED);
    forget(id);
  };

  let timer = 0;
  let misses = 0;
  let stopped = false;
  const pending = () => Array.from(watched).filter((id) => !settled.has(id));
  const schedule = (delay) => {
    if (timer || stopped || !pending().length) return;
    timer = setTimeout(poll, delay !== undefined ? delay : document.hidden ? BACKGROUND_POLL : POLL);
  };
  // The server can't answer this page any more (it restarted since the page was loaded): say so on each line.
  const stop = (text) => {
    stopped = true;
    for (const id of pending()) {
      apply(Object.assign({}, views.get(id), { line: { tone: "failed", text }, count: null }));
    }
  };
  // The page shown again (the page-transitions spec's D4; ``shownAgain``, below): its token, ``server.page``, a mark of
  // what the page's data was read from and of the queue's changes as it was served (web/library_kept.py page_token;
  // none in the file, nor from a server older than it), and its one reload, a flag of the page's: a page loaded again
  // asks nothing (a ``reload``), so a server whose token moved at every answer reloads it once, never in a loop. The
  // reload two frames on: the browser puts the reader's place back on the first frame after a page drawn again is
  // shown (Chromium: after its pageshow), the app on a restored one a frame on, and a reload keeps the place the page is
  // at as it starts.
  // ``left``: the page's departures (each pagehide), so that an answer or a reload begun before the page was left
  // again is let go: the next showing asks for itself. ``ownLeft``: whether a request the page sent itself (``sentHere``,
  // ``track``) was still on its way as it was last left. ``catching``: the showing's own ask on its way (``poll(again)``;
  // from the start for a page drawn again by a Back or Forward, which asks once it is shown), so that requests.js hands
  // a 403 of that showing alone to the reload.
  const TOKEN = server && typeof server.page === "string" ? server.page : "";
  const sentHere = new Set();  // the jobs this page asked for itself (track): not those of elsewhere busy as it
  // loaded, though after.js tracks one (``found``)
  let reloading = false;
  let left = 0;
  let ownLeft = false;
  let catching = (() => {
    try {
      return Boolean(TOKEN) && String(performance.getEntriesByType("navigation")[0].type) === "back_forward";
    } catch (err) {
      return false;
    }
  })();
  // Unsent text (the page-transitions spec's D4, a page shown again): a text field of the page that the reader typed
  // in and that still holds text, until its form is sent: the add box, a songbook's name, the Sync and lyrics forms, a
  // YouTube link pasted in a song's card. A query box (type search: the library's own box, whose words are in the
  // address, which a reload keeps, and the Songbooks tab's Add a song, which keeps its query) never counts, nor does
  // the focus alone (a showing comes when nobody is mid-word). A page holding any isn't loaded again by itself; it
  // catches up at a later showing.
  const TEXT_KINDS = new Set(["text", "url", "email", "tel", "number", "password"]);
  const textField = (node) => node instanceof HTMLTextAreaElement ||
    (node instanceof HTMLInputElement && TEXT_KINDS.has(node.type));
  const typedIn = new Set();
  document.addEventListener("input", (e) => {
    if (e.isTrusted && textField(e.target)) typedIn.add(e.target);
  }, true);
  const sentFields = new WeakMap();  // a form -> the typed fields its last submit let go of (refusedUnsent)
  document.addEventListener("submit", (e) => {
    const sent = [...typedIn].filter((field) => field.form === e.target);
    for (const field of sent) typedIn.delete(field);
    sentFields.set(e.target, sent);
  }, true);
  // A form the server refused, its text left in its fields: what was typed there is unsent again.
  const refusedUnsent = (form) => {
    for (const field of sentFields.get(form) || []) typedIn.add(field);
  };
  const unsent = () => {
    for (const field of typedIn) {
      if (!field.isConnected) typedIn.delete(field);
      else if (field.value) return true;
    }
    return false;
  };
  // Whether the page is loaded again (once: a reload already under way is that one), never over unsent text, nor
  // over the "Not removed" of a removal its last going undid (``undidLeaving``): it catches up at a later showing. A
  // message showing at the foot as it goes (the app's, said as the page was drawn) is said again on the page loaded
  // (message.js ``carry``).
  let undidLeaving = false;
  const reloadOnce = () => {
    if (reloading) return true;
    if (unsent() || undidLeaving) return false;
    reloading = true;
    const at = left;
    requestAnimationFrame(() => requestAnimationFrame(() => {
      if (left !== at) return;  // left again before it went: the next showing asks for itself
      if (window.caracoleMessage && window.caracoleMessage.carry) window.caracoleMessage.carry();
      location.reload();
    }));
    return true;
  };
  addEventListener("pagehide", () => {
    undidLeaving = undoneLeaving();
    left += 1;
    reloading = false;  // a reload not yet begun is let go with the showing that asked it
    catching = false;
    ownLeft = pending().some((id) => sentHere.has(id));
  });
  // The reader's place drawn on the first frame of a restore. A WebView shows a page its back/forward cache restored
  // at its top: scrollY still the reader's place in pageshow, then 0 from the next frame, the app's own put-back
  // (Places) a few frames later still; and a run of the list (library.css .cv, content-visibility: auto) a frame at
  // the top left off the screen would paint blank for a frame or two once back.
  // - Held: a page left for that cache (pagehide persisted) holds the runs within KEPT_SCREENS screens of the window
  //   laid out (class kept: content-visibility: visible), never the whole list, nor any when the list has no box (a
  //   tab other than the list shown), and remembers where it was (``keptY``). It lets them go two frames after the
  //   first scroll that lands within a screen of that place once it is shown again, or KEPT_MS after its pageshow
  //   (a page that was never moved); a page left for good, or shown afresh, holds none.
  // - Put back: shown again (pageshow persisted) at a place below the top, the first scroll event or frame within
  //   PUT_BACK_MS that finds the page at 0, with no touch, wheel, key or pointer of the reader's since, scrolls it back
  //   to that place, once, before that frame is painted. The app re-places a restored page only if it finds it at the
  //   top, and a page already at its place is left alone, so the two never fight; a later reset is left alone.
  const KEPT_SCREENS = 1, KEPT_MS = 1000, PUT_BACK_MS = 300;
  const INPUTS = ["touchstart", "wheel", "keydown", "pointerdown"];
  let keptFor = 0;  // the departure (``left``) the runs are held for
  let keptY = 0;
  addEventListener("pagehide", (e) => {
    if (!e.persisted || !list) return;
    keptFor = left;
    keptY = scrollY;
    if (!list.getClientRects().length) return;  // no box (another tab shown): nothing near the screen to hold
    const room = innerHeight * KEPT_SCREENS;
    // Every box read before any class is set: a class set between two reads would lay the list out again at each.
    const near = Array.from(list.querySelectorAll(".cv")).filter((cv) => {
      const box = cv.getBoundingClientRect();
      return box.bottom >= -room && box.top <= innerHeight + room;
    });
    for (const cv of near) cv.classList.add("kept");
  });
  addEventListener("pageshow", (e) => {
    if (!e.persisted || !list) return;
    const at = left, since = performance.now(), place = scrollY;
    let waiting = place > 0, letting = false;
    const done = () => {
      waiting = false;
      for (const kind of INPUTS) removeEventListener(kind, done, true);
    };
    const putBack = () => {
      if (!waiting) return;
      if (left !== at || performance.now() - since > PUT_BACK_MS) done();
      else if (scrollY === 0) {
        done();
        scrollTo(scrollX, place);
      }
    };
    const letGo = () => {
      if (letting) return;
      letting = true;
      removeEventListener("scroll", scrolled);
      clearTimeout(cap);
      requestAnimationFrame(() => requestAnimationFrame(() => {
        if (keptFor !== at || left !== at) return;  // left again meanwhile: held for that departure
        for (const cv of list.querySelectorAll(".cv.kept")) cv.classList.remove("kept");
      }));
    };
    const scrolled = () => {
      putBack();
      if (left === at && Math.abs(scrollY - keptY) <= innerHeight) letGo();
    };
    const cap = setTimeout(letGo, KEPT_MS);
    addEventListener("scroll", scrolled, { passive: true });
    if (waiting) for (const kind of INPUTS) addEventListener(kind, done, { capture: true, passive: true });
    const frame = () => {
      putBack();
      if (waiting) requestAnimationFrame(frame);
    };
    if (waiting) requestAnimationFrame(frame);
  });
  // ``again``: the poll of a page shown again, asked at once with the token of now (``page=1``, which takes the
  // library's fingerprint afresh: once a showing, never in the poll's turns), ``again.restored`` for a page the
  // browser kept alive. It loads the page again where the server no longer knows its form token (403: the server
  // restarted while it was away) or where the token moved, but for a page restored alive that left while a request it
  // sent itself was still on its way (``ownLeft``): that request moved the token, and this poll catches up with it.
  // Such a page misses a change from elsewhere until a later showing, once its requests are over: the token then
  // differs (its own requests moved it too) and it loads again. A page holding unsent text isn't loaded again: its 403
  // is said as any page's, and a moved token waits for a later showing. An answer that comes once the page was left
  // again is let go. An ask that fails (no answer, a 5xx) is a poll's miss: no reload, nothing said until the third.
  // A page's check (``owed``, below) is asked again in each poll until an answer says the token, the polls going on
  // for it alone with no request to follow.
  let owed = false;
  let shownAgain = () => {};  // served: the ask of a page shown again (below)
  const poll = (again) => {
    timer = 0;
    const at = left;
    if (again) catching = true;
    const asks = Boolean(again) || owed;
    const ask = pending();
    const query = (ask.length ? ["jobs=" + ask.join(",")] : []).concat(asks && TOKEN ? ["page=1"] : []);
    fetch("jobs.json?" + query.join("&"), {
      cache: "no-store",
      headers: { Accept: "application/json", "X-Caracole-Form-Token": String(server.csrf || "") },
    }).then((r) => r.json().catch(() => null).then((body) => ({ ok: r.ok, status: r.status, body })))
      .then((answer) => {
        if (again && left !== at) return;  // left again meanwhile: the next showing asks for itself
        if (again) catching = false;
        if (answer.status === 403 && asks && reloadOnce()) return;
        if (answer.status === 403) {
          stop(failure(answer).line.text);
          return;
        }
        if (!answer.ok || !answer.body) {
          const e = new Error(String(answer.status));
          e.said = answer.body && typeof answer.body.error === "string" ? answer.body.error : "";
          throw e;
        }
        const now = answer.body.page;
        if (asks && typeof now === "string") owed = false;
        if (asks && TOKEN && typeof now === "string" && now !== TOKEN && !(again && again.restored && ownLeft) &&
            reloadOnce()) {
          // An end this answer brings that no line says (``quiet``: the foot does, after.js) is told first, or nothing
          // would say it: the page loaded again finds the job over, and the message goes along (message.js carry).
          for (const view of listOf(answer.body.jobs)) {
            if (view && quiet.has(Number(view.id)) && !isActive(view)) apply(view);
          }
          return;
        }
        misses = 0;
        requestsCount(Number(answer.body.active) || 0);
        const seen = new Set();
        for (const view of listOf(answer.body.jobs)) {
          if (!view || typeof view !== "object" || !watched.has(Number(view.id))) continue;
          seen.add(Number(view.id));
          apply(view);
        }
        for (const id of ask) if (!seen.has(id)) settled.add(id);  // forgotten: the server keeps the last few
        schedule();
      })
      .catch((e) => {
        if (again && left === at) catching = false;
        // The server is restarting, or the network is down: ask again, less and less often. From the third
        // miss in a row the lines say so, until an answer gives them back.
        misses += 1;
        if (misses >= MISSES) {
          const text = e && e.said ? String(e.said) + " Trying again." : UNREACHABLE_NOW;
          for (const id of pending()) {
            paint(Object.assign({}, views.get(id), { line: { tone: "waiting", text }, count: null }));
          }
        }
        const later = Math.min(POLL * 2 ** misses, 30000);
        schedule(later);
        if (owed && !timer && !stopped) timer = setTimeout(poll, later);
      });
  };
  track = (view, found) => {
    watched.add(Number(view.id));
    if (!found) sentHere.add(Number(view.id));
    trayClosed = false;
    apply(view);
    schedule();
  };
  // The Songbooks tab's seam (songbooks.js, which runs after this script): a job it asked for, followed as this
  // page's own are (``quiet``: its set list says how a lookup goes, so the list of requests leaves it out; ``found``:
  // one running as the page loaded, no request of its own), each of its views told back ("caracole:job"), a request's
  // line, written as this page writes them, and the search's fold.
  window.caracoleLibrary = Object.freeze({
    track: (view, options) => {
      if (options && options.quiet) quiet.add(Number(view.id));
      track(view, Boolean(options && options.found));
    },
    showLine,
    stepList,
    focusOn,
    fold,
    syncBehind,
    // The library may have moved under a page nobody left (sync.js as a sync is over; the app as its own is, or as its
    // Settings close over the page): its token asked once, as a page shown again asks it, and the page loaded again
    // where it moved. Never over an open dialog, a card's recording that plays or a removal counting down (the page's
    // going undoes it), nor, for a sync nobody here asked for (``unasked``: the app's Sync on Wi-Fi), over an open
    // card: it catches up at a later showing.
    check: (how) => {
      const sounding = player && !player.paused && !player.error;
      if (document.querySelector("dialog[open]") || sounding || removals.size) return;
      if (how && how.unasked && document.querySelector('.line-more[aria-expanded="true"]')) return;
      shownAgain(false);
    },
    // The Requests tab's Transcribe the lyrics (requests.js): the song a request names when it is offered one now, as
    // its card offers it, and its words; the song asked for there, so neither offers it again; and a request of a song
    // over, for the offer to be read again.
    offeredSong,
    transcribeHint,
    transcribing,
    requestOver,
    // The Journal's first line (requests.js): the foot's two links, fresh nodes, redrawn on "caracole:counts".
    statusLinks: () => statusLinks(),
    // A page shown again whose server no longer knows its form token (requests.js's 403 on a restore): loaded again,
    // once, unless it holds unsent text (``reloadOnce``, whether it is); whether it is being loaded again, so that
    // nothing says the server can't answer meanwhile; and whether the showing's own ask is on its way, so that a 403
    // of that showing alone is handed to the reload.
    reloadOnce,
    reloading: () => reloading,
    catchingUp: () => catching,
    // The rest of the list, past the first screen of a fresh open (render's stand-ins): drawn.js asks for it once the
    // page is painted; a page given ``window.caracoleHoldFill`` waits for it (the tests').
    fill: fillRest,
  });

  if (server) {
    const requested = byId("requested");
    const requestedList = byId("requested-list");
    // A song asked for, before the library has it: its names alone, and how its request goes.
    const placeholder = (artist, title) => {
      const line = resultRow({ title, artist });
      line.classList.add("pending");
      showLine(progressIn(line), { line: { tone: "queued", text: "Sending" } });
      return line;
    };
    // A result's line whose request the server has just answered, put where it would be had the answer come at
    // once: the line left the results while it was on its way (the ←, the ×, Escape, a newer answer
    // drawn). A newer answer with the same song takes this line in place of its own, its request line in it; else
    // the request's card comes under the bar (settleSpots), as for a line that leaves the results after the answer.
    const placed = (row) => {
      if (state.all && !row.isConnected && answer && answer.model && answer.model.items.has(hitKey(row))) {
        answer.model.lines.set(hitKey(row), row);
        drawGroups();
      }
      if (!state.all || !row.isConnected) settleSpots(state.all);
    };
    // A result's request, its request line in the result's own line, from "Sending" on: ``view`` finds the job in
    // the answer.
    const askFrom = (path, fields, names, row, go, view) => {
      if (!row) return;
      const line = progressIn(row);  // in the page before its first words, so they are read out
      showLine(line, { line: { tone: "queued", text: "Sending" } });
      if (row.contains(document.activeElement)) focusOn(line);  // a disabled button would drop it
      if (go) go.disabled = true;
      const body = new URLSearchParams({ csrf: String(server.csrf || "") });
      for (const name of names) {
        if (fields && fields[name] !== undefined && fields[name] !== null && fields[name] !== "") {
          body.set(name, String(fields[name]));
        }
        // A song of yours, by its id: its identity key right after it, as a song's form sends it (``songForm``).
        const mine = name === "song" && body.has("song") ? songs[byIndex.get(Number(body.get("song")))] : undefined;
        if (mine && mine.identity) body.set("identity", String(mine.identity));
      }
      fetch(path, { method: "POST", body, headers: { Accept: "application/json" } })
        .then((r) => r.json().catch(() => null).then((answer) => ({ ok: r.ok, status: r.status, body: answer })))
        .then((reply) => {
          const job = reply.ok && reply.body && view(reply.body);
          if (go) go.disabled = false;
          if (!job || typeof job !== "object") {
            showLine(progressIn(row), failure(reply));
            return;
          }
          if (go && go.closest(".line-action")) go.remove();  // its request line takes the button's place
          spots.set(Number(job.id), row);
          track(job);
          placed(row);
        }, () => {
          if (go) go.disabled = false;
          showLine(progressIn(row), UNREACHABLE);
        });
    };
    // Get it: the song looked up now (POST /lookup, one caracole get), to its sheet; a version picked under its chevron too.
    getIt = (pick, display, row, go) => askFrom("lookup", pick, ["song", "identity", "artist", "title", "ug", "tab",
      "lacuerda", "harptabs", "gametabs", "ireal"], row, go, (answer) => answer.view);
    // Add again, a song caracole removed: asked for as the request form asks, Fetch it now ticked (POST /request): a
    // wanted.txt line brings it back, and its lookup gets its sheet.
    addAgain = (pick, display, row, go) => askFrom("request", Object.assign({ fetch: "1" }, pick),
      ["artist", "title", "fetch"], row, go, (answer) => answer.job);
    // Back in your songs: a request's line in the results that is a song new to the library becomes its line
    // under the bar, which goes on saying how it goes; a song the list has says it on its own line. With
    // ``dropped``, only the lines a newer answer left out, at once; else a row's whose song is here by now too (redraw).
    settleSpots = (dropped) => {
      for (const [id, node] of Array.from(spots)) {
        // A newer answer has no such row.
        const left = !node.isConnected && (node.classList.contains("hit") || (!dropped && hitKey(node) !== ""));
        if (dropped ? !left : !left && !results.contains(node)) continue;
        const view = views.get(id);
        const song = view ? songOf(view) : null;
        if (song !== null && byIndex.has(song)) {
          spots.delete(id);
          continue;
        }
        const [artist, ...title] = String((view && view.display) || "").split(" - ");
        const card = song !== null && arrived.has(song)
          ? (arrived.get(song).status === "removed" ? goneItem : lineFor)(arrived.get(song))
          : title.length ? placeholder(artist, title.join(" - ")) : placeholder("", artist);
        if (view) showRequest(card, view);
        requestedList.prepend(card);
        requested.hidden = false;
        spots.set(id, card);
      }
    };
    for (const view of listOf(server.jobs)) {
      if (!view || typeof view !== "object") continue;
      watched.add(Number(view.id));
      const song = songOf(view);
      if (view.kind === "songbook") {
        // A songbook's change: on its songbook, in the Songbooks tab (songbooks.js reads the page's jobs itself).
      } else if (requestedList && isActive(view) && view.kind === "song" && (song === null || !byIndex.has(song))) {
        // A song new to the library, on its way since before this page loaded: its line under the bar.
        const [artist, ...title] = String(view.display || "").split(" - ");
        const spot = title.length ? placeholder(artist, title.join(" - ")) : placeholder("", artist);
        requestedList.appendChild(spot);  // newest first, as they come
        requested.hidden = false;
        spots.set(Number(view.id), spot);
      }
      apply(view);
    }
    // Seen again: asked in a task of its own, so that a page restored alive, whose pageshow comes in the same task,
    // asks once, as shown again (below).
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden && timer) {
        clearTimeout(timer);
        timer = setTimeout(poll, 0);
      }
    });
    // Shown again (the page-transitions spec's D4): restored alive from the browser's back/forward cache (``pageshow``
    // ``persisted``; its timers were frozen meanwhile), its requests and its token asked at once; drawn again from the
    // browser's HTTP cache by a Back or Forward (a ``back_forward`` load, perhaps as old as when it was left), its token
    // asked once. A page with no token (the file, an older server) and no request to follow asks nothing, nor does a
    // load or a reload. The scroll is the browser's (and the app's) to put back: nothing here touches it.
    const navigation = () => {
      try {
        const nav = performance.getEntriesByType("navigation")[0];
        return nav ? String(nav.type) : "";
      } catch (err) {
        return "";  // a browser that can't say: nothing asked
      }
    };
    shownAgain = (restored) => {
      if (reloading || (!TOKEN && !pending().length)) return;
      clearTimeout(timer);
      timer = 0;
      poll({ restored });
    };
    addEventListener("pageshow", (e) => {
      if (e.persisted) shownAgain(true);
      else if (TOKEN && navigation() === "back_forward") shownAgain(false);
    });
    // A page its server can't yet vouch for (``server.check``, the phone's alone: its data read from what a start
    // before kept, or served while the phone's start goes on): once it is whole (its load, then the rest of the list
    // drawn), its token asked as a page shown again asks it, and the page loaded again, once, if it moved. Its server
    // answers once it has built the data afresh to see. An ask that fails is asked again (``owed``) until one answers.
    if (server && server.check === true && TOKEN && navigation() !== "back_forward") {
      owed = true;
      const vouch = () => requestAnimationFrame(() => setTimeout(() => shownAgain(false), 0));
      if (document.readyState === "complete") vouch();
      else addEventListener("load", vouch, { once: true });
    }
    if (tray) {  // folded, on every width: the lines say how each goes, and it would cover them
      trayToggle.addEventListener("click", () => {
        const open = trayToggle.getAttribute("aria-expanded") !== "true";
        trayToggle.setAttribute("aria-expanded", String(open));
        trayList.hidden = !open;
        tray.classList.toggle("open", open);
      });
      byId("tray-close").addEventListener("click", () => {
        for (const [id, item] of trayItems) {
          if (!isActive(views.get(id) || {})) {
            item.remove();
            trayItems.delete(id);
          }
        }
        trayClosed = true;
        tray.hidden = true;
        document.body.classList.remove("with-tray");
        trayTabs();
      });
    }
    // The request form, under the results: a line for the song at once, under the bar, which says how its
    // request goes. It is filled in with the artist and the title the search's answer reads in what was searched
    // (``names``: song_names.py's reading, the server's, with the first of YouTube's videos for it; the page splits no
    // text itself), or with those read from the video picked in it (the video's own ``names``); else all of it the
    // artist's name when an artist leads, else the title, never the query cut at a space. Each field until you type
    // into it yourself.
    const requestForm = document.querySelector("form.request-form");
    const typedInto = new Set();
    let queried = { lead: null, names: null };  // what the search's answer read in the query
    let fillNames = () => {};
    requestTyped = () => typedInto.size > 0;
    if (requestForm) {
      for (const name of ["artist", "title", "youtube"]) {
        const field = requestForm.elements.namedItem(name);
        if (field) field.addEventListener("input", () => typedInto.add(name));
      }
      prefill = (lead, names) => {
        queried = { lead, names };
        fillNames();
      };
      fillNames = () => {
        const q = normal(state.q);
        const { lead, names } = queried;
        const read = [picked && picked.video.names, names].find((n) => n && typeof n === "object" && n.artist && n.title);
        const values = read ? { artist: String(read.artist), title: String(read.title) }
          : lead === "artist" ? { artist: q, title: "" } : { artist: "", title: q };
        for (const name of ["artist", "title"]) {
          const field = requestForm.elements.namedItem(name);
          if (field && !typedInto.has(name)) field.value = values[name];
        }
      };
    }
    // A video of YouTube's for the search, picked in the request form: its row pressed, or by itself the first where the
    // form opened by itself, nothing found on the sites or of yours, and no name is typed in it. The form's YouTube field
    // gives its place to one line, the video's title (a link to it) and a ×, and holds, out of sight, the address the one
    // Request sends; the names are the video's, where none was typed. Its row pressed again, or the ×, lets go of it: the
    // plain field back, empty, and the query's own names; none picks itself for that query from then on, nor once
    // Request sent one. A press takes the place of an address you typed in yourself; what picks itself never does. A form
    // with no such field (no sheet is made from a video here) picks nothing.
    const videoField = requestForm ? requestForm.elements.namedItem("youtube") : null;
    const videoLabel = videoField ? videoField.closest("label") : null;
    const videoDropped = new Set();  // the queries no video picks itself for any more
    let videoLine = null;
    const markPicked = () => {
      for (const [id, row] of ytRows ? ytRows.rows : []) {
        row.button.setAttribute("aria-pressed", String(Boolean(picked && picked.video.id === id)));
      }
    };
    const letGo = () => {
      if (!picked) return;
      picked = null;
      videoLine.remove();
      videoLine = null;
      videoLabel.hidden = false;
      videoField.value = "";
      markPicked();
      fillNames();
    };
    const pickVideo = (video, q, auto) => {
      letGo();
      picked = { video, q, auto };
      typedInto.delete("youtube");
      videoLine = el("div", "name-row yt-field");
      videoLine.setAttribute("role", "group");
      videoLine.setAttribute("aria-label", "YouTube video, picked for this request");
      const title = link({ label: "", href: video.url }, "yt-video", true);
      title.textContent = String(video.title || "A video");
      title.title = "Watch on YouTube";
      const drop = button("×", "yt-drop", () => {
        videoDropped.add(q);
        letGo();
        videoField.focus({ preventScroll: true });
      }, "Don't use this video");
      drop.title = "Don't use this video";
      videoLine.append(el("span", null, "YouTube"), title, drop);
      videoLabel.before(videoLine);
      videoLabel.hidden = true;
      videoField.value = String(video.url);
      markPicked();
      fillNames();
    };
    if (videoLabel && requestBox) {
      pressVideo = (video, q) => {
        if (picked && picked.video.id === video.id) {
          videoDropped.add(q);
          letGo();
          return;
        }
        pickVideo(video, q, false);
        requestBox.open = true;
        requestBox.scrollIntoView({ block: "nearest", behavior: smooth() });
      };
      offerVideos = (videos, q) => {
        const nothing = openedFor === q && requestBox.open;  // the form open by itself for this very query
        const same = picked && picked.q === q ? videos.find((v) => v.id === picked.video.id) : null;
        if (picked && (!same || (picked.auto && !requestBox.open))) letGo();
        else if (picked) picked.video = same;
        if (!picked && nothing && videos.length && !videoDropped.has(q) && !typedInto.size) pickVideo(videos[0], q, true);
      };
    }
    const refused = new Set();  // the lines of requests the server refused, gone at the next one
    // The line #requested shows already for the job's song (or, before the song is in the library, for the
    // same "Artist - Title"), if any, or the line made here that joined its artist (``made``): asked for again, it is
    // the one that says how this request goes.
    const spotOf = (view) => {
      const song = songOf(view);
      for (const [id, card] of spots) {
        const was = views.get(id);
        const joined = made.has(id) && made.get(id).joined;
        if (!was || !card.isConnected || !(joined || requestedList.contains(card))) continue;
        const same = song !== null && songOf(was) !== null ? songOf(was) === song : was.display === view.display;
        if (same) return [id, card];
      }
      return null;
    };
    // A request of a song by its names (``sending``, its POST: the answer's ``job``): a line for it at once under the
    // bar, "Sending", which then says how its request goes; a song the library has, its own line there; one shown
    // there already, asked for again, that line. A refusal says why on it until the next request. The view, or null.
    // The request form's, and a sheet from an audio file's (Make sheet in its dialog).
    const sendRequest = (artist, title, sending) => {
      for (const card of refused) card.remove();
      refused.clear();
      const asked = madeAt();  // the search it is asked for in: its line made counts in that one's results
      let spot = placeholder(artist, title);
      spot.classList.add("untaken");  // no job yet (Sending…), or none ever (refused, unreachable): the tray lists none
      requestedList.prepend(spot);
      requested.hidden = false;
      if (state.all) spot.scrollIntoView({ block: "nearest", behavior: smooth() });  // under the bar, in view
      return sending().then((answer) => {
        const view = answer.ok && answer.body && answer.body.job;
        if (!view) {
          showLine(progressIn(spot), failure(answer));
          refused.add(spot);
          return null;
        }
        spot.classList.remove("untaken");  // a job now, which the tray lists from two
        const id = Number(view.id);
        askedIn.set(id, asked);
        const shown = spots.has(id) ? [id, spots.get(id)] : spotOf(view);
        if (shown) {  // asked for again: its line says how it goes, where it is, still in the page
          if (chevronOf(spot)) awayGone(chevronOf(spot));  // it leaves the page
          spot.remove();
          keepSelected();
          spot = shown[1];
          if (shown[0] !== id) {
            spots.delete(shown[0]);
            if (made.has(shown[0])) made.set(id, made.get(shown[0]));  // a line made: still where it is put back
            made.delete(shown[0]);
          }
        } else {
          const i = songOf(view) === null ? undefined : byIndex.get(songOf(view));
          if (i !== undefined) spot = refill(spot, lineFor(songs[i]));  // a song the library has: its line
          for (const [job, entry] of Array.from(made)) {  // its line made before, out of sight now: this one is its
            if (job === id || entry.own || entry.song !== songOf(view)) continue;
            made.delete(job);
            spots.delete(job);
          }
        }
        spots.set(id, spot);
        track(view);
        return view;
      }, () => {
        showLine(progressIn(spot), UNREACHABLE);
        refused.add(spot);
        return null;
      });
    };
    if (requestForm && requested) {
      requestForm.addEventListener("submit", (e) => {
        e.preventDefault();
        const field = (name) => requestForm.elements.namedItem(name);
        const typed = (name) => String(field(name).value || "").trim().replace(/\s+/g, " ");
        const button = requestForm.querySelector('button[type="submit"]');
        button.disabled = true;
        sendRequest(typed("artist"), typed("title"), () => send(requestForm)).then((view) => {
          button.disabled = false;
          if (!view) {
            refusedUnsent(requestForm);
            return;
          }
          for (const q of [normal(state.q), picked && picked.q]) if (q) videoDropped.add(q);
          letGo();  // sent: no video stays picked, the plain field back
          for (const name of ["artist", "title", "album", "duration", "youtube"]) {
            if (field(name)) field(name).value = "";  // a YouTube video's field only where a sheet can be made of one
          }
          typedInto.clear();
          // Sent: the form closes (the owner's pick 3B of 2026-12-18), and the song's line under "Just requested",
          // which says how it goes, takes the focus the form had.
          const at = document.activeElement;  // the form's button, or nowhere once it was disabled
          const within = requestBox && (requestBox.contains(at) || at === document.body);
          const spot = spots.get(Number(view.id));
          if (requestBox) requestBox.open = false;
          if (within && spot && spot.isConnected) focusOn(progressIn(spot));
        });
      });
    }
    keepDrops();
    if (AUDIO && requested) audioDialog(sendRequest);
    schedule();
  }
  summarize();
  render();
  // Come from a sheet's artist line (#by=), or an address of the one-artist view's (#artist=): the address the page
  // writes for what it shows, in place of the link's, with no step of its own, so Back goes to the sheet and a reload
  // or a bookmark keeps the search.
  let cameBy = false;
  try {
    const params = new URLSearchParams(location.hash.slice(1));
    cameBy = params.has("by") || params.has("artist");
  } catch (err) {
    // A malformed address: nothing to write again.
  }
  if (cameBy) save();
  // Back from a page of caracole serve's about a song (Remove's question): its line in view, and the focus
  // on it; the address keeps the rest. In the next frame, once every script
  // has drawn what it draws (the Songbooks tab, shown as it was left).
  function openAsked() {
    try {
      const params = new URLSearchParams(location.hash.slice(1));
      return Number(params.get("song")) > 0 && params.get("open") === "1";
    } catch (err) {
      return false;  // a malformed address
    }
  }
  function toSong() {
    let back = NaN;
    try {
      back = Number(new URLSearchParams(location.hash.slice(1)).get("song"));
    } catch (err) {
      // A malformed address: nothing to show.
    }
    if (!back) return;
    let open = false;
    try {
      open = new URLSearchParams(location.hash.slice(1)).get("open") === "1";
    } catch (err) {
      // A malformed address: the line alone.
    }
    const i = byIndex.get(back);
    const item = i === undefined ? null : lines.get(i);
    if (item && item.isConnected) {
      item.scrollIntoView({ block: "center" });
      item.focus({ preventScroll: true });
      if (open) openCard(item);
    }
    save();
  }
  requestAnimationFrame(toSong);
  // A message at the foot (message.js): its timer the page's, and its Open of a song (#song=ID, "caracole:song") that
  // song's card. Only the app says one (a share's answer: a file filed since the page loaded, or a song made since), so
  // the page loads again at #song=ID&open=1, which toSong reads: the Library, no search or filter, the line in the
  // middle of the screen and its card opened, with what was filed in it.
  if (window.caracoleMessage) window.caracoleMessage.leaveAfter(paced("say", 6000));
  const openSong = (id) => {
    location.replace("#song=" + id + "&open=1");
    location.reload();
  };
  document.addEventListener("caracole:song", (e) => {
    const id = Number(e.detail && e.detail.id);
    if (id > 0) openSong(id);
  });
})();
