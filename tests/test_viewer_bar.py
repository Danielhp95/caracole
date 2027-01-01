"""caracole.viewer: the bar at the foot of the sheet viewer (page.py ``_CONTROLS``, viewer.js).

[− key +] [necks] [neck] [⇣] [⋯]: the song a semitone down or up, with its key in short; from 1200 px, the rail
of chord necks shown or hidden (its tests are test_viewer_necks.py's); below 1200 px, in its place, the overlay's sheet
up or down (test_viewer_overlay_sheet.py's); scrolling by itself, an arrow lit while it is on; and the settings, the
text size and the theme first, where All chord shapes is the strip's one switch. Each after the key says its word
under its icon (Instruments, Scroll, More). It slides away as you scroll down, and comes back when you scroll up, tap
the page or reach the end. From 1200 px it is a toolbar under the song's title instead (test_viewer_toolbar.py). The
tests that scroll and tap run in a Chromium of their own on real time (helpers/browser.py's ``Browser``).
"""

from __future__ import annotations

from pathlib import Path

from helpers import viewer_pages as pages
from helpers.browser import Browser, in_chromium
from helpers.viewer_pages import key, rest

from caracole.chordpro import to_chordpro

FIXTURES = Path(__file__).parent / "fixtures" / "chordpro"
UG_CHO = (FIXTURES / "ug_sheet.cho").read_text(encoding="utf-8")  # G shapes, capo 2
MINOR = to_chordpro("[ch]Cm[/ch]      [ch]Ab[/ch]\nTiny minor words\n[ch]Bb[/ch]     [ch]G7[/ch]\nand back home",
                    title="Minor", artist="Placeholders", key="Cm")
NO_KEY = "{title: T}\n{artist: A}\n{capo: 1}\n[(G)]la [H7]lo\n"
LONG = "{title: Long Song}\n{artist: Synthetic}\n{key: G}\n" + "".join(
    f"[G]Synthetic line [D]number {n} [Em]made up to [C]scroll by\n" for n in range(120))


# The bar as you see it: there or not, slid away or not, and what it says.
BAR = """(() => {
  const q = (s) => document.querySelector(s);
  const bar = q("#bar"), r = bar.getBoundingClientRect(), now = q("#key-now");
  const where = r.height === 0 ? "hidden" : r.top >= innerHeight - 1 ? "away"
    : Math.abs(r.bottom - innerHeight) < 1 ? "shown" : "moving";
  return {where, main: now.querySelector(".k").textContent, sub: now.querySelector(".d").textContent,
          full: q("#key-full").textContent, chord: q('#sheet .c[data-c="0"]') ? q('#sheet .c[data-c="0"]').textContent : "",
          hash: location.hash, focus: document.activeElement ? document.activeElement.id : "",
          fs: q("#fs-now").textContent,
          font: getComputedStyle(q("#sheet")).fontSize, panel: !q("#panel").hidden,
          more: q("#more").getAttribute("aria-expanded"), scrim: q("#scrim") !== null, inert: q(".page").inert,
          pill: !q("#pill").hidden, y: Math.round(scrollY)};
})()"""


def written(tmp_path: Path, cho: str = LONG, name: str = "Title") -> str:
    return pages.written(tmp_path, cho, name)


def viewer(tmp_path: Path, url: str | None = None, **options):
    """The viewer at ``url`` (a long sheet's, by default) in a Chromium of its own, once its script ran."""
    return pages.viewer(tmp_path, url or written(tmp_path), **options)


def bar(b: Browser) -> dict:
    return b.js(BAR)


def settled(b: Browser, where: str) -> bool:
    """Whether the bar comes to be ``where`` ("shown", "away", "hidden") within two seconds."""
    return b.wait(f"({BAR}).where === {where!r}", 2)


def watch_slides(b: Browser) -> None:
    """From now on, note whether the bar is ever told to slide away (``slid``): the page decides it in its
    scroll handler, at once, so this sees a slide the moment it starts, however short."""
    b.js("""(() => { window.slides = 0; const bar = document.querySelector('#bar');
      new MutationObserver(() => { if (bar.classList.contains('away')) window.slides += 1; })
        .observe(bar, { attributes: true, attributeFilter: ['class'] }); })()""")


def slid(b: Browser) -> bool:
    """Whether the bar was told to slide away since ``watch_slides``, once the scrolls sent so far have
    come to rest and the page has drawn two frames since (in which their scroll events fire)."""
    rest(b)
    b.js("new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))")
    return b.js("window.slides") > 0


