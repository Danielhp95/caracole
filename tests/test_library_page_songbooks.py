"""index.html's songbooks: the Songbooks tab's data, and the Select mode that makes one."""

from __future__ import annotations

import base64
import hashlib
import html as html_module
import json
import re
import shlex
from datetime import UTC, datetime
from pathlib import Path

import pytest

from caracole.library_page import WebControls, build_library_page, write_library_page
from caracole.overrides import Overrides
from caracole.songbook import make_songbook, render_songbooks, songbooks_file
from conftest import add_song
from helpers import browser
from helpers.browser import in_chromium
from helpers.songbooks import FakeChordPro, keep_sheet, render_sheets

NOW = datetime(2026, 10, 18, 3, 41, tzinfo=UTC)


def page(conn, cfg, controls=None) -> str:
    return build_library_page(conn, cfg, Overrides(), NOW, controls=controls)


def data_of(html: str) -> dict:
    return json.loads(re.search(r'<script type="application/json" id="songs">(.*?)</script>', html, re.S).group(1))


@pytest.fixture
def library(conn, cfg):
    """Three songs (two with sheets) and a songbook of them, rendered: Creep, Hysteria, De Música Ligera."""
    soda = add_song(conn, "Soda Stereo", "De Música Ligera")
    keep_sheet(conn, cfg, soda, tab_id=1)
    creep = add_song(conn, "Radiohead", "Creep")
    keep_sheet(conn, cfg, creep, tab_id=2)
    add_song(conn, "Muse", "Hysteria")
    render_sheets(conn, cfg)
    make_songbook(songbooks_file(cfg.library_dir), "Campfire",
                  ["Radiohead - Creep", "Muse - Hysteria", "Soda Stereo - De Música Ligera"])
    render_songbooks(conn, cfg, Overrides(), runner=FakeChordPro())
    return conn, cfg


# --- the Songbooks tab's data ---------------------------------------------------------------------


def books_of(html: str) -> list[dict]:
    return data_of(html)["songbooks"]["books"]


def test_each_songbook_is_data_with_its_songs_and_its_files(library):
    conn, cfg = library
    [book] = books_of(page(conn, cfg))
    assert (book["name"], book["songs"], book["missing"]) == ("Campfire", 3, 1)
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", book["changed"])  # the day caracole last made its files
    assert [(f["label"], f["href"]) for f in book["files"]] == [
        ("PDF", "_songbooks/Campfire/songbook.pdf"), ("Phone page", "_songbooks/Campfire/songbook.html"),
        ("ChordPro", "_songbooks/Campfire/songbook.cho")]
    songs = book["set"]
    assert [(s["n"], s["title"], s["artist"], s["entry"]) for s in songs] == [
        (1, "Creep", "Radiohead", "Radiohead - Creep"), (2, "Hysteria", "Muse", "Muse - Hysteria"),
        (3, "De Música Ligera", "Soda Stereo", "Soda Stereo - De Música Ligera")]
    creep, hysteria, _ = songs
    assert creep["plays"] == "A Minor" and creep["own"] and creep["home"] is None and creep["missing"] is None  # no capo: none said
    assert creep["at"] == {"tonic": 9, "mode": "aeolian", "capo": 0, "sounds": 9, "inst": "guitar"}  # the theory's
    assert creep["href"] == "Radiohead/Creep/sheet.html" and creep["get"] is False
    assert creep["key"] == "radiohead/creep"  # its identity key: a search's result is known in it by it
    assert (hysteria["missing"], hysteria["plays"], hysteria["at"], hysteria["href"]) == ("no sheet yet", None, None,
                                                                                         None)
    assert hysteria["get"] is True and isinstance(hysteria["id"], int)  # a lookup could get its sheet now


