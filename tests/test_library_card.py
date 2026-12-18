"""A song of yours opened on the library page (card.js, card.css), in a real browser: what you play from it as tiles,
each with a chevron that opens one drawer right under it (its downloads, then a part a source of its versions), its
progressions, where else to find it, and its foot, Remove at its end; on the file on disk, and on the page caracole
serve serves (here, as it writes it: its data and its forms, with no server behind them).

A test adds a script after the page's own (``with_script``), which opens the song's card and notes what it shows
(``KIT``: ``noteCard``, ``drawerOf``, ``noteDrawer``) into an attribute of the body, read back from the DOM once the
page ran.
"""

from __future__ import annotations

import json
import re
import time

import pytest
import test_web_page_again as served_page
from helpers import cards
from helpers.browser import CHROMIUM_MARKS
from helpers.library_songs import LACUERDA, hotel_california, with_versions
from test_library_page import NOW, attribute_of, dump_dom, page, put, with_script

from caracole.library import keep_file
from caracole.library_page import WebControls, build_library_page, write_library_page
from caracole.overrides import Overrides
from caracole.songs import update_song
from caracole.versions import upsert_version

from conftest import add_song

pytestmark = CHROMIUM_MARKS  # every test here opens the page in Chromium
# test_web_page_again's fixtures: caracole serve with its queue's fake lookup (``live``), and a Chromium to drive.
browser, live, lookup = served_page.browser, served_page.live, served_page.lookup

HOTEL = "Eagles/Hotel%20California/"

# What the tests' scripts share: a song's card opened by its title, its tiles and the order of its parts noted, and
# its drawer's.
KIT = cards.KIT + r"""
const text = (n) => (n ? n.textContent.replace(/\s+/g, " ").trim() : null);
const lineOf = (title) => Array.from(document.querySelectorAll("#list .line"))
  .find((l) => l.querySelector("h3").textContent === title);
const openCard = (title) => {
  const line = lineOf(title);
  openCardOf(line);
  return line;
};
const noteCard = (title) => {
  const line = openCard(title);
  const panel = cardOf(line);
  const tiles = Array.from(panel.querySelectorAll(".tiles > .tile")).map((t) => {
    const open = t.querySelector(".tile-open");
    const more = t.querySelector(":scope > button.tile-more");
    const link = t.querySelector(":scope > a.tile-source");
    return {
      cls: t.className, name: text(t.querySelector(".tile-name")), from: text(t.querySelector(".tile-from")),
      href: open.getAttribute("href"), said: open.getAttribute("aria-label"), download: open.getAttribute("download"),
      sources: Array.from(t.querySelectorAll(".tile-source [data-source]")).map((m) => m.dataset.source),
      link: link ? link.getAttribute("href") : null, more: more ? more.getAttribute("aria-label") : null,
      expanded: more ? more.getAttribute("aria-expanded") : null,
    };
  });
  const parts = Array.from(panel.children).filter((c) => !c.matches(".card-top"))  // the mark at its top: no part
    .map((c) => c.className.split(" ").find((x) => x !== "row-group") ||
    c.tagName.toLowerCase());
  // The foot's controls by name: an icon's its tooltip, a menu's item its words.
  return { tiles, parts, foot: Array.from(panel.querySelectorAll(".foot button:not(.tap-tip-btn), .foot a"))
    .map((n) => (n.classList.contains("icon") ? n.title : text(n))) };
};
// The song's card opened, and its tile of ``kind``'s drawer (a press of its chevron, unless that drawer shows); the
// chevron.
const drawerOf = (title, kind) => {
  const more = openCardOf(lineOf(title)).querySelector(".tile-" + kind + " > button.tile-more");
  if (more.getAttribute("aria-expanded") !== "true") more.click();
  return more;
};
// The card's drawer: where it is, what labels it, its downloads, the sources of its rows in their order; and the rows
// of ``source`` (every row, when none is given): one list since the card pass of 2026-12-01.
const noteDrawer = (title, source) => {
  const d = cardOf(lineOf(title)).querySelector(".drawer");
  const rows = Array.from(d.querySelectorAll(":scope > .vrows > .vrow"));
  const label = d.getAttribute("aria-labelledby");
  const q = (sel) => d.querySelector(sel);
  return { hidden: d.hidden, id: d.id, after: d.previousElementSibling ? d.previousElementSibling.className : null,
    label: label ? text(document.getElementById(label)) : null, tile: d.dataset.tile || null,
    files: Array.from(d.querySelectorAll(":scope > .drawer-files a.dl")).map((a) => ({ text: text(a),
      said: a.getAttribute("aria-label"), href: a.getAttribute("href"), download: a.getAttribute("download") })),
    parts: rows.map((r) => r.dataset.source || "").filter((x, n, all) => all.indexOf(x) === n),
    rows: rows.filter((r) => !source || r.dataset.source === source).map((r) => ({ cls: r.className,
      ver: text(r.querySelector(".ver")), dflt: r.querySelector(".dflt") !== null,
      stars: text(r.querySelector(".stars")), note: text(r.querySelector(".note")),
      acts: Array.from(r.querySelectorAll(".vbtns > *")).map((a) => text(a) || a.getAttribute("aria-label")),
      open: (r.querySelector("a.ver") || { getAttribute: () => null }).getAttribute("href") })),
    rest: text(q(".drawer-rest .rest-said")), command: text(q(".drawer-rest code")),
    restButtons: Array.from(d.querySelectorAll(".drawer-rest button")).map(text) };
};
const note = (name, value) => document.body.setAttribute("data-" + name, JSON.stringify(value));
"""


