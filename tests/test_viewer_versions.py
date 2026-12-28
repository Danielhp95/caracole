"""caracole.viewer: a sheet's versions and the song's other kinds (kinds.js, viewer.css, page.py's line and list).

Each viewer of a song with versions (its data's ``versions``, sheet_versions.as_data: the sheet's own
viewer and each kept version's) says under its artist which of UG's versions it is, its kind first and its rating
last ("Chords · Ver 3 of 13 · ★ 4.86 (408)"), then an icon for each kind of thing the song keeps to play from (its
data's ``kinds``, render.py ``_kinds_data``), the library card's glyphs, with how many of each. The line opens the
list of every version UG has: a kept one opens, in the same tab, with the text size and the screen's choices; one not
kept is kept (caracole serve's /versions page) or shows the command that keeps it (a file), a gone one is neither.
The data here is helpers/version_pages.py's, in the shape render.py writes.
"""

from __future__ import annotations

import http.server
import re
import threading
import time
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


from helpers.browser import Browser, in_chromium
from helpers.version_pages import EVERY_KIND, KINDS, UG, WONDERWALL, entry, folder
from helpers.viewer_pages import entries, viewer

from caracole.sheet_versions import SheetVersion, as_data
from caracole.viewer import viewer_csp
from caracole.viewer.harptab_page import build_harmonica_viewer

DESKTOP = {"width": 1280, "height": 800, "mobile": False}
DISPLAY = "'The Placeholders - Synthetic Test Song'"

# What the line and the list show: the line's words, its icons (each a glyph and its count) and what names them for a
# screen reader, the list's rows and each kept version's link.
SEEN = """(() => {
  const q = (s) => document.querySelector(s);
  const shown = (el) => Boolean(el) && !el.closest('[hidden]') && el.getClientRects().length > 0;
  const rows = [...document.querySelectorAll('#ver-items > li')].map((li) => {
    const main = li.querySelector('.ver-main');
    return {text: main.textContent, link: main.tagName === 'A' ? main.getAttribute('href') : null,
            current: main.getAttribute('aria-current'),
            end: li.querySelector('.ver-acts').textContent,
            actions: [...li.querySelectorAll('.ver-acts a, .ver-acts button')].map((a) =>
              [a.textContent, a.getAttribute('href')])};
  });
  const glyph = (kind) => (kind.querySelector('svg').getAttribute('class').match(/glyph-(\\w+)/) || [])[1];
  return {nav: shown(q('#versions')), line: q('#ver-line').textContent,
          icons: [...document.querySelectorAll('#kinds .kind')].map((k) => [glyph(k), k.querySelector('.n').textContent]),
          said: [...document.querySelectorAll('#kinds .vh')].map((s) => s.textContent),
          steppers: document.querySelectorAll('#ver-prev, #ver-next, .vstep').length,
          links: Object.fromEntries([...document.querySelectorAll('#version-list a[data-page]')].map((a) =>
            [a.dataset.page, a.getAttribute('href')])),
          list: shown(q('#version-list')), title: q('#version-list-title').textContent, rows,
          acts: [...document.querySelectorAll('#ver-acts a, #ver-acts button')].map((a) =>
            [a.textContent, a.getAttribute('href')]),
          sideways: document.documentElement.scrollWidth > innerWidth};
})()"""


# The list's groups, a kind each: its kind, its heading's words (its name and its count) and each row's name, address,
# the name it downloads under and whether it is this page.
GROUPS = """[...document.querySelectorAll('#kind-groups .kind-group')].map((g) =>
  [g.dataset.kind, g.querySelector('.kind-head').textContent, [...g.querySelectorAll('.ver-main')].map((m) =>
    [m.textContent, m.getAttribute('href'), m.getAttribute('download'), m.getAttribute('aria-current')])])"""


# The kinds whose rows show.
OPENED = """[...document.querySelectorAll('#kind-groups .kind-group')].filter((g) =>
  g.querySelector('.ver').checkVisibility()).map((g) => g.dataset.kind)"""