def test_a_songs_setting_says_where_the_songbook_plays_it(library):
    from caracole.songbook import Setting, set_song_setting

    conn, cfg = library
    set_song_setting(songbooks_file(cfg.library_dir), "Campfire", "Radiohead - Creep", Setting("G", "dorian", 0))
    creep = books_of(page(conn, cfg))[0]["set"][0]
    assert creep["plays"] == "G Dorian" and not creep["own"]  # never "G Dorian, capo 0"
    assert creep["at"] == {"tonic": 7, "mode": "dorian", "capo": 0, "sounds": 7, "inst": "guitar"}
    set_song_setting(songbooks_file(cfg.library_dir), "Campfire", "Radiohead - Creep", Setting("G", "dorian", 2))
    creep = books_of(page(conn, cfg))[0]["set"][0]
    assert creep["plays"] == "G Dorian, capo 2"
    assert creep["at"] == {"tonic": 7, "mode": "dorian", "capo": 2, "sounds": 9, "inst": "guitar"}  # sounds A
    # and where it would play without the setting: the song's own version
    assert creep["home"] == {"plays": "A Minor", "at": {"tonic": 9, "mode": "aeolian", "capo": 0, "sounds": 9,
                                                        "inst": "guitar"}}
    # on an instrument with no capo: the key it sounds in, no capo
    set_song_setting(songbooks_file(cfg.library_dir), "Campfire", "Radiohead - Creep",
                     Setting(mode="dorian", capo=2, instrument="piano"))
    creep = books_of(page(conn, cfg))[0]["set"][0]
    assert creep["plays"] == "A Dorian, piano"
    assert creep["at"] == {"tonic": 9, "mode": "dorian", "capo": 0, "sounds": 9, "inst": "piano"}


def test_the_data_offers_the_keys_modes_and_capos_a_setting_takes(library):
    conn, cfg = library
    shown = data_of(page(conn, cfg))["songbooks"]
    assert shown["keys"] == ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
    assert shown["modes"][:2] == [["ionian", "Major"], ["dorian", "Dorian"]] and len(shown["modes"]) == 7
    assert shown["capoMax"] == 11 and shown["error"] is None
    assert shown["instruments"][:2] == [["guitar", "Guitar", True], ["ukulele", "Ukulele", True]]
    assert ["piano", "Piano", False] in shown["instruments"] and ["harmonica", "Harmonica", False] in shown["instruments"]


def test_a_song_gone_from_the_library_is_missing_with_no_id(conn, cfg):
    add_song(conn, "Radiohead", "Creep")
    make_songbook(songbooks_file(cfg.library_dir), "Gig", ["Radiohead - Creep", "Pixies - Debaser"])
    debaser = books_of(page(conn, cfg))[0]["set"][1]
    assert (debaser["title"], debaser["artist"], debaser["id"], debaser["missing"], debaser["get"]) == (
        "Debaser", "Pixies", None, "not in the library", False)
    assert debaser["key"] == "pixies/debaser"  # its entry's


def test_the_page_has_no_songbooks_without_songbooks(conn, cfg):
    add_song(conn, "Radiohead", "Creep")
    html = page(conn, cfg)
    assert books_of(html) == [] and 'id="songbooks"' in html  # the tab is there, for the first one


def test_a_songbook_not_made_yet_has_no_files(conn, cfg):
    add_song(conn, "Radiohead", "Creep")
    make_songbook(songbooks_file(cfg.library_dir), "Campfire", ["Radiohead - Creep"])
    [book] = books_of(page(conn, cfg))
    assert book["files"] == [] and book["changed"] is None


def test_a_broken_songbooks_file_is_said_and_the_page_is_made_all_the_same(conn, cfg):
    add_song(conn, "Radiohead", "Creep")
    songbooks_file(cfg.library_dir).parent.mkdir(parents=True, exist_ok=True)
    songbooks_file(cfg.library_dir).write_text("[Campfire\n", encoding="utf-8")
    html = page(conn, cfg)
    said = data_of(html)["songbooks"]
    assert said["books"] == [] and "songbooks.toml can't be read" in said["error"] and "line 1" in said["error"]
    assert len(data_of(html)["songs"]) == 1


def test_names_are_data_and_links_are_percent_encoded(conn, cfg):
    add_song(conn, "Radiohead", "Creep")
    make_songbook(songbooks_file(cfg.library_dir), "<b>Camp</b> & fire?", ["Radiohead - Creep"])
    render_songbooks(conn, cfg, Overrides(), runner=FakeChordPro())
    html = page(conn, cfg)
    assert "<b>Camp</b>" not in html.split('<script type="application/json"')[1]  # each < escaped in the JSON
    [book] = books_of(html)
    assert book["name"] == "<b>Camp</b> & fire?"
    hrefs = {f["label"]: f["href"] for f in book["files"]}  # (no sheet in it yet: its phone page alone)
    assert hrefs["Phone page"] == "_songbooks/bCamp-b%20%26%20fire/songbook.html"  # its folder: safe_name


