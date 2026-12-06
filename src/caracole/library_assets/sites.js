// The Sites tab (sites.py gives its data, the page's "sites"): each website caracole reads, a line a site, under a
// heading of what it gives (GROUPS: the owner's pick of 2026-12-01, the columns' header once at the top). A line says
// what its index holds, what your library keeps from it, the last nightly run's requests and its status; pressed, it
// opens under itself to robots.txt in words (the closed paths worth naming, each with what it closes), the site's
// terms, how far its index has got, caracole's pace and its last request. The phone's data (android/server's
// SitesTab) is of its own records and has no run: its "lookups" (what it sent each site today and in the last hour)
// stand in the run's column and the head, and each catalogue's "fresh" says when its newest listing is from; neither
// is in the computer's data, so neither is drawn there. Drawn once, from the page's data alone: in the file read from
// disk as when served, it asks nothing of anyone. Every text is put in with textContent.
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
  // "<b>1,284</b> words": a figure and its unit.
  const figure = (parent, n, unit) => {
    parent.append(el("b", "", number(n)), " " + String(unit || ""));
    return parent;
  };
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
  const pill = (parent, parts) => {
    const p = el("span", "stat");
    for (const part of parts) p.append(typeof part === "string" ? part : el("b", "", part.b));
    parent.append(p);
  };

  const head = el("div", "sites-head");
  head.append(el("h2", "", "Sites"));
  const totals = sites.totals || {};
  pill(head, [{ b: number(totals.sites) }, " sites"]);
  pill(head, [{ b: short(totals.indexed) }, " songs catalogued"]);
  pill(head, [{ b: number(totals.kept) }, " kept from them"]);
  const run = sites.run;
  // A phone's data (android/server's SitesTab) has no run: its "lookups" say what it sent each site itself.
  const sent = sites.lookups && typeof sites.lookups === "object" ? sites.lookups : null;
  if (sent) {
    pill(head, [{ b: number(sent.today) }, Number(sent.today) === 1 ? " request today" : " requests today"]);
  } else if (run && run.started) {
    pill(head, run.finished ? ["Last run ", { b: run.started + " – " + run.finished }, " · ", { b: number(run.requests) },
      " requests"] : ["Running since ", { b: run.started }, " · ", { b: number(run.requests) }, " requests so far"]);
  } else {
    pill(head, ["No run yet"]);
  }

  // The table's groups, by what each site gives, a site under its main one (UG's sheets, not its text tabs); one the
  // groups don't name under "Other", last. Each a group of lines named by its heading, the columns' header's look.
  const GROUPS = [["Chord sheets", ["ug", "lacuerda", "ireal"]], ["Tabs", ["gtptabs", "harptabs", "gametabs"]],
    ["Lyrics", ["lrclib", "megalobiz", "azlyrics"]], ["Scores", ["musescore"]], ["Audio", ["youtube"]]];
  const groupOf = (key) => {
    const found = GROUPS.find(([, keys]) => keys.indexOf(key) >= 0);
    return found ? found[0] : "Other";
  };
  const groups = new Map(GROUPS.map(([name]) => [name, []]).concat([["Other", []]]));
  const ledger = el("div", "ledger");
  const columns = el("div", "site-row head");
  columns.setAttribute("aria-hidden", "true");
  const asked = sent ? "Requests" : "Last run";
  for (const name of ["Site", "Catalogued", "In your library", asked, "Status", ""]) columns.append(el("span", "", name));
  ledger.append(columns);

  const indexedCell = (s, cls) => {
    const cell = el("span", cls);
    if (s.indexed) {
      figure(cell, s.indexed.songs, s.indexed.unit);
      if (s.fresh) cell.append(el("small", "", "as of " + s.fresh));
      if (s.progress) {
        cell.append(meter(s.progress.done, s.progress.of, "index",
          number(s.progress.done) + " of " + number(s.progress.of) + " " + s.progress.what));
      }
    } else {
      cell.append(el("span", "none", s.asked || "—"));
    }
    return cell;
  };
  const keptCell = (s, cls) => {
    const cell = el("span", cls);
    const kept = s.kept || {};
    figure(cell, kept.count, kept.unit);
    cell.append(el("small", "", share(kept.songs, sites.songs) + "% of your songs"));
    return cell;
  };
  // A phone's: what it sent the site today, and of a lookup's hour, how much of it its lookups spent.
  const sentCell = (s, cls) => {
    const cell = el("span", cls);
    const l = s.lookups;
    if (!l || typeof l !== "object") {
      cell.append(el("span", "none", "—"));
      return cell;
    }
    figure(cell, l.today, "today");
    if (l.hour !== null && l.hour !== undefined && l.perHour) {
      const hour = number(l.hour) + " of " + number(l.perHour) + " in the last hour";
      cell.append(meter(l.hour, l.perHour, "", hour), el("small", "", hour));
    } else {
      cell.append(el("small", "", l.unit));
    }
    return cell;
  };
  const nightCell = (s, cls) => {
    if (sent) return sentCell(s, cls);
    const cell = el("span", cls);
    if (s.night && s.night.budget === null) { // a site with no budget: what it was sent, of nothing
      cell.append(el("b", "", number(s.night.used)));
      cell.append(el("small", "", s.night.unit));
    } else if (s.night) {
      cell.append(el("b", "", number(s.night.used) + " / " + number(s.night.budget)));
      cell.append(meter(s.night.used, s.night.budget, "",
        number(s.night.used) + " of " + number(s.night.budget) + " " + s.night.unit));
    } else {
      cell.append(el("span", "none", "—"));
    }
    return cell;
  };

  for (const s of listOf(sites.list)) {
    if (!s || typeof s.key !== "string") continue;
    const status = s.status || {};
    const wrap = el("div", "site" + (status.state === "off" ? " is-off" : ""));
    const line = el("button", "site-row site-line");
    line.type = "button";
    line.dataset.site = s.key;
    line.setAttribute("aria-expanded", "false");
    line.setAttribute("aria-controls", "site-more-" + s.key);
    const id = el("span", "site-id");
    const icon = el("span", "site-icon");
    const mark = kit ? kit.sourceMark(s.key) : null;
    if (mark) {
      mark.setAttribute("alt", "");  // the name beside it says which
      mark.removeAttribute("title");
      mark.setAttribute("aria-hidden", "true");
      icon.append(mark);
    }
    const names = el("span", "site-names");
    names.append(el("span", "site-name", s.name), el("span", "site-role", s.role));
    id.append(icon, names);
    line.append(id, indexedCell(s, "site-cell indexed"), keptCell(s, "site-cell kept"),
      nightCell(s, "site-cell night"));
    const badge = el("span", "badge " + String(status.state || "ok"), status.label || "OK");
    if (status.detail) badge.title = status.detail;
    const chev = el("span", "chev", "⌄");
    chev.setAttribute("aria-hidden", "true");
    line.append(badge, chev);

    const more = el("div", "site-more");
    more.id = "site-more-" + s.key;
    more.setAttribute("role", "region");
    more.setAttribute("aria-label", String(s.name) + ": details");
    more.hidden = true;
    // On a phone the line keeps the site and its status alone: its figures are here.
    const figures = el("dl", "more-figures");
    for (const [name, cell] of [["Catalogued", indexedCell(s, "")], ["In your library", keptCell(s, "")],
      [asked, nightCell(s, "")]]) {
      const row = el("div");
      const dd = el("dd");
      dd.append(cell);
      row.append(el("dt", "", name), dd);
      figures.append(row);
    }
    const robots = s.robots || {};
    const said = el("div", "more-robots");
    const title = el("h3");
    title.append(el("span", "robots-tag", "robots.txt"));
    said.append(title, el("p", "", robots.text));
    const paths = listOf(robots.paths);
    if (paths.length) {
      const closed = el("div", "closed");
      for (const [path, words] of paths) {
        const code = el("code", "", path);
        code.title = words;
        closed.append(code);
      }
      if (robots.more) closed.append(el("span", "more", "and " + number(robots.more) + " more"));
      said.append(closed);
    }
    if (s.terms) said.append(el("p", "terms", s.terms));
    const facts = el("div", "more-facts");
    if (s.indexed && s.indexed.detail) {
      const what = el("div");
      what.append(el("h3", "", "Its catalogue"), el("p", "", s.indexed.detail));
      if (s.fresh) what.append(el("p", "", "Newest listing from " + s.fresh));
      if (s.progress) {
        what.append(el("p", "", number(s.progress.done) + " of " + number(s.progress.of) + " " + s.progress.what),
          meter(s.progress.done, s.progress.of, "index", s.progress.what));
      }
      facts.append(what);
    }
    if (s.kept && s.kept.detail) {
      const kept = el("div");
      kept.append(el("h3", "", "In your library"), el("p", "", s.kept.detail));
      facts.append(kept);
    }
    if (status.detail) {
      const why = el("div");
      why.append(el("h3", "", status.label), el("p", "", status.detail));
      facts.append(why);
    }
    const pace = el("div");
    pace.append(el("h3", "", "Pace"), el("p", "", s.pace));
    const last = el("div");
    last.append(el("h3", "", "Last request"), el("p", "", s.last || "None yet"));
    facts.append(pace, last);
    more.append(figures, said, facts);

    line.addEventListener("click", () => {
      const open = line.getAttribute("aria-expanded") !== "true";
      line.setAttribute("aria-expanded", String(open));
      more.hidden = !open;
    });
    wrap.append(line, more);
    groups.get(groupOf(s.key)).push(wrap);
  }
  let n = 0;
  for (const [name, lines] of groups) {
    if (!lines.length) continue;
    const group = el("div", "site-group");
    const heading = el("h3", "site-group-head", name);
    heading.id = "site-group-" + n++;
    group.setAttribute("role", "group");
    group.setAttribute("aria-labelledby", heading.id);
    group.append(heading, ...lines);
    ledger.append(group);
  }
  panel.replaceChildren(head, ledger);
})();
