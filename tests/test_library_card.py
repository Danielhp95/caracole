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
from urllib.parse import quote

import pytest
import test_web_page_again as served_page
from helpers import cards
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.library_songs import EXPORT, LACUERDA, hotel_california, with_versions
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


def test_tiles_in_order_with_their_open_links(conn, cfg, tmp_path):
    hotel(conn, cfg)
    card = attribute_of(run(conn, cfg, tmp_path, 'note("card", noteCard("Hotel California"));'), "data-card")
    tiles = card["tiles"]
    # The line's order, its text tab a tile of its own beside its Guitar Pro files.
    assert [t["name"] for t in tiles] == ["Chords", "Guitar Pro", "Tab", "Harmonica", "Lyrics",
                                          "Score"], tiles
    assert [t["href"] for t in tiles] == [HOTEL + "sheet.html", HOTEL + "guitar-1.gp5", HOTEL + "tab.txt",
                                          HOTEL + "harmonica-1.txt", HOTEL + "lyrics.txt", HOTEL + "score-1.mxl"]
    assert [t["said"] for t in tiles] == [
        "Open the chords of Hotel California", "Download the Guitar Pro file of Hotel California",
        "Open the tab of Hotel California", "Open the harmonica tab of Hotel California",
        "Open the lyrics of Hotel California", "Download the score of Hotel California"]
    # From the file, a Guitar Pro file and a MusicXML score download under the song's name.
    assert tiles[1]["download"] == "Eagles - Hotel California.gp5" and tiles[0]["download"] is None
    assert tiles[5]["download"] == "Eagles - Hotel California.mxl"
    # A second line only for what you'd choose by (the card pass of 2026-12-01).
    assert [t["from"] for t in tiles] == ["★ 4.9 · Ver 3", "2 files", None, None, "timed", "MusicXML"]
    assert not any("primary" in t["cls"].split() for t in tiles)  # none first
    # Served with alphaTab, the Guitar Pro tile opens caracole serve's Guitar Pro page.
    served = attribute_of(run(conn, cfg, tmp_path, 'note("card", noteCard("Hotel California"));', controls=SERVED),
                          "data-card")["tiles"][1]
    assert served["href"].startswith("guitar?file=") and served["download"] is None
    assert served["said"] == "Open the Guitar Pro tab of Hotel California"


def test_each_tiles_drawer_holds_its_downloads_and_a_part_a_source(conn, cfg, tmp_path):
    hotel(conn, cfg)
    script = """const card = noteCard("Hotel California");
    const kinds = ["sheet", "guitar", "tab", "harmonica", "lyrics", "score"];
    note("drawers", { more: card.tiles.map((t) => t.more), sources: card.tiles.map((t) => t.sources),
      stacks: card.tiles.map((t) => t.cls.split(" ").includes("stack")), expanded: card.tiles.map((t) => t.expanded),
      drawers: kinds.map((k) => { drawerOf("Hotel California", k); const d = noteDrawer("Hotel California");
        return [d.tile, d.after.split(" ")[1], d.files.map((f) => f.text), d.parts]; }),
      open: cardOf(lineOf("Hotel California")).querySelectorAll(".drawer:not([hidden])").length });"""
    shown = attribute_of(run(conn, cfg, tmp_path, script), "data-drawers")
    assert shown["more"] == ["Chords: its versions and downloads", "Guitar Pro: its files and downloads",
                             "Tab: its downloads", "Harmonica: its downloads", "Lyrics: its downloads",
                             "Score: its downloads"]
    assert shown["sources"] == [["ug", "lacuerda"], ["gtptabs", "inbox"], [], ["harptabs"], ["lrclib"], ["inbox"]]
    assert shown["drawers"] == [
        ["sheet", "tile-sheet", ["PDF", "Text", "ChordPro", "PDF · G Dorian, capo 0"], ["ug", "lacuerda", "auto"]],
        ["guitar", "tile-guitar", [".gp5"], ["gtptabs", "inbox"]], ["tab", "tile-tab", ["Text"], []],
        ["harmonica", "tile-harmonica", ["Text"], []], ["lyrics", "tile-lyrics", ["Text", "Timed (.lrc)"], []],
        ["score", "tile-score", ["MusicXML"], []]]
    assert shown["open"] == 1  # one at a time, right after its own tile
    # More than one version: a small stack. Every drawer closed at first.
    assert shown["stacks"] == [True, True, False, False, False, False]
    assert shown["expanded"] == ["false"] * 6


def test_lyrics_from_megalobiz_link_back_to_their_page_from_the_tile(conn, cfg, tmp_path):
    # Megalobiz's fair use asks a link to the record's page wherever its lyrics show: the Lyrics tile's source is it.
    from caracole.lyrics import Lyrics
    from caracole.songs import update_song

    song = hotel(conn, cfg)
    url = "https://megalobiz.com/lrc/24519/hotel-california"
    update_song(conn, song.id, lyrics_status="found", lyrics_json=Lyrics(
        plain="x", synced="[00:01.00]x", instrumental=False, duration=None, lrclib_id=None, provider="megalobiz",
        url=url).to_json())
    script = """
    openCard("Hotel California");
    const link = cardOf(lineOf("Hotel California")).querySelector(".tile-lyrics > a.tile-source");
    note("link", { tag: link.tagName.toLowerCase(), href: link.getAttribute("href"), target: link.target,
                   rel: link.rel, said: link.getAttribute("aria-label"),
                   name: link.title, mark: link.querySelector("[data-source]").dataset.source });
    """
    link = attribute_of(run(conn, cfg, tmp_path, script), "data-link")
    assert link == {"tag": "a", "href": url, "target": "_blank", "rel": "noopener noreferrer",
                    "said": "Lyrics: its page on Megalobiz", "name": "Lyrics: its page on Megalobiz", "mark": "megalobiz"}
    # Its mark alone (the card pass of 2026-12-01: no site's name beside it), its words its name and its tooltip.


def test_lyrics_from_azlyrics_link_back_to_their_page_from_the_tile(conn, cfg, tmp_path):
    from caracole.lyrics import Lyrics
    from caracole.songs import update_song

    song = hotel(conn, cfg)
    url = "https://www.azlyrics.com/lyrics/eagles/hotelcalifornia.html"
    update_song(conn, song.id, lyrics_status="found", lyrics_json=Lyrics(
        plain="x", synced=None, instrumental=False, duration=None, lrclib_id=None, provider="azlyrics",
        url=url).to_json())
    script = """
    openCard("Hotel California");
    const link = cardOf(lineOf("Hotel California")).querySelector(".tile-lyrics > a.tile-source");
    note("link", { href: link.getAttribute("href"), said: link.getAttribute("aria-label"),
                   name: link.title });
    """
    link = attribute_of(run(conn, cfg, tmp_path, script), "data-link")
    assert link == {"href": url, "said": "Lyrics: its page on AZLyrics", "name": "Lyrics: its page on AZLyrics"}


def test_a_tab_of_game_music_is_a_tile_of_its_own_opened_as_text(conn, cfg, tmp_path):
    song = add_song(conn, "Hollow Knight", "Resting Grounds")
    for number in (1, 2):
        vid = upsert_version(conn, provider="gametabs", tab_id=f"tabs/hollow-knight/resting-grounds-{number}",
                             song_id=song.id, slot="guitar", kind="gametab", rating=5.0, votes=10, version=1,
                             label=None, url="https://gametabs.net/tabs/hollow-knight/resting-grounds-2", raw={},
                             now="2026-10-28T03:30:00Z")
        keep_file(conn, cfg.library_dir, song=song, version_id=vid, name=f"gametab-{number}.txt", data=f"E|--{number}--|\n".encode(),
                  rank=number)
    update_song(conn, song.id, status="found")
    script = ('note("card", noteCard("Resting Grounds"));\ndrawerOf("Resting Grounds", "gametab");\n'
              'note("drawer", noteDrawer("Resting Grounds"));')
    dom = run(conn, cfg, tmp_path, script)
    [tile] = attribute_of(dom, "data-card")["tiles"]
    folder = "Hollow%20Knight/Resting%20Grounds/"
    assert (tile["name"], tile["from"], tile["href"], tile["said"], tile["more"]) == (
        "Game tab", "2 tabs", folder + "gametab-1.txt", "Open the game tab of Resting Grounds",
        "Game tab: its tabs and downloads")
    assert tile["sources"] == ["gametabs"]
    drawer = attribute_of(dom, "data-drawer")
    assert [f["text"] for f in drawer["files"]] == ["Text"]
    assert drawer["parts"] == ["gametabs"] and [r["ver"] for r in drawer["rows"]] == ["Tab 1", "Tab 2"]


def test_the_sheet_tile_downloads_pdf_text_chordpro_and_each_export(conn, cfg, tmp_path):
    hotel(conn, cfg)
    drawer = attribute_of(run(conn, cfg, tmp_path, 'drawerOf("Hotel California", "sheet");\n'
                                                   'note("drawer", noteDrawer("Hotel California"));'), "data-drawer")
    files = drawer["files"]
    assert [(d["text"], d["href"]) for d in files] == [
        ("PDF", HOTEL + "sheet.pdf"), ("Text", HOTEL + "sheet.txt"), ("ChordPro", HOTEL + "sheet.cho"),
        ("PDF · G Dorian, capo 0", HOTEL + quote(EXPORT))]
    assert all(d["download"] is not None for d in files)
    assert files[0]["said"] == "Download the PDF of Hotel California"
    assert files[3]["said"] == "Download the PDF of Hotel California in G Dorian, capo 0"


# Opens the sheet's drawer, then the Guitar Pro tile's (one drawer at a time), then the Guitar Pro's again (closed);
# notes each step.
CHEVRONS = """
const card = cardOf(openCard("Hotel California"));
const sheet = drawerOf("Hotel California", "sheet");
const first = { drawer: noteDrawer("Hotel California"), sheet: sheet.getAttribute("aria-expanded"),
  controls: sheet.getAttribute("aria-controls"),
  open: Array.from(card.querySelectorAll(".tile.open")).map((t) => t.className) };
const guitar = card.querySelector(".tile-guitar > button.tile-more");
guitar.click();
const second = { drawer: noteDrawer("Hotel California"), sheet: sheet.getAttribute("aria-expanded"),
  guitar: guitar.getAttribute("aria-expanded"), open: card.querySelectorAll(".tile.open").length };
guitar.click();
note("chevrons", { first, second, closed: noteDrawer("Hotel California").hidden,
  guitar: guitar.getAttribute("aria-expanded"), drawers: card.querySelectorAll(".drawer").length, open: card.querySelectorAll(".tile.open").length });
"""


def test_a_tiles_chevron_opens_its_drawer_and_another_closes_it(conn, cfg, tmp_path):
    hotel(conn, cfg)
    chevrons = attribute_of(run(conn, cfg, tmp_path, CHEVRONS), "data-chevrons")
    first, second = chevrons["first"], chevrons["second"]
    assert first["sheet"] == "true" and first["controls"] == first["drawer"]["id"] and not first["drawer"]["hidden"]
    assert (first["drawer"]["label"], first["drawer"]["tile"]) == ("Chords", "sheet")  # named by its tile
    assert first["drawer"]["after"] == first["open"][0] and first["open"][0].startswith("tile tile-sheet")
    assert first["drawer"]["parts"][0] == "ug"  # one list, its rows' marks first (no heading)
    assert second["sheet"] == "false" and second["guitar"] == "true" and second["open"] == 1
    assert (second["drawer"]["label"], second["drawer"]["parts"]) == ("Guitar Pro", ["gtptabs", "inbox"])
    assert second["drawer"]["after"].startswith("tile tile-guitar")
    assert chevrons["closed"] is True and chevrons["guitar"] == "false" and chevrons["drawers"] == 1
    assert chevrons["open"] == 0