def test_the_page_writes_no_songbook_of_its_own(library):
    # The tab is the script's, drawn from the data: no songbook's markup, and no form, in the page caracole wrote.
    conn, cfg = library
    for controls in (None, WebControls(csrf="tok")):
        html = page(conn, cfg, controls).split("<script")[0]
        assert "sb-card" not in html and 'action="/songbook' not in html


def test_each_line_carries_its_songs_id(library):
    from caracole.library_page import _SCRIPT

    assert "line.dataset.id = String(s.id);" in _SCRIPT  # the Select mode finds the lines by it


# --- a song's Guitar Pro mark ---------------------------------------------------------------------------


def by_title(html: str) -> dict[str, dict]:
    return {s["title"]: s for s in books_of(html)[0]["set"]}


def test_a_song_with_a_guitar_pro_file_carries_its_mark_and_one_without_none(library):
    from caracole.songs import find_song
    from helpers.guitar import keep_guitar

    conn, cfg = library
    creep = find_song(conn, "radiohead/creep")
    keep_guitar(conn, cfg, creep, b"FICHIER GUITAR PRO 5", name="guitar-1.gp5")
    songs = by_title(page(conn, cfg))
    # A file caracole keeps: the file, the name it downloads under, and caracole serve's Guitar Pro page of it.
    assert songs["Creep"]["guitar"] == {
        "kind": "file", "href": "Radiohead/Creep/guitar-1.gp5", "download": "Radiohead - Creep.gp5",
        "page": "guitar?file=Radiohead%2FCreep%2Fguitar-1.gp5"}
    assert songs["De Música Ligera"]["guitar"] is None
    assert songs["Hysteria"]["guitar"] is None


def test_a_file_the_browser_shows_wins_over_a_power_tab_file(library):
    from caracole.songs import find_song
    from helpers.guitar import keep_guitar

    conn, cfg = library
    creep, soda = find_song(conn, "radiohead/creep"), find_song(conn, "soda-stereo/de-musica-ligera")
    keep_guitar(conn, cfg, creep, b"ptab", name="guitar-1.ptb", tab="1")
    keep_guitar(conn, cfg, creep, b"FICHIER GUITAR PRO 5", name="guitar-2.gp5", tab="2")
    keep_guitar(conn, cfg, soda, b"ptab", name="guitar-1.ptb")  # a Power Tab file alone: a download, no page
    songs = by_title(page(conn, cfg))
    assert songs["Creep"]["guitar"] == {
        "kind": "file", "href": "Radiohead/Creep/guitar-2.gp5", "download": "Radiohead - Creep (2).gp5",
        "page": "guitar?file=Radiohead%2FCreep%2Fguitar-2.gp5"}
    assert songs["De Música Ligera"]["guitar"] == {
        "kind": "file", "href": "Soda%20Stereo/De%20M%C3%BAsica%20Ligera/guitar-1.ptb",
        "download": "Soda Stereo - De Música Ligera.ptb", "page": None}


def test_a_file_gone_from_the_folder_is_no_mark(library):
    from caracole.library import song_dir
    from caracole.songs import find_song
    from helpers.guitar import keep_guitar

    conn, cfg = library
    creep = find_song(conn, "radiohead/creep")
    keep_guitar(conn, cfg, creep, b"FICHIER GUITAR PRO 5", name="guitar-1.gp5")
    (song_dir(cfg.library_dir, creep) / "guitar-1.gp5").unlink()  # deleted on a device: Syncthing took it away
    songs = by_title(page(conn, cfg))
    assert songs["Creep"]["guitar"] is None


def test_a_song_not_in_the_library_has_no_guitar_pro_mark(conn, cfg):
    add_song(conn, "Radiohead", "Creep")
    make_songbook(songbooks_file(cfg.library_dir), "Gig", ["Radiohead - Creep", "Pixies - Debaser"])
    assert [s["guitar"] for s in books_of(page(conn, cfg))[0]["set"]] == [None, None]


