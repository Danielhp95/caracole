// What an update, or a newer file of the site catalogues, leaves to do (the owner's pick 5D of 2026-12-28): a card over
// the search box, a row each, which covers nothing and stays until each is done or put away with Not now. The served
// page's alone, asked by its data's server:
//   server.redraw      the sheets are in an older design (pages_design.py, the phone's PagesDesign): how many (sheets).
//                      Redraw posts /pages/redraw (web/pages_routes.py, the phone's PagesRoutes);
//   server.catalogues  a newer file is out, the phone's alone (CataloguesCheck.toSay): its day and size (said, "1 Dec ·
//                      52 MB"). Download is the app's link, which asks about a metered network itself (CataloguesFlow).
// A row whose job waits or runs says how far it has got over a bar of its own, so two are seen side by side, whoever
// asked for it and wherever: library.js follows it ("caracole:job"), those the page found running (server.jobs) too. An
// end is said at the foot (message.js), with the Journal: done, its row leaves; else it is offered again. Ends heard
// in one answer, or while the page is out of sight, are said together. The catalogues' first download (Getting
// started's) has no row, only that end.
(() => {
  "use strict";
  const view = document.getElementById("library-view");
  const foot = window.caracoleMessage;
  const library = window.caracoleLibrary;
  let data;
  try {
    data = JSON.parse(document.getElementById("songs").textContent);
  } catch (err) {
    return;
  }
  const server = data.server && typeof data.server === "object" ? data.server : null;
  if (!server || !view || !foot || !library) return;
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text) node.textContent = text;
    return node;
  };
  const asked = (name) => (server[name] && typeof server[name] === "object" ? server[name] : null);
  const sheets = asked("redraw") ? Math.floor(Number(server.redraw.sheets)) || 0 : 0;
  const newer = asked("catalogues") ? String(server.catalogues.said || "") : "";
  const wordsOf = (job) => String((job.line && job.line.text) || "Starting");
  const redraw = el("button", "btn small edge", "Redraw");
  redraw.type = "button";
  const download = el("a", "btn small edge", "Download");
  download.href = "/app/catalogues";
  // Each: whether it is asked (``offer``), its name, its line at rest and as its job goes, and the button that starts it.
  const rows = {
    redraw: { offer: sheets > 0, act: redraw, rest: "New design · no data used",
              name: "Redraw " + (sheets > 1 ? sheets.toLocaleString("en-US") + " sheets" : sheets ? "your sheet" : "your sheets"),
              going: (job) => (job.count ? job.count + " · no data used" : wordsOf(job)) },
    catalogues: { offer: Boolean(newer), act: download, rest: newer, name: "Newer site catalogues", going: wordsOf },
  };
  const card = el("section", "after");
  card.id = "after";
  card.setAttribute("aria-labelledby", "after-head");
  const head = el("h2");
  head.id = "after-head";
  const no = el("button", "btn small edge after-no", "Not now");
  no.type = "button";
  const top = el("div", "after-top");
  top.append(head, no);
  card.append(top);
  for (const [what, row] of Object.entries(rows)) {
    row.node = el("div", "after-row");
    row.node.dataset.what = what;
    row.said = el("span", "after-said");
    row.bar = el("span", "how-far");
    row.bar.setAttribute("aria-hidden", "true");  // its words say it
    row.bar.append(el("i"));
    const words = el("div", "after-words");
    words.append(el("b", "after-name", row.name), row.said, row.bar);
    row.node.append(words, row.act);
  }
  // The card as things are now: a row for each that is asked or has its job, none and no card. A view that brings no
  // row and takes none leaves them in place, a press or a screen reader on one of them too. The focus, where what had
  // it left, goes to its row's line, else to the songs.
  const draw = () => {
    const had = card.contains(document.activeElement) ? document.activeElement : null;
    const shown = Object.values(rows).filter((row) => row.offer || (row.job && row !== rows.catalogues));
    for (const row of shown) {
      const job = row.job;
      row.said.textContent = job ? row.going(job) : row.rest;
      row.act.hidden = Boolean(job);
      row.bar.hidden = !job;
      const step = (job && Array.isArray(job.steps) && job.steps[0]) || {};
      const counts = Number(step.total) > 0;
      row.bar.classList.toggle("moving", !counts);
      row.bar.firstElementChild.style.width = counts
        ? Math.round(Math.min(1, Number(step.done) / Number(step.total) || 0) * 100) + "%" : "";
    }
    no.hidden = shown.every((row) => row.job);
    head.textContent = sheets || shown.length > 1 ? "After the update"
      : shown[0] === rows.catalogues ? "New to download" : "Your sheets";
    const nodes = [top, ...shown.map((row) => row.node)];
    if (nodes.length !== card.children.length || nodes.some((node, i) => node !== card.children[i])) {
      card.replaceChildren(...nodes);
    }
    if (!shown.length) card.remove();
    else if (!card.isConnected) view.prepend(card);
    if (!had || had === document.activeElement) return;
    const row = shown.find((r) => r.node.contains(had));
    if (row && !had.hidden) had.focus({ preventScroll: true });
    else library.focusOn(row ? row.said : document.getElementById("list"));
  };
  const ended = new Set();  // the jobs whose end was said
  let ends = [];  // the ends no one has seen yet, each its row's
  const sayEnds = () => {
    if (!ends.length) return;
    const words = ends.map((end, i) => end.words + (i < ends.length - 1 && !/[.!?…]$/.test(end.words) ? "." : "")).join(" ");
    foot.say(words, "Journal", "#tab=requests" + (ends.length > 1 ? "" : "&job=" + ends[0].id));
    for (const end of ends) end.row.end = words;
    if (!document.hidden) ends = [];
  };
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) ends = [];
  });
  document.addEventListener("caracole:job", (e) => {
    const job = e.detail;
    const row = job && Object.hasOwn(rows, job.kind) ? rows[job.kind] : null;
    if (!row || ended.has(Number(job.id))) return;
    if (job.state === "queued" || job.state === "running") {
      row.job = job;
      ends = ends.filter((end) => end.row !== row);
      foot.unsay(row.end);  // why the one before came to nothing: it goes again
    } else {
      ended.add(Number(job.id));
      if (row.job && Number(row.job.id) === Number(job.id)) row.job = null;
      if (job.state === "done" && !(job.line && job.line.tone === "waiting")) {  // waiting: a stop, a metered network
        row.offer = false;
        if (row === rows.catalogues && window.caracoleStart) window.caracoleStart.done("catalogues");
      }
      ends.push({ row, words: wordsOf(job), id: Number(job.id) });
      queueMicrotask(sayEnds);
    }
    draw();
  });
  const post = (button, path, answered) => {
    button.disabled = true;
    fetch(path, { method: "POST", body: new URLSearchParams({ csrf: String(server.csrf || "") }),
                  headers: { Accept: "application/json" } })
      .then((r) => r.json().catch(() => null).then((answer) => {
        if (r.ok) answered(answer || {});
        else foot.say(String((answer && answer.error) || "The answer wasn't taken (" + r.status + ")."));
      }))
      .catch(() => foot.say("The answer couldn't be sent. Reload the page."))
      .then(() => { button.disabled = false; });
  };
  redraw.addEventListener("click", () => post(redraw, "/pages/redraw", (answer) => {
    if (answer.job) library.track(answer.job, { quiet: true });
  }));
  no.addEventListener("click", () => post(no, "/pages/not-now", () => {
    for (const row of Object.values(rows)) if (!row.job) row.offer = false;
    draw();
    foot.say(sheets && server.redraw.here !== "phone" ? "Not now: your sheets keep their design."
      : "Not now. You can still do it in Settings.");
  }));
  draw();
  for (const job of Array.isArray(server.jobs) ? server.jobs : []) {
    if (job && Object.hasOwn(rows, job.kind)) library.track(job, { quiet: true, found: true });
  }
})();