def test_a_version_with_no_rating_is_new(conn, cfg, tmp_path):
    song = add_song(conn, "Radiohead", "Creep")
    v = upsert_version(conn, provider="ug", tab_id="7", song_id=song.id, slot="sheet", kind="chords", rating=0,
                       votes=0, version=1, label=None,
                       url="https://tabs.ultimate-guitar.com/tab/radiohead/creep-chords-7", raw={}, now="x")
    keep_file(conn, cfg.library_dir, song=song, version_id=v, name="sheet.txt", data=b"[ch]G[/ch]\nx", rank=1)
    upsert_version(conn, provider="ug", tab_id="8", song_id=song.id, slot="sheet", kind="chords", rating=4.5, votes=3,
                   version=2, label=None, url="https://tabs.ultimate-guitar.com/tab/radiohead/creep-chords-8", raw={},
                   now="x")  # a second, not kept: one version alone would say it all, with no part in the drawer
    put(cfg, song, "sheet.html")
    update_song(conn, song.id, status="found")
    script = ('const card = noteCard("Creep");\ndrawerOf("Creep", "sheet");\n'
              'note("new", { from: card.tiles[0].from, stars: noteDrawer("Creep", "ug").rows.map((r) => r.stars) });')
    assert attribute_of(run(conn, cfg, tmp_path, script), "data-new") == {"from": "Ver 1",
                                                                         "stars": ["New"]}


def test_a_ug_version_is_named_by_what_differs(conn, cfg, tmp_path):
    song = hotel(conn, cfg)
    conn.execute("UPDATE versions SET label = 'acoustic' WHERE song_id = ? AND tab_id = '46191'", (song.id,))
    script = 'drawerOf("Hotel California", "sheet");\nnote("drawer", noteDrawer("Hotel California", "ug"));'
    rows = attribute_of(run(conn, cfg, tmp_path, script), "data-drawer")["rows"]
    assert [(r["ver"], r["note"], r["dflt"]) for r in rows] == [("Ver 3", "All the lyrics", True),
                                                                ("Ver 4", "Acoustic · 80% lyrics", False),
                                                                ("Ver 5", "50% lyrics", False)]


def test_the_ug_drawer_lists_the_kept_versions_and_counts_the_rest(conn, cfg, tmp_path):
    from helpers.cli_lines import parsed

    hotel(conn, cfg)
    drawer = attribute_of(run(conn, cfg, tmp_path, 'drawerOf("Hotel California", "sheet");\n'
                                                   'note("drawer", noteDrawer("Hotel California", "ug"));'),
                          "data-drawer")
    rows = drawer["rows"]
    assert [(r["ver"], r["stars"]) for r in rows] == [
        ("Ver 3", "★ 4.86 · 408"), ("Ver 4", "★ 4.75 · 850"), ("Ver 5", "★ 4.70 · 800")], rows
    assert [r["note"] for r in rows] == ["All the lyrics", "80% lyrics", "50% lyrics"]
    assert [r["dflt"] for r in rows] == [True, False, False]  # caracole's own pick: default
    assert [r["acts"] for r in rows] == [["Default, in use"], [], []]  # "✓ Default" on the one in use; the file chooses nothing
    assert [r["open"] for r in rows] == [HOTEL + "sheet.html", HOTEL + "version-46191.html",
                                         HOTEL + "version-46192.txt"]
    assert "cur" in rows[0]["cls"].split()
    # The rest are counted, not listed; from the file, the command that fetches them.
    assert drawer["rest"] == "+10 on UG" and drawer["restButtons"] == []
    assert drawer["command"] == "caracole versions --keep-more 'Eagles - Hotel California'"
    words, params = parsed(drawer["command"])
    assert words == ("versions",) and params["keep_more"] is True and list(params["song"]) == ["Eagles - Hotel California"]


def test_the_lacuerda_and_auto_drawers_list_theirs(conn, cfg, tmp_path):
    hotel(conn, cfg)
    script = ('drawerOf("Hotel California", "sheet");\n'
              'note("drawers", [noteDrawer("Hotel California", "lacuerda"), noteDrawer("Hotel California", "auto")]);')
    lc, auto = attribute_of(run(conn, cfg, tmp_path, script), "data-drawers")
    assert [(r["ver"], r["note"], r["acts"], r["open"]) for r in lc["rows"]] == [
        ("Ver 1", "90% lyrics", [], LACUERDA[0]),
        ("Ver 2", "60% lyrics", [], LACUERDA[1])]  # the sheet is UG's: ✓ on none; from the file, no Use
    [row] = auto["rows"]
    assert row["open"] == HOTEL + "sheet%20%28auto%29.html" and row["ver"] == "Auto chords" and row["acts"] == []


def test_a_files_part_lists_that_sources_files(conn, cfg, tmp_path):
    hotel(conn, cfg)
    script = 'drawerOf("Hotel California", "guitar");\nnote("drawer", noteDrawer("Hotel California", "inbox"));'
    drawer = attribute_of(run(conn, cfg, tmp_path, script, controls=SERVED), "data-drawer")
    [row] = drawer["rows"]
    assert row["ver"] == "guitar-2.gp5" and row["acts"] == ["Download Guitar Pro 2 of Hotel California"]
    assert row["open"].startswith("guitar?file=")  # the row opens it, its ⬇ downloads it


def test_escape_closes_the_drawer_and_gives_the_focus_back_to_its_chevron(conn, cfg, tmp_path):
    # The sheet's drawer opened, the focus on its first Open: Escape closes it, the focus back on its chevron; so does
    # its ✕; and on its chevron, Escape too.
    hotel(conn, cfg)
    kit = "(() => {\n" + KIT + "\nObject.assign(window, { openCard, cardOf, lineOf });\n})();"
    path = write_library_page(cfg.library_dir, with_script(page(conn, cfg), kit))
    try:
        browser = Browser(tmp_path / "chrome")
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    with browser:
        browser.open(path.as_uri())
        browser.js('openCard("Hotel California")')
        browser.click(".tile-sheet > button.tile-more")
        assert browser.wait("!document.querySelector('.drawer').hidden")
        browser.js("document.querySelector('.drawer a.ver').focus()")
        browser.press("Escape")
        assert browser.wait("document.querySelector('.drawer').hidden")
        assert browser.js("document.activeElement.matches('.tile-sheet > button.tile-more')") is True
        assert browser.js("document.activeElement.getAttribute('aria-expanded')") == "false"
        assert browser.js("document.querySelectorAll('.tile.open').length") == 0
        browser.click(".tile-sheet > button.tile-more")
        assert browser.js("document.querySelector('.drawer .drawer-close').getAttribute('aria-label')") == (
            "Close: Chords")
        browser.click(".drawer .drawer-close")
        assert browser.wait("document.querySelector('.drawer').hidden")
        assert browser.js("document.activeElement.matches('.tile-sheet > button.tile-more')") is True
        # On its chevron, outside the drawer, Escape closes it too, the focus staying there; and the card stays open.
        browser.press("Enter")
        assert browser.wait("!document.querySelector('.drawer').hidden")
        browser.press("Escape")
        assert browser.wait("document.querySelector('.drawer').hidden")
        assert browser.js("document.activeElement.matches('.tile-sheet > button.tile-more')") is True
        assert browser.js("document.activeElement.getAttribute('aria-expanded')") == "false"
        assert browser.js("cardOf(lineOf('Hotel California')).checkVisibility()") is True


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


def test_a_song_with_no_sheet_has_no_tiles_but_its_notes_and_links(conn, cfg, tmp_path):
    lost = add_song(conn, "The Beatles", "Yesterday")
    update_song(conn, lost.id, match_decision="not_found")
    script = ('note("card", noteCard("Yesterday"));\n'
              'note("action", lineOf("Yesterday").querySelector(".line-action button").getAttribute("aria-label"));')
    dom = run(conn, cfg, tmp_path, script, controls=WebControls(csrf="tok"))
    card = attribute_of(dom, "data-card")
    assert card["tiles"] == [] and "tiles" not in card["parts"]
    # Look in the index; which sites had it; links
    assert card["parts"] == ["card-head", "facts", "actions", "foot", "find-elsewhere"], card["parts"]
    assert attribute_of(dom, "data-action") == "Fetch Yesterday by The Beatles"


def test_musescore_links_show_beside_a_sheet_too(conn, cfg, tmp_path):
    from caracole.musescore import parse_song_url

    hotel(conn, cfg)
    conn.execute("INSERT INTO musescore_index VALUES (?, ?, ?, '18')",
                 parse_song_url("https://musescore.com/song/hotel_california-1234"))
    script = ('note("card", noteCard("Hotel California"));\n'
              'note("elsewhere", text(cardOf(lineOf("Hotel California")).querySelector(".find-elsewhere")));')
    dom = run(conn, cfg, tmp_path, script)
    assert attribute_of(dom, "data-card")["parts"] == ["card-head", "tiles", "facts", "foot", "find-elsewhere"]
    elsewhere = attribute_of(dom, "data-elsewhere")
    assert elsewhere.startswith("ElsewhereScores on MuseScore") and "hotel_california-1234" in elsewhere


def test_a_text_tab_alone_is_a_guitar_tab_tile(conn, cfg, tmp_path):
    creep = add_song(conn, "Radiohead", "Creep")
    tab = upsert_version(conn, provider="ug", tab_id="9", song_id=creep.id, slot="guitar", kind="tabs", rating=4.5,
                         votes=3, version=1, label=None, url="https://tabs.ultimate-guitar.com/tab/9", raw={}, now="x")
    keep_file(conn, cfg.library_dir, song=creep, version_id=tab, name="tab.txt", data=b"e|--0--|", rank=1)
    put(cfg, creep, "sheet.pdf")
    update_song(conn, creep.id, status="found")
    dom = run(conn, cfg, tmp_path, 'note("card", noteCard("Creep"));\ndrawerOf("Creep", "tab");\n'
                                   'note("drawer", noteDrawer("Creep"));')
    guitar = attribute_of(dom, "data-card")["tiles"][1]
    assert (guitar["name"], guitar["href"], guitar["said"]) == (
        "Tab", "Radiohead/Creep/tab.txt", "Open the tab of Creep")
    assert guitar["sources"] == ["ug"] and guitar["more"] == "Tab: its downloads"
    drawer = attribute_of(dom, "data-drawer")
    assert [d["text"] for d in drawer["files"]] == ["Text"] and drawer["parts"] == []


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


def test_served_each_game_music_tab_of_the_drawer_opens_the_player(conn, cfg, tmp_path):
    song = add_song(conn, "Hollow Knight", "Resting Grounds")
    for n in (1, 2):
        v = upsert_version(conn, provider="gametabs", tab_id=f"tabs/hk/rg-{n}", song_id=song.id, slot="guitar",
                           kind="gametab", rating=5.0, votes=10, version=1, label=None,
                           url=f"https://gametabs.net/tabs/hk/rg-{n}", raw={}, now="2026-10-28T03:30:00Z")
        keep_file(conn, cfg.library_dir, song=song, version_id=v, name=f"gametab-{n}.txt",
                  data=f"e|--{n}--|".encode(), rank=n)
    update_song(conn, song.id, status="found")
    dom = run(conn, cfg, tmp_path, 'note("card", noteCard("Resting Grounds"));\n'
                                   'drawerOf("Resting Grounds", "gametab");\n'
                                   'note("drawer", noteDrawer("Resting Grounds", "gametabs"));', controls=SERVED)
    [game] = [t for t in attribute_of(dom, "data-card")["tiles"] if t["name"] == "Game tab"]
    folder = "Hollow%20Knight%2FResting%20Grounds%2F"
    assert game["href"] == "guitar?file=" + folder + "gametab-1.txt"
    drawer = attribute_of(dom, "data-drawer")
    assert [r["open"] for r in drawer["rows"]] == ["guitar?file=" + folder + "gametab-1.txt",
                                                   "guitar?file=" + folder + "gametab-2.txt"]
    assert [(f["text"], f["href"]) for f in drawer["files"]] == [
        ("Text", "Hollow%20Knight/Resting%20Grounds/gametab-1.txt")]