SIMILAR_OFF = "const SIMILAR_OFFERED = false;"


def offering_similar(html):
    """The page with its Similar songs offered (library.js ``SIMILAR_OFFERED`` true), its script allowed by the hash
    of its text so changed."""
    from test_library_page import csp_of, sha

    script = next(s for s in re.findall(r"<script[^>]*>(.*?)</script>", html, re.S) if SIMILAR_OFF in s)
    offered = script.replace(SIMILAR_OFF, "const SIMILAR_OFFERED = true;")
    csp = csp_of(html)
    assert sha(script) in csp
    return html.replace(csp, csp.replace(sha(script), sha(offered))).replace(script, offered)


def run(conn, cfg, tmp_path, script, *, controls=None, overrides=None, size="1280,900", media=None, touch=False,
        similar=False, fragment=""):
    """The page written with KIT and ``script`` after its own, as served (``controls``) or as the file; its DOM.
    ``similar``: with its Similar songs offered, which the page ships without (``offering_similar``); ``fragment``:
    opened at that address."""
    html = build_library_page(conn, cfg, overrides or Overrides(), NOW, controls=controls) if controls is not None \
        else page(conn, cfg, overrides)
    if similar:
        html = offering_similar(html)
    path = write_library_page(cfg.library_dir, with_script(html, "(() => {\n" + KIT + script + "\n})();"))
    return dump_dom(path, tmp_path, fragment, size=size, media=media, touch=touch)


def hotel(conn, cfg):
    song = hotel_california(conn, cfg)
    with_versions(conn, cfg, song)
    return song


SERVED = WebControls(csrf="tok", guitar=True)


# --- the tiles ------------------------------------------------------------------------------------------------


    # Its mark alone (the card pass of 2026-12-01: no site's name beside it), its words its name and its tooltip.


# Notes every fetch the page makes and every resource it loads while each tile's chevron opens and closes its drawer.
QUIET = """
const asked = [];
const real = window.fetch;
window.fetch = (...args) => { asked.push(String(args[0])); return real(...args); };
const loaded = performance.getEntriesByType("resource").length;
openCard("Hotel California");
for (const more of cardOf(lineOf("Hotel California")).querySelectorAll("button.tile-more")) {
  more.click();
  more.click();
}
note("quiet", { asked, loaded: performance.getEntriesByType("resource").length - loaded,
  chevrons: cardOf(lineOf("Hotel California")).querySelectorAll("button.tile-more").length });
"""


def test_opening_a_drawer_sends_no_request(conn, cfg, tmp_path):
    hotel(conn, cfg)
    quiet = attribute_of(run(conn, cfg, tmp_path, QUIET, controls=SERVED), "data-quiet")
    assert quiet == {"asked": [], "loaded": 0, "chevrons": 6}, quiet


# --- what a card shows of a song with no sheet, a text tab, a score, links elsewhere ---------------------------


