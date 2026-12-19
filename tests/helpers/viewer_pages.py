"""A sheet viewer written to a file and driven in a Chromium of its own, on real time, as a finger,
the mouse and the keyboard would: the bar's, the settings', the card's and the scroll's tests::

    from helpers.viewer_pages import drag, rest, tap, viewer as open_viewer, written

    with open_viewer(tmp_path, written(tmp_path, cho)) as b:
        drag(b, 500)  # on down the song
        rest(b)
        tap(b, "#sheet .w")

A finger is touch events (``Input.dispatchTouchEvent``): ``Input.synthesizeScrollGesture`` with a
touch scrolls nothing in a headless Chromium. Back and Forward are the browser's own, through the tab's history
(``back``, ``forward``; ``entries``, where it is in it), as its button and a phone's take them. The Instruments
sheet's two menus are a step away at any width: ``show(b, id)`` and ``sheet_for(b, id)``, or ``SHOW`` and
``SHEET_FOR`` as JavaScript; its Harmony pane ``harmony_tab(b)``, or ``HARMONY_TAB`` and ``LEAVE_HARMONY``. A page
with no storage, as caracole serve's sandbox gives it: ``viewer(..., before=[NO_STORAGE])``. A screen wake lock that
writes down what it is asked, minutes passed in a moment and the permission denied: ``WAKE_LOCK`` (``wakeLog``,
``system()``), ``LONG_TIMERS`` (``skip(ms)``) and ``DENIED`` (``queried``), for ``before`` too.
"""

from __future__ import annotations

import json
import tempfile
import time
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path

from caracole.viewer import build_viewer

from helpers.browser import Browser, BrowserError


# localStorage refused, as in caracole serve's sandbox (an origin of its own, no storage): for ``viewer``'s ``before``.
NO_STORAGE = """Object.defineProperty(window, 'localStorage', {configurable: true,
  get() { throw new DOMException('The document is sandboxed', 'SecurityError'); }});"""

# A screen wake lock that writes down what it is asked (``wakeLog``: "request screen", "release"); ``system()`` lets go
# of the lock as a browser does when the page is hidden, writing nothing down. For ``viewer``'s ``before``.
WAKE_LOCK = """(() => {
  window.wakeLog = [];
  let held = null;
  window.system = () => { if (held) { held.released = true; held.dispatchEvent(new Event("release")); held = null; } };
  Object.defineProperty(navigator, "wakeLock", { configurable: true, value: { request(type) {
    wakeLog.push("request " + type);
    const lock = new EventTarget();
    lock.type = type;
    lock.released = false;
    lock.release = () => {
      if (!lock.released) { lock.released = true; wakeLog.push("release"); lock.dispatchEvent(new Event("release")); }
      if (held === lock) held = null;
      return Promise.resolve();
    };
    held = lock;
    return Promise.resolve(lock);
  } } });
})()"""

# Minutes in a moment: every setTimeout of 60 s or more held back (a shorter one runs as ever), ``skip(ms)`` moving
# ``performance.now()`` on by ``ms`` and running those now due, in the order they fall due; clearTimeout drops one.
# For ``viewer``'s ``before``, with WAKE_LOCK: ten minutes after the last touch, in a test's second.
LONG_TIMERS = """(() => {
  let ahead = 0, ids = 1e9;
  const now = performance.now.bind(performance);
  const set = window.setTimeout.bind(window), clear = window.clearTimeout.bind(window);
  const held = new Map();
  performance.now = () => now() + ahead;
  window.setTimeout = (fn, ms, ...args) => {
    if (!(Number(ms) >= 60000)) return set(fn, ms, ...args);
    held.set(++ids, { at: performance.now() + Number(ms), fn, args });
    return ids;
  };
  window.clearTimeout = (id) => { if (!held.delete(id)) clear(id); };
  window.skip = (ms) => {
    ahead += ms;
    for (;;) {
      let due = null;
      for (const entry of held) if (entry[1].at <= performance.now() && (!due || entry[1].at < due[1].at)) due = entry;
      if (!due) return;
      held.delete(due[0]);
      due[1].fn(...due[1].args);
    }
  };
})()"""

