"""A pressed link is tinted until its page shows (the page-transitions spec's D1), in Chromium, through caracole serve:
on the library page, a sheet and the Guitar Pro page, a link that loads another document is tinted the moment it is
pressed (``a[href]:active``, base.css and viewer.css: the accent at ``--press``, 16 % light and 24 % dark, laid over
the link's own background) and keeps the tint
while the next page is on its way (class ``pressed``, set by the page's script on its click: library.js, layers.js,
guitar.js), taken off as a page is shown again (``pageshow``, the browser's back/forward cache) and 3 s after it was
set (a link the app answers natively, which leaves the page where it is). A link to the page's own address (a
fragment), a download or one that opens elsewhere is never pressed. A pressed tile stands out from the others in either
theme, and a filled primary button pressed keeps its label readable (its hover's shade, not the tint over its accent).
The tap highlight stays transparent (the owner's ask of 2026-11-23), and serve's own pages, which carry no script, have
the ``:active`` tint alone.

A page on its way is held back by its server (``serving``'s ``slow``), as a phone's server builds the library page,
so that what the page shows meanwhile can be asked."""

from __future__ import annotations

import base64
import json
import threading
import time
from dataclasses import replace
from urllib.parse import urlencode

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.guitar import SYNTHETIC, alphatab_dir, keep_guitar
from helpers.png import png_rgb
from test_viewer_back import (
    GUITAR_SONG,
    LIBRARY_AGAIN,
    NAVIGATION,
    SHEET_SONG,
    SHOWS,
    library,
    link_of,
    opened_library,
)

from caracole.songs import update_song
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

from conftest import add_song

pytestmark = CHROMIUM_MARKS

SHEET = "Lantern/Pine%20Needles/sheet.html"
HELD = 2.0  # seconds a page held back is on its way
NO_CACHE = "--disable-back-forward-cache"
# The tint the rule gives, measured in the page itself: a probe of the accent and the strength (--press) the element
# sees, laid as the rule lays it, so that the comparison is of computed values, whatever the browser writes them as.
TINT_OF = """((el) => {
  const probe = el.parentNode.appendChild(document.createElement('span'));
  const style = getComputedStyle(el);
  const tint = `color-mix(in srgb, ${style.getPropertyValue('--accent').trim()} ${style.getPropertyValue('--press').trim()}, transparent)`;
  probe.style.backgroundImage = `linear-gradient(${tint}, ${tint})`;
  const laid = getComputedStyle(probe).backgroundImage;
  probe.remove();
  return laid;
})"""
APART = 40  # how far apart, in RGB, a pressed tile's colour on screen is from an unpressed one's, in either theme
READABLE = 4.5  # WCAG's contrast for a label
# Every click the page didn't prevent itself, prevented after it (a window listener, the last to hear it): the page
# stays, as it does under a link the app answers natively.
STAY = "addEventListener('click', (e) => { if (e.target.closest && e.target.closest('a')) e.preventDefault(); });"


@pytest.fixture
def serving():
    """``serving(cfg, slow)``: caracole serve on a free port for ``cfg``, its address; ``slow``, a dict whose ``paths``
    (request targets, fragment and query left out) are answered ``seconds`` late. Shut down after the test."""
    started = []

    def start(cfg, slow: dict | None = None) -> str:
        app = WebApp(cfg, JobQueue(lambda args, emit: 0), allowed=allowed_hosts("127.0.0.1"), csrf="tok")
        if slow is not None:
            answer = app.handle

            def handle(request):
                if request.target.split("#")[0].split("?")[0] in slow["paths"]:
                    time.sleep(slow["seconds"])
                return answer(request)

            app.handle = handle
        server = make_server(app, "127.0.0.1", 0)
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        started.append(server)
        return f"http://127.0.0.1:{server.server_address[1]}/"

    yield start
    for server in started:
        server.shutdown()
        server.server_close()


def browser(tmp_path, *args: str) -> Browser:
    try:
        return Browser(tmp_path / "chrome", width=1280, height=900, args=args)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")


