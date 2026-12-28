// The Sites tab (sites.py gives its data, the page's "sites"): each website caracole reads, in the song card's style
// (tiles.css), a box of rows for each thing a site gives (GROUPS: the owner's pick of 2026-12-01), the same at every
// width. A row says what the site is, what your library keeps from it and its status; pressed, it opens under itself
// to why its status is what it is, and its facts, a row each, its name left and its value right: what your library
// keeps, its catalogue and how far it has been read, the last nightly run's requests, caracole's pace and its last
// request; then the site's terms, and, folded, robots.txt in words (the closed paths worth naming). The phone's data
// (android/server's SitesTab) is of its own records and has no run: its "lookups" (what it sent each site today and in
// the last hour) stand for the run there and in the head, and each catalogue's "fresh" says when its newest listing is
// from; neither is in the computer's data, so neither is drawn there. Drawn once, from the page's data alone: in the
// file read from disk as when served, it asks nothing of anyone. Every text is put in with textContent.
(() => {
  "use strict";
  const byId = (id) => document.getElementById(id);
  const panel = byId("sites");
  if (!panel) return;
  let data;
  try {
    data = JSON.parse(byId("songs").textContent);
  } catch (err) {
    return;
  }
  const sites = data && data.sites && typeof data.sites === "object" ? data.sites : null;
  if (!sites) return;
  const listOf = (value) => (Array.isArray(value) ? value : []);
  const kit = typeof caracoleRows === "function" ? caracoleRows(data.icons && typeof data.icons === "object"
    ? data.icons : {}) : null;
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  };
  const number = (n) => Number(n || 0).toLocaleString("en-US");
  // A big count in a pill: 1.92 M, 642k.
  const short = (n) => {
    const v = Number(n || 0);
    if (v >= 1e6) return (v / 1e6).toFixed(2).replace(/\.?0+$/, "") + " M";
    return v >= 1e4 ? Math.round(v / 1e3) + "k" : number(v);
  };
  const share = (part, whole) => (whole ? Math.round((100 * part) / whole) : 0);
  const meter = (done, of, cls, label) => {
    const bar = el("span", "meter" + (cls ? " " + cls : ""));
    bar.setAttribute("role", "img");
    bar.setAttribute("aria-label", label);
    bar.title = label;
    const fill = el("span");
    fill.style.width = Math.min(100, Math.max(done ? 2 : 0, share(done, of))) + "%";
    bar.append(fill);
    return bar;
  };
  const words = (...parts) => parts.filter(Boolean).join(" · ");

  const totals = sites.totals || {};
  const run = sites.run;
  // A phone's data (android/server's SitesTab) has no run: its "lookups" say what it sent each site itself.
  const sent = sites.lookups && typeof sites.lookups === "object" ? sites.lookups : null;
  const head = el("div", "sites-head");
  head.append(el("h2", "", "Sites"), " ", el("p", "", words(number(totals.sites) + " sites",
    short(totals.indexed) + " songs catalogued", number(totals.kept) + " kept from them",
    sent ? number(sent.today) + (Number(sent.today) === 1 ? " request today" : " requests today")
      : !run || !run.started ? "No run yet"
        : run.finished ? "Last run " + run.started + " – " + run.finished + " · " + number(run.requests) + " requests"
          : "Running since " + run.started + " · " + number(run.requests) + " requests so far")));

  // The groups, by what each site gives, a site under its main one (UG's sheets, not its text tabs); one the
  // groups don't name under "Other", last.
  const GROUPS = [["Chord sheets", ["ug", "lacuerda", "ireal"]], ["Tabs", ["gtptabs", "harptabs", "gametabs"]],
    ["Lyrics", ["lrclib", "megalobiz", "azlyrics"]], ["Audio", ["youtube"]]];
  const groupOf = (key) => {
    const found = GROUPS.find(([, keys]) => keys.indexOf(key) >= 0);
    return found ? found[0] : "Other";
  };
  const groups = new Map(GROUPS.map(([name]) => [name, []]).concat([["Other", []]]));
  const glyph = (name) => (kit ? kit.glyph(name) : el("span"));
  const chevron = () => {
    const mark = el("span", "site-chev");
    mark.appendChild(glyph("chevron"));
    return mark;
  };
  // A button that opens what is under it.
  const opens = (button, box) => {
    button.type = "button";
    button.setAttribute("aria-controls", box.id);
    button.setAttribute("aria-expanded", "false");
    box.hidden = true;
    button.addEventListener("click", () => {
      box.hidden = !box.hidden;
      button.setAttribute("aria-expanded", String(!box.hidden));
    });
  };
  // A fact: its name, its value, what more there is to say of it, and how much of something it is.
  const fact = (name, value, more, bar) => {
    const row = el("div");
    const dd = el("dd", "", value);
    for (const line of listOf(more).filter(Boolean)) dd.append(" ", el("small", "", line));
    if (bar) dd.append(bar);
    row.append(el("dt", "", name), dd);
    return row;
  };
  const keptFact = (s) => {
    const kept = s.kept || {};
    return fact("In your library", number(kept.count) + " " + String(kept.unit || ""),
      [share(kept.songs, sites.songs) + "% of your songs", kept.detail]);
  };
  const indexedFact = (s) => {
    if (!s.indexed) return fact("Catalogued", s.asked || "—");
    const read = s.progress ? number(s.progress.done) + " of " + number(s.progress.of) + " " + s.progress.what : "";
    return fact("Catalogued", number(s.indexed.songs) + " " + String(s.indexed.unit || ""),
      [s.indexed.detail, s.fresh ? "Newest listing from " + s.fresh : "", read],
      read ? meter(s.progress.done, s.progress.of, "index", read) : null);
  };
  // A phone's: what it sent the site today, and of a lookup's hour, how much of it its lookups spent.
  const sentFact = (s) => {
    const l = s.lookups;
    if (!l || typeof l !== "object") return fact("Asked", "—");
    if (l.hour === null || l.hour === undefined || !l.perHour) {
      return fact("Asked", number(l.today) + " today", [l.unit]);
    }
    const hour = number(l.hour) + " of " + number(l.perHour) + " in the last hour";
    return fact("Asked", number(l.today) + " today", [hour], meter(l.hour, l.perHour, "", hour));
  };
  const runFact = (s) => {
    if (sent) return sentFact(s);
    if (!s.night) return fact("Last run", run && run.started ? "—" : "None yet");
    if (s.night.budget === null) return fact("Last run", number(s.night.used) + " " + s.night.unit);  // no budget
    const used = number(s.night.used) + " of " + number(s.night.budget) + " " + s.night.unit;
    return fact("Last run", used, [], meter(s.night.used, s.night.budget, "", used));
  };
  // What the site's robots.txt closes, folded: in words, the paths, and the site's own number of the rest.
  const robotsOf = (s) => {
    const robots = s.robots || {};
    const paths = listOf(robots.paths);
    const box = el("div", "card-rows site-robots");
    const go = el("button", "card-row");
    const named = el("span", "tile-words");
    named.append(el("span", "row-name", "What it asks us not to read"), " ",
      el("span", "site-role", paths.length ? paths.map(([, said]) => said).join(", ") : "nothing"));
    go.append(named, chevron());
    const closed = el("div", "site-closed");
    closed.id = "site-robots-" + s.key;
    closed.append(el("p", "", robots.text));
    if (paths.length) {
      const list = el("p", "site-paths");
      for (const [path, said] of paths) {
        const code = el("code", "", path);
        code.title = said;
        list.append(code, " ");
      }
      if (robots.more) list.append(el("span", "more", "and " + number(robots.more) + " more"));
      closed.append(list);
    }
    opens(go, closed);
    box.append(go, closed);
    return box;
  };

  for (const s of listOf(sites.list)) {
    if (!s || typeof s.key !== "string") continue;
    const status = s.status || {};
    const wrap = el("div", "site" + (status.state === "off" ? " is-off" : ""));
    const line = el("button", "card-row site-line");
    line.dataset.site = s.key;
    const icon = el("span", "row-ico");
    const mark = kit ? kit.sourceMark(s.key) : null;
    if (mark) {
      mark.setAttribute("alt", "");  // the name beside it says which
      mark.removeAttribute("title");
      mark.setAttribute("aria-hidden", "true");
      icon.append(mark);
    }
    const names = el("span", "tile-words");
    names.append(el("span", "row-name", s.name), " ", el("span", "site-role", s.role));
    const kept = s.kept || {};
    const end = el("span", "site-end");
    const badge = el("span", "site-status " + String(status.state || "ok"), status.label || "OK");
    if (status.detail) badge.title = status.detail;
    end.append(el("span", "site-kept", number(kept.count) + " " + String(kept.unit || "")), " ", badge);
    line.append(icon, names, end, chevron());

    const more = el("div", "site-more");
    more.id = "site-more-" + s.key;
    more.setAttribute("role", "region");
    more.setAttribute("aria-label", String(s.name) + ": details");
    const facts = el("dl", "site-facts");
    if (status.detail) {  // why, first: it can be sentences, under its name then
      const why = fact(status.label, status.detail);
      why.className = "said";
      facts.append(why);
    }
    facts.append(keptFact(s), indexedFact(s), runFact(s));
    facts.append(fact("Pace", s.pace), fact("Last request", s.last || "None yet"));
    more.append(facts);
    if (s.terms) more.append(el("p", "terms", s.terms));
    more.append(robotsOf(s));
    opens(line, more);
    wrap.append(line, more);
    groups.get(groupOf(s.key)).push(wrap);
  }
  let n = 0;
  const boxes = [];
  for (const [name, lines] of groups) {
    if (!lines.length) continue;
    const group = el("section", "card-sect");
    const heading = el("h3", "card-label", name);
    heading.id = "site-group-" + n++;
    group.setAttribute("aria-labelledby", heading.id);
    const box = el("div", "card-rows");
    box.append(...lines);
    group.append(heading, box);
    boxes.push(group);
  }
  panel.replaceChildren(head, ...boxes);
})();