def test_a_score_you_filed_is_a_tile(conn, cfg, tmp_path):
    song = add_song(conn, "Eagles", "Desperado")
    put(cfg, song, "sheet.pdf", "score-1.pdf", "score-1.mxl", "score-2.pdf")
    update_song(conn, song.id, status="found")
    dom = run(conn, cfg, tmp_path, 'note("card", noteCard("Desperado"));\ndrawerOf("Desperado", "score");\n'
                                   'note("drawer", noteDrawer("Desperado"));')
    score = attribute_of(dom, "data-card")["tiles"][1]
    # It opens its PDF, which the browser shows, whatever file is first (the card pass of 2026-12-01); its second line
    # its formats.
    assert (score["name"], score["href"], score["said"], score["from"]) == (
        "Score", "Eagles/Desperado/score-1.pdf", "Open the score of Desperado", "PDF · MusicXML")
    assert score["download"] is None
    assert "stack" in score["cls"].split()
    drawer = attribute_of(dom, "data-drawer")
    assert [d["text"] for d in drawer["files"]] == ["MusicXML", "PDF", "PDF"]
    # Put there by hand, from no site: no mark on the tile, and one part of their own, a row a file.
    # Its formats are downloads alone, no rows (the card pass of 2026-12-01): no mark on the tile, from no site.
    assert score["sources"] == [] and drawer["parts"] == [] and drawer["rows"] == []


def test_an_auto_sheet_alone_is_its_own_tile_in_its_colour(conn, cfg, tmp_path):
    zebra = add_song(conn, "宋冬野", "斑马，斑马")
    put(cfg, zebra, "sheet (auto).html", "sheet (auto).pdf", "sheet (auto).txt")
    update_song(conn, zebra.id, status="found")
    dom = run(conn, cfg, tmp_path, 'note("card", noteCard("斑马，斑马"));\ndrawerOf("斑马，斑马", "sheet");\n'
                                   'note("drawer", noteDrawer("斑马，斑马"));')
    [tile] = attribute_of(dom, "data-card")["tiles"]
    assert tile["name"] == "Auto chords" and tile["from"] is None  # its mark says it (the card pass of 2026-12-01)
    assert "auto" in tile["cls"].split() and "primary" not in tile["cls"].split()
    assert tile["sources"] == ["auto"] and tile["more"] == "Auto chords: its versions and downloads"
    drawer = attribute_of(dom, "data-drawer")
    assert [d["text"] for d in drawer["files"]] == ["PDF", "Text"] and drawer["parts"] == ["auto"]
    assert [(r["ver"], r["acts"]) for r in drawer["rows"]] == [("Auto chords", [])]  # the recording it came from


# --- the foot -------------------------------------------------------------------------------------------------

def test_the_file_page_offers_no_change_but_the_command_that_fetches_versions(conn, cfg, tmp_path):
    hotel(conn, cfg)
    script = ('drawerOf("Hotel California", "sheet");\nnote("card", noteCard("Hotel California"));\n'
              'note("drawer", noteDrawer("Hotel California", "ug"));\n'
              'note("forms", cardOf(lineOf("Hotel California")).querySelectorAll("form").length);')
    dom = run(conn, cfg, tmp_path, script)
    card, drawer = attribute_of(dom, "data-card"), attribute_of(dom, "data-drawer")
    assert card["foot"] == ["Add to a songbook"]  # no Fetch again, no Remove
    assert attribute_of(dom, "data-forms") == 0
    assert all("Use" not in r["acts"] for r in drawer["rows"]) and drawer["restButtons"] == []
    assert drawer["command"].startswith("caracole versions --keep-more ")


PROGS = """
const line = openCard("Synthetic Song");
const panel = cardOf(line);
const chips = Array.from(panel.querySelectorAll(".harmony .prog"));
const before = { label: text(panel.querySelector(".harmony .card-label").firstChild),
  em: text(panel.querySelector(".harmony .card-label em")), hint: panel.querySelector(".harmony .card-label").title,
  chips: chips.map((c) => [text(c), c.getAttribute("aria-label"), !!c.querySelector("svg.glyph-search")]) };
chips[0].click();
note("progs", { before, hash: location.hash,
  titles: Array.from(document.querySelectorAll("#list .line h3")).map((h) => h.textContent).sort() });
"""


def test_the_harmony_boxs_progressions_are_search_chips_that_filter(conn, cfg, tmp_path):
    from test_library_page import progression_library

    progression_library(conn, cfg)
    progs = attribute_of(run(conn, cfg, tmp_path, PROGS), "data-progs")
    assert (progs["before"]["label"], progs["before"]["em"]) == ("Harmony", None)  # no line of words about it
    assert progs["before"]["hint"] == "Find songs that play one"  # the label says it as a tooltip
    assert progs["before"]["chips"][0][0] == "vi–IV–I–V" and progs["before"]["chips"][0][2] is True
    assert progs["before"]["chips"][0][1].startswith("Songs with I–V–vi–IV")
    assert "prog=I+V+vi+IV" in progs["hash"] and progs["titles"] == ["In A Minor", "Synthetic Song"]


TILE_ROWS = """
const line = openCard("Hotel California");
const panel = cardOf(line);
const mid = (n) => { const b = n.getBoundingClientRect(); return Math.round(b.top + b.height / 2); };
note("rows", Array.from(panel.querySelectorAll(".tiles > .tile")).map((t) => ({
  name: text(t.querySelector(".tile-name")), height: Math.round(t.getBoundingClientRect().height),
  mids: [t.querySelector(".tile-open"), t.querySelector(".tile-source"), t.querySelector(".tile-more")]
    .filter(Boolean).map(mid),
  mark: !!t.querySelector(".tile-source [data-source]"),
  visible: Array.from(panel.querySelectorAll(".foot button:not(.tap-tip-btn), .foot a, .foot summary")).filter((n) => n.checkVisibility())
    .map((n) => (n.classList.contains("icon") ? n.title : text(n))) })));
"""


@pytest.mark.parametrize(("size", "touch"), [("360,780", True), ("390,844", True), (cards.IN_PLACE, False),
                                             ("1280,900", False)])
def test_a_tile_is_one_row_and_its_source_keeps_its_mark_beside_its_name(conn, cfg, tmp_path, size, touch):
    # What you play from, a row each at every width: its name and version, the marks of where it came from, its
    # chevron at the end; 56 to 64 px tall on a touch screen, 48 px at most with a mouse, whether the card is under its
    # line (a phone, a laptop under 1200 px) or in the pane beside the list (1280). Under the card's foot Fetch again,
    # Add to a songbook and Remove show (no ⋯: the card pass of 2026-12-01), then the sites' marks.
    hotel(conn, cfg)
    rows = attribute_of(run(conn, cfg, tmp_path, TILE_ROWS, controls=SERVED, size=size, touch=touch), "data-rows")
    assert rows and all(max(r["mids"]) - min(r["mids"]) <= 16 for r in rows), rows  # one row
    assert all(56 <= r["height"] <= 64 if touch else r["height"] <= 48 for r in rows), rows
    [sheet] = [r for r in rows if r["name"] == "Chords"]
    assert sheet["mark"] is True, sheet  # the marks of where its versions came from
    assert rows[0]["visible"] == ["Fetch again", "Add to a songbook", "Remove Hotel California"], rows[0]["visible"]


# The sheet's tile and the score's: whether each shows its arrow or its download glyph, and the sheet's version line as
# it shows (the parts inside its box, left to right) and whether it is cut.
PHONE_TILE = """
const card = cardOf(openCard("Hotel California")), q = (sel) => card.querySelector(sel);
const from = q(".tile-sheet .tile-from"), rated = from.querySelector(".tile-rated");
note("tile", { opens: q(".tile-sheet .tile-go") !== null, downloads: q(".tile-score .tile-go").checkVisibility(),
  glyph: q(".tile-score .tile-go svg").getAttribute("class"), text: text(from),
  shown: Array.from(from.children).filter((c) => { const b = c.getBoundingClientRect(), f = from.getBoundingClientRect();
    return b.bottom <= f.bottom + 0.5 && b.right <= f.right + 0.5; }).sort((a, b) => a.getBoundingClientRect().left -
    b.getBoundingClientRect().left).map((c) => c.textContent).join(""),
  fits: from.scrollWidth <= from.clientWidth, whole: rated ? getComputedStyle(rated).display : null });
"""


@pytest.mark.parametrize(("size", "touch"), [("360,780", True), ("390,844", True), ("1200,900", False),
                                             ("1280,900", False)])
def test_a_phones_tile_keeps_a_downloads_glyph_and_its_version_whole(conn, cfg, tmp_path, size, touch):
    # A tile that opens has no arrow at any width (the card pass of 2026-12-01), but one that downloads keeps its
    # download glyph, so it never looks like one that opens; the sheet's version is the one in use (its tile shows no
    # other), so it says its rating and number alone, "★ 4.9 · Ver 3", which fits uncut (the owner's pick 3.a of
    # 2026-12-01). Its rating is shown whole or not at all.
    hotel(conn, cfg)
    tile = attribute_of(run(conn, cfg, tmp_path, PHONE_TILE, controls=SERVED, size=size, touch=touch), "data-tile")
    assert tile["downloads"] is True and "glyph-download" in tile["glyph"].split(), tile
    assert tile["text"] == "★ 4.9 · Ver 3", tile  # what a screen reader is told, whatever the width
    assert tile["fits"] is True and tile["whole"] == "block", tile  # a flex item: whole, or on a line out of sight
    assert tile["opens"] is False and tile["shown"] == "★ 4.9 · Ver 3", tile


MANY = """
const card = caracoleCard({}, caracoleRows({}));
const long = "I–V7/IV–IV–I–vi–V7/V–V7–I–V7/IV–IV–iv–I–vi–V7–I";
const box = card.harmony({ progs: ["a", "b", "c", "d", "e", "f"].map((k, n) => ({ text: n ? "I–IV–V" + n : long,
  said: "Your songs with " + k, go: () => {} })) });
document.body.appendChild(box);
const shown = () => Array.from(box.querySelectorAll(".prog")).filter((c) => c.checkVisibility());
const first = shown().map((c) => [Math.round(c.getBoundingClientRect().width), c.getAttribute("aria-label")]);
const more = box.querySelector("button.progs-more");
const before = { n: first.length, widest: Math.max(...first.map((f) => f[0])), said: first[0][1], more: more ? text(more) : null };
if (more) more.click();
note("many", { before, after: shown().length, gone: !box.querySelector("button.progs-more") || !box.querySelector("button.progs-more").checkVisibility() });
"""


def test_the_harmony_boxs_progressions_are_short_chips_four_and_a_button_for_the_rest(conn, cfg, tmp_path):
    many = attribute_of(run(conn, cfg, tmp_path, MANY), "data-many")
    assert many["before"]["n"] == 4 and many["before"]["more"] == "+2", many  # four, and the rest one press away
    assert many["before"]["widest"] <= 17 * 16, many  # a string of numerals is cut, never a wide chip
    assert many["before"]["said"] == "Your songs with a"  # the whole of it for a screen reader
    assert many["after"] == 6 and many["gone"] is True, many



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


SHIPPED_JS = """
const boxOf = (title) => {
  const box = cardOf(openCard(title)).querySelector(".harmony");
  return box ? { label: text(box.querySelector(".card-label")), similar: box.querySelector("button.similar") !== null }
    : null;
};
note("shipped", { a: boxOf("Song A"), b: boxOf("Song B") });
"""
SHOWN_JS = """
note("shown", Array.from(document.querySelectorAll("#list .line h3")).map((h) => h.textContent));
"""


def test_the_page_ships_without_similar_songs_on_a_card_and_the_address_still_shows_them(conn, cfg, tmp_path):
    # Judged poor on the owner's songs (a few long sheets fill most songs' top five), Similar songs is hidden: no
    # card offers it (and works none out as it is drawn), a box of it alone is none; #like= typed still shows them.
    from caracole.songs import list_songs

    colour_library(conn, cfg)
    a = next(s for s in list_songs(conn) if s.title == "Song A")
    seen = attribute_of(run(conn, cfg, tmp_path, SHIPPED_JS), "data-shipped")
    assert seen["a"] == {"label": "Harmony", "similar": False}, seen
    assert seen["b"] == {"label": "Harmony", "similar": False}, seen
    shown = attribute_of(run(conn, cfg, tmp_path, SHOWN_JS, fragment="#like=" + quote(a.key)), "data-shown")
    assert shown == ["Song B", "Heard Song", "Song C"], shown


