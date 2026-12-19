"""A chosen theme picks the viewer's palette on screen, whatever the system's scheme (viewer.css), and Aa chooses
it, kept for every viewer page (screen.js, ``window.caracoleScreen``).

``html[data-theme="light"|"dark"]`` wins over ``prefers-color-scheme``; no attribute is Auto, today's rule. The dark
palette is written twice (a media query and an attribute can't share a selector): a test fails on any token one
copy lacks. The choice is kept as the rail of necks is: localStorage ``caracole-viewer-theme`` (``auto``, ``light``,
``dark``), and ``theme=`` in the address while it isn't Auto, which a link to another page of the song and a songbook's
next song take on, so that it holds where the browser keeps nothing (caracole serve's sandbox).
"""

from __future__ import annotations

import re

import pytest

from caracole.inline import sha256_source
from caracole.viewer import build_viewer, page
from caracole.viewer.book import BookSong, build_songbook
from caracole.viewer.harptab_page import build_harmonica_viewer

from helpers.browser import in_chromium
from helpers.viewer_pages import NO_STORAGE, viewer, written
from test_viewer_necks import reload

SONG = """{title: Theme Song}
{key: C}
{start_of_verse: Verse}
[C]First line of the [G]song
[Am]Second line goes [F]on
[C]Third line of the [G]song
{end_of_verse}
{start_of_chorus: Chorus}
[F]Fourth line to [C]sing
[G]Fifth line to [Am]sing
[F]Sixth line to [C]end
{end_of_chorus}
"""

PALETTE = """(() => { const root = [...document.styleSheets].flatMap((s) => [...s.cssRules])
    .find((r) => r.selectorText === ":root" && r.style.getPropertyValue("--bg"));
  const css = getComputedStyle(document.documentElement);
  return {scheme: css.colorScheme, vars: Object.fromEntries([...root.style].filter((n) => n.startsWith("--"))
    .map((n) => [n, css.getPropertyValue(n).trim()]))}; })()"""


@in_chromium
def test_a_chosen_theme_wins_over_the_system_on_screen(tmp_path):
    with viewer(tmp_path, written(tmp_path, SONG)) as b:
        own, chosen = {}, {}
        for system in ("light", "dark"):
            b.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": system}])
            b.js("delete document.documentElement.dataset.theme")
            own[system] = b.js(PALETTE)
            for theme in ("light", "dark"):
                b.js(f"document.documentElement.dataset.theme = '{theme}'")
                chosen[system, theme] = b.js(PALETTE)
    assert own["light"]["vars"]["--bg"] == "#f6f5f1" and own["dark"]["vars"]["--bg"] == "#131312"
    for (system, theme), seen in chosen.items():
        assert seen["vars"] == own[theme]["vars"], (system, theme)  # one dark palette, one light
        assert seen["scheme"] == theme


# --- Aa: Auto, Light or Dark, kept for every page ------------------------------------------------------------------

DARK, LIGHT = "rgb(19, 19, 18)", "rgb(246, 245, 241)"  # the body's --bg in each palette
READY = "document.documentElement.dataset.ready === '1'"
# What the page shows of the theme: the attribute, the body's background and the root's scheme, the Aa box's buttons
# pressed, what the browser keeps ("refused" where it keeps nothing) and the address.
STATE = """(() => { const doc = document.documentElement;
  let kept;
  try { kept = localStorage.getItem('caracole-viewer-theme'); } catch (err) { kept = 'refused'; }
  return {theme: doc.dataset.theme || null, bg: getComputedStyle(document.body).backgroundColor,
    scheme: getComputedStyle(doc).colorScheme, kept, hash: location.hash, error: doc.dataset.error || null,
    pressed: [...document.querySelectorAll('#theme > button')].filter((e) => e.getAttribute('aria-pressed') === 'true')
      .map((e) => e.id)}; })()"""


def inlined(name: str) -> str:
    """viewer/'s script ``name`` as a page inlines it."""
    return f"<script>{(page.HERE / name).read_text(encoding='utf-8')}</script>"


def system(b, scheme: str) -> None:
    """The system's colour scheme, ``light`` or ``dark`` (with no reduced motion, as ``viewer`` opens a page)."""
    b.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": scheme},
                                                   {"name": "prefers-reduced-motion", "value": "no-preference"}])


def choose(b, theme: str) -> None:
    """The theme's control shown (the settings' Text line on a sheet, More's box on a harmonica tab's page), and
    ``theme`` chosen there: Auto, Light or Dark."""
    if b.js("Boolean(document.getElementById('sizes')) && document.getElementById('sizes').hidden"):
        b.click("#more")
    elif b.js("Boolean(document.getElementById('panel')) && document.getElementById('panel').hidden"):
        b.click("#more")
    b.click(f"#theme-{theme}")
    assert b.wait(f"document.getElementById('theme-{theme}').getAttribute('aria-pressed') === 'true'")