def test_served_a_text_tab_s_tile_opens_the_player_and_its_drawer_keeps_the_text(conn, cfg, tmp_path):
    creep = add_song(conn, "Radiohead", "Creep")
    tab = upsert_version(conn, provider="ug", tab_id="9", song_id=creep.id, slot="guitar", kind="tabs", rating=4.5,
                         votes=3, version=1, label=None, url="https://tabs.ultimate-guitar.com/tab/9", raw={}, now="x")
    keep_file(conn, cfg.library_dir, song=creep, version_id=tab, name="tab.txt", data=b"e|--0--|", rank=1)
    put(cfg, creep, "sheet.pdf")
    update_song(conn, creep.id, status="found")
    dom = run(conn, cfg, tmp_path, 'note("card", noteCard("Creep"));\ndrawerOf("Creep", "tab");\n'
                                   'note("drawer", noteDrawer("Creep"));', controls=SERVED)
    guitar = attribute_of(dom, "data-card")["tiles"][1]
    assert (guitar["name"], guitar["href"]) == ("Tab", "guitar?file=Radiohead%2FCreep%2Ftab.txt")
    assert guitar["said"] == "Open the tab of Creep"
    drawer = attribute_of(dom, "data-drawer")
    assert [(f["text"], f["href"]) for f in drawer["files"]] == [("Text", "Radiohead/Creep/tab.txt")]


# --- the foot -------------------------------------------------------------------------------------------------


# --- colours and similar songs ----------------------------------------------------------------------------------

SHEETS = {
    # the axis loop played twice, then I–IV–V once
    "Song A": "{title: Song A}\n{key: C}\n{comment: Verse}\n[Am]a [F]b [C]c [G]d\n[Am]a [F]b [C]c [G]d\n"
              "{comment: Bridge}\n[F]e [G]f [C]g\n",
    "Song B": "{title: Song B}\n{key: C}\n{comment: Verse}\n[C]a [F]b [G]c\n",  # I–IV–V alone
    "Song C": "{title: Song C}\n{key: G}\n{comment: Chorus}\n[Em]a [C]b [G]c [D]d\n[Em]a [C]b [G]c [D]d\n",  # axis
    "Song D": "{title: Song D}\n{key: C}\n{comment: Verse}\n[C]a [E]b\n[C]a [E]b\n",  # steps none of them share
}


def colour_library(conn, cfg):
    """Songs A to D recorded as a render records them (A and C play the axis loop, A and B I–IV–V, D nothing they
    do), one whose only colour is struck, one heard from audio alone that plays the axis loop, and one with none."""
    from caracole.db import kv_set_json
    from caracole.progressions import KV, sheet_progressions

    for title, sheet in SHEETS.items():
        song = add_song(conn, "Band " + title[-1], title)
        kv_set_json(conn, f"{KV}{song.id}", sheet_progressions(sheet, None))
    struck = add_song(conn, "Band E", "Struck Alone")
    kv_set_json(conn, f"{KV}{struck.id}", {"key": "D major", "sections": [
        {"key": "I ♭VII", "numerals": ["I", "♭VII"], "steps": "10M 2M", "colours": ["flat-seven/mixolydian"]}]})
    heard = add_song(conn, "Band F", "Heard Song")
    put(cfg, heard, "sheet (auto).html", "sheet (auto).pdf", "sheet (auto).txt")
    update_song(conn, heard.id, status="found")
    kv_set_json(conn, f"{KV}{heard.id}", {**sheet_progressions(SHEETS["Song C"], None, auto=True), "heard": True})
    add_song(conn, "Radiohead", "Creep")


COLOURS_JS = """
// A card's colours: its progressions' tags and the chips of colours no progression carries, in the Harmony box.
const chipsOf = (title) => {
  const box = cardOf(openCard(title)).querySelector(".harmony");
  const found = box ? Array.from(box.querySelectorAll("button.ctag, button.colour")).map((c) => ({ text: text(c),
    said: c.getAttribute("aria-label"), title: c.title, tag: c.classList.contains("ctag") })) : [];
  return found.length ? found : null;
};
const seen = { chips: chipsOf("Song A"), struck: chipsOf("Struck Alone"), heard: chipsOf("Heard Song"),
  none: chipsOf("Creep") };
cardOf(lineOf("Song A")).querySelector(".harmony button.ctag").click();
seen.hash = location.hash;
seen.focus = document.activeElement.closest("#list article.line") !== null;  // a keyboard's place kept in the list
seen.shown = Array.from(document.querySelectorAll("#list .line h3")).map((h) => h.textContent).sort();
seen.line = text(document.getElementById("prog"));
document.querySelector("#prog button").click();
seen.after = { n: document.querySelectorAll("#list .line").length, hash: location.hash,
  hidden: document.getElementById("prog").hidden };
note("colours", seen);
"""


