(() => {
  "use strict";
  // A page's layers: what a viewer page opens over its sheet (the settings, Aa, a chord's card, the necks' sheet, the
  // versions list, the key list), each one entry of the browser's history while it is open, so that Back, a phone's or
  // the app's, closes the one on top rather than leaving the page. Inlined on every viewer page (sheet.html and a kept
  // version's page, a songbook, a harmonica tab's page) before the page's own script, which calls it. It makes no
  // element of its own and loads nothing: the standard library alone.
  //
  // window.caracoleLayers:
  //   history(back)    the history's side of a page's layers: { sync(count) }. sync(count) says how many
  //                    layers are open now (a count that is no whole number above 0, none: never fewer entries than the
  //                    page's own); at the end of the task (a microtask) the entries above the page's own are made that
  //                    many: history.pushState({ caracoleLayer: n }, "") for each one more (n its depth, 1 for the
  //                    first), with no address (the document's own, which caracole serve's sandbox allows), and
  //                    history.go(-k) for k fewer. A Back that takes k entries off calls back(k): the page closes its k
  //                    top layers and calls sync again (then nothing to do). Forward onto a layer's entry, or the page
  //                    loaded at one (a reload, Back from a page a layer's link opened), goes back to the entry of what
  //                    is open. A go the page asked for (k layers closed, or the page loaded at a layer's entry) takes
  //                    the page's address down with it to the entry it comes to (history.replaceState), so what the
  //                    page wrote there while a layer was open (a key changed with the settings open) stays; after a
  //                    Back the page writes its own (back(k)). A step down to an entry under a layer leaves the page
  //                    scrolled where it is: history.scrollRestoration is "manual" from the first layer's entry on (the
  //                    song scrolled under a layer stays where it is as the layer closes), "auto" again once the page
  //                    is back at its own entry (a reload restores the place). A pushState or a go that throws (a
  //                    browser's history refused on file:) turns it off for good: the layers still open and close, and
  //                    Back leaves the page.
  //                    The ‹, leave(link), layers.js's own: what the page's ‹ (a.back with no data-sheet) does on a
  //                    plain click of one (its own document listener, so a songbook's contents, whose page runs no
  //                    viewer, have it too), the link prevented when it answers true: when the page link names is
  //                    behind(link) and the page can tell its entries (below), the history goes back to it past the
  //                    layers' entries and the page's own (history.go(-(pushed + from + 1)), once a go of ours on its
  //                    way has come: the entry it reached the one counted from), nothing more settled meanwhile. A go
  //                    that throws, or that takes the page nowhere within LEAVE_MS (500) ms (no entry behind in this
  //                    tab: history.length counts those ahead too), follows the link, the layers' history going on as
  //                    before; a page on its way out (beforeunload, pagehide: a slow server's page still to come) waits
  //                    for it. False (the link followed at once) when it isn't behind, the history is off, or the page
  //                    can't tell its entries. The page restored from the browser's cache (pageshow persisted) is the
  //                    page's again.
  //   behind(link)     whether the page link names is the one behind the page's first entry: history.length above 1,
  //                    and the referrer the same page as link.href, origin and path, a folder's "index.html" its
  //                    folder's ("/" and "/index.html" the same), its query and fragment left out (a referrer carries
  //                    no fragment: the library left on a tab or a search is still the library). The referrer is the
  //                    first entry's, kept in the entries' states (a songbook's song is loaded again, and a sandboxed
  //                    page loaded again has none), else document.referrer. A page opened by its address, or from a
  //                    file (which sends no referrer), has none.
  //                    The page's entries: the one a link loaded the page at (a navigation, not a reload, Back or
  //                    Forward) marks its state { caracoleFrom: 0, caracoleReferrer: document.referrer }; an entry the
  //                    page made by its fragment (a songbook's next song, which book.js then loads again) caracoleFrom
  //                    one more than the entry it left, the referrer carried; a layer's entry its page's. An entry it
  //                    couldn't mark, or one marked by none, can't be told: ‹ is its link there.
  //
  //   doubleTap(root, skip, then)
  //                    then(event) on a double tap on root: two clicks within DOUBLE_MS (350) ms and DOUBLE_PX
  //                    (30) px of each other, neither on an element inside what the selector skip matches (a click
  //                    there starts none), a keyboard's click (detail 0) never counting. The sheet viewer's full
  //                    screen, by a double tap beside the song.
  //   MARGIN_SKIP      the selector of what a double tap beside the song skips: the song's own elements (a chord, a
  //                    word, a tab, the title, the facts, the notes, the foot) and every control. The
  //                    sheet viewer passes it as it is, the harmonica tab's page with its own elements added.
  //
  //   SHORT            the media query of a short screen, a phone on its side: (max-height: 499.98px).
  //   autoFull({ handle, idle, changed })
  //                    the short screen's rule, written once for the pages: while SHORT matches, at start and as it
  //                    changes, html's data-full is "auto" (the page in full screen of itself, "on" being the reader's
  //                    own) and handle shown, when idle() says no layer is open, no data-full is set and the reader
  //                    has not ended it; when it stops matching the "auto" is deleted and the handle hidden. changed()
  //                    is called after either. It makes no history entry. Returns { end() }: ends an "auto" (the
  //                    handle's tap, Escape, any layer opened) and keeps it ended until SHORT changes again.
  //
  //   placeUnder(pop, anchor)
  //                    a popover's place under what opens it, measured from the boxes as they are now: pop's
  //                    --pop-top and --pop-left (px, in the page's coordinates: the page's stylesheet sets it absolute
  //                    at them, so that it scrolls with the page) put it UNDER_GAP (6) px under anchor's box, its left
  //                    edge on the anchor's, kept UNDER_EDGE (8) px within the window less the page's rails (the room
  //                    body's padding leaves them: viewer.css's html[data-necks] on the left, html[data-panel] on the
  //                    right) on either side; --pop-room, that room's width, as wide as the stylesheet lets it be;
  //                    --pop-y, its top in the window as it is placed, which the stylesheet's max-height counts, so
  //                    that it ends above the bar (--foot). The versions list's, from 900 px wide. It writes to pop
  //                    alone.
  //
  //   TOOLBAR          the media query from which the bar is a toolbar under the song's title: (min-width: 1200px).
  //   toolbar(bar, head, busy, gliding)
  //                    the bar's place, written once for the pages: { wide, place(), edge(), room(pill, docked), wake() }.
  //                    wide is matchMedia(TOOLBAR). place() puts bar right after head() (the song's header.head: a
  //                    songbook's shown song's own) while wide, in the page's flow, where the page's stylesheet makes
  //                    it a toolbar that sticks to the window's top once the title scrolls away; while narrow, back
  //                    where the page wrote it (before what followed it then: the pill), at the foot. Moved, it keeps
  //                    the focus on the control that had it. While wide on a screen, place() also lends the toolbar's
  //                    row (.bar-in) the head's byline (the artist and the version line) while the row has the room
  //                    for the tools, the byline on one line and FACTS_LEAST px more, and its facts (its dl.facts: a sheet's, none on a harmonica tab's page) while
  //                    it is FACTS_ROOM px wide at least, right of the tools in that order, so the head is shorter (the
  //                    owner's asks of 2026-12-18: every pixel above the song counts); each goes back to its place in
  //                    its head on a narrower row (a rail open beside the song: the row is watched, a ResizeObserver),
  //                    below 1200 px, as another song's head takes the bar, and for print, which hides the bar; and
  //                    where a fact lent would not be seen whole on the row's two rows, the byline first, then the
  //                    facts. Moved, each keeps the focus on its control. It also measures the row's reach (--reach).
  //                    The toolbar is an overlay (the owner's ask of 2026-12-18): the song's fit keeps no room for it.
  //                    Stuck to the window's top over the song, it rests (bar[data-idle], which the stylesheet fades
  //                    away and lets the pointer through) IDLE_MS after the page last scrolled (but by itself, while
  //                    gliding() says so: the sheet that follows its recording) or the pointer last
  //                    moved or touched, and wakes again at the next; never while it is in its place under the title
  //                    (the page at its top), while the pointer is over it, while one of its controls has the
  //                    focus (the keyboard's or a click's), while a menu of it is open (a control of it
  //                    aria-expanded) or while busy() says so (the page's layers open); below 1200 px, in full screen
  //                    and for print never. A touch that wakes it is the song's: its tools take no tap until WAKING_MS
  //                    after the finger lifts.
  //                    wake() wakes it as those do (the page calls it as autoscroll ends).
  //                    edge() writes --toolbar-bottom on <html> while wide: the
  //                    toolbar's bottom edge in the window, in px, 0 at least (0 where it shows nothing: full screen),
  //                    which the stylesheet puts the autoscroll pill under; narrow, it takes it off; only when that
  //                    changes. place() calls it, and the page calls it as it scrolls and resizes and as full screen
  //                    comes and goes. room(pill, docked), the window's room the page's controls leave the song,
  //                    measured as it is called, { top, bottom } in CSS px. While wide, top is the toolbar's height,
  //                    its bottom once stuck to the window's top (where a turn down leaves it; above it, unstuck, is
  //                    the song's title alone), and below that the pill (the autoscroll pill) while it shows, as far
  //                    under it as it is under --toolbar-bottom now; none where the toolbar shows nothing (full
  //                    screen, asleep as autoscroll runs, resting); bottom is the window's foot. While narrow, top is 0
  //                    and bottom the top of the bar's place at the foot (its height, slid away or not, as a scroll
  //                    back up brings it; none while it is hidden or in full screen), and above the pill while it
  //                    shows, and docked's top (the layer docked on the bar, or null) while it shows. It writes to the
  //                    bar's place, its data-idle and <html>'s --toolbar-bottom alone.
  //
  // The marker is an entry's state's caracoleLayer, an integer from 1; every history.replaceState in viewer/'s
  // scripts passes history.state, never null, so that an entry keeps its depth through what the page writes into its
  // address.

  const depthOf = (s) => (s && Number.isInteger(s.caracoleLayer) && s.caracoleLayer > 0 ? s.caracoleLayer : 0);
  const fromOf = (s) => (s && Number.isInteger(s.caracoleFrom) && s.caracoleFrom >= 0 ? s.caracoleFrom : null);
  // How the page came to be loaded: "navigate" (a link, an address), "reload", "back_forward"; "" where it can't say.
  const navigationType = () => {
    try {
      const entry = performance.getEntriesByType("navigation")[0];
      return entry ? entry.type : "";
    } catch (err) {
      return "";
    }
  };
  const LEAVE_MS = 500;

  // A page by its address, for behind: its origin and path, a folder's index.html its folder; null for none. The
  // address parser under a name of its own, so that the page's text never names the CSS function a page that loads
  // nothing has none of (test_viewer_book.py), and layers.js makes no element.
  const Address = window.URL;
  const pageOf = (address) => {
    try {
      const url = new Address(address);
      const path = url.pathname.endsWith("/index.html") ? url.pathname.slice(0, -"index.html".length) : url.pathname;
      return url.origin + path;
    } catch (err) {
      return null;  // no referrer ("") or no address
    }
  };
  // The page's entries, for the ‹ (leave): the one a link loaded the page at (a navigation, not a reload, Back or
  // Forward) marks its state { caracoleFrom: 0, caracoleReferrer: document.referrer }; an entry the page made by its
  // address's fragment (a songbook's next song, which book.js then loads again: a reload, which a sandboxed page's
  // referrer doesn't survive) caracoleFrom one more than the entry it left, the referrer carried; a layer's entry its
  // page's. ``from``: how many of the page's own entries the one it is at is above the first, null where it can't be
  // told (an entry it couldn't mark, one made before); ``referrer``: what the first heard.
  let from = null, referrer = "";
  const marks = () => (from === null ? {} : { caracoleFrom: from, caracoleReferrer: referrer });
  const mark = (state, steps, heard) => {
    try {
      history.replaceState(Object.assign({}, state, { caracoleFrom: steps, caracoleReferrer: heard }), "");
      from = steps;
      referrer = heard;
    } catch (err) {
      from = null;  // an entry the page can't mark: ‹ is its link
    }
  };
  const readMarks = (state) => {
    from = fromOf(state);
    referrer = from !== null && typeof state.caracoleReferrer === "string" ? state.caracoleReferrer : "";
  };
  readMarks(history.state);
  if (from === null && depthOf(history.state) === 0 && navigationType() === "navigate") {
    mark(history.state, 0, document.referrer);
  }
  // A step to an entry: a new one the fragment made has no state (marked here, at its popstate, before the
  // hashchange on which book.js loads the page again); one come back to says its own.
  addEventListener("popstate", () => {
    const state = history.state;
    if (state === null && from !== null) mark(state, from + 1, referrer);
    else readMarks(state);
  });

  const behind = (link) => {
    if (!(link instanceof HTMLAnchorElement) || history.length < 2) return false;
    const was = pageOf(from !== null ? referrer : document.referrer);
    return was !== null && was === pageOf(link.href);
  };

  // The ‹ on its way: ``leaving`` its link, while the history takes the page back to it; ``going``, the page on its
  // way out meanwhile (beforeunload, pagehide: a slow server's page still to come); ``wait``, the time after which a
  // ‹ that took the page nowhere follows its link. ``layered``: the page's layers' history once made (history()):
  // { depth(), waiting(), off(), thaw() }.
  let leaving = null, going = false, wait = 0, layered = null;
  // Heard, the beforeunload listener takes itself off: the page left keeps none (a page with one, Firefox keeps out of
  // its back/forward cache).
  const sure = () => {
    going = true;
    removeEventListener("beforeunload", sure);
  };
  addEventListener("pagehide", sure);
  // The ‹'s link followed after all: the layers' history goes on as before should the page stay.
  const follow = () => {
    const link = leaving;
    clearTimeout(wait);
    removeEventListener("beforeunload", sure);
    leaving = null;
    if (layered) layered.thaw();
    if (link) location.assign(link.href);
  };
  // Back past the page's layers' entries and its own (``from`` above the first) to the page behind it. A go that
  // throws, or that took the page nowhere within LEAVE_MS (no entry behind in this tab: history.length counts those
  // ahead too), follows the ‹'s link instead; a page on its way out waits for it.
  const goBehind = () => {
    going = false;
    addEventListener("beforeunload", sure);
    try {
      history.go(-((layered ? layered.depth() : 0) + from + 1));
    } catch (err) {
      follow();
      return;
    }
    clearTimeout(wait);
    wait = setTimeout(() => { if (leaving && !going) follow(); }, LEAVE_MS);
  };
  const leave = (link) => {
    if (leaving) return true;  // pressed again on the way
    if (from === null || (layered && layered.off()) || !behind(link)) return false;
    leaving = link;
    if (!(layered && layered.waiting())) goBehind();  // else once the page's own go has come (its popstate)
    return true;
  };
  // The page shown again from the browser's cache (the library's Forward, after a ‹): its own again.
  addEventListener("pageshow", (e) => {
    if (!e.persisted) return;
    going = false;
    if (!leaving) return;
    clearTimeout(wait);
    removeEventListener("beforeunload", sure);
    leaving = null;
    if (layered) layered.thaw(true);
  });
  // A link pressed that loads another page keeps its tint until that page shows (viewer.css a[href].pressed), on
  // every viewer page: a plain click (the main button, no modifier) that nothing prevented, on a link whose address is
  // another than the page's beyond its fragment, with no download and that opens here (no target, or _self), sets
  // class pressed on it alone (pressLink), and so does the ‹ that goes back in the history (below, which prevents its
  // link); every pressed is taken off as a page is shown (pageshow: the page brought back from the browser's cache
  // comes back as it left) and PRESSED_MS after it was set (a link the app answers itself leaves the page where it
  // is). library_assets/library.js and web/guitar.js have the same block, as each page inlines its own scripts.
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
  // Every viewer page's ‹ to the library (a.back with no data-sheet: the sheet, a kept version, a songbook, its
  // contents too, a harmonica tab with no sheet), a plain click alone; the harmonica tab's ‹ to its sheet stays a
  // link, which carries the reader's choices in its address.
  document.addEventListener("click", (e) => {
    const link = e.target instanceof Element ? e.target.closest("a.back:not([data-sheet])") : null;
    if (!link || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    if (!leave(link)) return;
    e.preventDefault();
    pressLink(link);
  });

  const layerHistory = (back) => {
    // pushed: the depth of the entry the tab is at, as the page last heard; wanted: the layers open; pending: a go
    // of ours on its way, until its popstate; queued: a settle due at the task's end; off: the history refused us;
    // carry: the page's address as a go of ours left it, for the entry the go comes to.
    let pushed = depthOf(history.state), wanted = 0, pending = false, queued = false, off = false, carry = null;
    const scrolls = (mode) => {
      try {
        history.scrollRestoration = mode;
      } catch (err) { /* a browser without it: as it scrolls */ }
    };
    // ``carrying``: a go the page asked for (a layer closed, or the page loaded at a layer's entry) takes its address
    // down with it; a Forward's takes none, its entry's address older than the one it goes back to.
    const settle = (carrying = true) => {
      queued = false;
      if (off || pending || leaving || wanted === pushed) return;
      try {
        if (wanted > pushed) {
          scrolls("manual");  // a step down to the entry under a layer leaves the page scrolled where it is
          for (; pushed < wanted; pushed++) {
            history.pushState(Object.assign({ caracoleLayer: pushed + 1 }, marks()), "");
          }
        } else {
          carry = carrying ? location.href : null;
          pending = true;
          history.go(wanted - pushed);
        }
      } catch (err) {
        off = true;
        pending = false;
        carry = null;
        scrolls("auto");
      }
    };
    // Down at the page's own entry, a task after the step (which scrolled nothing): a reload restores the place.
    const landed = () => {
      if (pushed === 0) setTimeout(() => { if (pushed === 0) scrolls("auto"); }, 0);
    };
    addEventListener("popstate", (e) => {
      const depth = depthOf(e.state);
      if (leaving) {  // our own go come while the ‹ waited for it: on from the entry it reached
        pending = false;
        carry = null;
        pushed = depth;
        goBehind();
        return;
      }
      let ours = false;
      if (pending) {  // our own go, arrived: the page's address with it
        pending = false;
        ours = true;
        if (carry !== null && carry !== location.href) {
          try {
            history.replaceState(history.state, "", carry);
          } catch (err) { /* an address the page can't change */ }
        }
        carry = null;
      } else if (depth < pushed) {
        const k = pushed - depth;
        pushed = depth;
        back(k);
        settle();
        landed();
        return;
      }
      pushed = depth;  // a Forward onto a layer's entry, or our go: back to what is open
      settle(ours);
      landed();
    });
    // ``restored``: the page shown again from the browser's cache, at the entry it is shown at.
    layered = {
      depth: () => pushed,
      waiting: () => pending,
      off: () => off,
      thaw(restored) {
        pending = false;
        carry = null;
        if (restored) pushed = depthOf(history.state);
        settle();
      },
    };
    settle();  // a page loaded at a layer's entry, with none open yet
    return Object.freeze({
      sync(count) {
        wanted = Number.isInteger(count) && count > 0 ? count : 0;  // never below the page's own entry
        if (!queued) { queued = true; queueMicrotask(settle); }
      },
    });
  };

  const DOUBLE_MS = 350, DOUBLE_PX = 30;
  const MARGIN_SKIP = "a, button, input, select, textarea, summary, label, [role=button], [tabindex], .c, .s, .w, .y, .m, "
    + "pre, h1, h2, h3, .title-row, .byline, .artist, .facts, .versions, .sheet-ui, .bar, .pill, .handle, .necks, "
    + ".strip, .tip, details, .foot, .pager, .barcell, .beat";
  const doubleTap = (root, skip, then) => {
    let last = null;  // the click before, a double tap's first: when and where
    // On what skip matches, by the click's path as it was dispatched: a handler before this one may have drawn its
    // target anew (a neck's dot picked), out of the page.
    const skipped = (e) => Boolean(skip) && e.composedPath().some((n) => n instanceof Element && n.matches(skip));
    root.addEventListener("click", (e) => {
      if (!e.detail || !(e.target instanceof Element) || skipped(e)) {
        last = null;
        return;
      }
      if (last && e.timeStamp - last.t <= DOUBLE_MS && Math.hypot(e.clientX - last.x, e.clientY - last.y) <= DOUBLE_PX) {
        last = null;
        then(e);
        return;
      }
      last = { t: e.timeStamp, x: e.clientX, y: e.clientY };
    });
  };

  const SHORT = "(max-height: 499.98px)";
  const autoFull = ({ handle, idle, changed }) => {
    const doc = document.documentElement, mq = matchMedia(SHORT);
    let slimmed = false;  // the reader ended it: no "auto" again until SHORT changes
    const sync = (first) => {
      if (mq.matches) {
        if (!first) slimmed = false;
        if (!idle() || doc.dataset.full || slimmed) return;
        doc.dataset.full = "auto";
        handle.hidden = false;
      } else {
        slimmed = false;
        if (doc.dataset.full !== "auto") return;
        delete doc.dataset.full;
        handle.hidden = true;
      }
      changed();
    };
    mq.addEventListener("change", () => sync(false));
    sync(true);
    return Object.freeze({
      end() {
        slimmed = true;
        if (doc.dataset.full !== "auto") return;
        delete doc.dataset.full;
        handle.hidden = true;
        changed();
      },
    });
  };

  const UNDER_GAP = 6, UNDER_EDGE = 8;
  const placeUnder = (pop, anchor) => {
    if (!(pop instanceof HTMLElement) || !(anchor instanceof Element)) return;
    // Measured with the popover at the page's top left, where it moves nothing (a place of its own, or none yet, at
    // the document's end, could bring the page a scrollbar that shifts the anchor).
    for (const name of ["--pop-top", "--pop-left", "--pop-y"]) pop.style.setProperty(name, "0px");
    const a = anchor.getBoundingClientRect();
    // The window less the rails beside the song, which make room for themselves in body's padding.
    const body = document.body, b = body.getBoundingClientRect(), s = getComputedStyle(body);
    const from = Math.max(0, b.left + (parseFloat(s.paddingLeft) || 0)) + UNDER_EDGE;
    const to = Math.min(document.documentElement.clientWidth, b.right - (parseFloat(s.paddingRight) || 0)) - UNDER_EDGE;
    pop.style.setProperty("--pop-room", Math.max(0, Math.floor(to - from)) + "px");
    const left = Math.max(from, Math.min(a.left, to - pop.offsetWidth));  // its width within that room, measured
    // Its top on a whole pixel at or below the anchor's foot: the gap never less than UNDER_GAP.
    const top = Math.ceil(a.bottom) + UNDER_GAP;
    pop.style.setProperty("--pop-top", top + Math.round(window.scrollY) + "px");
    pop.style.setProperty("--pop-left", Math.round(left + window.scrollX) + "px");
    pop.style.setProperty("--pop-y", top + "px");
  };

  const TOOLBAR = "(min-width: 1200px)";
  const FACTS_ROOM = 1000;  // px: the tools with their words (650, 750 with Play) and the facts on two rows at most beside them
  const FACTS_LEAST = 240;  // px: what the facts keep beside the byline on the row, on two rows at most
  const REACH_EDGE = 24;  // px: the toolbar's row ends this far left of the room's right edge
  const IDLE_MS = 2500;  // the toolbar stuck over the song rests this long after the last scroll, move or touch
  const WAKING_MS = 400;  // after a touch woke the resting toolbar, its tools take no tap for this long once it lifts
  const toolbar = (bar, head, busy = () => false, gliding = () => false) => {
    const doc = document.documentElement, wide = matchMedia(TOOLBAR), screenWide = matchMedia("screen and " + TOOLBAR);
    const home = bar.parentNode, next = bar.nextSibling;  // where the page wrote it
    const row = bar.querySelector(".bar-in");
    const move = (el, put) => {
      const had = el.contains(document.activeElement) ? document.activeElement : null;
      put();
      if (had && document.activeElement !== had) had.focus({ preventScroll: true });  // the move took it away
    };
    // What the head lends the toolbar's row, in the row's order, each while the row has its room: the element lent
    // and the head it is from, or null.
    const lends = [
      { find: (h) => h.querySelector(":scope > .byline"), room: (el) => tools() + bylineWidth(el) + FACTS_LEAST,
        lent: null,
        back: (el, h) => {  // under the title, before the facts
          const title = h.querySelector(":scope > .title-row");
          if (title) title.after(el);
          else h.prepend(el);
        } },
      { find: (h) => h.querySelector(":scope > dl.facts"), room: () => FACTS_ROOM, lent: null,
        back: (el, h) => h.appendChild(el) },
    ];
    // The tools' width on the row: what is in it but what the head lent it, with the gaps between them.
    const tools = () => {
      let width = 0, n = 0;
      for (const el of row.children) {
        if (lends.some((one) => one.lent && one.lent.el === el) || !el.getClientRects().length) continue;
        width += el.getBoundingClientRect().width;
        n++;
      }
      return width + n * (parseFloat(getComputedStyle(row).columnGap) || 0);
    };
    // The byline's own width on one line, wherever it is now: the artist, then the version line (the dot and its room
    // between them), as wide as their words, never as wide as the head that holds them.
    const bylineWidth = (el) => {
      const words = (one) => (one && one.getClientRects().length ? one.getBoundingClientRect().width : 0);
      const artist = words(el.querySelector(".artist")), line = words(el.querySelector(".vnow"));
      return artist + (line ? line + 24 : 0) + 8;
    };
    const giveBack = (one) => {
      const { el, head: from } = one.lent;
      one.lent = null;
      move(el, () => one.back(el, from));
    };
    // The facts lent seen whole: each of them within the box the row keeps them (two rows, the rest clipped away) and
    // the row's right edge.
    const factsSeen = () => {
      const facts = lends[1].lent;
      if (!facts) return true;
      const box = facts.el.getBoundingClientRect(), right = row.getBoundingClientRect().right;
      return Array.from(facts.el.querySelectorAll(".fact")).every((f) => {
        if (!f.getClientRects().length) return true;
        const r = f.getBoundingClientRect();
        return r.bottom <= box.bottom + 1 && r.top >= box.top - 1 && r.right <= right + 1;
      });
    };
    // What the width rule lent but the facts then didn't fit beside, at the row's width and with the facts' words it
    // was tried at: not lent again until either changes, so a place() called again moves nothing to and fro.
    let refused = null;
    const lend = (after) => {
      const width = after && row && screenWide.matches ? row.clientWidth : 0;
      const facts = lends[1].lent ? lends[1].lent.el : after && lends[1].find(after);
      const tried = width + "|" + (facts ? facts.textContent : "");
      const said = refused && refused.tried === tried ? refused.n : 0;  // the first ``said`` lends stay in the head
      const fits = (one, el, i) => width > 0 && el !== null && width >= one.room(el) && i >= said;
      lends.forEach((one, i) => {
        const to = one.lent && fits(one, one.lent.el, i) ? after : null;
        if (one.lent && one.lent.head !== to) giveBack(one);
      });
      lends.forEach((one, i) => {
        if (!after || one.lent) return;
        const el = one.find(after);
        if (!el || !fits(one, el, i)) return;
        const to = after;
        one.lent = { el, head: to };
        const later = lends.slice(i + 1).find((o) => o.lent);  // before what comes after it in the row
        move(el, () => row.insertBefore(el, later ? later.lent.el : null));
      });
      // Every fact seen somewhere: where the facts lent don't fit the row's two rows, the byline goes back first,
      // then the facts themselves, to the head, where they wrap whole.
      let n = said;
      for (let i = 0; i < lends.length && !factsSeen(); i++) {
        if (!lends[i].lent) continue;
        giveBack(lends[i]);
        n = Math.max(n, i + 1);
      }
      refused = n ? { tried, n } : null;
    };
    let written = null;  // what --toolbar-bottom holds now, as this wrote it: none
    const edge = () => {
      const value = wide.matches ? Math.max(0, Math.round(bar.getBoundingClientRect().bottom)) + "px" : null;
      if (value === written) return;  // as it is: no style written as the page scrolls on, the toolbar stuck
      written = value;
      if (value === null) doc.style.removeProperty("--toolbar-bottom");
      else doc.style.setProperty("--toolbar-bottom", value);
    };
    // The toolbar over the song, resting while nothing calls for it.
    let resting = 0, over = false;
    // Stuck over the song: lower than its place right under the head (the page scrolled past it), not in that place.
    const stuck = () => {
      const above = bar.previousElementSibling;
      if (!above) return false;
      const gap = parseFloat(getComputedStyle(bar).marginTop) || 0;
      return above.getBoundingClientRect().bottom + gap < bar.getBoundingClientRect().top - 0.5;
    };
    // A control of it with the focus, the keyboard's or a click's: resting, Enter would press a tool nobody sees.
    const focusIn = () => bar.contains(document.activeElement);
    const wanted = () => over || focusIn() || bar.querySelector('[aria-expanded="true"]') !== null || busy();
    const rest = () => {
      resting = 0;
      if (!screenWide.matches || doc.dataset.full || !stuck()) return;  // in its place: shown, until a scroll
      if (wanted()) {
        resting = setTimeout(rest, IDLE_MS);  // asked again later: what keeps it may end without a move
        return;
      }
      bar.setAttribute("data-idle", "");
    };
    const wake = () => {
      clearTimeout(resting);
      resting = 0;
      if (bar.hasAttribute("data-idle")) bar.removeAttribute("data-idle");
      if (wide.matches) resting = setTimeout(rest, IDLE_MS);
    };
    window.addEventListener("scroll", () => { if (!gliding()) wake(); }, { passive: true });
    window.addEventListener("wheel", wake, { passive: true });
    // A touch wakes it too, but the tap that woke it is the song's: a resting bar lets the pointer through, and stays
    // let through (data-waking) until WAKING_MS after the finger lifts, so the click that follows is hit where the
    // finger saw the song, never on a tool that faded in under it.
    let waking = 0;
    window.addEventListener("touchstart", () => {
      if (bar.hasAttribute("data-idle")) {
        clearTimeout(waking);
        waking = 0;
        bar.setAttribute("data-waking", "");
      }
      wake();
    }, { passive: true });
    for (const kind of ["touchend", "touchcancel"]) {
      window.addEventListener(kind, () => {
        if (!bar.hasAttribute("data-waking") || waking) return;
        waking = setTimeout(() => {
          waking = 0;
          bar.removeAttribute("data-waking");
        }, WAKING_MS);
      }, { passive: true });
    }
    window.addEventListener("pointermove", (e) => {
      if (e.pointerType !== "touch") wake();  // a finger's moves scroll the page, which wakes it
    }, { passive: true });
    bar.addEventListener("pointerenter", () => { over = true; });
    bar.addEventListener("pointerleave", () => {
      over = false;
      wake();
    });
    bar.addEventListener("focusin", wake);
    bar.addEventListener("focusout", wake);
    // Its row's reach (viewer.css): from the song's column right to the room's right edge, the body's box between the
    // rails less REACH_EDGE px, as a margin-right of 0 or less, measured (a container query unit on the body kept
    // the room's width from before a rail came or went, in Firefox, and the row ran past the window).
    let reached = null;
    const reach = () => {
      let value = null;
      if (wide.matches && bar.parentElement) {
        const from = bar.parentElement, f = from.getBoundingClientRect(), fs = getComputedStyle(from);
        const inner = f.right - (parseFloat(fs.paddingRight) || 0) - (parseFloat(fs.borderRightWidth) || 0);
        const body = document.body, b = body.getBoundingClientRect(), bs = getComputedStyle(body);
        const room = Math.min(document.documentElement.clientWidth,
          b.right - (parseFloat(bs.paddingRight) || 0) - (parseFloat(bs.borderRightWidth) || 0)) - REACH_EDGE;
        value = Math.min(0, -Math.floor(room - inner)) + "px";
      }
      if (value === reached) return;
      reached = value;
      if (value === null) bar.style.removeProperty("--reach");
      else bar.style.setProperty("--reach", value);
    };
    const place = () => {
      const after = wide.matches ? head() : null;
      if (after ? after.nextSibling !== bar : bar.parentNode !== home || bar.nextSibling !== next) {
        const had = bar.contains(document.activeElement) ? document.activeElement : null;
        if (after) after.after(bar);
        else home.insertBefore(bar, next);
        if (had && document.activeElement !== had) had.focus({ preventScroll: true });  // the move took it away
      }
      reach();
      lend(after);
      edge();
      wake();
    };
    screenWide.addEventListener("change", place);  // print: the bar isn't printed, the byline and facts are
    if (row && typeof ResizeObserver === "function") {
      new ResizeObserver(place).observe(row);
      // The room's width: a rail come or gone (the body's padding), the window resized. Its height, which the song's
      // layout moves, changes nothing here.
      let roomWidth = null;
      new ResizeObserver((entries) => {
        const width = entries[entries.length - 1].contentRect.width;
        if (width === roomWidth) return;
        roomWidth = width;
        place();
      }).observe(document.body);
    }
    const shown = (el) => el instanceof Element && !el.hidden && el.getClientRects().length > 0;
    const room = (pill, docked) => {
      const full = Boolean(doc.dataset.full);
      if (wide.matches) {
        const showing = !full && !bar.hasAttribute("data-asleep") && !bar.hasAttribute("data-idle");
        let top = showing ? bar.getBoundingClientRect().height : 0;
        if (showing && shown(pill)) {
          const under = parseFloat(doc.style.getPropertyValue("--toolbar-bottom")) || 0;
          top += Math.max(0, pill.getBoundingClientRect().bottom - under);
        }
        return { top, bottom: window.innerHeight };
      }
      let bottom = window.innerHeight - (full || bar.hidden ? 0 : bar.offsetHeight);
      if (shown(pill)) bottom = Math.min(bottom, pill.getBoundingClientRect().top);
      if (shown(docked)) bottom = Math.min(bottom, docked.getBoundingClientRect().top);
      return { top: 0, bottom };
    };
    return Object.freeze({ wide, place, edge, room, wake });
  };

  window.caracoleLayers = Object.freeze({ history: layerHistory, behind, doubleTap, autoFull, placeUnder, toolbar,
    SHORT, TOOLBAR, FACTS_ROOM, FACTS_LEAST, REACH_EDGE, IDLE_MS, WAKING_MS, DOUBLE_MS, DOUBLE_PX, MARGIN_SKIP, UNDER_GAP,
    UNDER_EDGE });
})();