LABELS_JS = """
const boxOf = (title) => cardOf(openCard(title)).querySelector(".harmony");
const seen = {};
for (const title of ["Song A", "Song B", "Drone A", "Drone B", "Creep"]) {
  const box = boxOf(title);
  seen[title] = box ? { label: text(box.querySelector(".card-label")), similar: box.querySelector("button.similar") !== null,
    last: box.querySelector(".progs").lastElementChild.className } : null;
}
note("labels", seen);
"""


def test_a_one_chord_section_makes_no_song_similar_and_similar_songs_is_the_harmony_boxs_last_chip(conn, cfg,
                                                                                                    tmp_path):
    # Two songs whose one section holds one chord share its one step, which is no likeness: grams come from steps of
    # two tokens at least (and the page lists no one-chord progression). Similar songs, where offered, is the Harmony
    # box's last chip; a song with nothing in it (Creep: no progression, no colour, nothing similar) has no box.
    from caracole.db import kv_set_json
    from caracole.progressions import KV

    colour_library(conn, cfg)
    for title in ("Drone A", "Drone B"):
        song = add_song(conn, "Band Drone", title)
        kv_set_json(conn, f"{KV}{song.id}", {"key": "C major", "sections": [
            {"key": "I", "numerals": ["I"], "steps": "0M"}, {"key": "I", "numerals": ["I"], "steps": "0M"}]})
    seen = attribute_of(run(conn, cfg, tmp_path, LABELS_JS, similar=True), "data-labels")
    assert seen["Drone A"] is None and seen["Drone B"] is None, seen  # a one-chord section is no progression either
    assert seen["Song B"] == {"label": "Harmony", "similar": True, "last": "prog similar"}, seen
    assert seen["Song A"] == {"label": "Harmony", "similar": True, "last": "prog similar"}, seen
    assert seen["Creep"] is None, seen


# --- the Harmony box and, under a filter, the band of the parts that play it (the spec's 2A) ----------------------

# The card's Harmony box: its label, its chips shown in order (a progression's tags after it in brackets), its tags,
# its "+N"; its band: its label, what comes before it, its lines (their words and parts).
HARMONY_KIT = """
const harmonyOf = (panel) => {
  const box = panel.querySelector(".harmony");
  if (!box) return null;
  const chips = Array.from(box.querySelectorAll(".progs > .prog, .progs > .prog-pair")).filter((c) => c.checkVisibility());
  return { label: text(box.querySelector(".card-label")),
    chips: chips.map((c) => {
      const body = c.matches(".prog-pair") ? c.querySelector(":scope > button.prog") : c;
      return text(body) + Array.from(c.querySelectorAll("button.ctag")).map((t) => " [" + text(t) + "]").join("");
    }),
    pairs: Array.from(box.querySelectorAll(".prog-pair")).map((p) => [p.querySelectorAll("button button").length,
      p.children.length]),
    tags: Array.from(box.querySelectorAll("button.ctag")).map((t) => ({ text: text(t), title: t.title,
      said: t.getAttribute("aria-label") })),
    more: text(box.querySelector(".progs-more")) };
};
const bandOf = (panel) => {
  const band = panel.querySelector(":scope > .band");
  if (!band) return null;
  return { label: text(band.querySelector(".band-label")), after: band.previousElementSibling.className,
    lines: Array.from(band.querySelectorAll(".band-line")).map((l) => [text(l.querySelector(".band-prog")),
      Array.from(l.querySelectorAll(".part")).map((p) => ({ name: text(p), tag: p.tagName.toLowerCase(),
        href: p.getAttribute("href"), said: p.getAttribute("aria-label") }))]) };
};
"""


def parts_page(conn, cfg, tmp_path, script, fragment="", **kw):
    """test_library_page's songs of parts (``parts_library``) on the page, ``script`` run after KIT and HARMONY_KIT."""
    from test_library_page import parts_library

    parts_library(conn, cfg)
    return run(conn, cfg, tmp_path, HARMONY_KIT + script, fragment=fragment, **kw)


def test_one_harmony_box_its_progression_chip_carrying_its_colour_as_a_tag(conn, cfg, tmp_path):
    from caracole.viewer.colours import COLOURS

    axis = next(r for r in COLOURS if r.id == "axis")
    script = 'const panel = openCardOf(lineOf("Axis Song"));\nnote("box", { box: harmonyOf(panel), ' \
             'parts: Array.from(panel.children).map((c) => c.className) });'
    seen = attribute_of(parts_page(conn, cfg, tmp_path, script), "data-box")
    box = seen["box"]
    assert box["label"] == "Harmony" and box["chips"] == ["vi–IV–I–V [Axis]", "I–IV"], box
    assert box["pairs"] == [[0, 2]], box  # one chip and its tag side by side: never a button in a button
    assert box["tags"] == [{"text": "Axis", "title": axis.heard_as, "said": "Songs with Axis: " + axis.heard_as}], box
    assert not any(c in ("progressions", "colours") for c in seen["parts"]), seen  # one box in their place


TAG_PRESS = """
const press = (what) => {
  const box = openCardOf(lineOf("Axis Song")).querySelector(".harmony");
  box.querySelector(what).click();
  return { hash: decodeURIComponent(location.hash), line: text(document.getElementById("prog")) };
};
note("pressed", { tag: press("button.ctag"), body: press(".prog-pair > button.prog") });
"""


def test_the_tag_finds_the_colour_and_the_chips_body_the_progression(conn, cfg, tmp_path):
    seen = attribute_of(parts_page(conn, cfg, tmp_path, TAG_PRESS), "data-pressed")
    assert seen["tag"]["hash"] == "#colour=axis", seen
    assert seen["tag"]["line"].startswith("Songs with Axis"), seen
    assert seen["body"]["hash"] == "#prog=I+V+vi+IV", seen
    assert seen["body"]["line"].startswith("Songs with I–V–vi–IV"), seen


COLOURED_FIFTH = """
const card = caracoleCard({}, caracoleRows({}));
const tag = { text: "Axis", title: "often heard as …", said: "Songs with Axis", go: () => {} };
const box = card.harmony({ progs: [1, 2, 3, 4, 5, 6].map((n) => ({ text: "I–IV–V" + n, said: "Songs with " + n,
  go: () => {}, tags: n === 5 ? [tag] : [] })), colours: [{ text: "Lament", title: "t", said: "s", go: () => {} }],
  similar: { said: "Similar songs to it", go: () => {} } });
document.body.appendChild(box);
note("fifth", harmonyOf(document.body));
"""


def test_a_progression_with_a_colour_is_never_behind_the_more_button(conn, cfg, tmp_path):
    seen = attribute_of(run(conn, cfg, tmp_path, HARMONY_KIT + COLOURED_FIFTH), "data-fifth")
    # The coloured one first, then the song's order: four shown, two behind "+2"; a colour no progression carries,
    # then Similar songs, last.
    assert seen["chips"] == ["I–IV–V5 [Axis]", "I–IV–V1", "I–IV–V2", "I–IV–V3", "Lament", "Similar songs"], seen
    assert seen["more"] == "+2", seen


def test_an_auto_songs_tag_says_heard_in_its_tooltip_alone(conn, cfg, tmp_path):
    colour_library(conn, cfg)
    script = 'note("heard", harmonyOf(openCardOf(lineOf("Heard Song"))).tags);'
    tags = attribute_of(run(conn, cfg, tmp_path, HARMONY_KIT + script), "data-heard")
    assert [t["text"] for t in tags] == ["Axis"], tags  # its name alone, no " · heard"
    assert "heard from the recording" in tags[0]["title"], tags
    assert tags[0]["said"].endswith(", heard from the recording"), tags


def test_a_loose_colour_chip_of_an_auto_song_says_heard_in_its_tooltip_alone(conn, cfg, tmp_path):
    """A colour no progression carries (a record of an older caracole: its section has no numerals, so it is no
    progression to search, its colour all the same) is a chip of its own: its name alone, " · heard" in its tooltip and
    for a screen reader."""
    from caracole.db import kv_set_json
    from caracole.progressions import KV

    song = add_song(conn, "Band F", "Older Heard")
    put(cfg, song, "sheet (auto).html", "sheet (auto).pdf", "sheet (auto).txt")
    update_song(conn, song.id, status="found")
    kv_set_json(conn, f"{KV}{song.id}", {"key": "C major", "heard": True,
                                         "sections": [{"key": "I V vi IV", "colours": ["axis"]}]})
    script = """
const box = openCardOf(lineOf("Older Heard")).querySelector(".harmony");
note("loose", Array.from(box.querySelectorAll("button.colour")).map((c) => ({ text: text(c), title: c.title,
  said: c.getAttribute("aria-label") })));
"""
    chips = attribute_of(run(conn, cfg, tmp_path, HARMONY_KIT + script), "data-loose")
    assert [c["text"] for c in chips] == ["Axis"], chips  # its name alone, no " · heard"
    assert "heard from the recording" in chips[0]["title"], chips
    assert chips[0]["said"].endswith(", heard from the recording"), chips


BAND = """
const panel = openCardOf(lineOf("Axis Song"));
note("band", bandOf(panel));
"""


def test_under_a_colour_the_cards_band_lists_the_parts_the_line_names(conn, cfg, tmp_path):
    band = attribute_of(parts_page(conn, cfg, tmp_path, BAND, fragment="#colour=axis"), "data-band")
    assert band["label"] == "Axis in this song", band
    assert band["after"] == "card-head", band  # at the card's top
    (words, parts), = band["lines"]
    assert words == "vi–IV–I–V · the pop progression", band
    assert [p["name"] for p in parts] == ["Verse", "Chorus 1", "Chorus 3"], band
    assert {p["tag"] for p in parts} == {"a"}, band
    by = {p["name"]: p for p in parts}
    assert by["Verse"]["href"].endswith("sheet.html#parts=0,1,3&lens=Axis"), band  # the first: no part=
    assert by["Chorus 1"]["href"].endswith("sheet.html#parts=0,1,3&part=1&lens=Axis"), band
    assert by["Chorus 3"]["href"].endswith("sheet.html#parts=0,1,3&part=3&lens=Axis"), band
    assert by["Chorus 1"]["said"] == "Open the sheet at Chorus 1", band


def test_under_a_progression_the_band_says_in_this_song_and_each_item_its_parts(conn, cfg, tmp_path):
    band = attribute_of(parts_page(conn, cfg, tmp_path, BAND, fragment="#prog=" + quote("I IV")), "data-band")
    assert band["label"] == "In this song", band
    assert band["lines"] == [["I–IV", [{"name": "Chorus 2", "tag": "a", "href": band["lines"][0][1][0]["href"],
                                        "said": "Open the sheet at Chorus 2"}]]], band
    assert band["lines"][0][1][0]["href"].endswith("sheet.html#parts=2&lens=I%E2%80%93IV"), band


NO_BAND = """
const seen = {};
seen.none = bandOf(openCardOf(lineOf("Axis Song")));
seen.tile = bandOf(openCardOf(lineOf("No Tile")));
seen.older = bandOf(openCardOf(lineOf("Older Record")));
note("bands", seen);
"""
SHOW_ALL = """
const panel = openCardOf(lineOf("Axis Song"));
const before = bandOf(panel);
document.querySelector("#prog button").click();
note("shown", { before, after: bandOf(panel) });  // the card made before: its band drawn again, not a new line's
"""


def test_no_band_without_a_filter_and_text_not_chips_without_a_sheet(conn, cfg, tmp_path):
    seen = attribute_of(parts_page(conn, cfg, tmp_path, NO_BAND), "data-bands")
    assert seen["none"] is None, seen  # no filter: no band
    seen = attribute_of(parts_page(conn, cfg, tmp_path, NO_BAND, fragment="#colour=axis"), "data-bands")
    assert seen["none"] is not None, seen
    # Review Focus 5: a song with no sheet tile: its parts named, as text, no link.
    assert seen["tile"]["lines"][0][1] == [{"name": "Chorus", "tag": "span", "href": None, "said": None}], seen
    assert seen["older"] is None, seen  # Review Focus 1: a record with no parts, no band


