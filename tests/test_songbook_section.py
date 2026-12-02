"""songbook_section.songbooks_data: the Songbooks tab's data, and the files a caracole makes of a songbook.

The computer makes a songbook's PDF, its page for the phone and its ChordPro file; the phone makes the page alone
(``files``, the phone's ``[("songbook.html", "Phone page")]``), never chordpro's PDF or .cho: its tab names those it
makes, in their order, and links only them, whatever else is in the folder.
"""

from __future__ import annotations

import pytest

from caracole.overrides import Overrides
from caracole.songbook import FILE_NAME, FOLDER, make_songbook
from caracole.songbook_section import FILES, songbooks_data


PHONE = (("songbook.html", "Phone page"),)


def _campfire(cfg) -> None:
    cfg.library_dir.mkdir(parents=True, exist_ok=True)
    make_songbook(cfg.library_dir / FILE_NAME, "Camp Fire", ["Oasis - Wonderwall"])
    folder = cfg.library_dir / FOLDER / "Camp Fire"
    folder.mkdir(parents=True)
    for name in ("songbook.pdf", "songbook.html", "songbook.cho"):
        (folder / name).write_bytes(b"made")


def test_a_songbooks_files_are_the_computers_by_default(conn, cfg):
    _campfire(cfg)
    data = songbooks_data(conn, cfg, Overrides())
    assert [label for _, label in FILES] == ["PDF", "PDF, Traditional", "Phone page", "ChordPro"]
    # The files a songbook Select is making shows it will have: never its Traditional PDF, which only a songbook with
    # Chinese gets, so most made songbooks keep the row they were drawn with (nothing moves once made).
    assert data["fileLabels"] == ["PDF", "Phone page", "ChordPro"]
    [book] = data["books"]
    assert [(f["name"], f["label"], f["href"]) for f in book["files"]] == [
        ("songbook.pdf", "PDF", "_songbooks/Camp%20Fire/songbook.pdf"),
        ("songbook.html", "Phone page", "_songbooks/Camp%20Fire/songbook.html"),
        ("songbook.cho", "ChordPro", "_songbooks/Camp%20Fire/songbook.cho")]


def test_the_phone_makes_its_page_alone_and_its_tab_links_nothing_else(conn, cfg):
    _campfire(cfg)
    data = songbooks_data(conn, cfg, Overrides(), files=PHONE)
    assert data["fileLabels"] == ["Phone page"]
    [book] = data["books"]
    assert [(f["name"], f["label"]) for f in book["files"]] == [("songbook.html", "Phone page")]
    assert book["changed"] is not None  # when the page was written: the PDF beside it says nothing
    (cfg.library_dir / FOLDER / "Camp Fire" / "songbook.html").unlink()
    [book] = songbooks_data(conn, cfg, Overrides(), files=PHONE)["books"]
    assert book["files"] == [] and book["changed"] is None


def test_a_songbooks_file_that_cant_be_read_names_the_files_all_the_same(conn, cfg):
    cfg.library_dir.mkdir(parents=True, exist_ok=True)
    (cfg.library_dir / FILE_NAME).write_text("[broken\n", encoding="utf-8")
    data = songbooks_data(conn, cfg, Overrides(), files=PHONE)
    assert data["books"] == [] and data["error"] and data["fileLabels"] == ["Phone page"]



@pytest.fixture
def library(conn, cfg):
    """Three songs (two with sheets) and a songbook of them: test_library_page_songbooks.py's."""
    from caracole.songbook import render_songbooks, songbooks_file

    from conftest import add_song
    from helpers.songbooks import FakeChordPro, keep_sheet, render_sheets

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


def test_each_instrument_lists_its_variants_and_a_song_says_the_one_it_plays(library):
    from caracole.songbook import set_song_setting, songbooks_file
    from caracole.viewer.version import Setting

    conn, cfg = library
    data = songbooks_data(conn, cfg, Overrides())
    rows = {r[0]: r for r in data["instruments"]}
    assert rows["guitar"] == ["guitar", "Guitar", True]  # no variants: as before
    assert rows["whistle"][:3] == ["whistle", "Tin whistle", False] and rows["whistle"][3][0] == ["c", "in C"]
    assert rows["whistle"][4] == "d"  # the default's id, which the menu starts on
    assert [v for v, _ in rows["low-whistle"][3]] == ["c", "d", "eb", "e", "f", "g"]
    path = songbooks_file(cfg.library_dir)
    set_song_setting(path, "Campfire", "Radiohead - Creep", Setting(instrument="whistle", variant="c"))
    set_song_setting(path, "Campfire", "Soda Stereo - De Música Ligera", Setting(instrument="whistle"))
    [book] = songbooks_data(conn, cfg, Overrides())["books"]
    creep, _, soda = book["set"]
    assert creep["at"]["inst"] == "whistle" and creep["at"]["variant"] == "c"
    assert soda["at"]["variant"] == ""  # none named: the player's own, the menu's Default
    plain = songbooks_data(conn, cfg, Overrides())["books"][0]["set"][1]
    assert plain["at"] is None or "variant" not in plain["at"]



def test_the_handpans_row_offers_no_variant(library):
    conn, cfg = library
    assert {r[0]: r for r in songbooks_data(conn, cfg, Overrides())["instruments"]}["handpan"] == [
        "handpan", "Handpan", False]
