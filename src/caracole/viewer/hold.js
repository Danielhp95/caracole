(() => {
  "use strict";
  // A link held copies it, on every page that inlines this script: a sheet, a kept version's page, a songbook, a
  // harmonica tab's page (page.py's _page), and the library page (library_page.SCRIPTS), one listener on the document
  // for each link drawn now or later. The owner's asks of 2026-12-04 (the auto sheet's video) and 2026-12-19 (every
  // link, "YouTube or a file"). What a finger (or a pen) held for HOLD_MS, moved no more than HOLD_SLOP px, copies:
  //   - of a link to another site, its address: "Link copied";
  //   - of a file (a download, or a link to a file FILE names) its name, as its address is this caracole's own, which
  //     opens nowhere else from a phone: "Name copied";
  //   - of anything in a [data-copy], what that says (an auto sheet's audio file, card.js): "Name copied".
  // A link that only moves about caracole (a song's, a tab's, ‹) is left as it is. A link held is neither followed nor
  // given the browser's own menu; a tap follows it, and a mouse's right click keeps the browser's menu.
  //
  // The copy is made as the hold is reached and, where the browser refuses it then (it may want the finger lifted
  // first: a touch is the reader's act only once it ends), again as the finger is lifted. It is said only once made: by
  // window.caracoleMessage (message.js) where the page has it, else in a box of this script's own at the foot
  // (#held-say, viewer.css).
  const HOLD_MS = 500, HOLD_SLOP = 10, SAY_FOR = 3000;
  const FILE = /[.](?:pdf|txt|cho|gp|gp3|gp4|gp5|gpx|gtp|ptb|mid|midi|musicxml|mxl|xml|mscz|mscx|zip|json|caracole)$/i;

  const lastName = (a) => {
    const last = a.pathname.split("/").pop() || "";
    try {
      return decodeURIComponent(last);
    } catch (err) {
      return last;  // a "%" that begins no escape
    }
  };
  // What holding ``target`` copies, {node, text, said}, or null. A control inside what copies (a row's Play or Remove)
  // is the control's alone: held, it copies nothing, and its click is never swallowed.
  const heldAt = (target) => {
    const node = target instanceof Element ? target.closest("a[href], [data-copy]") : null;
    if (!node) return null;
    const control = target.closest("button, input, select, textarea, summary");
    if (control && node.contains(control)) return null;
    const named = node.closest("[data-copy]");
    const away = node.localName === "a" && /^https?:$/.test(node.protocol) && node.host !== location.host;
    if (away) return { node, text: node.href, said: "Link copied" };
    if (named && named.dataset.copy) return { node, text: named.dataset.copy, said: "Name copied" };
    if (node.localName !== "a") return null;
    const name = node.getAttribute("download") || (FILE.test(lastName(node)) ? lastName(node) : "");
    return name ? { node, text: name, said: "Name copied" } : null;
  };

  let box = null, leaving = 0;
  const say = (words) => {
    if (window.caracoleMessage) {
      window.caracoleMessage.say(words);
      return;
    }
    if (!box) {
      box = document.createElement("p");
      box.id = "held-say";
      box.setAttribute("role", "status");
      document.body.appendChild(box);
    }
    box.textContent = words;
    box.hidden = false;
    clearTimeout(leaving);
    leaving = setTimeout(() => { box.hidden = true; }, SAY_FOR);
  };

  const byHand = (text) => {  // no async clipboard (a page served over http to another host), or one that refuses
    const field = document.createElement("textarea");
    field.value = text;
    field.setAttribute("readonly", "");
    field.className = "copy-field";
    document.body.appendChild(field);
    field.focus({ preventScroll: true });
    field.select();
    let done = false;
    try {
      done = document.execCommand("copy");
    } catch (err) {
      done = false;
    }
    field.remove();
    return done;
  };
  const copy = (text) => {
    if (!navigator.clipboard || typeof navigator.clipboard.writeText !== "function") {
      return Promise.resolve(byHand(text));
    }
    return navigator.clipboard.writeText(text).then(() => true, () => byHand(text));
  };

  // at: the press that may become a hold; timer: until it does; held: the hold reached, its copy ({what, done}), until
  // the next press or the click that ends this one.
  let at = null, timer = 0, held = null;
  const drop = () => {
    clearTimeout(timer);
    timer = 0;
    at = null;
  };
  const hold = () => {
    const what = at.what;
    clearTimeout(timer);
    timer = 0;
    const mine = held = { what, done: copy(what.text) };
    mine.done.then((ok) => { if (ok) say(what.said); });
  };
  const lifted = () => {
    const mine = held;
    if (!mine || mine.lifted) return;
    mine.lifted = true;
    mine.done.then((ok) => ok || copy(mine.what.text).then((again) => {
      say(again ? mine.what.said : "This browser didn't let caracole copy it");
    }));
    setTimeout(() => { if (held === mine) held = null; }, 400);  // no click came of it: the next one is another's
  };
  document.addEventListener("pointerdown", (e) => {
    drop();
    held = null;
    if (!e.isPrimary || (e.pointerType !== "touch" && e.pointerType !== "pen")) return;
    const what = heldAt(e.target);
    if (!what) return;
    at = { what, x: e.clientX, y: e.clientY };
    timer = setTimeout(hold, HOLD_MS);
  }, true);
  document.addEventListener("pointermove", (e) => {
    if (timer && e.isPrimary && Math.hypot(e.clientX - at.x, e.clientY - at.y) > HOLD_SLOP) drop();
  }, true);
  for (const kind of ["pointerup", "pointercancel"]) {
    document.addEventListener(kind, () => {
      drop();
      lifted();
    }, true);
  }
  // A finger's long press is the browser's menu and, moved, a drag of the link: neither of one held here. Where the
  // browser's long press comes first, it is the hold.
  document.addEventListener("contextmenu", (e) => {
    if (!at && !held) return;
    e.preventDefault();
    if (!held) hold();
  }, true);
  document.addEventListener("dragstart", (e) => {
    if (at || held) e.preventDefault();
  }, true);
  document.addEventListener("click", (e) => {
    if (!held) return;
    held = null;
    e.preventDefault();
    e.stopPropagation();
  }, true);
})();