def test_a_band_whose_sheet_tile_opens_a_pdf_names_its_parts_as_text(conn, cfg, tmp_path):
    """Review Focus 5: a song whose sheet tile opens its PDF, not the sheet's page: its band's parts are text."""
    from caracole.db import kv_set_json
    from caracole.progressions import KV, sheet_progressions
    from test_library_page import PART_SHEETS

    song = add_song(conn, "Part Band", "Pdf Sheet")
    kv_set_json(conn, f"{KV}{song.id}", sheet_progressions(PART_SHEETS["Axis Song"], "C major", "chords"))
    put(cfg, song, "sheet.pdf")
    script = """
const panel = openCardOf(lineOf("Pdf Sheet"));
note("pdf", { band: bandOf(panel), tile: panel.querySelector(".tile-sheet .tile-open").getAttribute("href") });
"""
    seen = attribute_of(parts_page(conn, cfg, tmp_path, script, fragment="#colour=axis"), "data-pdf")
    assert seen["tile"].endswith("sheet.pdf"), seen  # what the tile opens: the PDF
    parts = seen["band"]["lines"][0][1]
    assert [p["name"] for p in parts] == ["Verse", "Chorus 1", "Chorus 3"], seen
    assert {p["tag"] for p in parts} == {"span"} and {p["href"] for p in parts} == {None}, seen


LONG_PART = "The Long Instrumental Interlude Before The Final Chorus Comes Back In"


def test_a_long_parts_name_is_cut_with_an_ellipsis_and_whole_in_its_title_on_a_phone(conn, cfg, tmp_path):
    from caracole.db import kv_set_json
    from caracole.progressions import KV, sheet_progressions
    from test_library_page import AXIS_LOOP

    song = add_song(conn, "Part Band", "Long Part")
    sheet = "{title: T}\n{key: C}\n{comment: " + LONG_PART + "}\n" + AXIS_LOOP + "{comment: Bridge}\n[C]a [F]b\n"
    kv_set_json(conn, f"{KV}{song.id}", sheet_progressions(sheet, "C major", "chords"))
    put(cfg, song, "sheet.html")
    script = """
const panel = openCardOf(lineOf("Long Part"));
const part = panel.querySelector(".band .part");
const name = part.querySelector(".part-text") || part;
const box = panel.getBoundingClientRect(), at = part.getBoundingClientRect();
note("long", { text: text(part), title: part.title, said: part.getAttribute("aria-label"),
  cut: name.scrollWidth > name.clientWidth, overflow: getComputedStyle(name).textOverflow,
  inside: at.left >= box.left - 0.5 && at.right <= box.right + 0.5 });
"""
    seen = attribute_of(parts_page(conn, cfg, tmp_path, script, fragment="#colour=axis", size="390,844"), "data-long")
    assert seen["text"] == LONG_PART and seen["title"] == LONG_PART, seen
    assert seen["said"] == "Open the sheet at " + LONG_PART, seen
    assert seen["cut"] is True and seen["overflow"] == "ellipsis" and seen["inside"] is True, seen


UNIT_BAND = """
const card = caracoleCard({}, caracoleRows({}));
const band = card.band({ label: "In this song", lines: [{ text: "", parts: [{ name: "Verse", href: null, said: "" }] }] });
const go = () => {};
const label = (h) => (h ? h.querySelector(".card-label").getAttribute("title") : "none");
note("unit", { progs: band.querySelectorAll(".band-prog").length, spanTitle: band.querySelector(".part").title,
  withProg: label(card.harmony({ progs: [{ text: "I–IV", said: "s", go }] })),
  coloursOnly: label(card.harmony({ colours: [{ text: "Axis", title: "t", said: "s", go }] })),
  similarOnly: label(card.harmony({ similar: { said: "s", go } })) });
"""


def test_a_bands_line_with_no_words_has_no_empty_paragraph_and_the_label_tip_needs_a_progression(conn, cfg,
                                                                                                    tmp_path):
    seen = attribute_of(run(conn, cfg, tmp_path, HARMONY_KIT + UNIT_BAND), "data-unit")
    assert seen["progs"] == 0 and seen["spanTitle"] == "Verse", seen
    assert seen["withProg"] == "Find songs that play one", seen
    assert seen["coloursOnly"] is None and seen["similarOnly"] is None, seen


SHEET_PAGE = """
const card = caracoleCard({}, caracoleRows({}));
const of = (href) => card.sheetPage({ title: "T", files: [{ name: "sheet.html", href, primary: true }] }, {});
note("page", [of("B/S/sheet.html"), of("/elsewhere/sheet.html"), of("javascript:alert(1)//.html")]);
"""


def test_the_bands_sheet_page_is_the_tiles_own_address_never_one_it_would_refuse(conn, cfg, tmp_path):
    seen = attribute_of(run(conn, cfg, tmp_path, SHEET_PAGE), "data-page")
    assert seen == ["B/S/sheet.html", None, None], seen  # rows.js safeHref: the tile's anchor opens "#" for both


def test_the_band_goes_with_the_filter_while_the_card_is_open(conn, cfg, tmp_path):
    seen = attribute_of(parts_page(conn, cfg, tmp_path, SHOW_ALL, fragment="#colour=axis"), "data-shown")
    assert seen["before"]["label"] == "Axis in this song", seen
    assert seen["after"] is None, seen


@pytest.mark.parametrize("size", [cards.IN_PLACE, "1280,900"])
def test_the_band_is_the_same_in_the_laptops_pane(conn, cfg, tmp_path, size):
    band = attribute_of(parts_page(conn, cfg, tmp_path, BAND, fragment="#colour=axis", size=size), "data-band")
    assert band["label"] == "Axis in this song" and [p["name"] for p in band["lines"][0][1]] == \
        ["Verse", "Chorus 1", "Chorus 3"], band


AIM_QUERY = """
const card = caracoleCard({}, caracoleRows({}));
const lineWith = (href) => {
  const line = document.createElement("article");
  const title = line.appendChild(document.createElement("div"));
  title.className = "line-title";
  const plays = title.appendChild(document.createElement("span"));
  plays.className = "line-plays";
  const a = plays.appendChild(document.createElement("a"));
  a.className = "play";
  a.dataset.kind = "sheet";
  a.setAttribute("href", href);
  return line;
};
const aimed = (href) => {
  const line = lineWith(href);
  card.aimSheet(line, { address: (h) => h + "#parts=1", said: "Open the sheet at Chorus" });
  return line.querySelector("a").getAttribute("href");
};
note("aimed", [aimed("B/S/sheet.html?v=2"), aimed("B/S/sheet.pdf"), aimed("B/S/sheet.pdf?x=.html")]);
"""


def test_a_sheets_page_with_a_query_is_still_aimed_and_a_pdf_never(conn, cfg, tmp_path):
    seen = attribute_of(run(conn, cfg, tmp_path, AIM_QUERY), "data-aimed")
    assert seen == ["B/S/sheet.html?v=2#parts=1", "B/S/sheet.pdf", "B/S/sheet.pdf?x=.html"], seen


# --- its layout: 390 px and a desktop, the drawer right under its tile ----------------------------------------

LAYOUT = """
const line = openCard("Hotel California");
const panel = cardOf(line);
const tiles = Array.from(panel.querySelectorAll(".tiles > .tile"));
const box = (n) => { const b = n.getBoundingClientRect(); return [Math.round(b.left), Math.round(b.right),
  Math.round(b.top), Math.round(b.bottom)]; };
const css = getComputedStyle;
const at = (kind) => {
  drawerOf("Hotel California", kind);
  const drawer = panel.querySelector(".drawer"), tile = panel.querySelector(".tile-" + kind);
  return { after: drawer.previousElementSibling.className, drawer: box(drawer), tile: box(tile),
    corners: [css(tile).borderBottomLeftRadius, css(tile).borderBottomRightRadius, css(drawer).borderTopLeftRadius,
      css(drawer).borderTopRightRadius],
    stack: [css(tile, "::before").content, css(tile, "::after").content], stacked: tile.classList.contains("stack"),
    score: box(panel.querySelector(".tile-score")) };
};
note("layout", { sheet: at("sheet"), guitar: at("guitar"), tiles: tiles.map(box),
  wide: [document.documentElement.scrollWidth, innerWidth] });
"""


@pytest.mark.parametrize(("size", "touch"), [("320,640", True), ("390,844", True), ("640,900", False),
                                             ("1280,900", False)])
def test_the_card_fits_with_the_drawer_under_its_tile(conn, cfg, tmp_path, size, touch):
    hotel(conn, cfg)
    layout = attribute_of(run(conn, cfg, tmp_path, LAYOUT, size=size, controls=SERVED, touch=touch), "data-layout")
    wide, width = layout["wide"]
    assert wide <= width, layout  # no sideways scroll
    for kind in ("sheet", "guitar"):
        at = layout[kind]
        left, right, _, bottom = at["tile"]
        assert at["after"].startswith("tile tile-" + kind), (kind, at)  # its tile's next sibling
        assert abs(at["drawer"][2] - bottom) <= 1, (kind, at)  # touching it, right under it
        assert abs(at["drawer"][0] - left) <= 1 and abs(at["drawer"][1] - right) <= 1, (kind, at)  # its edges
        assert at["corners"] == ["0px"] * 4, (kind, at)  # one box: the tile's bottom corners and its top square
        assert at["stacked"] is True and at["stack"] == ["none", "none"], (kind, at)  # no stack under it while open
        assert at["score"][2] >= at["drawer"][3], (kind, at)  # the tiles after it under its drawer
    # One tile a row, on a phone, a small tablet's width and from 720 px.
    assert len({t[0] for t in layout["tiles"]}) == 1 and len({t[2] for t in layout["tiles"]}) == len(layout["tiles"])


# The sheet's drawer opened: where its downloads lie, in rows, and its ✕.
CLOSE_ROOM = """
openCard("Hotel California");
drawerOf("Hotel California", "sheet");
const d = cardOf(lineOf("Hotel California")).querySelector(".drawer");
const box = (n) => { const b = n.getBoundingClientRect(); return [b.left, b.right, b.top, b.bottom]; };
note("room", { close: box(d.querySelector(".drawer-close")), list: box(d.querySelector(".vrows")),
  files: Array.from(d.querySelectorAll(".drawer-files > *")).map(box), drawer: box(d),
  first: box(d.querySelector(".vrows > .vrow .vbtns")) });
"""


@pytest.mark.parametrize(("size", "touch"), [("390,844", True), ("1280,900", False)])
def test_a_drawers_downloads_leave_room_for_its_close_and_wrap_under_it(conn, cfg, tmp_path, size, touch):
    # The ✕ at the drawer's top right: no download lies under it, nor the first row's action; the downloads come
    # last, under the list (the card pass of 2026-12-01).
    hotel(conn, cfg)
    room = attribute_of(run(conn, cfg, tmp_path, CLOSE_ROOM, controls=SERVED, size=size, touch=touch), "data-room")
    cl, cr, ct, cb = room["close"]
    assert not [f for f in room["files"] if f[0] < cr and f[1] > cl and f[2] < cb and f[3] > ct], room
    assert all(f[1] <= room["drawer"][1] for f in room["files"]), room  # inside it
    assert all(f[2] >= room["list"][3] - 0.5 for f in room["files"]), room  # last
    f = room["first"]
    assert not (f[0] < cr and f[1] > cl and f[2] < cb and f[3] > ct), room


# --- the card at the pane's width: as it reads in place ------------------------------------------------------

PANE = """
const line = openCard("Hotel California");  // from 1200 px its card goes into lane 1's #card-pane, 400-480 px wide
const card = cardOf(line), pane = document.getElementById("card-pane");
drawerOf("Hotel California", "sheet");
const box = (n) => n.getBoundingClientRect();
const row = card.querySelector('.drawer .vrow[data-source="ug"]');
note("pane", { inPane: pane.contains(card), width: pane.clientWidth, outer: pane.offsetWidth, wide: pane.scrollWidth,
  inline: box(row.querySelector(".vbtns")).top < box(row.querySelector(".ver")).bottom,
  buttons: Array.from(card.querySelectorAll(".vrow .vbtns > *")).map((b) => Math.round(box(b).height)),
  rows: Array.from(card.querySelectorAll(".tile")).map((t) => Math.round(box(t).height)) });
"""