def test_a_guitar_pro_file_changes_nothing_of_the_songbooks_files(library):
    # The mark is the tab's alone: the songbook's PDF, ChordPro file and phone page are made from its sheets.
    from caracole.songs import find_song
    from helpers.guitar import keep_guitar

    conn, cfg = library
    folder = cfg.library_dir / "_songbooks" / "Campfire"
    before = {p.name: p.read_bytes() for p in folder.iterdir()}
    keep_guitar(conn, cfg, find_song(conn, "radiohead/creep"), b"FICHIER GUITAR PRO 5", name="guitar-1.gp5")
    stats = render_songbooks(conn, cfg, Overrides(), runner=FakeChordPro())
    assert (stats.rendered, stats.skipped) == (0, 1)
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == before


# --- the Select mode, in a real browser ---------------------------------------------------------------


def sha(text: str) -> str:
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode() + "'"


def run_in_page(html: str, cfg, tmp_path: Path, body: str, *, size: str = "1280,900", fragment: str = ""):
    """What ``body`` (JavaScript, run once the page's scripts ran) sets as ``out``, in Chromium."""
    script = ("window.addEventListener(\"load\", () => { setTimeout(async () => {\n"
              "const q = (s) => document.querySelector(s);\nconst qa = (s) => Array.from(document.querySelectorAll(s));\n"
              "let out;\ntry {\n" + body + "\n} catch (err) { out = {error: String(err && err.stack || err)}; }\n"
              "document.body.dataset.result = JSON.stringify(out === undefined ? null : out);\n"
              "}, 30); });")
    csp = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', html).group(1)
    html = html.replace(csp, csp.replace("script-src ", f"script-src {sha(script)} "))
    html = html.replace("</body>", f"<script>{script}</script>\n</body>")
    path = write_library_page(cfg.library_dir, html)
    width, height = (int(n) for n in size.split(","))
    # A phone's width, narrower than any window, laid out as a phone's screen (test_library_page.py).
    dom = browser.dump_dom(path.as_uri() + fragment, (width, height), hide_scrollbars=True, mobile=width < 500)
    found = re.search(r'data-result="([^"]*)"', dom)
    assert found, dom[-3000:]
    out = json.loads(html_module.unescape(found.group(1)))
    assert not (isinstance(out, dict) and "error" in out), out["error"]
    return out


# Select, as the Songbooks tab's + New songbook turns it on: on the library, its bar ready for the name (unfolded on a
# phone).
PICK = """
  const card = (title) => qa("#list article").find((a) => a.querySelector("h3").textContent === title);
  const pick = (title) => { const box = card(title).querySelector(".pick input"); box.click(); };
  q(".new-book").click();
"""


@in_chromium
def test_select_mode_shows_the_command_to_make_the_songbook_on_the_page_on_disk(library, tmp_path):
    conn, cfg = library
    out = run_in_page(page(conn, cfg), cfg, tmp_path, PICK + """
      const before = [q(".pickbar").hidden, qa("#list .pick").filter((p) => p.offsetParent).length];
      pick("Hysteria"); pick("De Música Ligera"); pick("Creep"); pick("De Música Ligera"); pick("De Música Ligera");
      const numbers = ["Hysteria", "Creep", "De Música Ligera"].map((t) => card(t).querySelector(".pick-n").textContent);
      const count = q(".pick-count").textContent;
      q(".pick-name").value = "  Beach  nights ";
      q(".pickbar-form button[type=submit]").click();
      out = {before, numbers, count, command: q(".pick-command code").textContent, shown: !q(".pick-command").hidden};
    """)
    assert out["before"] == [False, 3]  # the bar, and a box on each line
    assert out["numbers"] == ["1", "2", "3"]  # in the order picked: the songbook's
    assert out["count"] == "3 selected"
    assert out["shown"]
    assert out["command"] == ("caracole songbook make 'Beach nights' 'Muse - Hysteria' 'Radiohead - Creep' "
                              "'Soda Stereo - De Música Ligera'")


@in_chromium
def test_the_command_to_copy_quotes_each_word_so_no_shell_expands_it(conn, cfg, tmp_path):
    title = 'Wow!Wow $HOME `id` "x"'  # bash and zsh expand ! even inside double quotes
    add_song(conn, "Rock'n Band", title)
    out = run_in_page(page(conn, cfg), cfg, tmp_path, """
      q(".new-book").click();
      qa("#list article")[0].querySelector(".pick input").click();
      q(".pick-name").value = "It's $5!";
      q(".pickbar-form button[type=submit]").click();
      out = q(".pick-command code").textContent;
    """)
    assert out == "caracole songbook make 'It'\\''s $5!' 'Rock'\\''n Band - Wow!Wow $HOME `id` \"x\"'"
    assert shlex.split(out) == ["caracole", "songbook", "make", "It's $5!", f"Rock'n Band - {title}"]