def background(page: Browser, selector: str) -> str:
    """What the element's background lays over its colour: the tint, when it has one."""
    return page.js(f"getComputedStyle(document.querySelector({json.dumps(selector)})).backgroundImage")


def tint(page: Browser, selector: str) -> str:
    return page.js(f"{TINT_OF}(document.querySelector({json.dumps(selector)}))")


def active_background(page: Browser, selector: str) -> str:
    """The element's background image while it is held down (``:active`` forced on it by the DevTools protocol), once a
    transition the page gives it is over."""
    page.send("DOM.enable")
    page.send("CSS.enable")
    root = page.send("DOM.getDocument")["root"]["nodeId"]
    node = page.send("DOM.querySelector", nodeId=root, selector=selector)["nodeId"]
    assert node, selector
    page.send("CSS.forcePseudoState", nodeId=node, forcedPseudoClasses=["active"])
    try:
        time.sleep(0.3)
        return background(page, selector)
    finally:
        page.send("CSS.forcePseudoState", nodeId=node, forcedPseudoClasses=[])


def box(page: Browser, selector: str) -> dict:
    """A spot of the element's own background in the window: a few pixels in from its top left corner, clear of
    what it holds, in the document's coordinates (a screenshot's clip)."""
    return page.js(f"""(() => {{ const r = document.querySelector({json.dumps(selector)}).getBoundingClientRect();
      return {{ x: r.left + scrollX + 3, y: r.top + scrollY + 3, width: 2, height: 2, scale: 1 }}; }})()""")


def shown(page: Browser, selector: str, spot: dict | None = None) -> tuple[int, int, int]:
    """The colour on screen at the element's spot (``spot``, else measured now): a screenshot, which the browser
    answers while a page is on its way, as the page's own script doesn't."""
    spot = spot or box(page, selector)
    data = page.send("Page.captureScreenshot", format="png", clip=spot)["data"]
    return png_rgb(base64.b64decode(data))[0][0]


