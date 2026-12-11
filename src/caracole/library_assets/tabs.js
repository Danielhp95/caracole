// The page's tabs: body.html's tablist in the masthead, Library, Songbooks, Sites and, served, Requests, then on
// caracole serve's page Sync, the last (the phone's page has none: its sync is a sheet, sync.js). Each is a button of
// the tablist whose id is "tab-NAME" and whose aria-controls names its panel; the first, the library, is the page as
// it opens. A tab put in body.html is one more here, with no change to this script.
// The address says which shows: #tab=NAME, none for the first, beside the library's own words. A tab clicked, or
// reached with the tablist's own keys (← → Home End, the focus roving with them), shows its panel and hides the
// others; so does a link to this page whose address names a tab (#tab=requests&job=4: a request line's Details, the
// list of requests'), which leaves the page where it is, and Back or Forward to an address that names another one
// (or none: the library). Every script that draws a tab hears it shown ("caracole:tab": its name, the one before,
// and the words of the address that asked for it, as requests.js reads job=N), and may show one itself
// (window.caracoleTabs.show, which says whether it took the step out of the library back: true, a popstate on its way).
// Back: leaving the library for another tab is a step of the browser's history, an entry of this script's own
// ({ tab: 1 }, with search mode's count beside it while body.search-mode is on: one more of its steps), so Back
// returns to the library; between the other tabs each replaces the one before, and the library's tab pressed (or
// reached with the keys, or the library shown by a script or a link) while that step is there takes it back
// (history.back()) rather than adding another. An address that names a tab, as the page opens or with Back or
// Forward, shows it with no step; a browser that refuses the step (a local file's) changes the tab all the same.
// Every address written in place keeps the entry's state.
(() => {
  "use strict";
  const list = document.querySelector(".masthead .tabs[role=tablist]");
  if (!list) return;
  const tabs = Array.from(list.querySelectorAll("[role=tab]")).filter((tab) => /^tab-./.test(tab.id));
  if (!tabs.length) return;
  const nameOf = (tab) => tab.id.slice("tab-".length);
  const names = tabs.map(nameOf);
  const first = names[0];
  const panelOf = (tab) => document.getElementById(tab.getAttribute("aria-controls") || "");
  const words = (hash) => {
    try {
      return new URLSearchParams(String(hash || "").replace(/^#/, ""));
    } catch (err) {
      return new URLSearchParams();  // a malformed address: no words
    }
  };
  const named = (params) => (names.indexOf(params.get("tab")) >= 0 ? params.get("tab") : first);
  // A row that scrolls sideways (a phone's) ends in a fade while more of it lies past its trailing edge
  // (data-more="end", library.css's mask), none at its end or where the tabs fit.
  const fade = () => {
    if (list.scrollLeft + list.clientWidth < list.scrollWidth - 1) list.dataset.more = "end";
    else delete list.dataset.more;
  };
  // The tab in use whole, between the row's left and its right less the fade (the last tab: the right itself, the row's
  // end having none), by the row's own scroll alone: scrollIntoView would move the page.
  const inView = (tab) => {
    if (!tab || list.scrollWidth <= list.clientWidth) return;
    const row = list.getBoundingClientRect();
    const box = tab.getBoundingClientRect();
    const edge = tab === tabs[tabs.length - 1]
      ? 0 : parseFloat(getComputedStyle(list).getPropertyValue("--tabs-fade")) || 0;
    if (box.left < row.left) list.scrollLeft += box.left - row.left;
    else if (box.right > row.right - edge) list.scrollLeft += box.right - (row.right - edge);
  };
  // Where the row's edge, at rest, would fall on the next tab's padding (or its first few pixels of letters), the fade
  // would show nothing that says the row scrolls: every tab before it gives up as much of its padding as brings
  // NEXT_SEEN px of its letters into the row (--tab-pad, library.css), down to PAD_LEAST px; never its height.
  const NEXT_SEEN = 12;
  const PAD_LEAST = 4;
  const roomForNext = () => {
    list.style.removeProperty("--tab-pad");
    if (list.scrollWidth <= list.clientWidth + 1) return;
    const row = list.getBoundingClientRect();
    const at = (tab) => tab.getBoundingClientRect().left - row.left + list.scrollLeft;  // from the row's start
    const k = tabs.findIndex((tab) => at(tab) + tab.getBoundingClientRect().width > list.clientWidth + 0.5);
    if (k <= 0) return;
    const pad = parseFloat(getComputedStyle(tabs[k]).paddingLeft) || 0;
    const need = at(tabs[k]) + pad + NEXT_SEEN - list.clientWidth;
    if (need <= 0) return;
    const less = Math.ceil(need / (2 * k + 1));  // each tab before it both sides, and its own leading side
    if (pad - less >= PAD_LEAST) list.style.setProperty("--tab-pad", pad - less + "px");
  };
  list.addEventListener("scroll", fade, { passive: true });
  if (typeof ResizeObserver === "function") {
    const watch = new ResizeObserver(() => {
      roomForNext();
      inView(tabs.find((tab) => tab.getAttribute("aria-selected") === "true"));
      fade();
    });
    watch.observe(list);
    for (const tab of tabs) watch.observe(tab);  // a count that grows (songbooks, requests) widens its tab
  }
  let current = "";
  let fromLibrary = false;  // the step this script took out of the library is the one before this entry
  let refocus = false;  // the library's tab takes the focus once Back shows it (its keys asked for it)
  // ``how``: "push", a step out of the library (an entry of this script's own, marked ``tab``); else in place.
  const save = (how) => {
    const params = words(location.hash);
    params.delete("tab");
    if (current !== first) params.set("tab", current);
    const url = "#" + params.toString();
    if (how === "push") {
      const entry = { tab: 1 };
      if (document.body.classList.contains("search-mode")) {
        entry.search = (Number(history.state && history.state.search) || 0) + 1;
      }
      try {
        history.pushState(entry, "", url);
        fromLibrary = true;
        return;
      } catch (err) {
        // A browser that refuses the step (a local file's): the tab changes in place, with none to go back to.
      }
    }
    try {
      history.replaceState(history.state, "", url);
    } catch (err) {
      // Some browsers refuse this for local files: the page works the same.
    }
  };
  // ``options``: ``focus``, the tab takes the focus (its keys); ``words``, the address that asked for it; ``pop``,
  // Back or Forward showed it, and ``load``, the page opened at it: no step either way.
  // The library shown by a script or a link while the step out of it is there (songbooks.js's + New songbook, from the
  // Songbooks tab): that step is taken back (back()), as the library's tab takes it, so that no second entry of the
  // library is left for Back to land on; the library shows at once all the same, so that what the script does next
  // (Select, its name field) is there, and popstate, finding it shown, shows nothing again. It returns whether it took
  // that step back (history.back() on its way: a popstate follows), so a script may wait for Back to land
  // (library.js's showStatus, a count's link in the Journal).
  const show = (name, options) => {
    const opts = options || {};
    const to = names.indexOf(name) >= 0 ? name : first;
    const stepBack = to === first && !opts.pop && !opts.load && back(false);
    for (const tab of tabs) {
      const on = nameOf(tab) === to;
      tab.setAttribute("aria-selected", String(on));
      tab.tabIndex = on ? 0 : -1;
      const panel = panelOf(tab);
      if (panel) panel.hidden = !on;
    }
    document.body.dataset.tab = to;
    const from = current;
    current = to;
    if (!stepBack) save(from === first && to !== first && !opts.pop && !opts.load ? "push" : "replace");
    if (to === first) fromLibrary = false;  // back in the library however it came: no step of it to take back
    if (opts.focus) tabs[names.indexOf(to)].focus({ preventScroll: true });
    inView(tabs[names.indexOf(to)]);
    fade();
    document.dispatchEvent(new CustomEvent("caracole:tab", { detail: { name: to, from, words: opts.words || null } }));
    return stepBack;
  };
  // The library's tab while the step out of it is there: that step taken back, and nothing else (popstate shows it).
  // Pressed again before Back is heard (a double click), it is the same Back: a second would leave the page.
  let backing = false;
  const back = (focus) => {
    if (backing) {
      refocus = refocus || Boolean(focus);
      return true;
    }
    if (!fromLibrary || current === first) return false;
    backing = true;
    refocus = Boolean(focus);
    try {
      history.back();
    } catch (err) {
      backing = false;  // no Back on its way: the next press may ask again
      return false;
    }
    return true;
  };
  for (const tab of tabs) {
    tab.addEventListener("click", () => {
      if (nameOf(tab) === first && back(false)) return;
      show(nameOf(tab));
    });
  }
  list.addEventListener("keydown", (e) => {
    const at = tabs.indexOf(document.activeElement);
    if (at < 0) return;
    const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    const to = step ? (at + step + tabs.length) % tabs.length : e.key === "Home" ? 0 : e.key === "End"
      ? tabs.length - 1 : -1;
    if (to < 0) return;
    e.preventDefault();
    if (names[to] === first && back(true)) return;
    show(names[to], { focus: true });
  });
  // A link to this very page that names a tab: that tab, the page staying where it is (a link to open in another
  // tab or window goes there, as any link does).
  document.addEventListener("click", (e) => {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const a = e.target instanceof Element ? e.target.closest("a[href]") : null;
    if (!a || (a.target && a.target !== "_self")) return;
    if (a.origin !== location.origin || a.pathname !== location.pathname || a.search !== location.search) return;
    const params = words(a.hash);
    if (names.indexOf(params.get("tab")) < 0) return;
    e.preventDefault();
    show(params.get("tab"), { words: params });
  });
  // Back or Forward: the address's tab, and whether this entry is the step out of the library (its own marker, so
  // Forward to it makes the library's tab Back again).
  window.addEventListener("popstate", () => {
    backing = false;
    const focus = refocus;
    refocus = false;
    const params = words(location.hash);
    if (named(params) !== current) show(named(params), { words: params, pop: true, focus });
    fromLibrary = named(params) !== first && Boolean(history.state && history.state.tab);
  });
  window.caracoleTabs = Object.freeze({
    show,
    current: () => current,
    names: names.slice(),
  });
  show(named(words(location.hash)), { words: words(location.hash), load: true });
})();
