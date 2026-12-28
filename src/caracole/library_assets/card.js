// A song of yours on index.html: on its line, a button for each thing to play from (``plays``, rows.js puts them right
// after its title), and opened, what card.css draws as a card under its line (library.js lineFor puts these parts in
// its panel): what you play from it as tiles, each with a chevron that opens its drawer right under it (its downloads,
// then a part a source of its versions), which sites have it, its harmony (its progressions, their colours, similar
// songs) and, under a filter, the band of the parts that play it at its top, the links that find it elsewhere, and
// its facts. Drawn from the song's data alone, with createElement, createElementNS
// and textContent: a button opens a file of the library's, and opening a drawer asks nothing of anyone. ``icons``: the
// data's sources (icons.py); ``rows``: caracoleRows', whose marks, glyphs and links it shares.
const caracoleCard = (icons, rows) => {
  "use strict";
  const own = Object.prototype.hasOwnProperty;
  const ICONS = icons && typeof icons === "object" ? icons : {};
  const { glyph, sourceMark, siteMarks, safeHref, link, many, tapTip } = rows;
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  };
  const listOf = (value) => (Array.isArray(value) ? value : []);
  const nameOf = (key) => (typeof key === "string" && own.call(ICONS, key) && ICONS[key] && ICONS[key].name
    ? String(ICONS[key].name) : "this folder");
  let serial = 0;
  const idFor = (what) => {
    serial += 1;
    return "card-" + what + "-" + serial;
  };
  // A link of the library's (``href``, relative); a download (``download``, the name it saves under, else the
  // file's own), or one to another site, opened in a new tab (``external``).
  const anchor = (href, cls, how) => {
    const h = how || {};
    const a = el("a", cls);
    a.href = safeHref(href, Boolean(h.external));
    if (h.external) {
      a.target = "_blank";
      a.rel = "noopener noreferrer";
    } else if (typeof h.download === "string") {
      a.setAttribute("download", h.download);
    }
    return a;
  };
  const withGlyph = (node, name, text) => {
    node.appendChild(glyph(name));
    if (text) node.appendChild(document.createTextNode(text));
    return node;
  };
  const percent = (share) => Math.round(Number(share) * 100) + "%";
  // A tile's rating: one decimal, no votes ("★ 4.8"); none for a version with no votes (its drawer says New).
  const starsOf = (v) => (typeof v.rating === "number" && isFinite(v.rating) && Number(v.votes) > 0
    ? "★ " + v.rating.toFixed(1) : "");

  // --- the files, by what they are -----------------------------------------------------------------------------
  const SHEET_FILES = [["sheet.pdf", "PDF"], ["sheet.txt", "Text"], ["sheet.cho", "ChordPro"]];
  const AUTO_FILES = [["sheet (auto).pdf", "PDF"], ["sheet (auto).txt", "Text"], ["sheet (auto).cho", "ChordPro"]];
  const HUMAN = /^sheet[.](html|pdf|txt|cho)$/;
  const AUTO = /^sheet [(]auto[)][.](html|pdf|txt|cho)$/;
  const GUITAR = /^guitar-\d+[.]([A-Za-z0-9]+)$/;
  const HARMONICA = /^harmonica-\d+[.]txt$/;
  // A harmonica tab's page beside it (``harmonicaPage``: render.py's harmonica-N.html), which its tile and its row open.
  const harpPage = (f) => (f && f.harmonicaPage && typeof f.harmonicaPage.href === "string" ? f.harmonicaPage.href : "");
  const SCORE = /^score-\d+[.]([a-z]+)$/;
  const GAMETAB = /^gametab-\d+[.]txt$/;  // a text tab of game music from gametabs.net
  const SCORE_FORMATS = { mscz: "MuseScore", mxl: "MusicXML", musicxml: "MusicXML", pdf: "PDF", mid: "MIDI",
    midi: "MIDI" };
  const LYRICS = ["lyrics.txt", "lyrics.lrc"];
  // A file's label without where it came from ("Guitar Pro 1 · gtptabs.com": "Guitar Pro 1").
  const plainLabel = (f) => String(f.label || f.name || "").split(" · ")[0];
  // The files of one kind, by where each came from, in their order: [{ source, files }].
  const bySource = (files) => {
    const groups = [];
    for (const f of files) {
      const key = typeof f.source === "string" && f.source ? f.source : "";
      let group = groups.find((g) => g.source === key);
      if (!group) groups.push(group = { source: key, files: [] });
      group.files.push(f);
    }
    return groups;
  };

  // --- a tile's drawer: one list (the owner's card pass of 2026-12-01) -------------------------------------------
  // A row a version or a file, its site's mark first, its name a link that opens it (the whole row its target: a
  // LaCuerda row its page, in a new tab, ↗ in its tooltip), what you'd choose it by, and one short action: Use, or ✓
  // on the one in use (a file's ⬇, a recording's Remove). ``r``: { source, ver, href, how, said, stars, note, actions,
  // cls }; ``note`` and ``actions`` Nodes or texts. The default row says so in its action, at the row's right end, in
  // the room the others' Use takes (the owner's ask of 2026-12-01): "✓ Default" in use, a Default button else.
  const DEFAULT_SAID = "caracole's pick: the best rated version with the most of the lyrics";
  // The default row with no [pin] on another site: the sheet caracole chose and the title opens.
  const IN_USE_SAID = "caracole's pick: the sheet in use";
  const versionRow = (r) => {
    const row = el("li", "vrow" + (r.cls ? " " + r.cls : ""));
    if (r.source) row.dataset.source = r.source;
    const mark = el("span", "vmark");
    const m = r.source ? sourceMark(r.source) : null;
    if (m) mark.appendChild(m);
    row.appendChild(mark);
    const main = row.appendChild(el("span", "vmain"));
    if (r.href) {
      const ver = anchor(r.href, "ver", r.how || {});
      ver.textContent = r.ver;
      if (r.said) ver.setAttribute("aria-label", r.said);
      ver.title = (r.said || r.ver) + (r.how && r.how.external ? " ↗" : "");
      main.appendChild(ver);
    } else {
      main.appendChild(el("span", "ver", r.ver));
    }
    const stars = main.appendChild(el("span", "stars"));
    if (r.stars === "New") stars.appendChild(el("span", "new", "New"));
    else if (r.stars) stars.appendChild(el("b", null, r.stars));
    const note = main.appendChild(el("span", "note"));
    listOf(r.note).filter(Boolean).forEach((part, n) => {
      if (n || stars.textContent) note.appendChild(document.createTextNode(n ? " · " : ""));
      note.appendChild(part instanceof Node ? part : document.createTextNode(String(part)));
    });
    const acts = el("span", "vbtns");
    for (const node of listOf(r.actions)) if (node) acts.appendChild(node);
    row.appendChild(acts);
    return row;
  };
  // ✓ on the one in use, its words a screen reader's; on the default row "✓ Default", its tooltip ``said``.
  const inUse = (said) => {
    const box = el("span", said ? "inuse dflt" : "inuse");
    box.appendChild(glyph("check"));
    if (said) {
      box.appendChild(el("span", "dflt-word", "Default"));
      box.appendChild(el("span", "visually-hidden", ", in use"));
    } else {
      box.appendChild(el("span", "visually-hidden", "In use"));
    }
    box.title = said || "In use";
    return box;
  };
  // The default row's button (acts.clear's form), marked as the default (its words the form's: "Use caracole's
  // pick for …").
  const asDefault = (form) => {
    const button = form && form.tagName === "BUTTON" ? form : form && form.querySelector ? form.querySelector("button") : null;
    if (button) button.classList.add("dflt");
    return form;
  };
  const downloadLink = (f, label, said) => {
    const a = anchor(f.href, "dl", { download: typeof f.download === "string" ? f.download : "" });
    withGlyph(a, "download", label);
    a.setAttribute("aria-label", said);
    a.title = said;
    return a;
  };
  // A file's own ⬇ in its row, its words its name and its tooltip.
  const downloadIcon = (f, said) => {
    const a = anchor(f.href, "dl dl-icon", { download: typeof f.download === "string" ? f.download : "" });
    a.appendChild(glyph("download"));
    a.setAttribute("aria-label", said);
    a.title = said;
    return a;
  };
  // A version's rating as a row says it: "★ 4.85 · 12.6k" (votes shortened), "New" for none.
  const votes = (n) => (n < 1000 ? String(n) : (Math.round(n / 100) / 10).toString().replace(/[.]0$/, "") + "k");
  const rowStars = (v) => (typeof v.rating === "number" && isFinite(v.rating) && Number(v.votes) > 0
    ? "★ " + v.rating.toFixed(2) + " · " + votes(Number(v.votes)) : "New");
  // How much of the song's lyrics a sheet has, as a row says it: "All the lyrics", "87% lyrics"; "" never scored.
  const rowShare = (complete, coverage) => {
    if (typeof coverage !== "number") return "";
    const said = coverage >= 0.995 ? "All the lyrics" : percent(coverage) + " lyrics";
    return complete === true ? el("b", null, said) : said;
  };

  // Whether the sheet's drawer has rows of Ultimate Guitar's versions (``versions``, the data's): UG has some, or
  // caracole keeps some.
  const ugListed = (v) => Boolean(v && typeof v === "object" && (Number(v.total) > 0 || listOf(v.list).length));
  // Ultimate Guitar's versions of the sheet (the data's ``versions``), in rank order: ✓ on the one in use, Use on the
  // others (``acts.choose``, a [pin]). The default row (the review of 2026-12-01, I1): with no [pin], the row in use,
  // whatever its site (here a UG one, "✓ Default", else LaCuerda's in lacuerdaRows); under a [pin], caracole's own
  // pick (``pick``, the data's), its one action Default, which takes your choice out (``acts.clear``: no Back to our
  // pick). A [pin] always has a way out: on caracole's pick itself its "✓ Default" is that button, and with that pick
  // not kept the ✓ row's is "✓ Unpin". Each row's right end holds one thing. Then the rest counted, with what fetches
  // them (``acts.keepMore``, or the file's command).
  const ugRows = (s, ol, acts) => {
    const v = s.versions;
    const list = listOf(v.list).filter((x) => x && typeof x === "object");
    const title = String(s.title);
    const pick = list.find((x) => x.pick === true) || null;
    const unpinOnCheck = Boolean(v.pinned) && (!pick || pick.chosen);
    for (const x of list) {
      const ver = "Ver " + (Number(x.number) || "?");
      const dflt = v.pinned ? x === pick : Boolean(x.chosen);
      const note = [];
      if (x.gone) note.push("gone from UG");
      // What differs ("Acoustic"), never the type a tile says already ("Chords").
      if (typeof x.label === "string" && x.label && !/^(chords|ukulele chords)$/i.test(x.label)) {
        note.push(x.label.charAt(0).toUpperCase() + x.label.slice(1));
      }
      const share = rowShare(x.complete, x.coverage);
      if (share) note.push(share);
      if (x.note) note.push(String(x.note));
      const actions = [];
      if (x.chosen && unpinOnCheck && acts.clear) {
        actions.push(dflt ? asDefault(acts.clear("✓ Default")) : acts.clear("✓ Unpin"));
      } else if (x.chosen) {
        actions.push(dflt ? inUse(DEFAULT_SAID) : inUse());
      } else if (dflt && v.pinned && acts.clear) {
        actions.push(asDefault(acts.clear("Default")));
      } else if (!x.gone && acts.choose) {
        actions.push(acts.choose(x, ver));
      }
      ol.appendChild(versionRow({ source: "ug", ver, href: x.href, said: "Open " + ver + " of " + title,
        stars: rowStars(x), note, actions, cls: (x.chosen ? "cur" : "") + (x.gone ? " gone" : "") }));
    }
    const rest = Number(v.rest) || 0;
    if (rest > 0) {
      const more = el("li", "drawer-rest");
      more.appendChild(el("span", "rest-said", "+" + rest + " on UG"));
      const fetch = acts.keepMore ? acts.keepMore(rest, Number(v.keepMore) || 0) : null;
      if (fetch) {
        more.appendChild(fetch);
      } else if (acts.keepMoreCommand) {
        const said = el("span", "rest-command", "Keep them: ");
        said.appendChild(el("code", null, acts.keepMoreCommand));
        more.appendChild(said);
      }
      ol.appendChild(more);
    }
  };
  // The LaCuerda sheets caracole met for the song (``lacuerdaVersions``), best first: each a row that opens its page on
  // LaCuerda, its share of the lyrics, ✓ for the sheet, else Use (``acts.useLaCuerda``). A UG version you chose (a
  // [pin]) outranks them: while one does, none has a Use (the default row's Use takes the choice out first).
  // ``extra``: a LaCuerda sheet it doesn't list ({ href, from }: your [lacuerda] pick not fetched yet, or one the bar's
  // search found), a row of its own first, "LaCuerda · your pick", with its Use (the card pass of 2026-12-01: the
  // foot's Use LaCuerda's sheet, here beside the sheets it would stand with).
  const lacuerdaRows = (s, ol, acts, extra) => {
    const met = listOf(s.lacuerdaVersions).filter((x) => x && typeof x === "object");
    const title = String(s.title);
    const pinned = Boolean(s.versions && s.versions.pinned);
    const external = { external: true };
    if (extra) {
      const use = acts.useLaCuerda && !pinned ? acts.useLaCuerda(extra, "sheet") : null;
      ol.appendChild(versionRow({ source: "lacuerda", ver: "LaCuerda · " + extra.from, href: extra.href, how: external,
        said: "LaCuerda's sheet of " + title + " on LaCuerda, new tab", cls: "lc-extra", actions: [use] }));
    }
    met.forEach((x, n) => {
      const ver = met.length > 1 ? "Ver " + (n + 1) : "LaCuerda";
      const actions = [];
      if (x.sheet) actions.push(pinned ? inUse() : inUse(IN_USE_SAID));
      else if (acts.useLaCuerda && !pinned) actions.push(acts.useLaCuerda(x, ver === "LaCuerda" ? "sheet" : ver));
      ol.appendChild(versionRow({ source: "lacuerda", ver, href: x.href, how: external,
        said: (ver === "LaCuerda" ? "LaCuerda's sheet" : ver) + " of " + title + " on LaCuerda, new tab",
        note: [rowShare(null, x.coverage) || "not scored"], actions,
        cls: x.sheet ? "cur" : "" }));
    });
  };
  // The song's recording (``recording``, library_page.py ``_recording``), or null; its length as a row says it; the
  // mark it goes by: YT for a video's sound, ♪ for a file of yours. ``heardIn``: the one its auto chords were heard in.
  const recordingOf = (s) => (s.recording && typeof s.recording === "object" ? s.recording : null);
  const heardIn = (s) => {
    const rec = recordingOf(s);
    return rec && typeof rec.heard === "string" ? rec : null;
  };
  const lengthOf = (rec) => {
    const sec = Math.round(Number(rec.seconds) || 0);
    return sec > 0 ? Math.floor(sec / 60) + ":" + String(sec % 60).padStart(2, "0") : "";
  };
  const markOf = (rec) => (rec && rec.kind === "youtube" ? "youtube" : "auto");
  // In the app a recording may be the computer's (``on``, its name): its server gets it at the first Play and keeps a
  // copy (``here`` from then on). Whether the page can play one, and what its tile says of it.
  const isCopy = (rec) => rec.here === true && typeof rec.on === "string";
  const canPlay = (rec) => typeof rec.src === "string" && (rec.here === true || typeof rec.on === "string");
  const recordingSays = (rec) => [canPlay(rec) ? (rec.here === true ? "" : "on " + rec.on)
    : rec.here === true ? "no browser plays this kind of file" : "not on this device",
    lengthOf(rec), String(rec.name)].filter(Boolean).join(" · ");  // a long name is cut, and nothing else
  // The auto chords beside a human sheet, or alone (``autoSheet``; the sheet's own for an auto sheet alone): a row
  // that opens them, named by the recording they were heard in, with its length and its mark. No Use: caracole has no
  // way yet to make the auto chords the sheet in use.
  const autoRows = (s, ol, href) => {
    const rec = heardIn(s);
    const row = ol.appendChild(versionRow({ source: markOf(rec || { kind: s.source }), href,
      ver: rec && rec.name ? String(rec.name) : "Auto chords", said: "Open the auto chords of " + String(s.title),
      note: [rec ? lengthOf(rec) : ""], cls: "auto-row" }));
    if (rec && rec.kind !== "youtube" && rec.name) row.dataset.copy = String(rec.name);  // held: the file's name (viewer/hold.js)
  };
  // The recording's drawer, one row: its video, and Remove (``acts.unrecord``), which a track you bought never has (the
  // phone's copy of the computer's has it: the track stays there).
  const recordingRow = (s, ol, rec, acts) => {
    const video = typeof rec.video === "string" && /^https:[/][/]/.test(rec.video) ? rec.video : null;
    ol.appendChild(versionRow({ source: markOf(rec), ver: String(rec.name), href: video, how: { external: true },
      said: "The video of " + String(s.title) + " on YouTube, new tab", note: [video ? "video ↗" : lengthOf(rec)],
      actions: [acts.unrecord ? acts.unrecord(rec) : null] }));
  };
  // One source's files of a tile (``group``): a row each, its name (a Guitar Pro file's, else "Tab 1"), opening it
  // where the page shows it, and its own ⬇.
  const fileRows = (s, ol, t, group) => {
    const title = String(s.title);
    for (const f of group.files) {
      const label = plainLabel(f);
      const opens = t.opener ? t.opener(f) : null;
      const ver = t.kind === "guitar" ? String(f.name) : label.replace(/^(Harmonica tab|Game music tab|Score)\s*/, "Tab ");
      ol.appendChild(versionRow({ source: group.source, ver: t.kind === "score" ? label : ver,
        href: opens ? opens.href : f.href, how: opens || { download: typeof f.download === "string" ? f.download : "" },
        said: (opens ? "Open " : "Download ") + label + " of " + title,
        actions: [downloadIcon(f, "Download " + label + " of " + title)] }));
    }
  };

  // --- the tiles ----------------------------------------------------------------------------------------------
  // A tile, one thing to play from (``things``): its body opens what it holds (``open``, ``said`` its name for a screen
  // reader), its subtitle says which (``from``); after it the marks of where its versions came from (``sources``, two
  // at most, as its line's button), or, for one source that links back to its page (a fixed chip's ``href``:
  // Megalobiz's or AZLyrics' lyrics), that link; then a chevron, which opens its drawer (``tiles``), when that would
  // hold anything: its downloads (``downloads``), then a part a source of its versions (``partsOf``). More than one
  // version: a small stack. Every tile alike, none first; an auto sheet's in its own colour.
  const MARKS_SHOWN = 2;  // a tile's marks, and its line's button's
  const UNIT_WORDS = { version: "versions", file: "files", tab: "tabs", recording: "file" };
  // The parts of a tile's drawer: its chips that list something (``fill``), but a tile's one chip with one version,
  // which its mark says all of.
  const partsOf = (t) => {
    const chips = listOf(t.chips);
    return chips.length === 1 && chips[0].fixed ? [] : chips.filter((c) => typeof c.fill === "function");
  };
  const tileOf = (t) => {
    const box = el("div", "tile tile-" + t.kind + (t.auto ? " auto" : ""));
    const chips = listOf(t.chips);
    if (chips.reduce((n, c) => n + (Number(c.count) || 0), 0) > 1) box.classList.add("stack");
    const open = t.open ? anchor(t.open.href, "tile-open", t.open) : el(t.play ? "button" : "div", "tile-open");
    if (t.open) open.setAttribute("aria-label", t.said);
    const ico = el("span", "tile-ico");
    ico.appendChild(glyph(t.glyph));
    const words = el("span", "tile-words");
    const name = words.appendChild(el("span", "tile-name", t.name));
    name.id = idFor("tile");
    if (t.version) {  // the sheet's version in use: its rating, whole or not at all, then its number ("★ 4.8 · Ver 1")
      const from = words.appendChild(el("span", "tile-from"));
      if (t.version.stars) from.append(el("span", "tile-rated", t.version.stars + " · "));
      from.append(el("span", "tile-ver", t.version.ver));  // what stays where the tile is narrow (tiles.css)
      from.id = idFor("from");
      open.setAttribute("aria-describedby", from.id);
    } else if (t.from) {
      const from = words.appendChild(el("span", "tile-from", t.from));
      from.id = idFor("from");
      open.setAttribute("aria-describedby", from.id);
    }
    open.append(ico, words);
    if (t.play) {  // a recording's: its body plays and pauses it
      open.type = "button";
      t.play(open, ico);
    }
    if (t.open && t.open.download !== undefined) {  // a tap downloads: its ⬇ says so (one that opens has no arrow)
      const go = open.appendChild(el("span", "tile-go"));
      go.appendChild(glyph("download"));
    }
    box.appendChild(open);
    const one = chips.length === 1 && chips[0].fixed ? chips[0] : null;
    if (one && one.href) {
      const back = anchor(one.href, "tile-source", { external: true });
      back.setAttribute("aria-label", t.name + ": its page on " + nameOf(one.source));
      back.title = t.name + ": its page on " + nameOf(one.source);
      const mark = sourceMark(one.source);
      if (mark) {
        mark.removeAttribute("title");
        back.appendChild(mark);
      }
      box.appendChild(back);
    } else {
      const marks = el("span", "tile-source");
      for (const key of listOf(t.sources).slice(0, MARKS_SHOWN)) {
        const mark = sourceMark(key);
        if (mark) marks.appendChild(mark);
      }
      if (marks.childNodes.length) box.appendChild(marks);
    }
    const holds = [partsOf(t).length ? UNIT_WORDS[t.unit] || "versions" : "",
      listOf(t.downloads).length ? "downloads" : ""].filter(Boolean);
    if (holds.length) {
      const more = el("button", "tile-more");
      more.type = "button";
      const said = t.name + ": its " + holds.join(" and ");
      more.setAttribute("aria-label", said);
      more.title = said;
      more.setAttribute("aria-expanded", "false");
      more.appendChild(glyph("chevron"));
      box.appendChild(more);
    }
    if (listOf(t.ends).length) {  // a site's one version: its page and its Fetch where a chevron would be
      const ends = el("span", "tile-ends");
      ends.append(...t.ends);
      box.appendChild(ends);
    }
    return box;
  };
  // --- a site's song, before it is fetched -----------------------------------------------------------------------
  // Its card's tiles (rows.js indexLine's ``kinds``), drawn as a song of yours' are: one kind each, with how many the
  // sites have, its marks and its chevron, whose drawer lists them, a row each with ↗ (look at it there) and Fetch; one
  // version alone has both in its tile; a kind with one page alone (``page``) opens it. Asks nothing until a Fetch.
  const awayTo = (url, site, said) => {
    const go = anchor(url, "away", { external: true });
    go.appendChild(glyph("away"));
    go.setAttribute("aria-label", said + ", on " + site + ", new tab");
    go.title = "Look at it on " + site;
    return go;
  };
  const siteActions = (x) => {
    const ends = [];
    if (x.tip) ends.push(rows.infoTip(x.tip));
    if (/^https:[/][/]/i.test(String(x.url || ""))) ends.push(awayTo(x.url, x.site, x.said));
    if (x.fetch) ends.push(rows.button("Fetch", "small", (e) => x.fetch(e.currentTarget), "Fetch " + x.said));
    return ends;
  };
  const siteTiles = (kinds, display, held) => {
    const box = tilesOf(listOf(kinds).map((k) => {
      const count = k.count ? many(k.count, k.unit) : "";
      const one = k.rows.length === 1 ? k.rows[0] : null;
      const t = { kind: k.kind, glyph: k.glyph, name: k.name, unit: k.unit, count: k.count, chips: [],
        sources: distinct(k.page ? [k.page.source] : k.rows.map((x) => x.source)),
        from: k.from || [count, one && one.note !== count ? one.note : ""].filter(Boolean).join(" · ") };
      if (k.page) {
        const away = Boolean(k.page.site);
        t.open = { href: k.page.href, external: away };
        t.said = away ? k.name + " of " + display + ", on " + k.page.site + ", new tab" : "Open " + display;
        const out = el("span", "away");
        out.appendChild(glyph(away ? "away" : "open"));
        t.ends = [out];
      } else if (one) {
        t.ends = siteActions(one);
      } else {
        t.chips = [{ source: t.sources[0], count: k.count, fill: (ol) => {
          for (const x of k.rows) {
            ol.appendChild(versionRow({ source: x.source, ver: x.name, note: [x.note], actions: siteActions(x), cls: "site-row" }));
          }
        } }];
      }
      return t;
    }));
    if (!box) return null;
    const part = el("div", "card-sect");
    const head = el("div", "versions-head");
    head.appendChild(el("p", "card-label", "Versions"));
    if (held) head.appendChild(el("span", "versions-held", held));  // "23 versions on 3 sites"
    part.append(head, box);
    return part;
  };

  // What a song of yours holds to play from, in this order: its chord sheet (the human one, else the auto one; UG's
  // Ukulele Chords), its recording, its Guitar Pro files, its text tab, its harmonica tabs, its tabs of game music, its
  // lyrics and the scores you filed; a tile each in its card (tiles), and but its recording and its lyrics a button each
  // on its line (plays). Each
  // { kind, glyph, name, open, said, from, version, chips, downloads, opener, auto, sources, count, unit }: ``from``,
  // which it is; ``version``, the sheet's version in use ({ ver, stars }), which its tile's from line is made of;
  // ``chips``, its versions a source each ({ source, count, unit, fixed, href, fill(part) }: ``fixed``, one version
  // and nothing to choose; ``href``, a fixed source's page to link back to; ``fill``, what draws that source's part
  // of its drawer);
  // ``downloads``, its formats' links; ``sources``, where its versions came from, the one in use first; ``count``, how
  // many versions of it the card lists (in its drawer, or as files), in ``unit``s. ``opts``: ``guitar``, caracole
  // serve shows Guitar Pro files (alphaTab); ``acts``, what a drawer's versions do (Use, Fetch them, the default row's
  // Use that clears a pin, LaCuerda's Use, a recording's Remove: each makes its control; ``play``, what makes a
  // recording's tile play it; or, from the file,
  // ``keepMoreCommand``, the command
  // that fetches them). ``claimed``, given, gets every file a tile shows.
  const things = (s, opts) => {
    const o = opts || {};
    const acts = o.acts || {};
    const title = String(s.title);
    const files = listOf(s.files).filter((f) => f && typeof f.name === "string" && f.href);
    const named = (n) => files.find((f) => f.name === n) || null;
    const claim = (f) => {
      if (f && o.claimed) o.claimed.add(f);
      return f;
    };
    const made = [];
    // A LaCuerda sheet the drawer doesn't list, to keep (``o.lacuerdaExtra``: { href, from }), a row of the sheet's
    // drawer, else of a tile of its own.
    const extra = o.lacuerdaExtra && typeof o.lacuerdaExtra.href === "string" ? o.lacuerdaExtra : null;

    // The chord sheet: the human one, else the auto one; its versions from each source.
    const primary = files.find((f) => f.primary) || null;
    const autoOnly = s.auto === true;
    if (primary && (HUMAN.test(primary.name) || AUTO.test(primary.name))) {
      const auto = s.autoSheet && typeof s.autoSheet === "object" && !autoOnly ? s.autoSheet : null;
      files.filter((f) => (autoOnly ? AUTO : HUMAN).test(f.name) || (auto && AUTO.test(f.name))).forEach(claim);
      const ukulele = listOf(s.instruments).indexOf("ukulele") >= 0;
      const name = autoOnly ? "Auto chords" : ukulele ? "Ukulele" : "Chords";
      const v = s.versions && typeof s.versions === "object" ? s.versions : null;
      const one = v ? listOf(v.list).find((x) => x && x.chosen) : null;
      const version = one ? { ver: "Ver " + (Number(one.number) || "?"), stars: starsOf(one) } : null;
      const from = version ? [version.stars, version.ver].filter(Boolean).join(" · ") : "";  // its marks say whose
      const chips = [];
      if (ugListed(v)) {
        chips.push({ source: "ug", count: Number(v.total) || listOf(v.list).length, unit: "version",
          fixed: Number(v.total) <= 1 && !(Number(v.rest) > 0), fill: (ol) => ugRows(s, ol, acts) });
      }
      const met = listOf(s.lacuerdaVersions);
      if (met.length || extra) {
        chips.push({ source: "lacuerda", count: met.length + (extra ? 1 : 0), unit: "version",
          fixed: !extra && met.length === 1 && Boolean(met[0] && met[0].sheet),
          fill: (ol) => lacuerdaRows(s, ol, acts, extra) });
      }
      // The auto sheet's mark, its tile's and its drawer's alike: YT for audio YouTube gave, ♪ for your own.
      const autoMark = markOf(heardIn(s));
      if (auto) {
        chips.push({ source: autoMark, count: 1, unit: "version",
          fixed: false,
          fill: (ol) => autoRows(s, ol, auto.href) });
      }
      if (autoOnly) {  // its drawer's one row: the recording it was made from (autoRows)
        chips.push({ source: String(s.source || "auto"), count: 1, fixed: false,
          fill: (ol) => autoRows(s, ol, primary.href) });
      }
      if (!chips.length && s.source) chips.push({ source: String(s.source), count: 1, fixed: true });
      const downloads = (autoOnly ? AUTO_FILES : SHEET_FILES).map(([n, label]) => [named(n), label])
        .filter(([f]) => f).map(([f, label]) => downloadLink(f, label, "Download the " + label + " of " + title));
      for (const f of files.filter((x) => typeof x.version === "string" && x.version)) {
        claim(f);
        downloads.push(downloadLink(f, "PDF · " + f.version, "Download the PDF of " + title + " in " + f.version));
      }
      // Its versions the card lists: UG's kept, LaCuerda's met, the auto sheet beside it; and the one in use, if none
      // of those is it (a sheet from your inbox, say). Where they came from, the one in use first.
      const kept = v ? listOf(v.list).filter((x) => x && typeof x === "object").length : 0;
      const listed = kept + met.length + (auto ? 1 : 0);
      const inUse = (s.source === "ug" && kept > 0) || (s.source === "lacuerda" && met.some((x) => x && x.sheet));
      const sources = [s.source, kept ? "ug" : "", met.length ? "lacuerda" : "", auto ? autoMark : ""];
      made.push({ kind: "sheet", glyph: ukulele ? "ukulele" : "sheet", name, auto: autoOnly,
        open: { href: primary.href }, said: "Open the " + (autoOnly ? "auto chords" : ukulele ? "ukulele chords"
          : "chords") + " of " + title, from, version,
        chips, downloads, sources: distinct(sources), count: listed + (inUse ? 0 : 1),
        unit: "version" });
    }

    // No sheet for the LaCuerda sheet's row to live in (a wanted song): a tile of its own, so that it has one way, never
    // none.
    if (extra && !made.length) {
      made.push({ kind: "lacuerda", glyph: "sheet", name: "LaCuerda's sheet",
        open: { href: extra.href, external: true }, said: "Open LaCuerda's sheet of " + title + ", new tab",
        from: "LaCuerda · " + extra.from, chips: [{ source: "lacuerda", count: 1, unit: "version", fixed: false,
          fill: (ol) => lacuerdaRows(s, ol, acts, extra) }], downloads: [], sources: ["lacuerda"], count: 1,
        unit: "version" });
    }

    // Its recording, on the page a server serves alone (``acts.play``): the file on disk has nothing to play it.
    const rec = recordingOf(s);
    if (rec && acts.play) {
      made.push({ kind: "recording", glyph: "play", name: "Recording", unit: "recording",
        play: canPlay(rec) ? (go, ico) => acts.play(rec, go, ico) : null, from: recordingSays(rec),
        chips: [{ source: markOf(rec), count: 1, unit: "recording",
          // neither a video nor anything to remove
          fixed: rec.kind === "bought" ? !isCopy(rec) : rec.here !== true && !rec.video,
          fill: (ol) => recordingRow(s, ol, rec, acts) }], downloads: [] });
    }

    // Guitar Pro files (or a Power Tab file); and a text tab, a thing of its own.
    const guitar = files.filter((f) => GUITAR.test(f.name));
    const tab = named("tab.txt");
    const browser = (f) => (o.guitar && typeof f.guitarPage === "string" && f.guitarPage ? { href: f.guitarPage }
      : null);
    // A text tab, served where caracole serve has alphaTab (o.guitar): its Guitar Pro page, which converts and plays
    // it (guitar?file=<its library path>, from its own href); else, and from the file, the text itself.
    const player = (f) => {
      const href = typeof f.href === "string" ? f.href : "";
      if (!o.guitar || !href || /^[a-z][a-z0-9+.-]*:/i.test(href) || /^\/|[?#]/.test(href)) return null;
      try {
        return { href: "guitar?file=" + encodeURIComponent(decodeURIComponent(href)) };
      } catch (e) {
        return null;
      }
    };
    if (guitar.length) {
      guitar.forEach(claim);
      const first = guitar[0];
      const shown = browser(first);
      const ext = "." + GUITAR.exec(first.name)[1].toLowerCase();
      const t = { kind: "guitar", glyph: "guitarpro", name: "Guitar Pro", plural: "Guitar Pro files", unit: "file",
        open: shown || { href: first.href, download: typeof first.download === "string" ? first.download : "" },
        said: (shown ? "Open the Guitar Pro tab of " : "Download the Guitar Pro file of ") + title,
        from: guitar.length > 1 ? many(guitar.length, "file") : "",
        downloads: [downloadLink(first, ext, "Download " + plainLabel(first) + " of " + title)],
        opener: (f) => browser(f), count: guitar.length };
      t.chips = bySource(guitar).map((g) => ({ source: g.source, count: g.files.length, unit: "file",
        fixed: g.files.length === 1, fill: (ol) => fileRows(s, ol, t, g) }));
      made.push(t);
    }
    if (tab) {
      claim(tab);
      made.push({ kind: "tab", glyph: "tab", name: "Tab", open: player(tab) || { href: tab.href },
        said: "Open the tab of " + title, from: "",
        chips: tab.source ? [{ source: tab.source, count: 1, fixed: true }] : [],
        downloads: [downloadLink(tab, "Text", "Download the guitar tab of " + title)], count: 1, unit: "tab" });
    }

    // Harmonica tabs.
    const harp = files.filter((f) => HARMONICA.test(f.name));
    if (harp.length) {
      harp.forEach(claim);
      const first = harp[0];
      const t = { kind: "harmonica", glyph: "harmonica", name: "Harmonica", plural: "harmonica tabs", unit: "tab",
        open: { href: harpPage(first) || first.href }, said: "Open the harmonica tab of " + title,
        from: harp.length > 1 ? many(harp.length, "tab") : "",
        downloads: [downloadLink(first, "Text", "Download " + plainLabel(first) + " of " + title)],
        opener: (f) => ({ href: harpPage(f) || f.href }), count: harp.length };
      t.chips = bySource(harp).map((g) => ({ source: g.source, count: g.files.length, unit: "tab",
        fixed: g.files.length === 1, fill: (ol) => fileRows(s, ol, t, g) }));
      made.push(t);
    }

    // Text tabs of game music from gametabs.net, opened as Ultimate Guitar's tab.txt is: served with alphaTab, each on
    // its Guitar Pro page, which plays it; else as text.
    const games = files.filter((f) => GAMETAB.test(f.name));
    if (games.length) {
      games.forEach(claim);
      const first = games[0];
      const t = { kind: "gametab", glyph: "gametab", name: "Game tab", plural: "game tabs", unit: "tab",
        open: player(first) || { href: first.href }, said: "Open the game tab of " + title,
        from: games.length > 1 ? many(games.length, "tab") : "",
        downloads: [downloadLink(first, "Text", "Download " + plainLabel(first) + " of " + title)],
        opener: (f) => player(f) || { href: f.href }, count: games.length };
      t.chips = bySource(games).map((g) => ({ source: g.source, count: g.files.length, unit: "tab",
        fixed: g.files.length === 1, fill: (ol) => fileRows(s, ol, t, g) }));
      made.push(t);
    }

    // Lyrics, plain and timed: LRCLIB's, or Megalobiz's or AZLyrics', whose tile links to their page there
    // (``lyricsFrom``).
    const lyrics = LYRICS.map(named).filter(Boolean);
    if (lyrics.length) {
      lyrics.forEach(claim);
      const plain = named("lyrics.txt");
      const timed = named("lyrics.lrc");
      const downloads = [];
      if (plain) downloads.push(downloadLink(plain, "Text", "Download the lyrics of " + title));
      if (timed) downloads.push(downloadLink(timed, "Timed (.lrc)", "Download the timed lyrics of " + title));
      const source = lyrics[0].source;
      const from = s.lyricsFrom && s.lyricsFrom.source === source && typeof s.lyricsFrom.href === "string"
        ? s.lyricsFrom.href : null;
      made.push({ kind: "lyrics", glyph: "lyrics", name: "Lyrics", open: { href: lyrics[0].href },
        said: "Open the lyrics of " + title, from: timed ? "timed" : "",
        chips: source ? [{ source, count: 1, fixed: true, href: from }] : [], downloads });
    }

    // Scores you filed.
    const scores = files.filter((f) => SCORE.test(f.name));
    if (scores.length) {
      scores.forEach(claim);
      const format = (f) => SCORE_FORMATS[SCORE.exec(f.name)[1]] || f.name;
      // It opens its PDF where one of its files is one, whatever file is first; else the first downloads (its ⬇).
      const shownPdf = scores.find((f) => /[.]pdf$/i.test(f.name)) || null;
      const first = shownPdf || scores[0];
      const pdf = Boolean(shownPdf);
      const formats = distinct((shownPdf ? [shownPdf] : []).concat(scores).map(format));
      const t = { kind: "score", glyph: "score", name: "Score", plural: "scores", unit: "file",
        open: pdf ? { href: first.href } : { href: first.href, download: typeof first.download === "string"
          ? first.download : "" },
        said: (pdf ? "Open the score of " : "Download the score of ") + title, from: formats.join(" · "),
        downloads: scores.map((f) => downloadLink(f, format(f), "Download " + plainLabel(f) + " of " + title)),
        opener: (f) => (/[.]pdf$/i.test(f.name) ? { href: f.href } : null), count: scores.length };
      // Its formats are downloads alone (the drawer's chips), no rows: a score is read as its PDF.
      t.chips = bySource(scores).map((g) => ({ source: g.source, count: g.files.length, unit: "file",
        fixed: g.files.length === 1 }));
      made.push(t);
    }

    for (const t of made) {  // where each came from, as its chips say, but where it said already (the sheet's)
      if (!t.sources) t.sources = distinct(listOf(t.chips).map((c) => c.source));
      if (!t.count) t.count = 1;
    }
    return made;
  };
  const distinct = (keys) => keys.filter((k, n) => typeof k === "string" && k && keys.indexOf(k) === n);

  // A tile each (``things``, the same ``opts``), and one drawer, which a tile's chevron opens right after its tile
  // (closing it under another), the chevron again closes, as does Escape (in the drawer, or on the chevron
  // while it shows), the focus back on the chevron:
  // made each time it opens (``fill``), its tile's downloads (made once, in ``things``, and moved into it), then a part
  // a source (each chip's ``fill``, so a version's buttons are as the song is now), and emptied as it closes. Null for
  // no tile.
  const tiles = (s, opts) => tilesOf(things(s, opts));
  const tilesOf = (made) => {
    if (!made.length) return null;
    const box = el("div", "tiles");
    const drawer = el("div", "drawer");  // a region, named by its tile; no section, as a line's group has one
    drawer.setAttribute("role", "region");
    drawer.id = idFor("drawer");
    drawer.hidden = true;
    let opened = null;  // the { tile, more } whose drawer shows
    const close = (focusBack) => {
      const was = opened;
      opened = null;
      drawer.hidden = true;
      drawer.replaceChildren();
      drawer.removeAttribute("aria-labelledby");
      delete drawer.dataset.tile;
      if (!was) return;
      was.tile.classList.remove("open");
      was.more.setAttribute("aria-expanded", "false");
      if (focusBack) was.more.focus();
    };
    const fill = (t, tile, more) => {
      drawer.replaceChildren();
      // One list, every source's rows in it (the card pass of 2026-12-01), then the downloads, last, chips of ⬇.
      const ol = el("ol", "vrows");
      for (const c of partsOf(t)) c.fill(ol);
      if (ol.childNodes.length) drawer.appendChild(ol);
      const downloads = listOf(t.downloads);
      if (downloads.length) {
        const files = el("div", "drawer-files");
        for (const d of downloads) files.appendChild(d);
        drawer.appendChild(files);
      }
      const name = tile.querySelector(".tile-name");
      if (name) drawer.setAttribute("aria-labelledby", name.id);
      drawer.dataset.tile = t.kind;
      tile.after(drawer);
      tile.classList.add("open");
      more.setAttribute("aria-expanded", "true");
      drawer.hidden = false;
      opened = { tile, more };
    };
    const escape = (e) => {
      if (e.key !== "Escape" || !opened) return;
      e.preventDefault();
      e.stopPropagation();
      close(true);
    };
    drawer.addEventListener("keydown", escape);
    for (const t of made) {
      const tile = tileOf(t);
      const more = tile.querySelector(":scope > .tile-more");
      if (more) {
        more.setAttribute("aria-controls", drawer.id);
        more.addEventListener("click", () => {
          const was = Boolean(opened) && opened.more === more;
          close(false);
          if (!was) fill(t, tile, more);
        });
        more.addEventListener("keydown", (e) => {  // its own drawer's: another chevron's Escape is the page's
          if (opened && opened.more === more) escape(e);
        });
        if (!t.open && !t.play) {  // nothing of its own to open: the whole tile is its chevron's
          tile.classList.add("folds");
          tile.addEventListener("click", (e) => {
            if (!more.contains(e.target)) more.click();
          });
        }
      }
      box.appendChild(tile);
    }
    box.appendChild(drawer);
    return box;
  };

  // --- the line's buttons -------------------------------------------------------------------------------------
  // A song's line has a button for each thing it holds to play from but its lyrics (``things``, the same ``opts``),
  // in their order, none first: a link that opens it at once (its viewer, its harmonica tab's page, the Guitar Pro
  // page, the file: what its tile opens). Each its instrument's glyph (an auto sheet's in its own colour), the marks
  // of the sites its versions came from at its foot (two at most, the one in use first), how many versions the card
  // lists of it at its corner when more than one; named for all of it ("Open the harmonica tab of Creep, from
  // harptabs.com, 2 tabs"), and ``data-inst`` the Filter panel's instruments it is one of (library.js INSTRUMENTS),
  // which filter.css lights while one is on. None: null.
  const PLAYS = ["sheet", "guitar", "tab", "harmonica", "gametab", "score"];
  const listed = (names) => (names.length > 1 ? names.slice(0, -1).join(", ") + " and " + names[names.length - 1]
    : names.join(""));
  const instOf = (s, t) => (t.kind === "sheet"
    ? (listOf(s.instruments).indexOf("ukulele") >= 0 ? "sheet ukulele" : "sheet")
    : t.kind === "harmonica" || t.kind === "score" ? t.kind : "guitar");
  // Whether a song holds something to play from that its tiles open here (the Filter's On device, library.js): one
  // of the PLAYS ``things`` makes, read from its files as ``things`` reads them, with no element made: its chord sheet
  // (the file its line opens, a human or auto sheet's), a Guitar Pro file, a text tab, a harmonica tab, a game tab, a
  // score. Its lyrics aside, and LaCuerda's sheet kept on the site. Each side's card lists the files it serves now
  // (the computer's folder; the phone's own and the mirror's under its gate), so a file listed is one this device opens.
  const OPENS_HERE = [GUITAR, HARMONICA, GAMETAB, SCORE];
  const opensHere = (s) => listOf(s.files).some((f) => f && typeof f.name === "string" && f.href &&
    ((f.primary && (HUMAN.test(f.name) || AUTO.test(f.name))) || f.name === "tab.txt" ||
      OPENS_HERE.some((p) => p.test(f.name))));
  const plays = (s, opts) => {
    const shown = things(s, opts).filter((t) => PLAYS.indexOf(t.kind) >= 0);
    if (!shown.length) return null;
    const box = el("span", "line-plays");
    for (const t of shown) {
      const a = anchor(t.open.href, "play play-" + t.kind + (t.auto ? " auto" : ""), t.open);
      const from = t.sources.map(nameOf);
      const said = t.said + (from.length ? ", from " + listed(from) : "") +
        (t.count > 1 ? ", " + many(t.count, t.unit || "version") : "");
      a.setAttribute("aria-label", said);
      a.title = said;
      a.dataset.kind = t.kind;
      a.dataset.inst = instOf(s, t);
      a.appendChild(glyph(t.glyph));
      if (t.count > 1) {
        const n = el("span", "n", t.count);
        n.setAttribute("aria-hidden", "true");
        a.appendChild(n);
      }
      const marks = el("span", "marks");
      marks.setAttribute("aria-hidden", "true");
      for (const key of t.sources.slice(0, MARKS_SHOWN)) {
        const mark = sourceMark(key);
        if (!mark) continue;
        mark.removeAttribute("title");
        marks.appendChild(mark);
      }
      if (marks.childNodes.length) a.appendChild(marks);
      box.appendChild(a);
    }
    return box;
  };
  // The line's sheet button aimed at a place in the sheet (library.js: under a progression's or a colour's filter, the
  // first part that plays it): ``aim`` ({ address(href), said }) where it opens the sheet's own page, never a PDF or a
  // site's; null puts it back as plays made it.
  const aimedFrom = new WeakMap();
  // Whether ``href`` opens a page of the library's (its path's, never its query's or its fragment's, ".html").
  const pageOnly = (href) => /[.]html$/.test(String(href).split(/[?#]/)[0]);
  // The address of the song's sheet's own page, as its line's sheet button opens it; null where it opens anything else
  // (a PDF, a site's page) or the song has no sheet (``opts``: plays's).
  const sheetPage = (s, opts) => {
    const t = things(s, opts).find((x) => x.kind === "sheet");
    const href = t && t.open ? safeHref(t.open.href, false) : null;  // as the tile's anchor has it
    return href && pageOnly(href) ? href : null;
  };
  const aimSheet = (line, aim) => {
    const a = line.querySelector(':scope > .line-title > .line-plays > a.play[data-kind="sheet"]');
    if (!a || (!aim && !aimedFrom.has(a))) return;
    if (!aimedFrom.has(a)) aimedFrom.set(a, { href: a.getAttribute("href") || "", said: a.getAttribute("aria-label") });
    const was = aimedFrom.get(a);
    const page = Boolean(aim) && pageOnly(was.href);
    a.setAttribute("href", page ? aim.address(was.href) : was.href);
    a.setAttribute("aria-label", page ? aim.said : was.said);
    a.title = page ? aim.said : was.said;
  };

  // Which sites have the song (``sites``, song_sites.py, rows.js siteMarks), a line of the card's About:
  // every site's mark, in its colours where it has it, grey where it had nothing,
  // fainter on a dashed edge where it wasn't asked yet; each a tap tip (rows.js tapTip) whose words are its own ("UG:
  // has it"), named so, its hover's and a tap's. None: null.
  const sitesOf = (sites) => {
    const marks = siteMarks(sites);
    if (!marks.childNodes.length) return null;
    const box = el("span", "card-sites line-sites");
    for (const mark of Array.from(marks.childNodes)) {
      const said = mark.title;
      mark.removeAttribute("title");
      mark.removeAttribute(mark.localName === "img" ? "role" : "aria-label");
      if (mark.localName === "img") mark.setAttribute("alt", "");
      else mark.removeAttribute("role");
      box.appendChild(tapTip(mark, said, "site-tip"));
    }
    return box;
  };

  // The song's harmony, one box (the spec's 2A), "Harmony": a chip a progression (``progs``: { text, said, go, tags }),
  // pressed, your songs that play it; each of its colours a tag at its end (``tags``: { text, title, said, go }), a
  // button of its own beside it (never a button in a button: the two in one ``span.prog-pair``, drawn as one chip),
  // pressed, your songs with that colour; then a chip a colour no progression carries (``colours``, the same shape); then
  // Similar songs (``similar``: { said, go }), where the page found any (library.js ``similar``), last. Four
  // progressions shown, those with a tag first (each group in the song's order) and never hidden, the rest one press
  // away ("+2"); a long string of numerals is cut short in its chip (card.css, ``prog-text``), the whole of it in its
  // tooltip and for a screen reader. Nothing in it: null.
  const PROGS_SHOWN = 4;
  const chip = (cls, text, title, said, go) => {
    const b = el("button", cls);
    b.type = "button";
    b.append(glyph("search"), el("span", "prog-text", String(text)));
    b.title = String(title || text);
    b.setAttribute("aria-label", String(said || text));
    b.addEventListener("click", go);
    return b;
  };
  const harmony = (parts) => {
    const p = parts || {};
    const progs = listOf(p.progs).filter((x) => x && x.text);
    const hues = listOf(p.colours).filter((c) => c && c.text);
    if (!progs.length && !hues.length && !p.similar) return null;
    const box = el("div", "harmony");
    const label = el("p", "card-label", "Harmony");
    if (progs.length) label.title = "Find songs that play one";
    box.appendChild(label);
    const row = el("div", "progs");
    const tagsOf = (x) => listOf(x.tags).filter((t) => t && t.text);
    const tagged = progs.filter((x) => tagsOf(x).length);
    const ordered = tagged.concat(progs.filter((x) => !tagsOf(x).length));
    const chips = ordered.map((x) => {
      const go = chip("prog", x.text, x.said, x.said, x.go);
      const tags = tagsOf(x);
      if (!tags.length) return row.appendChild(go);
      const pair = el("span", "prog-pair");
      pair.appendChild(go);
      for (const t of tags) {
        const tag = el("button", "ctag");
        tag.type = "button";
        tag.appendChild(el("span", "ctag-text", String(t.text)));
        tag.title = String(t.title || t.text);
        tag.setAttribute("aria-label", String(t.said || t.text));
        tag.addEventListener("click", t.go);
        pair.appendChild(tag);
      }
      return row.appendChild(pair);
    });
    const rest = chips.slice(Math.max(PROGS_SHOWN, tagged.length));
    if (rest.length) {
      for (const c of rest) c.hidden = true;
      const more = el("button", "progs-more", "+" + rest.length);
      more.type = "button";
      more.setAttribute("aria-label", "Show " + rest.length + " more");
      more.addEventListener("click", () => {
        for (const c of rest) c.hidden = false;
        more.remove();
        rest[0].focus();
      });
      row.appendChild(more);
    }
    for (const c of hues) row.appendChild(chip("prog colour", c.text, c.title, c.said, c.go));
    if (p.similar) {
      row.appendChild(chip("prog similar", "Similar songs", "Your songs whose chord steps are most like this one's",
        p.similar.said, p.similar.go));
    }
    box.appendChild(row);
    return box;
  };
  // Under a progression's or a colour's filter, the band at the card's top (the spec's 2A): its ``label`` ("Axis in
  // this song", "In this song"), then a line each (``lines``: { text, parts }), its words (a progression's numerals as
  // the song plays them, and its catalogue name) and its parts (``parts``: { name, href, said }), each a part chip
  // that opens the sheet there; one with no ``href`` (the song has no sheet page) its name as text; a long name cut
  // short, whole in its tooltip. A line with no words has no paragraph for them. None: null.
  const band = (parts) => {
    const p = parts || {};
    const lines = listOf(p.lines).filter((l) => l && listOf(l.parts).length);
    if (!lines.length) return null;
    const box = el("div", "band");
    box.appendChild(el("p", "card-label band-label", p.label));
    for (const l of lines) {
      const line = box.appendChild(el("div", "band-line"));
      if (l.text) line.appendChild(el("p", "band-prog", l.text));
      const row = line.appendChild(el("div", "band-parts"));
      for (const part of listOf(l.parts)) {
        const node = el(part.href ? "a" : "span", "part sm");
        node.appendChild(el("span", "part-text", part.name));  // cut with an ellipsis (card.css), whole in its title
        node.title = String(part.name);
        node.dir = "auto";
        if (part.href) {
          node.setAttribute("href", String(part.href));
          node.setAttribute("aria-label", String(part.said));
        }
        row.appendChild(node);
      }
    }
    return box;
  };
  // Where else to find it (``groups``: { heading, links }, those with links alone): links that leave caracole.
  const findElsewhere = (groups) => {
    const shown = listOf(groups).filter((g) => g && listOf(g.links).some((x) => x && x.href));
    if (!shown.length) return null;
    const box = el("div", "find-elsewhere");
    box.appendChild(el("p", "card-label", "Elsewhere"));
    for (const g of shown) {
      const group = el("div", "row-group");
      group.appendChild(el("p", "subhead", String(g.heading)));
      const line = el("div", "actions");
      for (const x of listOf(g.links).filter((y) => y && y.href)) line.appendChild(link(x, "btn small", true));
      group.appendChild(line);
      box.appendChild(group);
    }
    return box;
  };
  // Whether the song's sheet tile's drawer offers ``url``, a LaCuerda sheet, its own Use (lacuerdaRows):
  // a sheet tile, no UG [pin] over it, and that page among the LaCuerda sheets caracole met, not the one kept. Where it
  // does, the drawer is the one way to keep it (the owner's ask of 2026-12-01: never two side by side).
  const lacuerdaInDrawer = (s, url) => {
    if (!url) return false;
    const primary = listOf(s.files).find((f) => f && typeof f.name === "string" && f.href && f.primary) || null;
    if (!primary || !(HUMAN.test(primary.name) || AUTO.test(primary.name))) return false;
    if (s.versions && s.versions.pinned) return false;
    return listOf(s.lacuerdaVersions).some((x) => x && typeof x === "object" && !x.sheet && String(x.href) === url);
  };
  return { plays, aimSheet, sheetPage, opensHere, tiles, siteTiles, sites: sitesOf, harmony, band, findElsewhere,
    lacuerdaInDrawer, recordingSays };
};