def test_a_colour_tag_filters_to_the_songs_that_play_it(conn, cfg, tmp_path):
    from caracole.viewer.colours import CHIPS, COLOURS

    colour_library(conn, cfg)
    axis = next(r for r in COLOURS if r.id == "axis")
    assert "axis" in CHIPS
    seen = attribute_of(run(conn, cfg, tmp_path, COLOURS_JS), "data-colours")
    assert [c["text"] for c in seen["chips"]] == [axis.name] and seen["chips"][0]["title"] == axis.heard_as
    assert seen["chips"][0]["tag"] is True  # its progression's tag
    assert seen["chips"][0]["said"] == "Songs with " + axis.name + ": " + axis.heard_as
    assert seen["struck"] is None and seen["none"] is None  # a struck colour is no chip, and no colour none
    assert seen["hash"] == "#colour=axis"
    assert seen["focus"] is True, seen
    assert seen["shown"] == ["Heard Song", "Song A", "Song C"]
    # The line over the list says what the colour is often heard as, as the chip's tooltip does.
    assert seen["line"] == "Songs with " + axis.name + " · " + axis.heard_as + " · Show all"
    assert seen["after"]["n"] == 7 and "colour=" not in seen["after"]["hash"] and seen["after"]["hidden"] is True


LIKE_JS = """
const similarOf = (title) => cardOf(openCard(title)).querySelector("button.similar");
const seen = { none: similarOf("Song D") === null, creep: similarOf("Creep") === null };
const go = similarOf("Song A");
seen.said = go.getAttribute("aria-label");
seen.text = text(go);
go.click();
seen.focus = document.activeElement.closest("#list article.line") !== null;
seen.like = new URLSearchParams(location.hash.slice(1)).get("like");
seen.shown = Array.from(document.querySelectorAll("#list .line h3")).map((h) => h.textContent);
seen.line = text(document.getElementById("prog"));
// Another sort chosen: every song in it, the likeness let go, as the control and the address say.
const sort = document.getElementById("sort");
sort.value = "title";
sort.dispatchEvent(new Event("change"));
seen.sorted = { like: new URLSearchParams(location.hash.slice(1)).get("like"),
  shown: Array.from(document.querySelectorAll("#list .line h3")).map((h) => h.textContent),
  hidden: document.getElementById("prog").hidden };
note("like", seen);
"""


def test_similar_songs_rank_by_shared_rare_steps(conn, cfg, tmp_path):
    from caracole.songs import list_songs

    colour_library(conn, cfg)
    a = next(s for s in list_songs(conn) if s.title == "Song A")
    seen = attribute_of(run(conn, cfg, tmp_path, LIKE_JS, similar=True), "data-like")
    # B shares I–IV–V's six grams, which only A and B play (each worth log 6/2), C and the heard song the axis loop's
    # eight, which three songs play (log 6/3 each): the rarer steps first, then a tie by title. Of six songs with
    # steps (Creep has none), D and the struck song share none.
    assert seen["shown"] == ["Song B", "Heard Song", "Song C"], seen
    assert seen["like"] == a.key
    assert seen["line"] == "Songs like Song A · Show all"
    assert seen["text"] == "Similar songs" and seen["said"] == "Similar songs to Song A"  # its words in its name
    assert seen["focus"] is True, seen
    assert seen["none"] is True and seen["creep"] is True  # nothing similar, or no steps: no button
    assert seen["sorted"]["like"] is None and seen["sorted"]["hidden"] is True, seen
    assert len(seen["sorted"]["shown"]) == 7 and seen["sorted"]["shown"] == sorted(seen["sorted"]["shown"]), seen


# --- the Harmony box and, under a filter, the band of the parts that play it (the spec's 2A) ----------------------


SHEET_PAGE = """
const card = caracoleCard({}, caracoleRows({}));
const of = (href) => card.sheetPage({ title: "T", files: [{ name: "sheet.html", href, primary: true }] }, {});
note("page", [of("B/S/sheet.html"), of("/elsewhere/sheet.html"), of("javascript:alert(1)//.html")]);
"""