# --- the page as written ---------------------------------------------------------------------------


# --- what it says ------------------------------------------------------------------------------------


# --- what it does ------------------------------------------------------------------------------------


@in_chromium
def test_minus_and_plus_transpose_a_semitone_at_a_time(tmp_path):
    with viewer(tmp_path, written(tmp_path, UG_CHO)) as b:
        before = bar(b)
        b.click("#t-up")
        up = bar(b)
        b.click("#t-down")
        b.click("#t-down")
        down = bar(b)
    assert (before["main"], before["chord"], before["hash"]) == ("G", "G", "")
    assert (up["main"], up["sub"], up["chord"], up["hash"]) == ("Ab (+1)", "major", "Ab", "#t=1")
    assert up["full"] == "Ab shapes (+1) · capo 2 · sounds Bb"
    assert down["hash"] == "#t=-1" and down["main"] == "F# (−1)" and down["chord"] == "F#" and down["sub"] == "major"
    assert not up["panel"] and not down["panel"] and up["where"] == down["where"] == "shown"  # nothing opened


STATUS = "document.querySelector('#key-status').textContent"


@in_chromium
def test_minus_and_plus_are_said_to_a_screen_reader_and_nothing_else_is(tmp_path):
    # #key-status says the key's whole line as − and + move it; nothing as the page opens, nothing for a change of text
    # size, and nothing where something else says it: the settings' Transpose (an output) while they are open, the key's
    # own name as a key chosen from the list gives it the focus back. Then it is cleared, so the next line said is a
    # change, even to the one said last.
    with viewer(tmp_path, written(tmp_path, UG_CHO)) as b:
        loaded = b.js(STATUS)
        b.js("document.getElementById('bigger').click()")  # the settings' A+, the settings closed
        sized = b.js(STATUS)
        b.click("#t-up")
        up = [b.js(STATUS), bar(b)["full"]]
        b.click("#t-down")
        down = [b.js(STATUS), bar(b)["full"]]
        b.click("#key-now")
        assert b.wait("!document.querySelector('#key-list').hidden")
        b.click('#key-items button[data-k="1"]')
        assert b.wait("document.querySelector('#key-list').hidden")
        chosen = [b.js(STATUS), bar(b)["full"], bar(b)["focus"]]
        b.click("#t-down")  # back to the line said last: said again
        again = [b.js(STATUS), bar(b)["full"]]
        b.click("#more")
        assert b.wait("!document.querySelector('#panel').hidden")
        b.click("#t-up")
        settings = [b.js(STATUS), b.js("document.querySelector('#key-now .k').textContent + "
                                       "document.querySelector('#key-now .d').textContent")]
    assert loaded == "" and sized == ""
    assert up == ["Ab shapes (+1) · capo 2 · sounds Bb"] * 2
    assert down == ["G shapes · capo 2 · sounds A"] * 2
    assert chosen == ["", "Ab shapes (+1) · capo 2 · sounds Bb", "key-now"]  # its name says it as it takes the focus
    assert again == ["G shapes · capo 2 · sounds A"] * 2
    assert settings == ["", "Ab (+1)major"]  # the bar's key says it, the settings open beside it


@in_chromium
def test_the_settings_text_line_changes_the_size(tmp_path):
    with viewer(tmp_path) as b:
        b.click("#more")
        opened = bar(b)
        b.click("#bigger")
        b.click("#bigger")
        bigger = bar(b)
        size = b.js("getComputedStyle(document.documentElement).getPropertyValue('--fs').trim()")
    assert opened["panel"] and opened["fs"] == "18 px"
    assert bigger["fs"] == "22 px" and bigger["font"] == "22px" and bigger["hash"] == "#fs=22" and size == "22px"
    assert bigger["panel"] and bigger["focus"] == "bigger"  # the settings stay open, A+ keeps the focus


