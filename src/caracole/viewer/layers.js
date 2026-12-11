(() => {
  "use strict";
  // A page's layers: what a viewer page opens over its sheet (the settings, Aa, a chord's card, the necks' sheet, the
  // versions list, the key list), each one entry of the browser's history while it is open, so that Back, a phone's or
  // the app's, closes the one on top rather than leaving the page. Inlined on every viewer page (sheet.html and a kept
  // version's page, a songbook, a harmonica tab's page) before the page's own script, which calls it. It makes no
  // element of its own and loads nothing: the standard library alone.
  //
  // window.caracoleLayers:
  //   history(back)    the history's side of a page's layers: { sync(count), leave(link) }. sync(count) says how many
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
  //                    leave(link): the page's ‹ (a.back) pressed: when the page link names is behind(link), the
  //                    history goes back to it past the page's own entry and every layer's above it
  //                    (history.go(-(pushed + 1)), once a go of ours on its way has come: the entry it reached the one
  //                    counted from), nothing more settled meanwhile, and it answers true: the page's click handler
  //                    then prevents the link. False (the link followed) when it isn't behind or the history is off.
  //                    The page restored from the browser's cache (pageshow persisted) is the page's again.
  //   behind(link)     whether the page link names is the one behind this page in the history: history.length above
  //                    1, and document.referrer the same page as link.href, origin and path, a folder's "index.html"
  //                    its folder's ("/" and "/index.html" the same), its query and fragment left out (a referrer
  //                    carries no fragment: the library left on a tab or a search is still the library). A page opened
  //                    by its address, or from a file (which sends no referrer), has none.
  //
  //   doubleTap(root, skip, then)
  //                    then(event) on a double tap on root: two clicks within DOUBLE_MS (350) ms and DOUBLE_PX
  //                    (30) px of each other, neither on an element inside what the selector skip matches (a click
  //                    there starts none), a keyboard's click (detail 0) never counting. The sheet viewer's full
  //                    screen, by a double tap beside the song.
  //   MARGIN_SKIP      the selector of what a double tap beside the song skips: the song's own elements (a chord, a
  //                    word, a tab, the title, the facts, the notes, the credit, the foot) and every control. The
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
  //   toolbar(bar, head)
  //                    the bar's place, written once for the pages: { wide, place(), edge(), room(pill, docked) }. wide
  //                    is matchMedia(TOOLBAR). place() puts bar right after head() (the song's header.head: a
  //                    songbook's shown song's own) while wide, in the page's flow, where the page's stylesheet makes
  //                    it a toolbar that sticks to the window's top once the title scrolls away; while narrow, back
  //                    where the page wrote it (before what followed it then: the pill), at the foot. Moved, it keeps
  //                    the focus on the control that had it. edge() writes --toolbar-bottom on <html> while wide: the
  //                    toolbar's bottom edge in the window, in px, 0 at least (0 where it shows nothing: full screen),
  //                    which the stylesheet puts the autoscroll pill under; narrow, it takes it off; only when that
  //                    changes. place() calls it, and the page calls it as it scrolls and resizes and as full screen
  //                    comes and goes. room(pill, docked), the key map's (screen.js keys): the window's room the page's
  //                    controls leave the song, measured as it is called, { top, bottom } in CSS px. While wide, top is
  //                    the toolbar's height, its bottom once stuck to the window's top (where a turn down leaves it;
  //                    above it, unstuck, is the song's title alone), none in full screen, which hides it; and below
  //                    that the pill (the autoscroll pill) while it shows, as far under it as it is under
  //                    --toolbar-bottom now; bottom is the window's foot. While narrow, top is 0 and bottom the top of
  //                    the bar's place at the foot (its height, slid away or not, as a scroll back up brings it; none
  //                    while it is hidden or in full screen), and above the pill while it shows, and docked's top (the
  //                    layer docked on the bar, or null) while it shows. It writes to the bar's place and to <html>'s
  //                    --toolbar-bottom alone.
  //
  // The marker is an entry's state's caracoleLayer, an integer from 1; every history.replaceState in viewer/'s
  // scripts passes history.state, never null, so that an entry keeps its depth through what the page writes into its
  // address.

  const depthOf = (s) => (s && Number.isInteger(s.caracoleLayer) && s.caracoleLayer > 0 ? s.caracoleLayer : 0);

  // A page by its address, for behind: its origin and path, a folder's index.html its folder; null for none.
  const pageOf = (address) => {
    try {
      const url = new URL(address);
      const path = url.pathname.endsWith("/index.html") ? url.pathname.slice(0, -"index.html".length) : url.pathname;
      return url.origin + path;
    } catch (err) {
      return null;  // no referrer ("") or no address
    }
  };
  const behind = (link) => {
    if (!(link instanceof HTMLAnchorElement) || history.length < 2) return false;
    const from = pageOf(document.referrer);
    return from !== null && from === pageOf(link.href);
  };

  const layerHistory = (back) => {
    // pushed: the depth of the entry the tab is at, as the page last heard; wanted: the layers open; pending: a go
    // of ours on its way, until its popstate; queued: a settle due at the task's end; off: the history refused us;
    // carry: the page's address as a go of ours left it, for the entry the go comes to; leaving: the ‹'s link, while
    // the history takes the page back to it.
    let pushed = depthOf(history.state), wanted = 0, pending = false, queued = false, off = false, carry = null;
    let leaving = null;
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
          for (; pushed < wanted; pushed++) history.pushState({ caracoleLayer: pushed + 1 }, "");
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
    // Back past the page's own entry to the page behind it; a go that throws follows the ‹'s link instead.
    const goBehind = () => {
      try {
        history.go(-(pushed + 1));
      } catch (err) {
        const link = leaving;
        leaving = null;
        location.assign(link.href);
      }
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
    // The page shown again from the browser's cache (the library's Forward, after a ‹): its own again, at the entry
    // it is shown at.
    addEventListener("pageshow", (e) => {
      if (!e.persisted || !leaving) return;
      leaving = null;
      pending = false;
      carry = null;
      pushed = depthOf(history.state);
      settle();
    });
    settle();  // a page loaded at a layer's entry, with none open yet
    return Object.freeze({
      sync(count) {
        wanted = Number.isInteger(count) && count > 0 ? count : 0;  // never below the page's own entry
        if (!queued) { queued = true; queueMicrotask(settle); }
      },
      leave(link) {
        if (leaving) return true;  // pressed again on the way
        if (off || !behind(link)) return false;
        leaving = link;
        if (!pending) goBehind();  // else once our go has come (popstate)
        return true;
      },
    });
  };

  const DOUBLE_MS = 350, DOUBLE_PX = 30;
  const MARGIN_SKIP = "a, button, input, select, textarea, summary, label, [role=button], [tabindex], .c, .s, .w, .y, .m, "
    + "pre, h1, h2, h3, .title-row, .byline, .artist, .facts, .versions, .sheet-ui, .bar, .pill, .handle, .necks, "
    + ".strip, .tip, details, .notice, .credit, .foot, .pager, .barcell, .beat";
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
  const toolbar = (bar, head) => {
    const doc = document.documentElement, wide = matchMedia(TOOLBAR);
    const home = bar.parentNode, next = bar.nextSibling;  // where the page wrote it
    let written = null;  // what --toolbar-bottom holds now, as this wrote it: none
    const edge = () => {
      const value = wide.matches ? Math.max(0, Math.round(bar.getBoundingClientRect().bottom)) + "px" : null;
      if (value === written) return;  // as it is: no style written as the page scrolls on, the toolbar stuck
      written = value;
      if (value === null) doc.style.removeProperty("--toolbar-bottom");
      else doc.style.setProperty("--toolbar-bottom", value);
    };
    const place = () => {
      const after = wide.matches ? head() : null;
      if (after ? after.nextSibling !== bar : bar.parentNode !== home || bar.nextSibling !== next) {
        const had = bar.contains(document.activeElement) ? document.activeElement : null;
        if (after) after.after(bar);
        else home.insertBefore(bar, next);
        if (had && document.activeElement !== had) had.focus({ preventScroll: true });  // the move took it away
      }
      edge();
    };
    const shown = (el) => el instanceof Element && !el.hidden && el.getClientRects().length > 0;
    const room = (pill, docked) => {
      const full = Boolean(doc.dataset.full);
      if (wide.matches) {
        let top = full ? 0 : bar.getBoundingClientRect().height;
        if (shown(pill)) {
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
    return Object.freeze({ wide, place, edge, room });
  };

  window.caracoleLayers = Object.freeze({ history: layerHistory, behind, doubleTap, autoFull, placeUnder, toolbar,
    SHORT, TOOLBAR, DOUBLE_MS, DOUBLE_PX, MARGIN_SKIP, UNDER_GAP, UNDER_EDGE });
})();