@pytest.mark.parametrize("controls", [SERVED, None], ids=["served", "file"])
@pytest.mark.parametrize("size", ["1200,900", "1280,900", "1440,900"])
def test_the_card_fits_the_laptops_pane_on_a_wide_screen(conn, cfg, tmp_path, size, controls):
    # In the pane a card is as narrow as a phone's: a version's row its mark, its words and its one action side by
    # side (the card pass of 2026-12-01), its tiles a row each, nothing wider than the pane, whatever the window.
    hotel(conn, cfg)
    pane = attribute_of(run(conn, cfg, tmp_path, PANE, controls=controls, size=size), "data-pane")
    assert pane["inPane"] and 400 <= pane["outer"] <= 480 and pane["wide"] <= pane["width"], pane
    assert pane["inline"] is True and all(h <= 48 for h in pane["rows"]), pane
    assert pane["buttons"] and all(h <= 32 for h in pane["buttons"]), pane  # "Use" never wraps


WIDE_ROWS = """
const card = cardOf(openCard("Hotel California"));
drawerOf("Hotel California", "sheet");
const box = (n) => n.getBoundingClientRect();
note("wide", Array.from(card.querySelectorAll(".vrow")).map((r) => box(r.querySelector(".vbtns")).top
  < box(r.querySelector(".ver")).bottom));
"""


def test_a_version_takes_one_row_in_a_card_560_px_wide(conn, cfg, tmp_path):
    # Under its line on a laptop under 1200 px the card is about 780 px wide: a version's number, rating, note and
    # buttons side by side, as they were from 720 px; the card's own width decides it, never the window's.
    hotel(conn, cfg)
    wide = attribute_of(run(conn, cfg, tmp_path, WIDE_ROWS, controls=SERVED, size=cards.IN_PLACE), "data-wide")
    assert wide and all(wide), wide


BOX = """
const line = openCard("Hotel California"), card = cardOf(line), css = getComputedStyle;
note("box", { inPane: document.getElementById("card-pane").contains(card), selected: line.classList.contains("selected"),
  line: css(line).marginTop, card: [css(card).rowGap, css(card).paddingBottom], foot: css(card.querySelector(".foot")).display,
  tokens: [css(card).getPropertyValue("--card-gap").trim(), css(card).getPropertyValue("--card-pad-end").trim()],
  edge: [css(line).borderLeftWidth, css(line).borderTopLeftRadius] });
"""


@pytest.mark.parametrize("size", ["1280,900", cards.IN_PLACE])
def test_the_cards_box_is_its_panels_own_and_a_selected_line_is_no_empty_card(conn, cfg, tmp_path, size):
    hotel(conn, cfg)
    box = attribute_of(run(conn, cfg, tmp_path, BOX, controls=SERVED, size=size), "data-box")
    assert box["card"] == ["14px", "14px"] and box["foot"] == "flex", box  # .line-panel.song-card's, in place or not
    assert box["tokens"] == ["14px", "14px"], box  # card.css's --card-gap and --card-pad-end, which library.css reads
    if size == "1280,900":  # the card in the pane: its line, selected, isn't raised as an empty card
        assert box["inPane"] and box["selected"] and box["line"] == "0px", box
        assert box["edge"] == ["0px", "0px"], box  # no card's edge or corners: a line as its neighbours are
    else:  # in place, the opened line is raised as today
        assert not box["inPane"] and box["line"] == "6px", box
        assert box["edge"] == ["1px", "12px"], box


@pytest.mark.parametrize("size", ["390,844", "1280,900"])
def test_the_card_meets_touch_targets_with_a_drawer_open(conn, cfg, tmp_path, size):
    from helpers.targets import ARTIST_NAMES, noted, noting, small_targets

    hotel(conn, cfg)
    # A site's mark at the foot is 44 px tall and as wide as the mark and its gap: the owner's one row of marks beside
    # the foot's three icons (the card pass of 2026-12-01).
    script = 'openCard("Hotel California");\ndrawerOf("Hotel California", "sheet");\n' + noting(
        "data-short", small_targets(ARTIST_NAMES))
    dom = run(conn, cfg, tmp_path, script, size=size, controls=SERVED, touch=True)
    assert noted(dom, "data-short") == []


# The contrast of each text the card shows against the first solid background under it, in its theme.
READS = """
openCard("Hotel California");
drawerOf("Hotel California", "sheet");
const rgb = (t) => (/^rgba?\\(([\\d.]+),\\s*([\\d.]+),\\s*([\\d.]+)(?:,\\s*([\\d.]+))?\\)$/.exec(t) || []).slice(1).map(Number);
const lum = (c) => { const f = (v) => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4);
  return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
const behind = (n) => { for (let at = n; at; at = at.parentElement) { const c = rgb(getComputedStyle(at).backgroundColor);
  if (c.length && !(c[3] < 1)) return c; } return [255, 255, 255]; };
const ratio = (n) => { const [hi, lo] = [lum(rgb(getComputedStyle(n).color)), lum(behind(n))].sort((a, b) => b - a);
  return Math.round((hi + 0.05) / (lo + 0.05) * 100) / 100; };
const reads = {};
for (const sel of [".tile-name", ".tile-from", ".drawer .dl", ".dflt", ".vrow .ver",
  ".vrow .stars", ".vrow .note", ".inuse", ".drawer-rest", ".card-label", ".facts", ".btn.remove", ".tile-ico",
  ".line-plays .play", ".line-plays .play .n"]) {
  const n = (sel.startsWith(".line-plays") ? lineOf("Hotel California") : cardOf(lineOf("Hotel California"))).querySelector(sel);
  reads[sel] = n ? ratio(n) : null;
}
note("reads", reads);
"""


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_card_reads_in_both_themes(conn, cfg, tmp_path, scheme):
    from caracole.musescore import parse_song_url

    hotel(conn, cfg)
    conn.execute("INSERT INTO musescore_index VALUES (?, ?, ?, '18')",
                 parse_song_url("https://musescore.com/song/hotel_california-1234"))  # Find it elsewhere's label
    reads = attribute_of(run(conn, cfg, tmp_path, READS, controls=SERVED, media={"prefers-color-scheme": scheme}),
                         "data-reads")
    weak = {sel: value for sel, value in reads.items() if value is None or value < 4.5}
    assert weak == {}, (scheme, reads)


def card(browser, item):
    """The selector of the open card of the line ``item`` finds (opened if it is not): the card moves, so it is found
    again by its chevron each time it is read."""
    return cards.open_card(browser, item)


# --- served: a line drawn again ---------------------------------------------------------------------------------


def test_a_line_drawn_again_keeps_its_card_open_and_its_drawer_closed(conn, cfg, live, browser):
    # Fetch again pressed in its foot, a drawer open: once the lookup is over, the song's line is drawn again from
    # what the library has now, its card still open, its drawer closed.
    base, posted = live
    song = hotel(conn, cfg)
    item = f'article.line[data-id="{song.id}"]'
    browser.open(base)
    browser.click(cards.name_of(item))
    browser.click(card(browser, item) + " .tile-sheet > button.tile-more")
    assert browser.wait(f"!document.querySelector('{card(browser, item)} .drawer').hidden")
    browser.js(f"[...document.querySelectorAll('{card(browser, item)} .foot button')].find((b) => b.title === 'Fetch again')"
               ".click()")
    posted.next(0)
    assert browser.wait(f"document.querySelector('{item} .progress')?.dataset.tone === 'ready'", timeout=20)
    assert browser.js(f"document.querySelector('{item} .line-more').getAttribute('aria-expanded')") == "true"
    assert browser.js(f"document.querySelector('{card(browser, item)}').hidden") is False
    assert browser.js(f"document.querySelector('{card(browser, item)} .drawer').hidden") is True
    assert browser.js(f"[...document.querySelectorAll('{card(browser, item)} button.tile-more')].map((c) => "
                      "c.getAttribute('aria-expanded'))") == ["false"] * 6
    assert browser.js(f"document.querySelectorAll('{card(browser, item)} .tile.open').length") == 0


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
        import time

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


def test_the_default_sits_at_the_rows_right_end_in_the_room_the_others_use_takes(conn, cfg, versions_served,
                                                                                browser):
    # The owner's ask of 2026-12-01: "default" leaves the row's middle for its action column, one thing a row.
    base, _, _ = versions_served
    song = hotel(conn, cfg)
    browser.open(base)
    item = drawer_of(browser, song)
    rows = browser.js(f"""[...document.querySelectorAll('{card(browser, item)} {UG}')].map((r) => {{
      const acts = [...r.querySelectorAll('.vbtns > *')], b = r.querySelector('.vbtns').getBoundingClientRect();
      const row = r.getBoundingClientRect(), pad = parseFloat(getComputedStyle(r).paddingRight);
      return {{n: acts.length, right: Math.round(b.right), rowRight: Math.round(row.right - pad),
               middle: r.querySelector('.vmain .dflt') !== null, dflt: r.querySelector('.vbtns .dflt') !== null,
               words: acts.map((a) => a.textContent), title: (r.querySelector('.vbtns .dflt') || {{}}).title || null}}; }})""")
    assert [r["n"] for r in rows] == [1, 1, 1] and not any(r["middle"] for r in rows)
    assert rows[0]["dflt"] and rows[0]["words"] == ["Default, in use"]
    assert rows[0]["title"] == "caracole's pick: the best rated version with the most of the lyrics"  # the old tooltip
    # Each at its row's right end (the first row's leaves the drawer's ✕ its room), as the Use buttons are.
    assert all(abs(r["rowRight"] - r["right"]) <= 1 for r in rows), rows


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


# The default row in each case the review of 2026-12-01 named (I1): ``versions`` and ``lacuerdaVersions`` as the data
# gives them, each UG row's ``pick`` caracole's own (sheet_versions' rank 1, library_page._versions_data).
DEFAULTS = """
const kit = caracoleRows({}), card = caracoleCard({}, kit);
const made = (label) => (word) => { const said = typeof word === "string" ? word : "";
  const b = document.createElement("button"); b.textContent = said || label; b.dataset.made = label + (said ? ":" + said : "");
  return b; };
const acts = { clear: made("clear"), choose: made("choose"), useLaCuerda: made("lacuerda") };
const v = (number, rank, chosen, pick) => ({ number, rank, chosen, pick, rating: 4.5, votes: 9, href: "a/v" + number });
const base = { title: "Song", artist: "Band", instruments: [], files: [{ name: "sheet.txt", href: "a/sheet.txt",
  primary: true }] };
const cases = {
  pinOnPick: { source: "ug", versions: { pinned: true, total: 2, rest: 0, list: [v(3, 1, true, true), v(4, 2, false, false)] },
    lacuerdaVersions: [{ href: "https://acordes.lacuerda.net/x/y.shtml", coverage: 0.9, sheet: false }] },
  pinAlone: { source: "ug", versions: { pinned: true, total: 5, rest: 3, list: [v(4, 2, true, false)] } },
  lacuerdaInUse: { source: "lacuerda", versions: { pinned: false, total: 2, rest: 0, list: [v(3, 1, false, true)] },
    lacuerdaVersions: [{ href: "https://acordes.lacuerda.net/x/y.shtml", coverage: 0.9, sheet: true }] },
  chosenNotFirst: { source: "ug", versions: { pinned: false, total: 2, rest: 0, list: [v(3, 1, false, true), v(4, 2, true, false)] } },
};
const out = {};
for (const [name, c] of Object.entries(cases)) {
  const tiles = card.tiles(Object.assign({ id: name }, base, c), { acts });
  document.body.appendChild(tiles);
  tiles.querySelector(".tile-sheet > button.tile-more").click();
  out[name] = Array.from(tiles.querySelectorAll(".drawer .vrow")).map((r) => [r.dataset.source, r.querySelector(".ver").textContent,
    r.querySelector(".vbtns .dflt") !== null, Array.from(r.querySelectorAll(".vbtns > *")).map((b) => b.dataset.made || b.textContent)]);
  out[name + ":middle"] = tiles.querySelectorAll(".vmain .dflt").length;
}
note("defaults", out);
"""


