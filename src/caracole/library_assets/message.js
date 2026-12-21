// A message at the foot of the page (body.html's #say, message.css; the spec's 4.6): what a share or a sync came to,
// said for a few seconds, one piece on the phone and on the computer. window.caracoleMessage.say(text, label, href):
// the words, and one action at most, a link to this page (#song=ID, #sheet=sync, #tab=requests&job=N) or one of the
// phone's app's own (/app/…, which the app answers itself); any other address is no action. A second say replaces
// the first. It leaves by itself SAY_FOR ms after it shows (leaveAfter sets it: library.js, from the page's timers),
// the count held while a pointer is over it or the focus is in it, and at once when its action is pressed. #song=ID
// is no link: "caracole:song" (library.js openSong) opens that song's card. The region is always in the page, a
// status, so each message is read once; no <dialog>, which the app's pull to sync would read as a layer open.
// window.caracoleMessage.ask(text, [{label, act}, …]): a question, a button an answer, that waits for one with no
// timer (library.js asks Redraw or Not now after an upgrade that draws sheets in a new design: server.redraw).
// window.caracoleMessage.going(words, bar): a job on its way, its words and its bar under them (a node of the caller's,
// library.js's progress.step-fill), with no timer, changed in place as it goes (library.js follows a Redraw so: "120 /
// 312 sheets redrawn", then its end said). A say or an ask takes its place for as long as it shows, the job's words
// kept meanwhile and shown again once it leaves; going(null) ends the job, as its end is about to be said.
// window.caracoleMessage.carry(): the message showing (a say's, not a question or a job), kept in the tab's
// sessionStorage for the next document, which says it again as it starts: library.js calls it as it loads the page
// again by itself (reloadOnce: a check's token moved as the app said its note), so that no message is lost to it.
(() => {
  "use strict";
  const region = document.getElementById("say");
  const box = document.getElementById("say-box");
  const text = document.getElementById("say-text");
  const go = document.getElementById("say-go");
  if (!region || !box || !text || !go) return;
  let sayFor = 6000;
  let timer = 0;
  let pointed = false;
  let focused = false;
  let answers = [];  // a question's buttons (ask), while it waits for one
  let bar = null;  // a job's bar (going), while it shows
  let job = null;  // a job on its way (going): its last words and bar, shown again once another message leaves
  const stop = () => {
    clearTimeout(timer);
    timer = 0;
  };
  const unask = () => {
    for (const b of answers) b.remove();
    answers = [];
    box.classList.remove("asking");
    if (bar) bar.remove();
    bar = null;
    box.classList.remove("going");
  };
  const leave = () => {
    stop();
    unask();
    box.hidden = true;
    text.textContent = "";
    go.textContent = "";
    go.hidden = true;
    go.removeAttribute("href");
    document.body.classList.remove("saying");
    document.documentElement.style.removeProperty("--say-h");
    if (job) going(job.words, job.node);  // a job on its way: back in the place the other message left
  };
  const count = () => {
    stop();
    if (!box.hidden && !pointed && !focused && !answers.length && !bar) timer = setTimeout(leave, sayFor);
  };
  // An action this page or the app answers: an address of this page's (#…), or the app's (/app/…).
  const ours = (href) => typeof href === "string" && (href.startsWith("#") || href.startsWith("/app/"));
  const say = (words, label, href) => {
    unask();
    text.textContent = String(words == null ? "" : words);
    const acts = Boolean(label) && ours(href);
    go.hidden = !acts;
    go.textContent = acts ? String(label) : "";
    if (acts) go.setAttribute("href", href);
    else go.removeAttribute("href");
    // Over Select's bar, fixed at the page's foot too (songbooks.css .pickbar): the box rises above it.
    const bar = document.querySelector(".pickbar");
    const lift = bar && !bar.hidden && bar.getClientRects().length ? bar.getBoundingClientRect().height : 0;
    region.style.setProperty("--say-lift", lift + "px");
    box.hidden = false;
    document.body.classList.add("saying");
    document.documentElement.style.setProperty("--say-h", box.offsetHeight + "px");
    count();
  };
  // A question: the words and a button an answer ({label, act}), which stays until one is pressed (no timer), or
  // another message takes its place. A press takes the box away, then runs that answer's act.
  const ask = (words, given) => {
    say(words, null, null);
    box.classList.add("asking");  // its words the box's width, its answers a row under them (message.css)
    for (const one of Array.isArray(given) ? given : []) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "say-go say-answer";
      b.textContent = String(one && one.label ? one.label : "");
      b.addEventListener("click", () => {
        pointed = false;
        focused = false;
        leave();
        if (one && typeof one.act === "function") one.act();
      });
      box.insertBefore(b, go);
      answers.push(b);
    }
    document.documentElement.style.setProperty("--say-h", box.offsetHeight + "px");
    count();
  };
  // A job on its way: its words, and its bar under them, the box's width (message.css .going); shown again, both
  // changed in place, the words only where they changed (the region reads each change).
  const going = (words, node) => {
    if (words === null) {  // over: nothing to come back to
      job = null;
      return;
    }
    const said = String(words == null ? "" : words);
    job = { words: said, node: node instanceof Node ? node : job && job.node };
    if (!box.hidden && !bar) return;  // another message shows: it stays its time, the job's words after it
    if (box.hidden) say(said, null, null);
    else if (text.textContent !== said) text.textContent = said;
    box.classList.add("going");
    if (node instanceof Node && node !== bar) {
      if (bar) bar.replaceWith(node);
      else box.appendChild(node);
      bar = node;
    }
    stop();
    document.documentElement.style.setProperty("--say-h", box.offsetHeight + "px");
  };
  const leaveAfter = (ms) => {
    if (ms > 0 && ms < Infinity) sayFor = ms;
  };
  box.addEventListener("pointerenter", () => {
    pointed = true;
    stop();
  });
  box.addEventListener("pointerleave", () => {
    pointed = false;
    count();
  });
  box.addEventListener("focusin", () => {
    focused = true;
    stop();
  });
  box.addEventListener("focusout", (e) => {
    if (e.relatedTarget instanceof Node && box.contains(e.relatedTarget)) return;
    focused = false;
    count();
  });
  go.addEventListener("click", (e) => {
    const href = go.getAttribute("href") || "";
    const song = /^#song=(\d+)$/.exec(href);
    if (song) {
      e.preventDefault();
      document.dispatchEvent(new CustomEvent("caracole:song", { detail: { id: Number(song[1]) } }));
    }
    pointed = false;
    focused = false;
    stop();
    // A link of the page's own (#tab=…, #sheet=…) goes on, tabs.js and sync.js answering it: its href is still there
    // as they read it, and the message leaves once they have.
    setTimeout(leave, 0);
  });
  const CARRIED = "caracole:say";
  const carry = () => {
    if (box.hidden || answers.length || bar) return;
    try {
      sessionStorage.setItem(CARRIED, JSON.stringify({
        words: text.textContent, label: go.hidden ? null : go.textContent, href: go.getAttribute("href") }));
    } catch (err) {
      // no storage here: the message goes with the page
    }
  };
  let carried = null;
  try {
    carried = JSON.parse(sessionStorage.getItem(CARRIED) || "null");
    sessionStorage.removeItem(CARRIED);
  } catch (err) {
    carried = null;
  }
  if (carried && typeof carried === "object" && typeof carried.words === "string") {
    say(carried.words, carried.label, carried.href);
  }
  window.caracoleMessage = Object.freeze({ say, ask, going, leaveAfter, carry });
})();