def looks(page: Browser, selector: str) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    """The element's colour on screen pressed (the class set by hand) and as it is, the mouse over it as a click leaves
    it (a tile's hover under the tint), once it is scrolled into the middle of the window."""
    page.js(f"document.querySelector({json.dumps(selector)}).scrollIntoView({{ block: 'center' }})")
    page.scroll_settled()
    x, y = page.js(f"""(() => {{ const r = document.querySelector({json.dumps(selector)}).getBoundingClientRect();
      return [r.left + r.width / 2, r.top + r.height / 2]; }})()""")
    page.send("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
    page.js(f"document.querySelector({json.dumps(selector)}).classList.add('pressed')")
    time.sleep(0.3)
    as_pressed = shown(page, selector)
    page.js(f"document.querySelector({json.dumps(selector)}).classList.remove('pressed')")
    time.sleep(0.3)
    as_left = shown(page, selector)
    assert not near(as_pressed, as_left), (as_pressed, as_left)
    return as_pressed, as_left


def near(one: tuple[int, ...], other: tuple[int, ...]) -> bool:
    return all(abs(p - q) <= 2 for p, q in zip(one, other, strict=True))


def pressed(page: Browser, selector: str) -> bool:
    return page.js(f"document.querySelector({json.dumps(selector)}).classList.contains('pressed')")


@pytest.fixture
def pages(conn, cfg, serving):
    """``pages(name)``: caracole serve on the library of test_viewer_back (and its Guitar Pro song: skips without
    alphaTab) with the page ``name`` opened in a browser (``library``; ``sheet`` and ``guitar``, by their address), and
    the selector of the link to press there."""
    def open_page(name: str, page: Browser) -> str:
        nonlocal cfg
        if name == "guitar":
            cfg = replace(cfg, alphatab_dir=alphatab_dir())
        library(conn, cfg)
        guitar = add_song(conn, *GUITAR_SONG)
        path = keep_guitar(conn, cfg, guitar, SYNTHETIC.read_bytes())
        update_song(conn, guitar.id, status="found")
        conn.commit()
        site = serving(cfg)
        if name == "library":
            opened_library(page, site)
            return link_of(page, SHEET_SONG[1], "h.endsWith('sheet.html')")
        if name == "sheet":
            page.open(site + SHEET)
            return "a.back"
        page.open(site + "guitar?" + urlencode({"file": path}))
        return "a.gp-back"

    return open_page


@pytest.mark.parametrize("name", ["library", "sheet", "guitar"])
def test_a_pressed_link_is_tinted_until_its_page_shows(pages, tmp_path, name):
    with browser(tmp_path) as page:
        go = pages(name, page)
        held_down = active_background(page, go)
        assert held_down == tint(page, go), (name, held_down)
        assert background(page, go) != held_down  # not tinted until it is pressed
        page.js(STAY)
        page.click(go)
        assert pressed(page, go)
        assert background(page, go) == tint(page, go)  # the tint held, the mouse let go
        page.js("dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }))")
        assert not pressed(page, go)  # the page shown again
        page.click(go)
        assert pressed(page, go)
        time.sleep(3.2)
        assert not pressed(page, go)  # the app answered it, and the page stayed


def test_the_tint_stays_while_the_next_page_is_on_its_way(conn, cfg, serving, tmp_path):
    library(conn, cfg)
    site = serving(cfg, {"paths": ("/", "/index.html", "/" + SHEET), "seconds": HELD})
    with browser(tmp_path, NO_CACHE) as page:  # every page asked of its server, the library behind a sheet too
        # Its HTTP cache off too: the library is sent private, no-cache, and a Back would draw it from that cache at once
        # (the page-transitions spec's D2), never on its way; asked afresh, it is held back as a phone's server builds it.
        page.send("Network.enable")
        page.send("Network.setCacheDisabled", cacheDisabled=True)
        opened_library(page, site)  # held back too
        go = link_of(page, SHEET_SONG[1], "h.endsWith('sheet.html')")
        as_pressed, as_left = looks(page, go)
        spot = box(page, go)
        page.click(go)  # the sheet on its way: the page answers no script meanwhile, its screen is still there
        time.sleep(HELD / 2)
        assert page.send("Page.getNavigationHistory")["entries"][-1]["url"].rstrip("#") == site
        on_its_way = shown(page, go, spot)
        assert near(on_its_way, as_pressed), (on_its_way, as_pressed, as_left)  # the mouse over it, as in looks
        assert page.wait("location.pathname.endsWith('/sheet.html') && document.readyState === 'complete'")
        as_pressed, as_left = looks(page, "a.back")
        spot = box(page, "a.back")
        page.click("a.back")  # back in the history (layers.js), the library on its way (held: the sheet still shown)
        time.sleep(HELD / 2)
        on_its_way = shown(page, "a.back", spot)
        assert near(on_its_way, as_pressed), (on_its_way, as_pressed, as_left)
        assert page.wait(LIBRARY_AGAIN, timeout=15)
        assert not page.js("!!document.querySelector('a.pressed')")


def test_a_page_shown_again_from_the_browsers_cache_is_let_go(conn, cfg, serving, tmp_path):
    library(conn, cfg)
    site = serving(cfg)
    with browser(tmp_path) as page:
        page.send("Page.addScriptToEvaluateOnNewDocument", source=SHOWS)
        opened_library(page, site)
        go = link_of(page, SHEET_SONG[1], "h.endsWith('sheet.html')")
        page.click(go)
        assert page.wait("location.pathname.endsWith('/sheet.html') && document.readyState === 'complete'")
        page.click("a.back")
        assert page.wait(LIBRARY_AGAIN)
        assert page.js("(window.caracoleShows || []).includes(true)")  # kept whole, as it was left: its tile pressed
        assert not page.js("!!document.querySelector('a.pressed')")
        page.leave("history.forward()")
        assert page.wait("location.pathname.endsWith('/sheet.html')")
        assert page.js("(window.caracoleShows || []).includes(true)")  # the sheet kept too, its ‹ pressed
        assert not page.js("!!document.querySelector('a.pressed')")


def test_a_fragment_or_download_link_is_never_pressed(conn, cfg, serving, tmp_path):
    library(conn, cfg)
    site = serving(cfg)
    with browser(tmp_path) as page:
        for url in (site, site + SHEET):
            page.open(url)
            assert page.wait("document.readyState === 'complete' && !!document.querySelector('a[href]')")
            page.js(STAY)
            page.js("""(() => {
              const here = location.href.split('#')[0];
              const links = [['#x'], [here + '#y'], ['other.html', 'download'], ['other.html', 'target', '_blank']];
              links.forEach(([href, name, value], n) => {
                const a = document.body.insertBefore(document.createElement('a'), document.body.firstChild);
                a.href = href;
                a.textContent = 'link ' + n;
                a.id = 'test-link-' + n;
                a.style.cssText = 'display:block; position:relative; z-index:99999; padding:8px; background:#fff';
                if (name) a.setAttribute(name, value || '');
              });
              scrollTo(0, 0);
            })()""")
            for n in range(4):
                page.click(f"#test-link-{n}")
                assert not page.js("!!document.querySelector('a.pressed')"), (url, n)


@pytest.mark.parametrize("name", ["library", "sheet", "guitar"])
def test_the_tap_highlight_stays_transparent(pages, tmp_path, name):
    with browser(tmp_path) as page:
        go = pages(name, page)
        for selector in ("html", go):
            assert page.js(f"getComputedStyle(document.querySelector({json.dumps(selector)}))"
                           ".webkitTapHighlightColor") == "rgba(0, 0, 0, 0)", (name, selector)


def test_serves_own_pages_tint_on_active(conn, cfg, serving, tmp_path):
    site = serving(cfg)
    with browser(tmp_path) as page:
        page.open(site + "no-such-page.txt")  # a message page, pages.py's: no script
        assert page.js("document.scripts.length") == 0
        go = "a.btn[href='/']"
        assert active_background(page, go) == tint(page, go)
        assert background(page, go) != tint(page, go)


def in_theme(page: Browser, theme: str) -> None:
    page.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": theme}])


def apart(one: tuple[int, ...], other: tuple[int, ...]) -> float:
    return sum((p - q) ** 2 for p, q in zip(one, other, strict=True)) ** 0.5


def contrast(one: tuple[int, ...], other: tuple[int, ...]) -> float:
    """WCAG's contrast ratio of two sRGB colours."""
    def luminance(rgb):
        lin = [(c / 255) / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    light, dark = sorted((luminance(one), luminance(other)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_a_pressed_tile_stands_out_from_the_others(conn, cfg, serving, tmp_path, theme):
    library(conn, cfg)
    site = serving(cfg)
    with browser(tmp_path) as page:
        in_theme(page, theme)
        opened_library(page, site)
        page.js("""(() => { const tiles = [...document.querySelectorAll('#list article a.play[href]')].slice(0, 2);
          tiles[0].id = 'tile-pressed'; tiles[1].id = 'tile-other'; tiles[0].scrollIntoView({ block: 'center' }); })()""")
        page.scroll_settled()
        page.send("Input.dispatchMouseEvent", type="mouseMoved", x=1, y=1)
        page.js("document.getElementById('tile-pressed').classList.add('pressed')")
        time.sleep(0.3)
        one, other = shown(page, "#tile-pressed"), shown(page, "#tile-other")
        assert apart(one, other) >= APART, (theme, one, other, apart(one, other))


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("where", ["library", "sheet"])
def test_a_pressed_primary_button_keeps_its_label_readable(conn, cfg, serving, tmp_path, where, theme):
    library(conn, cfg)
    site = serving(cfg)
    with browser(tmp_path) as page:
        in_theme(page, theme)
        if where == "library":
            opened_library(page, site)
        else:
            page.open(site + SHEET)
        page.js("""(() => {
          const a = document.body.insertBefore(document.createElement('a'), document.body.firstChild);
          a.className = 'btn primary';
          a.id = 'test-primary';
          a.href = 'elsewhere.html';
          a.textContent = 'Open the sheet';
          a.style.cssText = 'position: relative; z-index: 99999; margin: 8px';
          scrollTo(0, 0);
        })()""")
        page.send("Input.dispatchMouseEvent", type="mouseMoved", x=1, y=1)
        page.js("document.getElementById('test-primary').classList.add('pressed')")
        time.sleep(0.3)
        label = tuple(int(n) for n in page.js(
            "getComputedStyle(document.getElementById('test-primary')).color.match(/\\d+/g).slice(0, 3)"))
        spot = page.js("""(() => { const r = document.getElementById('test-primary').getBoundingClientRect();
          return { x: r.left + scrollX + 6, y: r.top + scrollY + r.height / 2, width: 1, height: 1, scale: 1 }; })()""")
        under = shown(page, "#test-primary", spot)
        assert contrast(label, under) >= READABLE, (where, theme, label, under, contrast(label, under))


def test_a_pressed_lines_action_keeps_the_tint_hovered(conn, cfg, serving, tmp_path):
    """A line's action (rows.css ``.line-action``, a primary drawn as text) takes the tint while pressed, the pointer over
    it or not: its hover gives it a colour, never its background whole."""
    library(conn, cfg)
    site = serving(cfg)
    with browser(tmp_path) as page:
        opened_library(page, site)
        page.js("""(() => {
          const act = document.body.insertBefore(document.createElement('div'), document.body.firstChild);
          act.className = 'line-action';
          act.style.cssText = 'position: relative; z-index: 99999; margin: 8px';
          const a = act.appendChild(document.createElement('a'));
          a.className = 'btn small primary';
          a.id = 'test-action';
          a.href = 'elsewhere.html';
          a.textContent = 'Get it';
          scrollTo(0, 0);
        })()""")
        go = "#test-action"
        x, y = page.js("""(() => { const r = document.getElementById('test-action').getBoundingClientRect();
          return [r.left + r.width / 2, r.top + r.height / 2]; })()""")
        page.send("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
        assert page.wait("document.getElementById('test-action').matches(':hover')")
        hovered = page.js("getComputedStyle(document.getElementById('test-action')).backgroundColor")
        page.js("document.getElementById('test-action').classList.add('pressed')")
        assert background(page, go) == tint(page, go)  # the tint, over the hover's colour
        assert page.js("getComputedStyle(document.getElementById('test-action')).backgroundColor") == hovered


# Each click or middle click a link hears, as the last listener hears it (whether the page prevented it), then
# prevented so that the page stays (a new tab, a new window or a navigation would take it away).
HEARD = """window.heard = [];
for (const kind of ['click', 'auxclick']) addEventListener(kind, (e) => {
  const a = e.target.closest && e.target.closest('a');
  if (!a) return;
  window.heard.push([kind, a.id, e.defaultPrevented]);
  e.preventDefault();
});"""


def press(page: Browser, selector: str, *, button: str = "left", modifiers: int = 0) -> None:
    """A real press of the mouse's ``button`` on the element, with ``modifiers`` held (DevTools' bits: Alt 1, Ctrl 2,
    Meta 4, Shift 8)."""
    x, y = page.js(f"""(() => {{ const r = document.querySelector({json.dumps(selector)}).getBoundingClientRect();
      return [r.left + r.width / 2, r.top + r.height / 2]; }})()""")
    for kind in ("mousePressed", "mouseReleased"):
        page.send("Input.dispatchMouseEvent", type=kind, x=x, y=y, button=button, clickCount=1, modifiers=modifiers,
                  buttons=0 if kind == "mouseReleased" else {"left": 1, "middle": 4}[button])


@pytest.mark.parametrize("where", ["library", "sheet"])
def test_a_modified_click_or_a_link_that_opens_elsewhere_is_the_browsers(conn, cfg, serving, tmp_path, where):
    """A click with Ctrl, Meta or Shift, a middle click (a new tab, a new window) and a link with a target other than
    _self take no tint, and nothing of the page prevents them; a link whose target is _self opens here, and takes it."""
    library(conn, cfg)
    site = serving(cfg)
    with browser(tmp_path) as page:
        page.open(site + ("" if where == "library" else SHEET))
        assert page.wait("document.readyState === 'complete' && !!document.querySelector('a[href]')")
        page.js(HEARD)
        page.js("""(() => {
          [['plain', ''], ['blank', '_blank'], ['named', 'elsewhere'], ['self', '_self']].forEach(([id, target]) => {
            const a = document.body.insertBefore(document.createElement('a'), document.body.firstChild);
            a.href = 'other.html';
            a.textContent = 'link ' + id;
            a.id = 'test-' + id;
            a.style.cssText = 'display:block; position:relative; z-index:99999; padding:8px; background:#fff';
            if (target) a.target = target;
          });
          scrollTo(0, 0);
        })()""")
        cases = [("#test-plain", "left", 2, "click"), ("#test-plain", "left", 4, "click"),
                 ("#test-plain", "left", 8, "click"), ("#test-plain", "middle", 0, "auxclick"),
                 ("#test-blank", "left", 0, "click"), ("#test-named", "left", 0, "click")]
        for selector, button, modifiers, kind in cases:
            page.js("window.heard = []")
            press(page, selector, button=button, modifiers=modifiers)
            assert page.wait("window.heard.length > 0"), (where, selector, button, modifiers)
            assert page.js("window.heard") == [[kind, selector[1:], False]], (where, selector, button, modifiers)
            assert not page.js("!!document.querySelector('a.pressed')"), (where, selector, button, modifiers)
        page.js("window.heard = []")
        press(page, "#test-self")
        assert page.wait("window.heard.length > 0")
        assert page.js("window.heard") == [["click", "test-self", False]]
        assert pressed(page, "#test-self")


def test_the_guitar_pro_pages_back_in_the_history_keeps_the_tint_on_its_way(conn, cfg, serving, tmp_path):
    """The Guitar Pro page opened from the library: its ‹ goes back in the history (guitar.js, which prevents its link),
    tinted until the library, held back by its server, shows."""
    cfg = replace(cfg, alphatab_dir=alphatab_dir())  # skips without alphaTab
    library(conn, cfg)
    guitar = add_song(conn, *GUITAR_SONG)
    keep_guitar(conn, cfg, guitar, SYNTHETIC.read_bytes())
    update_song(conn, guitar.id, status="found")
    conn.commit()
    slow = {"paths": ("/", "/index.html"), "seconds": 0}
    site = serving(cfg, slow)
    with browser(tmp_path, NO_CACHE) as page:
        page.send("Network.enable")
        page.send("Network.setCacheDisabled", cacheDisabled=True)  # the library asked afresh, so held on its way
        opened_library(page, site)
        page.click(link_of(page, GUITAR_SONG[1], "h.includes('guitar?')"))
        assert page.wait("location.pathname === '/guitar' && document.readyState === 'complete'")
        as_pressed, as_left = looks(page, "a.gp-back")
        spot = box(page, "a.gp-back")
        slow["seconds"] = HELD
        page.click("a.gp-back")
        time.sleep(HELD / 2)
        assert page.send("Page.getNavigationHistory")["entries"][-1]["url"].startswith(site + "guitar?")
        on_its_way = shown(page, "a.gp-back", spot)
        assert near(on_its_way, as_pressed), (on_its_way, as_pressed, as_left)
        assert page.wait(LIBRARY_AGAIN, timeout=15)
        assert page.js(NAVIGATION) == "back_forward"  # back in the history, not the link
        assert page.send("Page.getNavigationHistory")["currentIndex"] == 1