def test_the_default_row_is_the_one_in_use_or_caracoles_pick_under_a_pin_and_a_pin_always_has_a_way_out(conn, cfg,
                                                                                                        tmp_path):
    dom = run(conn, cfg, tmp_path, DEFAULTS)
    seen = attribute_of(dom, "data-defaults")
    # Each row's right end holds one thing (the owner's ask of 2026-12-01): Use, ✓, "✓ Default" or Default.
    # A pin on caracole's own pick: its "✓ Default" is the way out (/versions/clear); LaCuerda's Use waits for it.
    assert seen["pinOnPick"] == [["ug", "Ver 3", True, ["clear:✓ Default"]], ["ug", "Ver 4", False, ["choose"]],
                                 ["lacuerda", "LaCuerda", False, []]]
    # Only the pinned version kept: no default row listed, the ✓ row unpins.
    assert seen["pinAlone"] == [["ug", "Ver 4", False, ["clear:✓ Unpin"]]]
    # LaCuerda's sheet in use, no pin: the default is that row; no UG row is default, its Use a pin as any version's.
    assert seen["lacuerdaInUse"] == [["ug", "Ver 3", False, ["choose"]], ["lacuerda", "LaCuerda", True, ["Default, in use"]]]
    # No pin, UG's sheet another version than rank 1 now: the default is the one in use.
    assert seen["chosenNotFirst"] == [["ug", "Ver 3", False, ["choose"]], ["ug", "Ver 4", True, ["Default, in use"]]]
    assert all(seen[name + ":middle"] == 0 for name in ("pinOnPick", "pinAlone", "lacuerdaInUse", "chosenNotFirst"))


TILE_MARKS = """
const kit = caracoleRows({}), card = caracoleCard({}, kit);
const s = { id: 1, title: "Song", artist: "Band", instruments: [], source: "ug",
  files: [{ name: "sheet.txt", href: "a/sheet.txt", primary: true }, { name: "sheet (auto).txt", href: "a/auto.txt" }],
  autoSheet: { href: "a/sheet%20(auto).html" }, autoAudio: { kind: "youtube", name: "Song (live)", seconds: 200,
    href: "https://www.youtube.com/watch?v=abcdefghijk", here: false },
  versions: { pinned: false, total: 1, rest: 0, list: [{ number: 1, rank: 1, chosen: true, pick: true, href: "a/sheet.html" }] } };
const tiles = card.tiles(s, { acts: {} });
document.body.appendChild(tiles);
note("marks", Array.from(tiles.querySelectorAll(".tile-sheet [data-source]")).map((m) => m.dataset.source));
"""


def test_the_sheet_tiles_marks_say_youtube_for_an_auto_sheet_made_from_a_video(conn, cfg, tmp_path):
    # As its drawer's row says it (the review of 2026-12-01, M4): YT, never ♪, for YouTube's audio.
    marks = attribute_of(run(conn, cfg, tmp_path, TILE_MARKS), "data-marks")
    assert "youtube" in marks and "auto" not in marks, marks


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


def test_while_a_ug_version_is_chosen_lacuerdas_rows_have_no_use(conn, cfg, versions_served, browser):
    # A UG version chosen (a [pin]) outranks a LaCuerda pick: its Use would do nothing until the pin goes, which the
    # default row's Use does; no note and no Back to our pick.
    from caracole.overrides import add_pin

    base, posts, _ = versions_served
    song = hotel(conn, cfg)
    add_pin(cfg.overrides_file, song.display, ["https://tabs.ultimate-guitar.com/tab/eagles/hotel-california-chords-46191"])
    browser.open(base)
    item = drawer_of(browser, song)
    buttons = f"[...document.querySelectorAll('{card(browser, item)} {LC} button')].map((b) => b.textContent)"
    assert browser.js(buttons) == []
    assert browser.js(f"document.querySelector('{card(browser, item)} .drawer .pin-note')") is None
    every = f"[...document.querySelectorAll('{card(browser, item)} .drawer button')].map((b) => b.textContent)"
    assert "Back to our pick" not in browser.js(every)


# --- a calm card ------------------------------------------------------------------------------------------------

CALM = """
const line = openCard("Hotel California"), card = cardOf(line);  // the card wherever it is (1d.1): the pane at 1280
drawerOf("Hotel California", "sheet");
// card.css's own: base.css's .btn and code are lane 1f's (and the radii it gives them).
const parts = [...line.querySelectorAll(".line-plays, .line-plays *"),
  ...card.querySelectorAll(".tiles, .tiles *, .card-sites *, .progressions *, .find-elsewhere *, .foot, .foot *")]
  .filter((n) => !n.closest(".btn, code"));
const probe = (v) => { const s = document.createElement("span"); s.style.color = v; document.body.appendChild(s);
  return getComputedStyle(s).color; };
const tile = card.querySelector(".tile.open"), drawer = card.querySelector(".drawer");
note("calm", { tile: [getComputedStyle(tile).borderTopStyle, getComputedStyle(tile).borderBottomStyle],
  drawer: getComputedStyle(drawer).borderLeftColor, border: probe("var(--border)"), accent: probe("var(--accent)"),
  weights: [".tile-name", ".drawer .vrow .ver"].map((s) => getComputedStyle(card.querySelector(s)).fontWeight),
  radii: [...new Set(parts.map((n) => getComputedStyle(n).borderTopLeftRadius))].sort() });
"""


@pytest.mark.parametrize("touch", [False, True], ids=["pane", "phone"])
def test_the_card_is_calm(conn, cfg, tmp_path, touch):
    hotel(conn, cfg)
    calm = attribute_of(run(conn, cfg, tmp_path, CALM, controls=SERVED, touch=touch,
                            size="390,844" if touch else "1280,900"), "data-calm")
    assert calm["tile"] == ["none", "none"] and calm["weights"] == ["600", "600"], calm  # no outline, titles at 600
    assert calm["drawer"] == calm["border"] != calm["accent"], calm  # the drawer's edge is --border's
    assert set(calm["radii"]) <= {"0px", "4px", "8px", "12px", "999px"}, calm


# --- the ⋯ menu and Back --------------------------------------------------------------------------------------

# --- the streamlined card (the owner's pick 3.a of 2026-12-01) -----------------------------------------------

FACTS = """
const facts = cardOf(openCard(window.TITLE)).querySelector(".facts");
note("facts", facts && { tag: facts.tagName, chips: Array.from(facts.children).map((c) => ({
  cls: c.className, shown: text(c.querySelector("[aria-hidden=true]") || c),
  said: text(c.querySelector(".visually-hidden") || c), title: c.title })) });
note("days", [caracoleDay("2026-10-22", new Date(2026, 11, 1)), caracoleDay("2025-10-22T10:00:00Z",
  new Date(2026, 11, 1)), caracoleDay("2026-01-02", new Date(2026, 0, 3)), caracoleDay("nonsense", new Date())]);
"""


def test_the_cards_facts_are_chips(conn, cfg, tmp_path):
    hotel(conn, cfg)
    dom = run(conn, cfg, tmp_path, 'window.TITLE = "Hotel California";\n' + FACTS)
    facts = attribute_of(dom, "data-facts")
    assert facts["tag"] == "DIV"
    by = {c["cls"].split()[-1]: c for c in facts["chips"]}
    assert all("chip" in c["cls"].split() for c in facts["chips"]), facts
    # The day added: "19 Oct" this year (the viewer's clock: its year after it), its whole date its name, its hover's
    # and its tap's (rows.js tapTip: test_on_a_touch_screen_a_tap_says_what_a_tooltip_would); a stored time's day in
    # this device's zone, the browser's as this process's (2026-10-19T00:00Z is 18 Oct west of UTC).
    from datetime import UTC, datetime

    at = datetime(2026, 10, 19, tzinfo=UTC).astimezone()
    month = at.strftime("%B")
    day = f"{at.day} {month[:3]}" + ("" if datetime.now().year == 2026 else " 2026")
    assert (by["added"]["shown"], by["added"]["said"]) == (day, f"Added {at.day} {month} 2026"), by["added"]
    assert attribute_of(dom, "data-days") == ["22 Oct", "22 Oct 2025", "2 Jan", "nonsense"]


def test_the_lyrics_chip_says_their_state(conn, cfg, tmp_path):
    song = add_song(conn, "The Beatles", "Yesterday", added_at="")
    update_song(conn, song.id, lyrics_status="pending")
    dom = run(conn, cfg, tmp_path, 'window.TITLE = "Yesterday";\n' + FACTS)
    assert attribute_of(dom, "data-facts")["chips"] == [
        {"cls": "chip lyrics", "shown": "lyrics pending", "said": "lyrics pending", "title": ""}]


def test_a_song_with_no_facts_has_no_chips_row(conn, cfg, tmp_path):
    song = add_song(conn, "The Beatles", "Yesterday", added_at="")
    update_song(conn, song.id, lyrics_status="found")
    dom = run(conn, cfg, tmp_path, 'window.TITLE = "Yesterday";\n' + FACTS)
    assert attribute_of(dom, "data-facts") is None


TILE_LINE = """
const card = cardOf(openCard("Hotel California"));
note("line", text(card.querySelector(".tile-sheet .tile-from")));
"""


def test_a_tiles_line_is_its_rating_and_version(conn, cfg, tmp_path):
    hotel(conn, cfg)
    assert attribute_of(run(conn, cfg, tmp_path, TILE_LINE), "data-line") == "★ 4.9 · Ver 3"


FOOT = """
const card = cardOf(openCard("Hotel California"));
const foot = card.querySelector(".foot");
const box = (n) => { const r = n.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; };
const failed = getComputedStyle(document.documentElement).getPropertyValue("--failed").trim();
const probe = document.body.appendChild(document.createElement("span"));
probe.style.color = failed;
const remove = foot.querySelector("form.remove button");
note("foot", { items: Array.from(foot.children).map((c) => c.className.split(" ")[0]),
  icons: Array.from(foot.querySelectorAll(":scope > .again form > button, :scope > button, :scope > form > button"))
    .map((b) => ({ words: text(b), name: b.getAttribute("aria-label"), title: b.title, box: box(b) })),
  marks: Array.from(foot.querySelectorAll(".foot-sites .site-tip")).map((t) => [t.querySelector("[data-source]")
    .dataset.source, t.querySelector("[data-source]").dataset.state, text(t.querySelector(".info-tip-text"))]),
  more: card.querySelector("details.foot-more, .foot-menu, .card-sites, .info-file") !== null,
  red: getComputedStyle(remove).color === getComputedStyle(probe).color,
  trash: remove.querySelector("svg.glyph-trash") !== null, filled: getComputedStyle(remove).backgroundColor,
  widths: Array.from(foot.querySelectorAll(".foot-sites .tap-tip-btn")).map((b) => b.getBoundingClientRect().width),
  inside: Array.from(foot.querySelectorAll(".foot-sites .tap-tip-btn")).every((b) =>
    b.getBoundingClientRect().right <= card.getBoundingClientRect().right + 0.5),
  sideways: document.documentElement.scrollWidth > innerWidth,
  outside: Array.from(foot.querySelectorAll("*")).filter((n) => { const b = n.getBoundingClientRect(),
    c = card.getBoundingClientRect(); return b.width && (b.left < c.left - 0.5 || b.right > c.right + 0.5); })
    .map((n) => n.tagName + "." + n.className),
  centres: Array.from(foot.children).map((c) => { const r = c.getBoundingClientRect();
    return Math.round((r.top + r.bottom) / 2); }),
  marks22: Array.from(foot.querySelectorAll(".foot-sites .source")).map(box),
  letters: Array.from(foot.querySelectorAll(".foot-sites span.source")).map((s) => getComputedStyle(s).fontSize),
  lefts: Array.from(foot.querySelectorAll(".foot-sites .tap-tip-btn")).map((b) => b.getBoundingClientRect().left),
  tall: Array.from(foot.querySelectorAll(".foot-sites .tap-tip-btn")).map((b) => b.getBoundingClientRect().height),
  markTops: Array.from(foot.querySelectorAll(".foot-sites .tap-tip-btn"))
    .map((b) => Math.round(b.getBoundingClientRect().top)) });
"""