def test_the_bands_sheet_page_is_the_tiles_own_address_never_one_it_would_refuse(conn, cfg, tmp_path):
    seen = attribute_of(run(conn, cfg, tmp_path, SHEET_PAGE), "data-page")
    assert seen == ["B/S/sheet.html", None, None], seen  # rows.js safeHref: the tile's anchor opens "#" for both


# --- its layout: 390 px and a desktop, the drawer right under its tile ----------------------------------------


# --- the card at the pane's width: as it reads in place ------------------------------------------------------


def card(browser, item):
    """The selector of the open card of the line ``item`` finds (opened if it is not): the card moves, so it is found
    again by its chevron each time it is read."""
    return cards.open_card(browser, item)


# --- served: a line drawn again ---------------------------------------------------------------------------------


# --- served: what a drawer's versions do ---------------------------------------------------------------------


class FakeVersions:
    """The commands the drawer's posts queue, faked (``ran``, each one's words): ``caracole versions --keep-more``
    keeps the next two versions not kept beside the sheet, as the real one would within a lookup's budget; any
    other (``--choose``, ``--clear``, ``caracole get``) changes nothing."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.ran: list[tuple[str, ...]] = []

    def __call__(self, args, emit):
        from helpers.library_songs import TABS

        from caracole import db
        from caracole.overrides import override_key
        from caracole.sheet_versions import version_names
        from caracole.songs import find_song

        self.ran.append(tuple(args))
        if args[0] == "versions" and "--keep-more" in args:
            conn = db.connect(self.cfg.db_path)
            try:
                song = find_song(conn, override_key(f"{args[-2]} - {args[-1]}"))
                for rank, tab in enumerate(TABS[3:5], start=4):
                    vid = conn.execute("SELECT id FROM versions WHERE song_id = ? AND tab_id = ?",
                                       (song.id, tab)).fetchone()[0]
                    text, doc, _ = version_names(tab)
                    keep_file(conn, self.cfg.library_dir, song=song, version_id=vid, name=text, data=tab.encode(),
                              rank=rank)
                    keep_file(conn, self.cfg.library_dir, song=song, version_id=vid, name=doc, data=b"{}", rank=rank)
            finally:
                conn.close()
        return 0


class Posts(list):
    """Each POST the page sent, as (path, its form), in order; ``next`` waits for the one after ``n``."""

    def next(self, n: int, timeout: float = 10.0) -> tuple[str, dict]:

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if len(self) > n:
                return self[n]
            time.sleep(0.05)
        raise AssertionError(f"the page posted nothing after {n}")


@pytest.fixture
def versions_served(cfg):
    """caracole serve on a free port, its queue running FakeVersions and its page asking how its requests go every
    100 ms: its address, the posts it got, and the commands it ran."""
    import threading
    from urllib.parse import parse_qs

    from caracole.web.app import WebApp
    from caracole.web.jobs import JobQueue
    from caracole.web.security import allowed_hosts
    from caracole.web.server import make_server

    runner = FakeVersions(cfg)
    queue = JobQueue(runner)
    queue.start()
    app = WebApp(cfg, queue, allowed=allowed_hosts("127.0.0.1"), csrf="tok", timers={"poll": 100, "undo": 500},
                 searches_lacuerda=False)
    posts = Posts()
    answer = app.handle

    def handle(request):
        if request.method == "POST":
            posts.append((request.target, {k: v[0] for k, v in parse_qs(request.body.decode()).items()}))
        return answer(request)

    app.handle = handle
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/", posts, runner
    server.shutdown()
    server.server_close()
    queue.stop()


# The sheet drawer's rows of each source (one list since the card pass of 2026-12-01), and UG's rest under them.
UG, LC, REST = '.drawer .vrow[data-source="ug"]', '.drawer .vrow[data-source="lacuerda"]', ".drawer .drawer-rest"


def drawer_of(browser, song):
    """The song's card opened, and its sheet tile's drawer, then shown; its line's selector."""
    item = f'article.line[data-id="{song.id}"]'
    browser.click(cards.name_of(item))
    browser.click(card(browser, item) + " .tile-sheet > button.tile-more")
    assert browser.wait(f"!document.querySelector('{card(browser, item)} .drawer').hidden")
    return item


