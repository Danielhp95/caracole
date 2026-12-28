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
    assert out["count"] == "3 songs picked"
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
      const names = qa(".pick-into label").map((l) => l.textContent);
      const first = q(".pick-into input:checked").value;
      q('.pick-into input[value="Campfire"]').click();
      const nameShown = q(".pick-name").checkVisibility();
      const label = q(".pickbar-form button[type=submit]").textContent;
      q(".pickbar-form button[type=submit]").click();
      out = {names, first, nameShown, label, command: q(".pick-command code").textContent};
    """)
    assert out == {"names": ["New songbook", "Campfire"], "first": "", "nameShown": False, "label": "Add to Campfire",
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
      const box = q("#list .line:has(.pick)").getBoundingClientRect();  // the whole line is the target
      for (const slide of q(".pickbar").getAnimations()) slide.finish();  // it slides up from the foot
      const bar = q(".pickbar").getBoundingClientRect();
      out = {count: q(".pick-count").textContent, creep: card("Creep").classList.contains("picked"),
             target: [Math.round(box.width), Math.round(box.height)], scroll: document.documentElement.scrollWidth,
             page: window.innerWidth, bar: [Math.round(bar.left), Math.round(bar.right), Math.round(bar.bottom)],
             height: window.innerHeight};
    """, size="360,740")
    assert out["count"] == "2 songs picked" and out["creep"]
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
             apart: !overlaps(box, title),
             scroll, page: window.innerWidth};
    """, size=size)
    assert out["boxes"] == 3  # a box on each line
    assert out["numbers"] == ["1", "2", ""] and out["picked"] == ["Hysteria", "Creep"]  # by artist: Muse, Radiohead
    assert out["again"] == ["1", "2"] and out["third"] == "3" and out["count"] == "3 songs picked"
    assert out["apart"]  # beside the title; the line is the target
    assert out["scroll"] <= out["page"]


# --- the panel of the songs picked ---------------------------------------------------------------------------


@in_chromium
def test_the_panel_says_how_many_are_picked_and_clear_lets_them_go(library, tmp_path):
    conn, cfg = library
    out = run_in_page(page(conn, cfg), cfg, tmp_path, PICK + """
      const said = () => [q(".pick-count").textContent, q(".pickbar .sheet-sub").textContent,
                          q(".pick-clear").checkVisibility(), q(".pickbar-form button[type=submit]").disabled];
      const none = said();
      pick("Creep");
      const one = said();
      pick("Hysteria");
      const two = said();
      q(".pick-clear").click();
      out = {none, one, two, cleared: said(), ticked: qa("#list .picked").length};
    """)
    assert out["none"] == out["cleared"] == ["No songs picked", "Tap songs to add them", False, True]
    assert out["one"] == ["1 song picked", "Tap more to add them", True, False]
    assert out["two"] == ["2 songs picked", "Tap more to add them", True, False]
    assert out["ticked"] == 0


# Where the panel and what is in it are, and the list behind it.
PLACES = """(() => {
  const q = (s) => document.querySelector(s);
  const at = (s) => { const r = q(s).getBoundingClientRect();
    return {left: Math.round(r.left), right: Math.round(r.right), top: Math.round(r.top), bottom: Math.round(r.bottom),
            width: Math.round(r.width), height: Math.round(r.height)}; };
  const colour = (s, name) => getComputedStyle(q(s))[name];
  return {panel: at('.pickbar'), head: at('.pickbar .sheet-top'), into: at('.pick-into'), name: at('.pickbar .card-rows'),
          go: at('.pickbar-form button[type=submit]'), x: at('.pick-done'),
          segments: Array.from(document.querySelectorAll('.pick-into label')).map((l) => l.getBoundingClientRect().height),
          chosen: [colour('.pick-into label:has(:checked)', 'backgroundColor'), colour('.pick-into label:has(:checked)', 'color')],
          other: [colour('.pick-into label:not(:has(:checked))', 'backgroundColor'), colour('.pick-into label:not(:has(:checked))', 'color')],
          glyph: q('.pickbar-form button[type=submit] svg.glyph') !== null, list: at('#list'),
          width: innerWidth, height: innerHeight, wide: document.documentElement.scrollWidth};
})()"""


def panel_open(library, tmp_path, size):
    """The library page served, at ``size``, in Select from the Songbooks tab: the browser it is in."""
    conn, cfg = library
    path = write_library_page(cfg.library_dir, page(conn, cfg, WebControls(csrf="tok")))
    b = browser.Browser(tmp_path / "chrome", width=size[0], height=size[1], mobile=min(size) < 500)
    b.open(path.as_uri())
    b.click("#tab-songbooks")
    b.click("#songbooks .new-book")
    assert b.wait("document.body.classList.contains('selecting') && document.querySelector('.pickbar').checkVisibility()")
    b.js("Promise.all(document.querySelector('.pickbar').getAnimations().map((a) => a.finished)).then(() => true)")
    return b


@in_chromium
@pytest.mark.parametrize("size", [(390, 844), (800, 900), (1280, 900)], ids=["phone", "narrow", "laptop"])
def test_the_panel_is_a_card_over_the_list_which_stays_to_be_picked_from(library, tmp_path, size):
    with panel_open(library, tmp_path, size) as b:
        b.click("#list article.line")  # nothing dims the list, nor is over it: a tap picks
        assert b.wait("document.querySelector('.pick-count').textContent === '1 song picked'")
        at = b.js(PLACES)
        panel, inside = at["panel"], [at[k] for k in ("into", "name", "go")]
        if size[0] < 720:  # a phone's: a sheet at its foot, as wide as it
            assert (panel["left"], panel["right"], panel["bottom"]) == (0, at["width"], at["height"]), at
        else:  # a card at the page's lower right
            assert panel["width"] <= 480 and 16 <= at["width"] - panel["right"] and 16 <= at["height"] - panel["bottom"], at
        if size[0] >= 1200:  # where the pane of a song's card is, else: none of the list under it
            assert panel["left"] >= at["list"]["right"], at
        assert len({(p["left"], p["width"]) for p in inside}) == 1, at
        assert panel["left"] + 10 <= inside[0]["left"] and inside[0]["right"] <= panel["right"] - 10, at
        assert min(at["segments"]) >= 40 and at["name"]["height"] >= 50 and at["go"]["height"] >= 48, at
        assert at["x"]["width"] >= 40 and at["x"]["height"] >= 40 and at["x"]["right"] <= inside[0]["right"] + 2, at
        assert at["chosen"][0] != at["other"][0] and at["chosen"][1] != at["other"][1], at
        assert at["glyph"] and at["wide"] <= at["width"], at
        # The page's end scrolls clear of it.
        b.js("window.scrollTo(0, document.documentElement.scrollHeight)")
        end = b.js("[document.querySelector('.lib-about').getBoundingClientRect().bottom, "
                   "document.querySelector('.pickbar').getBoundingClientRect().top]")
        assert size[0] >= 1200 or end[0] <= end[1], end


@in_chromium
def test_a_phones_panel_folds_to_its_head_by_its_handle(library, tmp_path):
    folded = """(() => { const h = document.querySelector('.pick-fold'); return [h.getAttribute('aria-expanded'),
      document.querySelector('.pick-name').checkVisibility(), document.querySelector('.pick-done').checkVisibility()]; })()"""
    height = "document.querySelector('.pickbar').getBoundingClientRect().height"
    room = "parseFloat(getComputedStyle(document.querySelector('.page')).paddingBottom)"
    with panel_open(library, tmp_path, (390, 844)) as b:
        assert b.js(folded) == ["true", True, True]
        whole, under = b.js(height), b.js(room)
        assert under >= whole
        b.click(".pick-fold")
        assert b.js(folded) == ["false", False, True]
        assert b.js(height) <= 110 < whole
        assert b.wait(f"{room} < {under} - 100")  # and the list has the room it left
        b.click("#list article.line")  # picking goes on
        assert b.wait("document.querySelector('.pick-count').textContent === '1 song picked'")
        assert b.js(folded)[0] == "false"
        b.click(".pick-fold")
        assert b.js(folded) == ["true", True, True] and b.js(height) == whole
        b.click(".pick-name")
        b.press("Escape")  # folds it too
        assert b.js(folded)[0] == "false" and b.js("document.activeElement.className") == "pick-fold"
    with panel_open(library, tmp_path / "wide", (1280, 900)) as b:
        assert not b.js("document.querySelector('.pick-fold').checkVisibility()")
        b.click(".pick-name")
        b.press("Escape")
        assert b.js(folded)[1:] == [True, True]


@in_chromium
def test_the_panel_is_the_library_tabs_alone(library, tmp_path):
    # Another tab opened while picking, by a link or the address too: the panel waits with the list it picks from.
    shown = "document.querySelector('.pickbar').checkVisibility()"
    with panel_open(library, tmp_path, (390, 844)) as b:
        b.click("#list article.line")
        b.js("location.hash = '#tab=sites'")
        assert b.wait(f"window.caracoleTabs.current() === 'sites' && !{shown}")
        b.click("#tab-library")
        assert b.wait(f"window.caracoleTabs.current() === 'library' && {shown}")
        assert b.js("document.querySelector('.pick-count').textContent") == "1 song picked"


@in_chromium
@pytest.mark.parametrize("size", [(390, 844), (1280, 900)], ids=["phone", "laptop"])
def test_many_songbooks_leave_the_panel_within_the_page(library, tmp_path, size):
    with panel_open(library, tmp_path, size) as b:
        before = b.js(PLACES)["panel"]["height"]
        b.js("document.dispatchEvent(new CustomEvent('caracole:songbooks', {detail: {songbooks: {books: "
             "Array.from({length: 24}, (_, i) => ({name: 'Songs for a long evening ' + (i + 1)}))}}}))")
        at = b.js(PLACES)
        assert len(at["segments"]) == 25 and at["wide"] <= at["width"], at
        assert at["panel"]["height"] <= before + (0 if size[0] < 720 else 110), at
        b.js("document.querySelector('.pick-into input[value=\"Songs for a long evening 24\"]').focus()")
        b.press(" ")  # the last of them, by its keys: chosen, and in view
        assert b.js("document.querySelector('.pickbar-form button[type=submit]').textContent") == (
            "Add to Songs for a long evening 24")
        seen = b.js("(() => { const r = (s) => document.querySelector(s).getBoundingClientRect(); const box = r('.pick-into'); "
                    "const one = r('.pick-into label:has(:checked)'); return [box.left <= one.left + 1, one.right <= box.right + 1, "
                    "box.top <= one.top + 1, one.bottom <= box.bottom + 1]; })()")
        assert seen == [True] * 4, seen


def songbooks_now(*names):
    """The page told the songbooks there are, as after a request (library.js)."""
    return ("document.dispatchEvent(new CustomEvent('caracole:songbooks', {detail: {songbooks: {books: "
            + json.dumps([{"name": n} for n in names]) + "}}}))")


@in_chromium
def test_a_phone_on_its_side_has_the_panel_as_a_sheet_that_folds(library, tmp_path):
    # Wide as a tablet and 360 px high: a card in the corner had Filter, Sort and half the list under it, for good.
    room = ("document.querySelector('.pickbar').getBoundingClientRect().top - "
            "document.querySelector('.searchbar').getBoundingClientRect().bottom")
    with panel_open(library, tmp_path, (740, 360)) as b:
        at = b.js(PLACES)
        assert (at["panel"]["left"], at["panel"]["right"], at["panel"]["bottom"]) == (0, 740, 360), at
        assert b.js(room) >= 0 and at["go"]["bottom"] <= 360, (b.js(room), at)
        b.click(".pick-name")
        b.press("Escape")
        assert b.js("document.activeElement.className") == "pick-fold"
        assert b.js(room) >= 120  # songs to pick, between the search box and the panel's head


@in_chromium
@pytest.mark.parametrize("size", [(360, 740), (1280, 800)], ids=["phone", "laptop"])
def test_a_songbooks_long_name_stays_within_its_button(library, tmp_path, size):
    name = "Rindfleischetikettierungsüberwachungsaufgabenübertragungsgesetz"
    with panel_open(library, tmp_path, size) as b:
        b.js(songbooks_now("Campfire", name))
        b.click("#list article.line")
        b.js(f"document.querySelector('.pick-into input[value=\"{name}\"]').click()")
        go = b.js("(() => { const b = document.querySelector('.pickbar-form button[type=submit]'); const p = "
                  "document.querySelector('.pickbar'); return [b.textContent, b.scrollWidth - b.clientWidth, "
                  "p.scrollWidth - p.clientWidth]; })()")
        assert go == ["Add to " + name, 0, 0]


@in_chromium
def test_filter_opened_while_picking_is_over_the_panel(library, tmp_path):
    # In a laptop's window 650 px high the panel had the popover's last rows under it, Clear all with them.
    with panel_open(library, tmp_path, (1280, 650)) as b:
        b.click("#filter")
        assert b.wait("document.querySelector('.clear-all').checkVisibility()")
        over = b.js("""(() => { const at = document.querySelector('.clear-all').getBoundingClientRect();
          const panel = document.querySelector('.pickbar').getBoundingClientRect();
          const popover = document.querySelector('.filter-panel').getBoundingClientRect();
          const top = document.elementFromPoint(Math.max(popover.left, panel.left) + 20, Math.max(popover.top, panel.top) + 10);
          return [popover.bottom > panel.top, Boolean(top.closest('.filter-panel')),
                  document.elementFromPoint(at.right - 4, at.top + at.height / 2).className]; })()""")
        assert over[:2] == [True, True] and "clear-all" in over[2], over


@in_chromium
def test_a_request_that_ends_leaves_the_focus_on_the_songbook_chosen(library, tmp_path):
    with panel_open(library, tmp_path, (1280, 900)) as b:
        b.js("document.querySelector('.pick-into input[value=Campfire]').focus()")
        b.press(" ")
        b.js(songbooks_now("Campfire"))  # a request is over: the songbooks as they are now
        assert b.js("[document.activeElement.value, document.activeElement.checked]") == ["Campfire", True]


# --- the Select mode for the thumb: a line that is one target -------------------------------------------------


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
    assert out["count"] == "1 song picked" and out["creep"]  # back in, the picks are as they were
    assert out["fields"]  # and the panel ready for the name again
