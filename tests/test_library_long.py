"""A long list on index.html (stage 1e of the library page's redesign), in Chromium: what is off the screen isn't laid
out. Each artist's band of 50 lines or fewer, and each run of lines or of folded artists (``div.run``: 40 a run, the
last of a sequence 8 or more, else none), has ``content-visibility: auto`` (``.cv``, library.css), with an estimate of
its height from what it holds (``--bands``, ``--lines``, ``--folds``: library.js ``render``) and library.css's heights
(``--band-h``, ``--line-h``, ``--fold-h``); the dividers, find in page, a card's menu and the laptop's placing of a
line's buttons are as they were. Most tests read tests/helpers/big_library.py's library of 600 songs."""

from __future__ import annotations

import json

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError



pytestmark = CHROMIUM_MARKS  # every test here opens the page in Chromium

RUN, RUN_MIN, BIG_GROUP = 40, 8, 50  # library.js's
PHONE = {"width": 390, "height": 844, "mobile": True}
LAPTOP = {"width": 1280, "height": 900}
SIZES = pytest.mark.parametrize("size", [PHONE, LAPTOP], ids=["390", "1280"])
FRAMES = "new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))"


@pytest.fixture(scope="module")
def big(tmp_path_factory):
    """big_library's library of 600 songs, built once for the module: its index.html's address."""
    from helpers.big_library import build

    return build(tmp_path_factory.mktemp("long") / "lib", 600).resolve().as_uri()


def _open(tmp_path, url, size, *, before=None):
    try:
        b = Browser(tmp_path / "chrome", **size)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    try:
        if before:
            b.send("Page.addScriptToEvaluateOnNewDocument", source=before)
        b.open(url)
        assert b.wait("!document.body.classList.contains('drawing')", 60)
        b.js(FRAMES)
    except BaseException:
        b.close()
        raise
    return b


def _sort(b, by):
    b.js(f"(() => {{ const s = document.getElementById('sort'); s.value = {json.dumps(by)}; "
         "s.dispatchEvent(new Event('change')); })()")
    b.js(FRAMES)


# What the list is cut into: each band group (its lines, whether it is .cv and content-visibility: auto), each run
# (its lines, whether it is the last of its sequence of runs, .cv, auto, what it holds and its counts), the elements
# with content-visibility: auto holding fewer than two lines, and for each line in no .cv, how long its sequence is
# (its folded artist's and those beside it, or its flat list's lines).
SHAPE = r"""(() => {
  const list = document.getElementById("list");
  const auto = (e) => getComputedStyle(e).contentVisibility === "auto";
  const lines = (e) => e.querySelectorAll(".line").length;
  const out = { bands: [], runs: [], singles: [], loose: [] };
  for (const s of list.querySelectorAll("section.artist:not(.folded)")) {
    out.bands.push({ n: lines(s), cv: s.classList.contains("cv"), auto: auto(s) });
  }
  for (const r of list.querySelectorAll("div.run")) {
    const next = r.nextElementSibling;
    out.runs.push({ n: lines(r), last: !(next && next.matches("div.run")), cv: r.classList.contains("cv"), auto: auto(r),
      holds: [...new Set(Array.from(r.children, (c) => c.matches("section.artist.folded") ? "folds"
        : c.matches("article.line") ? "lines" : c.tagName))],
      counts: ["--bands", "--lines", "--folds"].map((p) => r.style.getPropertyValue(p)) });
  }
  for (const e of list.querySelectorAll("*")) if (auto(e) && lines(e) < 2) out.singles.push(e.tagName + "." + e.className);
  const folded = (s) => Boolean(s && s.matches("section.artist.folded"));
  for (const line of list.querySelectorAll(".line")) {
    if (line.closest(".cv")) continue;
    const section = line.closest("section");
    let n = lines(section);
    if (folded(section)) {
      // the folded artists in a row around it, in the groups' box (a run's are its own: none is loose)
      n = 1;
      for (let s = section.previousElementSibling; folded(s); s = s.previousElementSibling) n += 1;
      for (let s = section.nextElementSibling; folded(s); s = s.nextElementSibling) n += 1;
    }
    out.loose.push(n);
  }
  return out;
})()"""