# The permission to keep the screen on answered "denied", as Android's WebView answers it while it grants the lock;
# ``queried``, how many times the page asked. For ``viewer``'s ``before``.
DENIED = """(() => {
  window.queried = 0;
  const status = Object.assign(new EventTarget(), { name: "screen-wake-lock", state: "denied", onchange: null });
  Object.defineProperty(navigator, "permissions", { configurable: true, value: { query() {
    window.queried += 1;
    return Promise.resolve(status);
  } } });
})()"""

# The Instruments sheet's two choices (overlay.js), at any width: from 1200 px the rail's head; narrower, the bar's neck
# first, unless the necks' sheet is open already. Showing (``SHOW``) opens a pane, Sheet for (``SHEET_FOR``) draws the
# sheet for an instrument; each as a hand sets it, the entry of that id focused and clicked. Functions of
# the id, for ``b.js`` as for a tap's (test_viewer_sound.py's ``tapped``).
_MENU = """((f) => (id) => {
  if (!matchMedia('(min-width: 1200px)').matches && !document.querySelector('#necks[data-sheet]')) {
    document.getElementById('necks-open').click();
  }
  const entry = document.querySelector('#necks-' + f + ' [data-id="' + id + '"]');
  entry.focus({preventScroll: true});
  entry.click();
})"""
# The two choices as they stand, [what, the entry chosen] each; and every entry's name of one, by ``which`` ("showing").
CHOSEN = """[...document.querySelectorAll('#necks .ov-choice')].map((c) => { const on = c.querySelector('[aria-checked=true]');
  return [c.querySelector('[role=radiogroup]').getAttribute('aria-label'), on.getAttribute('aria-label') || on.textContent]; })"""
ENTRIES = """((which) => [...document.querySelectorAll('#necks-' + which + ' [role=radio]')]
  .map((o) => o.getAttribute('aria-label') || o.textContent))"""
SHOW = _MENU + "('showing')"
SHEET_FOR = _MENU + "('sheet-for')"
# The overlay's Harmony pane shown, at any width: Showing's last entry. An expression.
HARMONY_TAB = "(" + SHOW + ")('harmony')"
# The Harmony tab left by the width's own way: the sheet's ✕, or the rail's Hide.
LEAVE_HARMONY = "document.querySelector('#necks .ov-close, #necks .nk-hide').click()"


def _menu(b: Browser, which: str, id: str) -> None:
    b.js(f"({which})({json.dumps(id)})")
    assert b.wait(f"document.querySelector('#necks .ov-pane[data-tab={json.dumps(id)}]') !== null"
                  " && document.getElementById('necks').getAnimations().length === 0")


def show(b: Browser, id: str) -> None:
    """Showing set to ``id`` (an instrument's, or "harmony"), once its pane is drawn and the sheet, narrower, is up."""
    _menu(b, SHOW, id)


def sheet_for(b: Browser, id: str) -> None:
    """Sheet for set to ``id``: the sheet drawn for that instrument, and Showing on it again."""
    _menu(b, SHEET_FOR, id)


def harmony_tab(b: Browser) -> None:
    """The overlay's Harmony tab shown (``HARMONY_TAB``), once it is drawn and its sheet, narrower, has slid up."""
    b.js(HARMONY_TAB)
    assert b.wait("document.querySelector('#necks #harmony') !== null"
                  " && document.getElementById('necks').getAnimations().length === 0")


def written(tmp_path: Path, cho: str, name: str = "Title", **options) -> str:
    """The viewer of ``cho``, written as Artist/<name>/sheet.html under ``tmp_path``; its address. ``options`` are
    ``build_viewer``'s (``timed=``: the song's timed lyrics)."""
    page = tmp_path / "Artist" / name / "sheet.html"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(build_viewer(cho, **options), encoding="utf-8")
    return page.as_uri()