@in_chromium
@pytest.mark.parametrize("name,artist", [("Camp", "-M-"), ("-30- live", "Radiohead")])
def test_the_command_to_copy_runs_for_a_name_that_starts_with_a_dash(conn, cfg, tmp_path, name, artist):
    # -M- is a French artist: run as shown, a name that starts with "-" must not be taken for an option ("No such
    # option: -M"), as caracole serve's own command lines have it.
    from helpers.cli_lines import parsed

    add_song(conn, artist, "Je dis aime")
    out = run_in_page(page(conn, cfg), cfg, tmp_path, f"""
      q(".new-book").click();
      qa("#list article")[0].querySelector(".pick input").click();
      q(".pick-name").value = {json.dumps(name)};
      q(".pickbar-form button[type=submit]").click();
      out = q(".pick-command code").textContent;
    """)
    assert parsed(out) == (("songbook", "make"), {"name": name, "songs": (f"{artist} - Je dis aime",)}), out


@in_chromium
def test_select_mode_can_add_to_a_songbook_there_is(library, tmp_path):
    conn, cfg = library
    out = run_in_page(page(conn, cfg), cfg, tmp_path, PICK + """
      pick("Creep");
      const into = q(".pick-into");
      into.value = "Campfire";
      into.dispatchEvent(new Event("change"));
      const nameShown = !q(".pick-name").closest("label").hidden;
      const label = q(".pickbar-form button[type=submit]").textContent;
      q(".pickbar-form button[type=submit]").click();
      out = {nameShown, label, command: q(".pick-command code").textContent};
    """)
    assert out == {"nameShown": False, "label": "Add to Campfire",
                   "command": "caracole songbook add 'Campfire' 'Radiohead - Creep'"}


@in_chromium
def test_select_mode_posts_the_songbook_on_the_served_page(library, tmp_path):
    conn, cfg = library
    html = page(conn, cfg, WebControls(csrf="tok"))
    out = run_in_page(html, cfg, tmp_path, PICK + """
      pick("De Música Ligera"); pick("Creep");
      const form = q(".pickbar-form");
      let sent = null;
      form.addEventListener("submit", (e) => {
        sent = {action: form.getAttribute("action"), method: form.method,
                fields: Array.from(new FormData(form).entries())};
        e.preventDefault();
      });
      q(".pick-name").value = "Campfire 2";
      q(".pickbar-form button[type=submit]").click();
      out = sent;
    """)
    ids = {s["display"]: s["id"] for s in data_of(html)["songs"]}
    assert out["action"] == "/songbook/make" and out["method"] == "post"
    assert dict(out["fields"]) == {"csrf": "tok", "name": "Campfire 2",
                                   "songs": f"{ids['Soda Stereo - De Música Ligera']},{ids['Radiohead - Creep']}"}


@in_chromium
def test_select_mode_needs_a_name_and_a_song(library, tmp_path):
    conn, cfg = library
    out = run_in_page(page(conn, cfg), cfg, tmp_path, PICK + """
      const disabled = q(".pickbar-form button[type=submit]").disabled;
      pick("Creep");
      q(".pick-name").value = "   ";
      q(".pickbar-form button[type=submit]").click();
      out = {disabled, shown: !q(".pick-command").hidden, said: q(".pick-error").textContent};
    """)
    assert out["disabled"] and not out["shown"] and "Name" in out["said"]


@in_chromium
def test_picks_survive_a_search_and_select_mode_works_on_a_phone(library, tmp_path):
    conn, cfg = library
    out = run_in_page(page(conn, cfg), cfg, tmp_path, PICK + """
      pick("Creep");
      const input = q("#q");
      input.value = "musica";
      input.dispatchEvent(new Event("input"));
      q("[data-show=all]").click();  // the list, drawn at once (typing draws it at the next frame)
      pick("De Música Ligera");
      q("#clear").click();  // the box empties, and the list is drawn at once
      const box = q("#list .pick").getBoundingClientRect();
      const bar = q(".pickbar").getBoundingClientRect();
      out = {count: q(".pick-count").textContent, creep: card("Creep").classList.contains("picked"),
             target: [Math.round(box.width), Math.round(box.height)], scroll: document.documentElement.scrollWidth,
             page: window.innerWidth, bar: [Math.round(bar.left), Math.round(bar.right), Math.round(bar.bottom)],
             height: window.innerHeight};
    """, size="360,740")
    assert out["count"] == "2 selected" and out["creep"]
    assert out["target"][0] >= 44 and out["target"][1] >= 44  # a thumb's target
    assert out["scroll"] <= out["page"]  # nothing wider than the phone
    assert out["bar"][0] == 0 and out["bar"][1] == out["page"] and out["bar"][2] == out["height"]