def press(browser, item, words, where=".drawer"):
    """The button of the song's ``where`` that says ``words``, pressed as a hand would."""
    found = (f"[...document.querySelectorAll('{card(browser, item)} {where} button')].find((b) => b.textContent === "
             f"{json.dumps(words)})")
    assert browser.wait(f"!!({found})"), browser.js(f"[...document.querySelectorAll('{card(browser, item)} {where} button')]"
                                                   ".map((b) => b.textContent)")
    browser.js(f"({found}).dataset.pressMe = '1'")
    browser.click(f"{card(browser, item)} {where} button[data-press-me]")


def test_use_this_one_posts_choose_with_the_tab(conn, cfg, versions_served, browser):
    base, posts, _ = versions_served
    song = hotel(conn, cfg)
    browser.open(base)
    item = drawer_of(browser, song)
    assert browser.js(f"[...document.querySelectorAll('{card(browser, item)} {UG}')].map((r) => "
                      "[...r.querySelectorAll('.vbtns button, .vbtns .inuse')].map((b) => b.textContent))") == [
        ["Default, in use"], ["Use"], ["Use"]]
    press(browser, item, "Use", UG)
    assert posts.next(0) == ("/versions/choose", {"csrf": "tok", "song": str(song.id), "identity": song.key, "tab": "46191"})
    # Its request shows on the song's line, as a lookup's does.
    assert browser.wait(f"!!document.querySelector('{item} .progress')?.textContent")


def six_a_lookup(cfg) -> None:
    """Ultimate Guitar's lookup_requests of 6 (10 by default since 2026-12-05): Hotel California's ten versions not
    kept are more than one lookup keeps."""
    from dataclasses import replace

    cfg.providers["ug"] = replace(cfg.providers["ug"], lookup_requests=6)


def test_fetch_them_posts_keep_more_and_says_fetch_n_more(conn, cfg, versions_served, browser):
    base, posts, _ = versions_served
    six_a_lookup(cfg)
    song = hotel(conn, cfg)
    few = add_song(conn, "Eagles", "Take It Easy")  # three versions not kept: one press keeps them all
    for n, tab in enumerate(("700", "701", "702", "703")):
        vid = upsert_version(conn, provider="ug", tab_id=tab, song_id=few.id, slot="sheet", kind="chords",
                             rating=4.5 - n / 10, votes=10, version=n + 1, label=None,
                             url=f"https://tabs.ultimate-guitar.com/tab/{tab}", raw={}, now="x")
        if n == 0:
            keep_file(conn, cfg.library_dir, song=few, version_id=vid, name="sheet.txt", data=b"G\n", rank=1)
    update_song(conn, few.id, status="found")
    browser.open(base)
    item = drawer_of(browser, song)
    rest = f"document.querySelector('{card(browser, item)} {REST}')"
    assert browser.js(f"{rest}.querySelector('.rest-said').textContent") == "+10 on UG"
    assert browser.js(f"{rest}.querySelector('button').getAttribute('aria-label')") == (
        "Fetch 6 more versions of Hotel California from UG")
    other = drawer_of(browser, few)
    assert browser.js(f"[...document.querySelectorAll('{card(browser, other)} {REST} button')]"
                      ".map((b) => b.textContent)") == ["Fetch them"]
    press(browser, item, "Fetch 6 more")
    assert posts.next(0) == ("/versions/keep-more", {"csrf": "tok", "song": str(song.id), "identity": song.key})


def test_after_keep_more_the_drawer_counts_again_from_the_jobs_view(conn, cfg, versions_served, browser):
    base, posts, runner = versions_served
    six_a_lookup(cfg)
    song = hotel(conn, cfg)
    browser.open(base)
    item = drawer_of(browser, song)
    press(browser, item, "Fetch 6 more")
    posts.next(0)
    # Once its job is over, the line is drawn again from what the library has: two more kept, eight left.
    assert browser.wait(f"document.querySelector('{item} .progress')?.dataset.tone === 'ready'", timeout=20)
    assert runner.ran == [("versions", "--keep-more", "--progress", "--", "Eagles", "Hotel California")]
    assert browser.js(f"document.querySelector('{card(browser, item)} .drawer').hidden") is True  # closed, as it was drawn again
    browser.click(card(browser, item) + " .tile-sheet > button.tile-more")
    assert browser.wait(f"!document.querySelector('{card(browser, item)} .drawer').hidden")
    assert browser.js(f"document.querySelector('{card(browser, item)} {REST} .rest-said').textContent") == "+8 on UG"
    assert browser.js(f"document.querySelectorAll('{card(browser, item)} {UG}').length") == 5