@pytest.mark.parametrize(("size", "touch"), [("320,640", True), ("360,740", True), ("390,844", True),
                                             ("1280,900", False)])
def test_the_foot_is_fetch_again_a_songbook_and_remove_then_every_site(conn, cfg, tmp_path, size, touch):
    # The owner's card pass (option B): no ⋯; Remove a red trash bin beside Add to a songbook; info.json gone; every
    # site's mark at the far end, its state its tooltip's and a tap's words.
    put(cfg, hotel(conn, cfg), "info.json")
    foot = attribute_of(run(conn, cfg, tmp_path, FOOT, controls=SERVED, size=size, touch=touch), "data-foot")
    assert foot["items"] == ["actions", "btn", "remove", "foot-sites"], foot
    names = [(i["words"], i["name"], i["title"]) for i in foot["icons"]]
    # "Add to a songbook" and "Remove Hotel California" (stage 1's Task 1.8 takes their "…" away: asserted without it).
    names = [tuple(words.removesuffix("…") for words in name) for name in names]
    assert names == [("", "Fetch Hotel California by Eagles again", "Fetch again"),
                     ("", "Add Hotel California by Eagles to a songbook", "Add to a songbook"),
                     ("", "Remove Hotel California", "Remove Hotel California")], names
    assert all(w >= 44 and h >= 44 for w, h in (i["box"] for i in foot["icons"])), foot  # at every pointer
    assert foot["more"] is False, foot  # no ⋯, no menu, no info.json
    assert foot["red"] and foot["trash"] and foot["filled"] == "rgba(0, 0, 0, 0)", foot  # red, never filled at rest
    states = {source: state for source, state, _ in foot["marks"]}
    assert set(states.values()) >= {"have"} and len(states) >= 5, foot  # every site, not only those that have it
    assert all(words.startswith(tuple(("UG", "LaCuerda", "LRCLIB", "gtptabs", "harptabs", "gametabs", "MuseScore",
                                       "YouTube", "Megalobiz", "AZLyrics", "iReal"))) for _, _, words in foot["marks"]), foot
    # Each mark 22 px, its letters 10 px, its target 22 wide and 44 tall at a 24 px pitch (WCAG 2.5.8 by spacing): one
    # row with the three icons from a 360 px phone, the marks a row of their own at 320, nothing shrunk.
    lefts = foot["lefts"]
    assert min(foot["widths"]) >= 22 and min(foot["tall"]) >= 44, foot
    assert all(b - a >= 23.5 for a, b in zip(lefts, lefts[1:])), foot
    assert set(map(tuple, foot["marks22"])) == {(22, 22)} and set(foot["letters"]) <= {"10px"}, foot
    assert foot["inside"] and not foot["sideways"], foot
    assert foot["outside"] == [], foot  # every part of the foot, the first icon's target too, inside the card's box
    if size.startswith("320,"):
        assert len(set(foot["markTops"])) == 1, foot  # the marks one row, under the icons where they don't fit
    else:
        assert max(foot["centres"]) - min(foot["centres"]) <= 1, foot  # one row


NARROW_LINE = """
const card = cardOf(openCard("Hotel California"));
const from = card.querySelector(".tile-sheet .tile-from");
from.style.width = "48px";  // a tile narrower than its line: what goes is the rating, never its number
const r = from.getBoundingClientRect(), shown = (n) => { const b = n.getBoundingClientRect();
  return b.top >= r.top - 0.5 && b.bottom <= r.bottom + 0.5 && b.left >= r.left - 0.5 && b.right <= r.right + 0.5; };
note("narrow", { ver: shown(from.querySelector(".tile-ver")), rated: shown(from.querySelector(".tile-rated")),
  text: text(from) });
"""


def test_a_narrow_tiles_line_drops_its_rating_never_its_version(conn, cfg, tmp_path):
    hotel(conn, cfg)
    assert attribute_of(run(conn, cfg, tmp_path, NARROW_LINE), "data-narrow") == {
        "ver": True, "rated": False, "text": "★ 4.9 · Ver 3"}


# --- the card pass (the owner's option B of 2026-12-01: docs/superpowers/specs/2026-12-01-card-pass.md) ---------

HEAD_KEY = """
const card = cardOf(openCard(window.TITLE));
const name = card.querySelector(".card-head .card-name"), key = card.querySelector(".card-head .card-key");
const box = (n) => { const r = n.getBoundingClientRect(); return [r.left, r.right, r.top, r.bottom]; };
note("key", key && { shown: text(key.querySelector("[aria-hidden=true]")), said: key.querySelector("button")
  .getAttribute("aria-expanded") !== null ? text(key.querySelector("button .visually-hidden")) : null,
  name: box(name), key: box(key), accent: getComputedStyle(key.querySelector("button")).color });
note("chips", Array.from(card.querySelectorAll(".facts > *")).map((c) => c.className));
"""


@pytest.mark.parametrize("size", ["1280,900", "390,844"])
def test_the_key_is_at_the_right_of_the_cards_title_line(conn, cfg, tmp_path, size):
    hotel(conn, cfg)
    dom = run(conn, cfg, tmp_path, 'window.TITLE = "Hotel California";\n' + HEAD_KEY, controls=SERVED, size=size)
    key = attribute_of(dom, "data-key")
    assert key["shown"] == "Bm" and key["said"].startswith("Key B minor"), key
    if size == "1280,900":  # the pane's heading: the key at its right end, on the name's line
        assert key["key"][0] > key["name"][1] and key["key"][2] < key["name"][3] and key["name"][2] < key["key"][3], key
    # The facts' chips keep the lyrics and the day; the key is the head's.
    assert not any("key" in c.split() for c in attribute_of(dom, "data-chips")), dom


def test_a_song_with_no_key_has_nothing_at_the_right_of_its_title(conn, cfg, tmp_path):
    song = add_song(conn, "The Beatles", "Yesterday")
    update_song(conn, song.id, lyrics_status="found")
    dom = run(conn, cfg, tmp_path, 'window.TITLE = "Yesterday";\n' + HEAD_KEY, controls=SERVED)
    assert attribute_of(dom, "data-key") is None


def tap_at(page, js_node):
    """A finger's tap at the middle of the node ``js_node`` (an expression), as a touch screen sends it."""
    x, y = page.js(f"(() => {{ const n = {js_node}; n.scrollIntoView({{block: 'center'}});"
                   " const r = n.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()")
    page.send("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": x, "y": y}])
    page.send("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])
    time.sleep(0.3)


@pytest.mark.parametrize("what", ["key", "day", "site"])
def test_on_a_touch_screen_a_tap_says_what_a_tooltip_would(conn, cfg, tmp_path, what):
    # The key's source, the day's whole date and a site's state are words a mouse reads in a tooltip: a finger taps
    # them, a second tap or Escape hides them again.
    hotel(conn, cfg)
    path = write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), NOW, controls=SERVED))
    try:
        b = Browser(tmp_path / "tablet", width=1280, height=900, mobile=True)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    try:
        b.open(path.as_uri())
        cards.install(b)
        b.wait("document.querySelector('#list article.line') !== null")
        b.js("openCardOf([...document.querySelectorAll('#list .line')].find((l) =>"
             " l.querySelector('h3').textContent === 'Hotel California'))")
        where = {"key": ".card-head .card-key", "day": ".facts .added", "site": ".foot-sites .site-tip"}[what]
        tip = f"document.querySelector('#card-pane {where}')"
        words = f"{tip}.querySelector('.info-tip-text')"
        said = b.js(f"{words}.textContent")
        assert said and b.js(f"{words}.getBoundingClientRect().width") <= 1
        assert b.js(f"{tip}.querySelector('button .visually-hidden').textContent") == said
        tap_at(b, f"{tip}.querySelector('button')")
        assert b.js(f"{words}.getBoundingClientRect().width") > 40, said
        tap_at(b, f"{tip}.querySelector('button')")
        assert b.js(f"{words}.getBoundingClientRect().width") <= 1
        tap_at(b, f"{tip}.querySelector('button')")
        b.press("Escape")
        assert b.js(f"{words}.getBoundingClientRect().width") <= 1
        if what == "day":
            from datetime import UTC, datetime

            at = datetime(2026, 10, 19, tzinfo=UTC).astimezone()  # the day added, in this device's zone
            assert said == f"Added {at.day} {at:%B} 2026", said
        if what == "key":
            assert said.startswith("Key B minor"), said
    finally:
        b.close()


# --- the tiles (the card pass's "Tiles", the mockup's Proposed column) -------------------------------------------

TILES_SAID = """
const card = cardOf(openCard("Hotel California"));
note("tiles", Array.from(card.querySelectorAll(".tiles > .tile")).map((t) => ({
  name: text(t.querySelector(".tile-name")), from: t.querySelector(".tile-from") ? text(t.querySelector(".tile-from")) : null,
  go: t.querySelector(".tile-go svg") ? t.querySelector(".tile-go svg").getAttribute("class") : null,
  said: t.querySelector(".tile-open").getAttribute("aria-label"),
  words: Array.from(t.querySelectorAll(".tile-source-name")).map(text) })));
"""


def test_the_tiles_say_little_short_names_no_arrows_marks_alone(conn, cfg, tmp_path):
    hotel(conn, cfg)
    tiles = attribute_of(run(conn, cfg, tmp_path, TILES_SAID), "data-tiles")
    assert [t["name"] for t in tiles] == ["Chords", "Guitar Pro", "Tab", "Harmonica", "Lyrics", "Score"], tiles
    # A second line only for what you'd choose by: the sheet's version, lyrics timed, a score's format.
    assert [t["from"] for t in tiles] == ["★ 4.9 · Ver 3", "2 files", None, None, "timed", "MusicXML"], tiles
    # No → on a tile that opens; a download keeps ⬇ (the score, a MusicXML file alone).
    # On the file page the Guitar Pro file is a download too (served with alphaTab, its page: no ⬇).
    assert [t["go"] for t in tiles] == [None, "glyph glyph-download", None, None, None, "glyph glyph-download"], tiles
    assert tiles[0]["said"] == "Open the chords of Hotel California", tiles
    assert all(t["words"] == [] for t in tiles), tiles  # no site's name beside its mark


def test_the_inbox_mark_is_in():
    from caracole import icons

    inbox = icons.SOURCES[icons.INBOX]
    assert inbox.letters == "IN" and inbox.name == "your inbox"


# --- no button ends in "…" ------------------------------------------------------------------------------------


def test_no_button_of_a_card_ends_in_an_ellipsis(conn, cfg, tmp_path, monkeypatch):
    import caracole.library_page as library_page

    monkeypatch.setattr(library_page, "audio_member", lambda cfg: {"ok": True, "why": None, "limit": 1 << 20,
                                                                   "too_big": "too big"})
    hotel(conn, cfg)
    add_song(conn, "Muse", "Hysteria")  # no human sheet: Sheet from an audio file, and Lyrics under another name
    script = """const labels = [];
    for (const title of ["Hotel California", "Hysteria"]) {
      const card = cardOf(openCard(title));
      for (const b of card.querySelectorAll("button, summary, a.btn, [role=button]")) {
        if (b.classList.contains("line-busy")) continue;
        for (const said of [b.textContent.trim(), b.title || "", b.getAttribute("aria-label") || ""]) {
          if (said.endsWith("…")) labels.push(title + ": " + said);
        }
      }
      const add = card.querySelector('[title^="Add to a songbook"]');
      labels.push("seen: " + (add ? add.title : "none"));
    }
    note("labels", labels);"""
    labels = attribute_of(run(conn, cfg, tmp_path, script, controls=WebControls(csrf="tok", guitar=True,
                                                                                 lyrics_search=True)), "data-labels")
    assert labels == ["seen: Add to a songbook", "seen: Add to a songbook"], labels