LINES_PICK = """
  const line = (title) => qa("#list .line").find((a) => a.querySelector("h3").textContent === title);
  const pickLine = (title) => { line(title).querySelector(".pick input").click(); };
  q(".new-book").click();
"""


@in_chromium
@pytest.mark.parametrize("size", ["390,844", "1280,900"])
def test_select_mode_puts_a_box_on_each_line_and_keeps_the_picks_when_the_list_is_drawn_again(library, tmp_path,
                                                                                               size):
    conn, cfg = library
    html = page(conn, cfg, WebControls(csrf="tok"))
    out = run_in_page(html, cfg, tmp_path, LINES_PICK + """
      const boxes = qa("#list .line .pick").filter((p) => p.offsetParent).length;
      pickLine("Hysteria"); pickLine("Creep");
      const numbers = ["Hysteria", "Creep", "De Música Ligera"].map((t) => line(t).querySelector(".pick-n").textContent);
      const picked = qa("#list .line.picked").map((r) => r.querySelector("h3").textContent);
      const box = line("Creep").querySelector(".pick").getBoundingClientRect();
      const title = line("Creep").querySelector(".line-title").getBoundingClientRect();
      const overlaps = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
      const scroll = document.documentElement.scrollWidth;
      const sort = q("#sort");
      sort.value = "title";  // the list drawn again, in another order: the same picks, in the same order
      sort.dispatchEvent(new Event("change"));
      await Promise.resolve();  // the boxes come with the list's observer, once the lines are in
      const again = ["Hysteria", "Creep"].map((t) => line(t).querySelector(".pick-n").textContent);
      pickLine("De Música Ligera");
      const third = line("De Música Ligera").querySelector(".pick-n").textContent;
      out = {boxes, numbers, picked, again, third, count: q(".pick-count").textContent,
             box: [Math.round(box.width), Math.round(box.height)], apart: !overlaps(box, title),
             scroll, page: window.innerWidth};
    """, size=size)
    assert out["boxes"] == 3  # a box on each line
    assert out["numbers"] == ["1", "2", ""] and out["picked"] == ["Hysteria", "Creep"]  # by artist: Muse, Radiohead
    assert out["again"] == ["1", "2"] and out["third"] == "3" and out["count"] == "3 selected"
    assert out["box"] == [44, 44] and out["apart"]  # a thumb's target, beside the title
    assert out["scroll"] <= out["page"]


# --- the Select mode for the thumb: a line that is one target, and a one-line bar ----------------------------


@in_chromium
def test_the_cross_leaves_select_mode_and_keeps_the_picks(library, tmp_path):
    conn, cfg = library
    out = run_in_page(page(conn, cfg), cfg, tmp_path, PICK + """
      pick("Creep");
      q(".pick-done").focus();
      q(".pick-done").click();
      // Out of the mode a picked song looks like any other (where the picks show again).
      const look = (n) => { const c = getComputedStyle(n); return [c.borderLeftColor, c.boxShadow, c.backgroundColor]; };
      const same = () => JSON.stringify(look(card("Creep"))) === JSON.stringify(look(card("Hysteria")));
      const left = {bar: q(".pickbar").hidden, selecting: document.body.classList.contains("selecting"),
                    focus: document.activeElement.id,  // + New songbook is out of sight: the Library tab
                    open: card("Creep").querySelector(".line-plays a").checkVisibility(), same: same()};
      q(".new-book").click();
      out = {left, count: q(".pick-count").textContent, creep: card("Creep").classList.contains("picked"),
             fields: q(".pick-name").checkVisibility()};
    """, size="390,844")
    assert out["left"] == {"bar": True, "selecting": False, "focus": "tab-library", "open": True, "same": True}
    assert out["count"] == "1 selected" and out["creep"]  # back in, the picks are as they were
    assert out["fields"]  # and the bar ready for the name again