def _check_shape(shape):
    for band in shape["bands"]:
        if band["n"] <= BIG_GROUP:
            assert band["cv"] and band["auto"], band
        else:
            assert not band["cv"] and not band["auto"], band
    for run in shape["runs"]:
        assert run["cv"] and run["auto"], run
        assert (RUN_MIN if run["last"] else 30) <= run["n"] <= 50, run
    assert shape["singles"] == [], shape["singles"]
    assert all(n < RUN_MIN for n in shape["loose"]), shape["loose"]


def test_find_in_page_finds_a_song_off_the_screen(big, tmp_path):
    b = _open(tmp_path, big, PHONE)
    try:
        last = b.js("(() => { const l = [...document.querySelectorAll('#list .cv .line')].pop(); "
                    "return [l.querySelector('h3').textContent, l.checkVisibility({ contentVisibilityAuto: true })]; })()")
        assert last[1] is False, last  # skipped: not laid out
        assert b.js(f"window.find({json.dumps(last[0])})") is True
        assert b.wait("[...document.querySelectorAll('#list .cv .line')].pop().checkVisibility({ contentVisibilityAuto: true })")
    finally:
        b.close()


# The page's scroll once it has stood still for 20 frames: a smooth scroll over, and anything after it.
SETTLED = """new Promise((done) => { let last = -1, still = 0;
  const step = () => { if (scrollY === last) still += 1; else { still = 0; last = scrollY; }
    if (still > 20) done(scrollY); else requestAnimationFrame(step); };
  requestAnimationFrame(step); })"""
# The page's scroll each frame from now on (window.__trace), and how many frames there were at the first scrollend
# (window.__ended); window.__tracing = false stops it.
TRACE = """(() => { window.__trace = []; window.__ended = -1; window.__tracing = true;
  const tick = () => { window.__trace.push(Math.round(scrollY)); if (window.__tracing) requestAnimationFrame(tick); };
  requestAnimationFrame(tick);
  addEventListener("scrollend", () => { if (window.__ended < 0) window.__ended = window.__trace.length; }, { once: true });
})()"""
JUMP_TO = "[...document.querySelectorAll('#jump button')].find((x) => x.textContent === {}).click()"