PINNED = """
// A song whose sheet is a UG version you chose (a [pin]: Ver 4, chosen), caracole's own pick (rank 1: Ver 3) another.
const kit = caracoleRows({}), card = caracoleCard({}, kit);
const made = (label) => { const b = document.createElement("button"); b.textContent = label; b.dataset.made = label;
  return b; };
const s = { id: 1, title: "Song", artist: "Band", instruments: [], files: [{ name: "sheet.txt", href: "a/sheet.txt",
  primary: true }], source: "ug", versions: { pinned: true, total: 2, rest: 0, list: [
    { number: 3, rank: 1, chosen: false, pick: true, rating: 4.8, votes: 900, href: "a/version-3.html" },
    { number: 4, rank: 2, chosen: true, rating: 4.7, votes: 90, href: "a/sheet.html" }] } };
const tiles = card.tiles(s, { acts: { clear: (word) => made("clear" + (word ? ":" + word : "")),
  choose: () => made("choose") } });
document.body.appendChild(tiles);
tiles.querySelector(".tile-sheet > button.tile-more").click();
note("pinned", Array.from(tiles.querySelectorAll(".drawer .vrow")).map((r) => ({ ver: r.querySelector(".ver").textContent,
  dflt: r.querySelector(".vbtns .dflt") !== null, middle: r.querySelector(".vmain .dflt") !== null,
  acts: Array.from(r.querySelectorAll(".vbtns > *")).map((b) => b.dataset.made || b.textContent) })));
note("words", tiles.querySelector(".drawer").textContent);
"""


def test_the_default_rows_use_takes_your_choice_out_and_nothing_says_back_to_our_pick(conn, cfg, tmp_path):
    # No Back to our pick anywhere (the card pass of 2026-12-01): caracole's own pick is the default row, and while you
    # chose another (a [pin]) its one action, Default at the row's right end, takes your choice out (acts.clear,
    # /versions/clear), never pins it; nothing says "default" in the row's middle (the owner's ask of 2026-12-01).
    dom = run(conn, cfg, tmp_path, PINNED)
    assert attribute_of(dom, "data-pinned") == [
        {"ver": "Ver 3", "dflt": True, "middle": False, "acts": ["clear:Default"]},
        {"ver": "Ver 4", "dflt": False, "middle": False, "acts": ["In use"]}]
    assert "Back" not in attribute_of(dom, "data-words") and "our pick" not in attribute_of(dom, "data-words")


def test_the_versions_data_marks_caracoles_own_pick(conn, cfg):
    from caracole.library_page import _versions_data, _UgVersions
    from caracole.sheet_versions import SheetVersion

    def version(tab, rank, *, gone=False, chosen=False):
        return SheetVersion(version_id=rank, tab_id=tab, number=rank, rating=4.0, votes=1, label=None, note=None,
                            coverage=None, complete=None, rank=rank, kept=True, chosen=chosen, gone=gone,
                            page=f"version-{tab}.html", url="u")
    data = _versions_data(_UgVersions(listed=[version("1", 1), version("2", 2, chosen=True), version("3", 3, gone=True)],
                                      rest=0, keep_more=0, pinned=True),
                          {"version-1.html", "version-2.html", "version-3.html", "sheet.txt"}, "A/B")
    assert [(x["tab"], x["pick"]) for x in data["list"]] == [("1", True), ("2", False), ("3", False)]


def test_lacuerda_use_posts_the_lookup_with_its_page(conn, cfg, versions_served, browser):
    base, posts, _ = versions_served
    song = hotel(conn, cfg)
    browser.open(base)
    item = drawer_of(browser, song)
    press(browser, item, "Use", LC)
    assert posts.next(0) == ("/lookup", {"csrf": "tok", "song": str(song.id), "identity": song.key, "lacuerda": LACUERDA[0]})


# --- a calm card ------------------------------------------------------------------------------------------------


# --- the ⋯ menu and Back --------------------------------------------------------------------------------------

# --- the streamlined card (the owner's pick 3.a of 2026-12-01) -----------------------------------------------


# --- the card pass (the owner's option B of 2026-12-01: docs/superpowers/specs/2026-12-01-card-pass.md) ---------


# --- the tiles (the card pass's "Tiles", the mockup's Proposed column) -------------------------------------------


# --- no button ends in "…" ------------------------------------------------------------------------------------