def test_screen_js_is_inlined_in_the_head_of_every_viewer_page():
    # In the head, so the theme is the page's before its body is drawn: a slow phone never shows the other palette
    # first. Allowed by its hash as every script is, the first the policy names (the page's order).
    assert page.HERE / "screen.js" in page.BUILD_FILES
    screen = inlined("screen.js")
    pages = [
        build_viewer(SONG),
        build_viewer(SONG, export=False),  # a kept version's page
        build_songbook("Book", [BookSong("Theme Song", "Artist", cho=SONG, id="aaaa")]),
        build_harmonica_viewer("4 -4 5", title="T", tab_file="harmonica-1.txt"),
    ]
    for html in pages:
        head = html[:html.index("</head>")]
        assert html.count(screen) == 1 and screen in head
        assert head.index("<style>") < head.index(screen)  # after the stylesheets, the head's last
        assert html.index("</head>") < html.index("<body>") < html.index("<script>", html.index("<body>"))
        assert re.search(r"script-src (\S+)", html).group(1) == sha256_source(page._screen())
    # It makes no element of its own and loads nothing; at start-up it reads the root, the address, storage and the
    # navigation alone, never the body (the head has none).
    for word in ("createElement", "document.body", "getElementById", "querySelector"):
        assert word not in page._screen(), word


# A script run as each document starts (``viewer``'s ``before``): the theme the root has once the body is there, read
# at the first chance after the body is made (a microtask checkpoint comes before the body's first script runs).
AT_BODY = """new MutationObserver((records, observer) => {
  if (!document.body) return;
  window.caracoleAtBody = document.documentElement.dataset.theme || null;
  observer.disconnect();
}).observe(document, {childList: true, subtree: true});"""


@in_chromium
@pytest.mark.parametrize("kind", ["sheet", "songbook", "harmonica"])
def test_the_theme_is_the_pages_before_its_body_is(tmp_path, kind):
    if kind == "sheet":
        url = written(tmp_path, SONG) + "#theme=dark"
    elif kind == "songbook":
        path = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
        path.parent.mkdir(parents=True)
        path.write_text(build_songbook("Campfire", [BookSong("Theme Song", "Synthetic", cho=SONG, id="aaaa")]),
                        encoding="utf-8")
        url = path.as_uri() + "#song-1&theme=dark"
    else:
        path = tmp_path / "Artist" / "Title" / "harmonica-1.html"
        path.parent.mkdir(parents=True)
        path.write_text(build_harmonica_viewer("4 -4 5", title="T", tab_file="harmonica-1.txt"), encoding="utf-8")
        url = path.as_uri() + "#theme=dark"
    with viewer(tmp_path, url, before=[AT_BODY]) as b:
        system(b, "light")
        named = b.js("window.caracoleAtBody")
        if kind == "sheet":  # and Dark kept by the browser, the address naming none
            choose(b, "dark")
            b.open(url.split("#")[0])
            assert b.wait(READY)
            kept = b.js("[window.caracoleAtBody, location.hash]")
            assert kept[0] == "dark", kept
    assert named == "dark"


@in_chromium
def test_without_storage_the_address_carries_the_theme(tmp_path):
    with viewer(tmp_path, written(tmp_path, SONG), before=[NO_STORAGE]) as b:
        system(b, "light")
        choose(b, "dark")
        reload(b)
        again = b.js(STATE)
    assert again["kept"] == "refused" and again["error"] is None
    assert again["theme"] == "dark" and again["bg"] == DARK and "theme=dark" in again["hash"]
    assert again["pressed"] == ["theme-dark"]


UNREADABLE = "Intro\nthis is not a tab at all\njust words\n"


@in_chromium
@pytest.mark.parametrize("stem", ["124_heart-of-gold", None], ids=["read", "as written"])
def test_the_harmonica_tabs_page_offers_the_theme_and_takes_it_back_to_the_sheet(tmp_path, stem):
    from test_viewer_harptab_browser import tab

    text = tab(stem) if stem else UNREADABLE
    path = tmp_path / "Artist" / "Title" / "harmonica-1.html"
    path.parent.mkdir(parents=True)
    path.write_text(build_harmonica_viewer(text, title="T", tab_file="harmonica-1.txt", back="sheet.html"),
                    encoding="utf-8")
    url = path.as_uri()
    with viewer(tmp_path, url) as b:
        system(b, "light")
        choose(b, "dark")
        dark = b.js(STATE)
        href = b.js("document.querySelector('a.back[data-sheet]').getAttribute('href')")
    assert dark["theme"] == "dark" and dark["bg"] == DARK and dark["pressed"] == ["theme-dark"]
    assert "theme=dark" in href.split("#", 1)[1], href
    with viewer(tmp_path, url + "#theme=light") as b:
        system(b, "dark")
        named = b.js(STATE)
    assert named["theme"] == "light" and named["bg"] == LIGHT, named
    with viewer(tmp_path, url, width=320, height=640) as b:
        b.click("#more")
        assert b.wait("!document.getElementById('sizes').hidden")
        box = b.js("""(() => { const r = document.getElementById('sizes').getBoundingClientRect();
          return {left: r.left, right: r.right, page: document.documentElement.scrollWidth,
            heights: [...document.querySelectorAll('#sizes button')].map((e) => e.getBoundingClientRect().height)};
          })()""")
    assert box["left"] >= 0 and box["right"] <= 320 and box["page"] <= 320, box
    assert len(box["heights"]) == 5 and min(box["heights"]) >= 48, box