@SIZES
@pytest.mark.parametrize("by", ["artist", "title"])
def test_the_a_to_z_strip_lands_where_it_aims_however_far(big, tmp_path, size, by):
    # A smooth scroll's end is set as it starts, while the runs it passes are as tall as their estimates: laid out on
    # the way, they would make a long jump land off its group or line (under the bar, or short of it). It lands where an
    # instant jump does, the rest of the way a smooth scroll too, never a snap.
    b = _open(tmp_path, big, size)
    try:
        if by != "artist":
            _sort(b, by)
        letters = b.js("[...document.querySelectorAll('#jump button')].map((x) => x.textContent)")
        assert len(letters) > 10, letters
        for letter in (letters[len(letters) * 2 // 3], letters[2], letters[-4]):  # far down, back up, down again
            b.js(TRACE)
            b.js(JUMP_TO.format(json.dumps(letter)))
            landed = b.js(SETTLED)
            b.js("window.__tracing = false")
            trace, ended = b.js("window.__trace"), b.js("window.__ended")
            assert ended > 0, (letter, trace)
            at_end, rest = trace[ended - 1], trace[ended:]
            if abs(landed - at_end) > 2:  # set right after the scroll's end: through frames between, not at once
                between = [y for y in rest if min(at_end, landed) + 1 < y < max(at_end, landed) - 1]
                assert between, (letter, at_end, landed, rest[:12])
            assert b.js("document.activeElement.matches('#list section.artist, #list .line')"), letter
            b.js("document.activeElement.scrollIntoView({ block: 'start' })")  # where an instant jump puts it
            assert abs(b.js(SETTLED) - landed) <= 1, (letter, landed, b.js("scrollY"))
    finally:
        b.close()


# --- a focused line's ring ------------------------------------------------------------------------------------------


# --- the laptop's buttons placed before the frame is painted ------------------------------------------------------

# Before the page's scripts: the list beside the pane narrowed to 470 px (a stylesheet the document adopts, which the
# page's policy doesn't govern), so that a line's two or three icon tiles don't fit beside its title and its artist and
# go under its title, as six beside a long name do in the list's own 760 px (test_library_card_place.py): the long
# list then holds lines placePlays puts under their title, on the screen and far down. (520 px did, while a line kept
# its chevron's 36 px.)
NARROW = r"""(() => {
  const sheet = new CSSStyleSheet();
  sheet.replaceSync("@media (min-width: 1200px) { "
    + ".lib-cols { grid-template-columns: minmax(0, 470px) minmax(400px, 1fr); } }");
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
})();"""




# --- the laptop's buttons placed where a run shows --------------------------------------------------------------

# Before the page's scripts: each read of a layout inside a run the browser skips (getBoundingClientRect,
# getClientRects) that is off the screen counted, as it lays the run out for that read. (A run on the screen that a
# draw of the list has just made is skipped until the next frame lays it out: its lines are read, as they would be.)
FORCED = r"""(() => {
  window.__forced = [];
  const box = Element.prototype.getBoundingClientRect;
  for (const name of ["getBoundingClientRect", "getClientRects"]) {
    const real = Element.prototype[name];
    Element.prototype[name] = function () {
      const cv = this.closest && this.closest(".cv");
      if (cv && cv !== this && this.checkVisibility() && !this.checkVisibility({ contentVisibilityAuto: true })) {
        const at = box.call(cv);
        if (at.bottom <= 0 || at.top >= innerHeight) window.__forced.push(this.tagName + "." + this.className);
      }
      return real.call(this);
    };
  }
})();"""

# The last run's lines: whether each is laid out, whether its buttons are under its title, and whether they would wrap
# on one row (library.js placePlays's rule), read with its class taken off and put back.
LAST_RUN = r"""(() => {
  const runs = document.querySelectorAll("#list .run");
  return [...runs[runs.length - 1].querySelectorAll(".line")].map((line) => {
    const shown = line.checkVisibility({ contentVisibilityAuto: true });
    const under = line.classList.contains("plays-under");
    let wraps = null;
    if (shown) {
      line.classList.remove("plays-under");
      const chips = line.querySelectorAll(":scope > .line-title > .line-plays > .play");
      wraps = chips.length > 1 && chips[chips.length - 1].getBoundingClientRect().top
        > chips[0].getBoundingClientRect().top + 1;
      if (under) line.classList.add("plays-under");
    }
    return { title: line.querySelector("h3").textContent, shown, under, wraps };
  });
})()"""


def test_a_line_far_down_is_placed_once_its_run_shows_and_no_skipped_run_is_laid_out(big, tmp_path):
    # From 1200 px a folded or flat line's buttons go under its title where they don't fit beside it (placePlays):
    # measured for the lines on the screen alone, never by laying out a run the browser skips; a line far down is
    # placed as its run comes on the screen. The list narrowed (NARROW), so that some of them go under their title.
    b = _open(tmp_path, big, LAPTOP, before=NARROW + FORCED)
    try:
        _sort(b, "title")  # flat lines, in runs
        assert b.js("window.__forced") == []
        before = b.js(LAST_RUN)
        assert not any(line["shown"] or line["under"] for line in before), before  # skipped, never placed
        b.js("scrollTo(0, document.scrollingElement.scrollHeight)")
        assert b.wait("(() => { const runs = document.querySelectorAll('#list .run'); const l = runs[runs.length - 1]"
                      ".querySelector('.line'); return l.checkVisibility({ contentVisibilityAuto: true }); })()")
        forced = b.js("window.__forced")
        assert b.wait(f"{LAST_RUN}.every((l) => !l.shown || l.under === l.wraps)", 10), b.js(LAST_RUN)
        after = b.js(LAST_RUN)
        assert any(line["under"] for line in after), after  # some of them under their title
        assert forced == [] and b.js("window.__forced") == [], forced
    finally:
        b.close()


# --- no action reads the layout of more lines when the library grows ---------------------------------------------

# Before the page's scripts: each layout read of an element inside #list (getBoundingClientRect, getClientRects,
# checkVisibility, getComputedStyle, the offset*, client* and scroll* getters) counted, by the action in hand.
READS = r"""(() => {
  window.__reads = 0;
  const inList = (e) => e && e.nodeType === 1 && e.closest && e.closest("#list") !== null;
  for (const name of ["getBoundingClientRect", "getClientRects", "checkVisibility"]) {
    const real = Element.prototype[name];
    Element.prototype[name] = function () { if (inList(this)) window.__reads += 1; return real.apply(this, arguments); };
  }
  const style = window.getComputedStyle;
  window.getComputedStyle = function (e) { if (inList(e)) window.__reads += 1; return style.apply(this, arguments); };
  const getters = [];
  for (const proto of [Element.prototype, HTMLElement.prototype]) {
    for (const name of Object.getOwnPropertyNames(proto)) {
      if (!/^(offset|client|scroll)(Width|Height|Top|Left)$/.test(name)) continue;
      const d = Object.getOwnPropertyDescriptor(proto, name);
      if (!d || !d.get) continue;
      Object.defineProperty(proto, name, { ...d, get() { if (inList(this)) window.__reads += 1; return d.get.call(this); } });
    }
  }
})();"""


def _reads_per_action(tmp_path, url):
    b = _open(tmp_path, url, PHONE, before=READS)
    counts = {}
    try:
        counts["load"] = b.js("window.__reads")

        def action(name, run):
            b.js("window.__reads = 0")
            run()
            b.js(FRAMES)
            b.js(FRAMES)
            counts[name] = b.js("window.__reads")

        def type_ra():
            b.js("document.querySelector('#q').focus()")
            b.type("ra")
            assert b.wait("document.querySelector('#q').value === 'ra'")

        def open_card():
            b.js("document.querySelector('#q').blur()")
            b.js("scrollTo(0, 0)")
            assert b.wait("document.querySelector('#list article.line > .line-more') !== null")
            b.js("document.querySelector('#list article.line > .line-more').click()")

        def clear():
            b.js("(() => { const q = document.querySelector('#q'); q.value = ''; "
                 "q.dispatchEvent(new Event('input', { bubbles: true })); })()")

        action("type ra", type_ra)
        action("open a card", open_card)
        action("clear the box", clear)
        action("scroll to the end", lambda: b.js("scrollTo(0, document.scrollingElement.scrollHeight)"))
    finally:
        b.close()
    return counts


def test_no_action_reads_the_layout_of_more_lines_with_more_songs(tmp_path_factory):
    from helpers.big_library import build

    counts = {}
    # 700: as few songs as still give the big artist more than a band's 50 lines
    # (library.js BIG_GROUP; big_library's songs * 3 / 40 is 52), which 200 doesn't
    for songs in (200, 700):
        url = build(tmp_path_factory.mktemp(f"reads{songs}") / "lib", songs).resolve().as_uri()
        counts[songs] = _reads_per_action(tmp_path_factory.mktemp(f"chrome{songs}"), url)
    print(counts)
    for action, few in counts[200].items():
        many = counts[700][action]
        assert few <= 12 and many <= 12, (action, counts)
        assert abs(many - few) <= 2, (action, counts)