@in_chromium
def test_the_line_being_read_stays_in_sight_as_the_text_grows_and_as_the_phone_turns(tmp_path):
    """The lines above it take other heights then, and the browser scrolls with them: the page leaves it to."""
    line = "document.querySelectorAll('#sheet p.l')[60].getBoundingClientRect().top"
    with viewer(tmp_path) as b:
        b.js(f"scrollBy(0, {line} - 200)")
        rest(b)
        for size in ("bigger", "bigger", "bigger", "smaller", "smaller", "smaller"):
            b.js(f"document.getElementById('{size}').click()")
            rest(b)
            assert 0 < b.js(line) < 400, size
        for width, height in ((844, 390), (390, 844)) * 2:
            b.send("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=True)
            assert b.wait(f"innerWidth === {width}")
            rest(b)
            assert 0 < b.js(line) < height, (width, b.js(line))


@in_chromium
def test_play_starts_the_scroll_and_the_pill_takes_the_bars_place(tmp_path):
    with viewer(tmp_path) as b:
        b.click("#scroll")
        counting = bar(b)
        status = b.js("document.querySelector('#scroll-status').textContent")
        b.click("#pill-end")
        ended = bar(b)
    # Pressed by the mouse, Scroll and × take no focus and give none (screen.js steer): it stays on the page, so that no
    # button the bar hides holds the next key (pressed from the keyboard, ▶ takes it, then Scroll: test_viewer_scroll.py).
    assert counting["pill"] and counting["where"] == "hidden" and counting["focus"] == ""
    assert status == "Scrolling in 3 s"
    assert not ended["pill"] and ended["where"] == "shown" and ended["focus"] == ""


# The strip of chord shapes and the settings' All chord shapes, its one switch.
SHAPES = """(() => {
  const strip = document.querySelector("#strip");
  return {strip: !strip.hidden && strip.querySelectorAll("button").length > 0,
          chip: document.querySelector("#strip-toggle").getAttribute("aria-pressed")};
})()"""


def shapes(b: Browser) -> dict:
    return b.js(SHAPES)


def all_chord_shapes(b: Browser) -> None:
    """The strip shown or hidden by its one switch, the settings' All chord shapes: ⋯, then the switch."""
    b.click("#more")
    b.click("#strip-toggle")


@in_chromium
def test_all_chord_shapes_is_kept_across_a_reload(tmp_path):
    # On a phone the strip shows by default: the switch hides it, kept for the song, and shows it again.
    url = written(tmp_path, UG_CHO)
    with viewer(tmp_path, url) as b:
        start = shapes(b)
        all_chord_shapes(b)
        b.open(url)
        assert b.wait("document.documentElement.dataset.ready === '1'")
        hidden = shapes(b)
        all_chord_shapes(b)
        b.open(url)
        assert b.wait("document.documentElement.dataset.ready === '1'")
        again = shapes(b)
    assert start["strip"] and start["chip"] == "true"
    assert not hidden["strip"] and hidden["chip"] == "false"
    assert again["strip"] and again["chip"] == "true"


@in_chromium
def test_the_keyboard_reaches_every_control_even_when_the_bar_is_away(tmp_path):
    # At 1100 px, the widest the bar is at the foot (from 1200 px it is a toolbar under the title, which never slides
    # away: test_viewer_toolbar.py).
    with viewer(tmp_path, width=1100, height=800, mobile=False) as b:
        b.send("Input.dispatchMouseEvent", type="mouseWheel", x=550, y=400, deltaX=0, deltaY=600)
        assert settled(b, "away")
        # The focus after the song's last line, without scrolling there (the end of the song brings the bar back).
        b.js("(() => { const end = document.createElement('span'); end.tabIndex = -1; "
             "document.getElementById('sheet').after(end); end.focus({preventScroll: true}); })()")
        assert bar(b)["where"] == "away"
        order = []
        for _ in range(6):
            b.press("Tab")
            order.append(bar(b)["focus"])
        back = settled(b, "shown")
        # A control with the keyboard's focus is never slid out of sight, whatever scrolls the page.
        watch_slides(b)
        key(b, "PageDown", 34)
        b.send("Input.dispatchMouseEvent", type="mouseWheel", x=550, y=400, deltaX=0, deltaY=600)
        down = b.wait(f"({BAR}).y > 600", 2)
        kept = down and not slid(b) and bar(b)["where"] == "shown"
        b.press("Enter")  # ⋯
        opened = bar(b)
    # the key a button between − and + (its list), the neck after it (the overlay's sheet, at 1100)
    assert order == ["t-down", "key-now", "t-up", "necks-open", "scroll", "more"]
    assert back and kept and opened["panel"]


# --- in a songbook ------------------------------------------------------------------------------------


# --- the song's end ----------------------------------------------------------------------------------