@contextmanager
def viewer(tmp_path: Path, url: str, *, width: int = 390, height: int = 844, mobile: bool = True,
           reduced: bool = False, args: Iterable[str] = (), before: Iterable[str] = ()) -> Iterator[Browser]:
    """The page at ``url`` in a Chromium of its own, ``width`` × ``height`` (``mobile``: a phone's, with
    touch), once its script ran; ``reduced``: with prefers-reduced-motion; ``args``: more of Chromium's switches;
    ``before``: scripts run in every document the page loads, before its own (``NO_STORAGE``)."""
    with Browser(Path(tempfile.mkdtemp(prefix="profile-", dir=tmp_path)), width=width, height=height,
                 mobile=mobile, args=args) as b:
        b.send("Emulation.setEmulatedMedia", features=[
            {"name": "prefers-reduced-motion", "value": "reduce" if reduced else "no-preference"}])
        for source in before:
            b.send("Page.addScriptToEvaluateOnNewDocument", source=source)
        b.open(url)
        assert b.wait("document.documentElement.dataset.ready === '1'")
        yield b


def drag(b: Browser, dy: float, *, start: float | None = None) -> None:
    """A finger drags the page by ``dy`` pixels (more than 0: on down the song) from ``start`` px down
    the screen (by default low for a drag down, high for one up), and lets go: it may glide on a little."""
    if start is None:
        start = 640 if dy > 0 else 200
    steps = 12
    b.send("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": 195, "y": start}])
    for i in range(1, steps + 1):
        b.send("Input.dispatchTouchEvent", type="touchMove", touchPoints=[{"x": 195, "y": start - dy * i / steps}])
        time.sleep(0.016)
    b.send("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])


def rest(b: Browser) -> None:
    """Until the page stops gliding after a drag: a tap on a page still moving only stops it, with no click."""
    last = None
    for _ in range(40):
        y = b.js("scrollY")
        if y == last:
            return
        last = y
        time.sleep(0.1)


def key(b: Browser, name: str, code: int) -> None:
    """A key pressed and let go where the focus is (``Browser.press`` knows Enter, Escape and Tab alone)."""
    for kind in ("keyDown", "keyUp"):
        b.send("Input.dispatchKeyEvent", type=kind, key=name, code=name, windowsVirtualKeyCode=code)


def tab(b: Browser, *, back: bool = False) -> None:
    """Tab, or Shift+Tab, where the focus is."""
    for kind in ("keyDown", "keyUp"):
        b.send("Input.dispatchKeyEvent", type=kind, key="Tab", code="Tab", windowsVirtualKeyCode=9,
               modifiers=8 if back else 0)


def tap_at(b: Browser, x: float, y: float) -> None:
    """A finger on the screen at ``x``, ``y``, lifted at once."""
    b.send("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": x, "y": y}])
    b.send("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])
    time.sleep(0.05)


def click_at(b: Browser, x: float, y: float) -> None:
    """The mouse pressed and let go at ``x``, ``y``."""
    for kind in ("mousePressed", "mouseReleased"):
        b.send("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", clickCount=1)
    time.sleep(0.05)


def double_tap(b: Browser, x: float, y: float) -> None:
    """Two taps at ``x``, ``y``, 80 ms apart: a double tap."""
    tap_at(b, x, y)
    time.sleep(0.03)  # tap_at rests 50 ms after its finger is lifted
    tap_at(b, x, y)


def entries(b: Browser) -> tuple[int, int]:
    """The browser's own history of the tab: the entry it is at (``currentIndex``) and how many it has."""
    found = b.send("Page.getNavigationHistory")
    return found["currentIndex"], len(found["entries"])


# What the protocol says of a step through the history once it is taken: in the document, or to another one.
_MOVED = ("Page.navigatedWithinDocument", "Page.frameNavigated")
# What the tab answers while it goes from one document to another in another process (a file's to about:blank).
_BETWEEN = "Not attached to an active page"


def _step(b: Browser, by: int, timeout: float = 10.0) -> None:
    """The browser's own Back (``by`` −1) or Forward (+1) as its button takes it, to the entry before or after the one
    it is at (``Page.navigateToHistoryEntry``), once taken: its ``currentIndex`` moved. A page that goes on from that
    entry by itself at once (``history.go``) may be back at the index it left by then, which the step's own event
    tells apart. Between two documents of two processes the tab answers nothing for a moment, which is no step yet."""
    found = b.send("Page.getNavigationHistory")
    at, seen = found["currentIndex"], len(b.events)
    assert 0 <= at + by < len(found["entries"]), f"no entry {at + by} in a history of {len(found['entries'])}"
    b.send("Page.navigateToHistoryEntry", entryId=found["entries"][at + by]["id"])
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            now = entries(b)[0]
        except BrowserError as e:
            if _BETWEEN not in str(e):
                raise
        else:
            if now != at or any(event.get("method") in _MOVED for event in b.events[seen:]):
                return
        time.sleep(0.03)
    raise AssertionError(f"the history stayed at entry {at}")


def back(b: Browser) -> None:
    """The browser's own Back, as its button (or a phone's) takes it: the entry before the one it is at."""
    _step(b, -1)


def forward(b: Browser) -> None:
    """The browser's own Forward: the entry after the one it is at."""
    _step(b, 1)


def tap(b: Browser, selector: str) -> None:
    """A finger on the first element ``selector`` finds in view, without scrolling to it, with no chord
    within a finger's reach: Chrome hit-tests a touch over an area, and a word beside a chord's larger
    target would open the chord's card. On the element's last line of text, as a word's box reaches up
    into the row of chords; one of the sheet's clear of the bar and the pill, at the foot."""
    x, y = spot(b, selector)
    b.send("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": x, "y": y}])
    b.send("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])


def spot(b: Browser, selector: str) -> list[float]:
    """Where ``tap`` puts its finger on the first element ``selector`` finds in view: its ``x`` and ``y``."""
    clear = 120 if selector.startswith("#sheet") else 0
    box = b.js(f"""(() => {{
      const at = (r) => [r.x + r.width / 2, r.bottom - Math.min(8, r.height / 2)];
      const near = [[0, 0], [-12, 0], [12, 0], [0, -12], [0, 12], [-9, -9], [9, -9], [-9, 9], [9, 9]];
      const el = [...document.querySelectorAll({json.dumps(selector)})].find((e) => {{
        const r = e.getBoundingClientRect();
        if (!r.width || r.top < 0 || r.bottom > innerHeight - {clear}) return false;
        const [x, y] = at(r);
        if (!e.contains(document.elementFromPoint(x, y))) return false;
        return near.every(([dx, dy]) => {{ const hit = document.elementFromPoint(x + dx, y + dy);
          return !(hit && hit.closest(".c")); }}); }});
      return el ? at(el.getBoundingClientRect()) : null; }})()""")
    assert box, f"nothing in view is {selector}"
    return box


# --- a sheet's parts marked (test_viewer_found.py, test_viewer_harmony_tab.py) ---------------------------------------

# Verse, Chorus 1 and Chorus 3 play the axis loop, Chorus 2 I–IV; its parts "Verse", "Chorus 1", "Chorus 2",
# "Chorus 3".
AXIS = ("{title: T}\n{key: C}\n{comment: Verse}\n[Am]a [F]b [C]c [G]d\n[Am]a [F]b [C]c [G]d\n"
        "{comment: Chorus}\n[C]a [G]b [Am]c [F]d\n[C]a [G]b [Am]c [F]d\n{comment: Chorus}\n[C]a [F]b [C]c [F]d\n"
        "{comment: Chorus}\n[C]a [G]b [Am]c [F]d\n[C]a [G]b [Am]c [F]d\n")


def found_sections(b: Browser) -> list[int]:
    """The sections marked (``section.sec.found``), by their place in the sheet."""
    return b.js("[...document.querySelectorAll('#sheet > section.sec')].flatMap((s, n) => "
                "s.classList.contains('found') ? [n] : [])")


def tags(b: Browser) -> list[str]:
    """The words of each marked section's heading's tag."""
    return b.js("[...document.querySelectorAll('#sheet > section.sec > h2.lbl > .found-tag')].map((t) => t.textContent)")


def pill(b: Browser) -> str | None:
    """The parts pill's words, or None while it isn't shown."""
    return b.js("""(() => { const p = document.getElementById('found-pill');
      return p && p.checkVisibility() ? p.querySelector('.found-words').textContent : null; })()""")


def members(b: Browser) -> dict:
    """The address's ``parts``, ``part`` and ``lens``, those it holds."""
    return b.js("Object.fromEntries([...new URLSearchParams(location.hash.slice(1))]"
                ".filter(([k]) => ['parts', 'part', 'lens'].includes(k)))")


def address(b: Browser) -> str:
    """The address's fragment, as written (no ``#``)."""
    return b.js("location.hash.slice(1)")