def seen(b: Browser) -> dict:
    return b.js(SEEN)


def open_list(b: Browser) -> None:
    b.click("#ver-now")
    assert b.wait("!document.querySelector('#version-list').hidden")


@contextmanager
def served(root: Path):
    """``root``'s files over HTTP on 127.0.0.1, each viewer with the policy and sandbox caracole serve gives it."""
    class Server(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            path = root / urlsplit(self.path).path.lstrip("/")
            if not path.is_file():
                self.send_error(404)
                return
            page = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Security-Policy", viewer_csp(page))
            self.end_headers()
            self.wfile.write(page)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()


# --- the line ----------------------------------------------------------------------------------------------


@in_chromium
def test_the_text_size_goes_along_to_the_next_version(tmp_path):
    # Served, a viewer keeps its text size in its address alone: the next version opens at the same size.
    pages = folder(tmp_path, WONDERWALL)
    with viewer(tmp_path, pages["sheet.html"].as_uri() + "#t=2&fs=24") as b:
        shown = seen(b)
    assert shown["links"]["version-39144.html"] == "version-39144.html#fs=24"  # the size, not the key: other chords


# --- the icons are the library's ------------------------------------------------------------------------------

ASSETS = Path(__file__).resolve().parents[1] / "src" / "caracole"


def _glyphs(path: Path, opening: str) -> dict[str, list[str]]:
    """A script's GLYPHS, each name's paths, read from its text (a path split by ``" +`` joined again)."""
    text = path.read_text(encoding="utf-8")
    body = text[text.index(opening):]
    body = body[:body.index("\n  }")]
    joined = re.sub(r'"\s*\+\s*"', "", body)
    return {name: re.findall(r'"([^"]*)"', paths)
            for name, paths in re.findall(r"^\s+(\w+): (?:frozen\()?\[(.*?)\]", joined, flags=re.M | re.S)}


def test_the_sheets_glyphs_are_the_librarys_and_each_kind_has_its_own():
    library = _glyphs(ASSETS / "library_assets" / "rows.js", "const GLYPHS = {")
    sheet = _glyphs(ASSETS / "viewer" / "kinds.js", "const GLYPHS = Object.freeze({")
    assert sheet and all(library[name] == paths for name, paths in sheet.items())
    kinds = (ASSETS / "viewer" / "kinds.js").read_text(encoding="utf-8")
    glyph_of = dict(re.findall(r'(\w+): "(\w+)"', kinds[kinds.index("const GLYPH_OF"):].split(");", 1)[0]))
    assert set(glyph_of.values()) <= set(sheet)
    assert len(set(glyph_of.values())) == len(glyph_of)  # one picture, one meaning: no two kinds share a glyph


# --- the list of every version -------------------------------------------------------------------


@in_chromium
def test_the_list_shows_every_version_and_opens_the_kept_ones(tmp_path):
    versions = deepcopy(WONDERWALL)
    versions["list"][3].update(rating=None, votes=None)  # UG hasn't rated it yet
    pages = folder(tmp_path, versions)
    with viewer(tmp_path, pages["version-39144.html"].as_uri()) as b:
        open_list(b)
        shown = seen(b)
        focus = b.js("document.activeElement.id")
        b.click("#ver-items > li:first-child .ver-main")
        assert b.wait("location.pathname.endsWith('/sheet.html') && document.documentElement.dataset.ready === '1'")
    rows = shown["rows"]
    assert shown["title"] == "Versions" and len(rows) == 13 and focus == "version-list-title"
    assert rows[0]["link"] == "sheet.html" and "Ver 3" in rows[0]["text"] and "★ 4.86" in rows[0]["text"]
    assert rows[0]["end"] == "Default" and "the version that oasis play on Wembley 2008" in rows[0]["text"]
    assert rows[1]["link"] is None and rows[1]["current"] == "page" and rows[1]["end"] == ""
    assert rows[2]["link"] == "version-2161290.html" and "acoustic" in rows[2]["text"]
    assert rows[3]["link"] is None and rows[3]["text"].startswith("Ver 4 · New")
    assert "capo 2, easy chords" in rows[4]["text"]


@in_chromium
def test_served_guitar_pro_opens_in_the_browser_and_versions_keep_through_caracole_serve(tmp_path):
    # Served, a Guitar Pro file caracole serve draws opens its Guitar Pro page (/guitar?file=…, "in the browser"),
    # the one way to it on a page with this list (the settings have no Guitar Pro row here); a Power Tab file is still a download; Keep is caracole serve's /versions page, as ever.
    folder(tmp_path, WONDERWALL, kinds=EVERY_KIND)
    with served(tmp_path) as root, viewer(tmp_path, root + "/Artist/Title/sheet.html") as b:
        groups = {kind: items for kind, _, items in b.js(GROUPS)}
        keep = seen(b)["rows"][3]["actions"]
    assert groups["guitar"] == [
        ["Guitar Pro 1 · gtptabs · in the browser", "/guitar?file=Artist%2FTitle%2Fguitar-1.gp5", None, None],
        ["Power Tab 2", "guitar-2.ptb", "Artist - Title (2).ptb", None]]
    assert groups["harmonica"] == [["Harmonica tab 1 · harptabs", "harmonica-1.html", None, None]]
    # A text tab and a game music tab open on the Guitar Pro page, which sends a server with no alphaTab to the text.
    assert groups["tab"] == [["Guitar tab · UG", "/guitar?file=Artist%2FTitle%2Ftab.txt", None, None]]
    assert groups["gametab"] == [["Game music tab 1 · gametabs", "/guitar?file=Artist%2FTitle%2Fgametab-1.txt",
                                  None, None]]
    assert groups["score"][0][1:3] == ["score-1.mscz", "Artist - Title.mscz"]
    assert keep == [["Keep", "/versions?sheet=Artist%2FTitle%2Fsheet.html&tab=504&do=keep"]]


@in_chromium
def test_a_kinds_tile_opens_and_closes_its_rows_from_the_keyboard(tmp_path):
    pages = folder(tmp_path, WONDERWALL, kinds=EVERY_KIND)
    with viewer(tmp_path, pages["sheet.html"].as_uri()) as b:
        open_list(b)
        at_first = b.js(OPENED)
        b.js("document.querySelector('[data-kind=score] .kind-head').focus()")
        b.press("Enter")
        opened = [b.js(OPENED), b.js("document.activeElement.getAttribute('aria-expanded')")]
        b.press("Enter")
        closed = [b.js(OPENED), b.js("document.activeElement.getAttribute('aria-expanded')")]
        uses = [row["actions"] for row in seen(b)["rows"][:3]]
    assert at_first == ["sheet"]
    assert opened == [["sheet", "score"], "true"] and closed == [["sheet"], "false"]
    assert uses == [[], [], []]  # from a file nothing can make another the sheet


@in_chromium
def test_a_gone_version_is_listed_but_opens_nothing(tmp_path):
    # Review Focus 5: gone from UG, kept or not, it is no link and offers nothing to do.
    versions = deepcopy(WONDERWALL)
    versions["list"][2]["gone"] = True  # a kept one gone too: its page stays until the next fetch drops it
    pages = folder(tmp_path, versions)
    with viewer(tmp_path, pages["sheet.html"].as_uri()) as b:
        open_list(b)
        shown = seen(b)
    for row in (shown["rows"][2], shown["rows"][8]):
        assert row["link"] is None and row["actions"] == [] and "gone from UG" in row["text"]
    assert list(shown["links"]) == ["version-39144.html"]  # the gone one opens nothing, kept or not
    with viewer(tmp_path, pages["version-39144.html"].as_uri()) as b:
        assert list(seen(b)["links"]) == ["sheet.html"]


@in_chromium
def test_a_version_you_chose_offers_caracoles_pick_back(tmp_path):
    # Your choice (a pin) is the one but not the first in rank order: the way back to caracole's pick.
    versions = deepcopy(WONDERWALL)
    versions["list"][0].update(chosen=False, page="version-1064463.html")
    versions["list"][5].update(chosen=True, kept=True, page="sheet.html")
    pages = folder(tmp_path, versions)
    with viewer(tmp_path, pages["sheet.html"].as_uri()) as b:
        shown = seen(b)
        b.click("#ver-now")
        assert b.wait("!document.querySelector('#version-list').hidden")
        b.click("#ver-acts button")
        assert b.wait("document.querySelector('#ver-acts .cmd') !== null")
        cmd = b.js("document.querySelector('#ver-acts .cmd').textContent")
    assert shown["line"] == "Chords · Ver 6 of 13 · ★ 4.58 (180)"
    assert shown["acts"] == [["Let caracole pick", None]]
    assert cmd == f"caracole versions {DISPLAY} --clear"


@in_chromium
def test_served_the_list_links_to_caracole_serves_versions_page(tmp_path):
    versions = deepcopy(WONDERWALL)
    versions["list"][0].update(chosen=False, page="version-1064463.html")
    versions["list"][5].update(chosen=True, kept=True, page="sheet.html")
    folder(tmp_path, versions)
    with served(tmp_path) as root, viewer(tmp_path, root + "/Artist/Title/version-39144.html") as b:
        open_list(b)
        shown = seen(b)
        sandboxed = b.js("(() => { try { localStorage.length; return false; } catch (e) { return true; } })()")
        b.click("#ver-items > li:nth-child(3) .ver-main")
        assert b.wait("location.pathname === '/Artist/Title/version-2161290.html'"
                      " && document.documentElement.dataset.ready === '1'")

    def query(href):
        parts = urlsplit(href)
        return parts.path, {k: v[0] for k, v in parse_qs(parts.query).items()}

    assert sandboxed  # the policy's sandbox: no storage
    keep = shown["rows"][3]["actions"]
    # Use, on each kept version but the sheet, and Default on caracole's pick, which takes your choice out.
    ends = [(row["end"], [query(href) for _, href in row["actions"]]) for row in shown["rows"]]
    at = {"sheet": "Artist/Title/version-39144.html"}
    assert ends[0] == ("Default", [("/versions", {**at, "do": "clear"})])
    assert ends[1] == ("Use", [("/versions", {**at, "tab": "39144", "do": "choose"})])
    assert ends[2] == ("Use", [("/versions", {**at, "tab": "2161290", "do": "choose"})])
    assert ends[5] == ("In use", []) and shown["acts"] == []
    assert len(keep) == 1 and keep[0][0] == "Keep" and query(keep[0][1]) == (
        "/versions", {"sheet": "Artist/Title/version-39144.html", "tab": "504", "do": "keep"})
    assert shown["rows"][8]["actions"] == []  # gone


# --- the list's place, on a phone and a laptop -----------------------------------------------------


def history_at(b: Browser, want: tuple[int, int]) -> tuple[int, int]:
    """The tab's history (``entries``) once it is ``want``, or as it is 10 s on: the browser hears of an entry the page
    pushed, or of a step it took, a moment after."""
    deadline = time.monotonic() + 10
    found = entries(b)
    while found != want and time.monotonic() < deadline:
        time.sleep(0.03)
        found = entries(b)
    return found


@in_chromium
def test_on_a_laptop_escape_closes_the_list_and_the_focus_goes_back_to_its_line(tmp_path):
    pages = folder(tmp_path, WONDERWALL, kinds=EVERY_KIND)
    with viewer(tmp_path, pages["sheet.html"].as_uri(), **DESKTOP) as b:
        b.js("document.querySelector('#ver-now').focus()")
        b.press("Enter")
        assert b.wait("!document.querySelector('#version-list').hidden")
        opened = b.js("document.activeElement.id")
        b.press("Escape")
        assert b.wait("document.querySelector('#version-list').hidden")
        focus = b.js("document.activeElement.id")
        expanded = b.js("document.querySelector('#ver-now').getAttribute('aria-expanded')")
        depth = history_at(b, (1, 3))
    assert opened == "version-list-title" and focus == "ver-now" and expanded == "false"
    assert depth == (1, 3)  # its entry stepped off


# --- a harmonica tab's page ---------------------------------------------------------------------------------------

HARP_TAB = "4 -4 5 -5 6\nla la la la la\n"
# KINDS with two harmonica tabs, each with its page.
TWO_TABS: dict = {**KINDS, "groups": [KINDS["groups"][0], {"kind": "harmonica", "items": [
    {"name": "harmonica-1.txt", "label": "Harmonica tab 1 · harptabs", "page": "harmonica-1.html"},
    {"name": "harmonica-2.txt", "label": "Harmonica tab 2 · harptabs", "page": "harmonica-2.html"}]}]}


def harmonica_pages(tmp_path: Path, versions: dict | None, kinds: dict | None) -> dict[str, Path]:
    """Each harmonica tab's page of ``kinds`` under Artist/Title/, as render.py writes them: ``versions`` none of its
    own (every ``this`` false), and its ‹ the sheet's page, or the library's for a song with none."""
    where = tmp_path / "Artist" / "Title"
    where.mkdir(parents=True, exist_ok=True)
    listed = None if versions is None else {**versions, "list": [{**v, "this": False} for v in versions["list"]]}
    tabs = next((g["items"] for g in (kinds or {}).get("groups", []) if g["kind"] == "harmonica"), [])
    out = {}
    for item in tabs or [{"name": "harmonica-1.txt", "page": "harmonica-1.html"}]:
        html = build_harmonica_viewer(HARP_TAB, title="Synthetic Test Song", artist="The Placeholders",
                                      tab_file=item["name"], back=(kinds or {}).get("page"), versions=listed,
                                      kinds=kinds)
        (where / item["page"]).write_text(html, encoding="utf-8")
        out[item["page"]] = where / item["page"]
    return out


@in_chromium
def test_served_a_harmonica_page_keeps_a_version_through_caracole_serve_on_the_songs_sheet(tmp_path):
    folder(tmp_path, WONDERWALL, kinds=TWO_TABS)
    harmonica_pages(tmp_path, WONDERWALL, TWO_TABS)
    with served(tmp_path) as root, viewer(tmp_path, root + "/Artist/Title/harmonica-1.html") as b:
        open_list(b)
        keep = seen(b)["rows"][3]["actions"]
        guitar = {kind: items for kind, _, items in b.js(GROUPS)}["guitar"]
        opened = b.js(OPENED)
        b.click('[data-kind="sheet"] .kind-head')  # its own kind is open; the sheet's, by its tile
        b.click("#ver-items > li:first-child .ver-main")
        assert b.wait("location.pathname === '/Artist/Title/sheet.html'"
                      " && document.documentElement.dataset.ready === '1'")
    assert opened == ["harmonica"]
    assert keep == [["Keep", "/versions?sheet=Artist%2FTitle%2Fsheet.html&tab=504&do=keep"]]
    assert guitar[0][1] == "/guitar?file=Artist%2FTitle%2Fguitar-1.gp5"  # the song's folder, from its sheet's


def test_the_fixture_has_the_shape_render_writes():
    # The fixture's keys are as_data's (sheet_versions.py): a change there changes them here too.
    one = SheetVersion(version_id=1, tab_id="1", number=1, rating=4.5, votes=10, label=None, note=None, coverage=None,
                       complete=None, rank=1, kept=False, chosen=False, gone=False, page=None, url=UG + "1")
    data = as_data([one], 1)
    assert set(data) == {"total", "list"} and data["list"] == [entry("1", 1, 4.5, 10, 1)]
