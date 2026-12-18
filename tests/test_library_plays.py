"""A song of yours' line on the library page (card.js ``plays``, rows.js, library.js, rows.css), in a real browser: served,
its Guitar Pro button opens the Guitar Pro page, a harmonica tab's its own, and a text tab and a game music tab open
in the player.

The tests add a script after the page's own (test_library_card's ``KIT`` and ``run``), which notes what the lines
show into an attribute of the body, read back from the DOM once the page ran.
"""

from __future__ import annotations

from helpers.browser import CHROMIUM_MARKS
from helpers.library_songs import hotel_california
from test_library_card import HOTEL, SERVED, run
from test_library_page import attribute_of, put

from caracole.library import keep_file
from caracole.library_page import WebControls
from caracole.songs import update_song
from caracole.versions import upsert_version

from conftest import add_song

pytestmark = CHROMIUM_MARKS  # every test here opens the page in Chromium

# A line's buttons, each as it is drawn and named.
PLAYS = r"""
const playsOf = (title) => Array.from(lineOf(title).querySelectorAll(":scope > .line-title > .line-plays > *"))
  .map((a) => ({ tag: a.tagName.toLowerCase(), kind: a.dataset.kind, inst: a.dataset.inst, cls: a.className,
    href: a.getAttribute("href"), download: a.getAttribute("download"), said: a.getAttribute("aria-label"),
    title: a.title, glyph: a.querySelector("svg.glyph").getAttribute("class"),
    n: a.querySelector(".n") ? a.querySelector(".n").textContent : null,
    hidden: Array.from(a.querySelectorAll(".n, .marks")).every((x) => x.getAttribute("aria-hidden") === "true"),
    marks: Array.from(a.querySelectorAll(".marks > [data-source]")).map((m) => m.dataset.source) }));
"""


def plays(conn, cfg, tmp_path, title, **how):
    return attribute_of(run(conn, cfg, tmp_path, PLAYS + f'note("plays", playsOf({title!r}));', **how), "data-plays")


def harmonica_song(conn, cfg):
    """Eagles - Take It Easy: a chord sheet from Ultimate Guitar and a harmonica tab of harptabs.com, with its page."""
    song = add_song(conn, "Eagles", "Take It Easy")
    harp = upsert_version(conn, provider="harptabs", tab_id="77", song_id=song.id, slot="guitar", kind="harmonica",
                          rating=0, votes=0, version=1, label=None, url="https://www.harptabs.com/song.php?ID=77",
                          raw={}, now="2026-10-19T00:00:00Z")
    keep_file(conn, cfg.library_dir, song=song, version_id=harp, name="harmonica-1.txt", data=b"4 -4 5\n", rank=1)
    ug = upsert_version(conn, provider="ug", tab_id="5", song_id=song.id, slot="sheet", kind="chords", rating=4.5,
                        votes=10, version=1, label=None, url="https://tabs.ultimate-guitar.com/tab/x-chords-5",
                        raw={"tonality_name": "G"}, now="2026-10-19T00:00:00Z")
    keep_file(conn, cfg.library_dir, song=song, version_id=ug, name="sheet.json",
              data=b'{"content": "[ch]G[/ch]\\nx"}', rank=1)
    keep_file(conn, cfg.library_dir, song=song, version_id=ug, name="sheet.txt", data=b"[ch]G[/ch]\nx", rank=1)
    put(cfg, song, "sheet.html", "harmonica-1.html")
    update_song(conn, song.id, status="found")
    return song


# --- a button for each thing to play from ------------------------------------------------------------------------


def test_served_the_guitar_pro_button_opens_its_page_and_a_harmonica_tab_its_own(conn, cfg, tmp_path):
    hotel_california(conn, cfg)
    harmonica_song(conn, cfg)
    guitar = plays(conn, cfg, tmp_path, "Hotel California", controls=SERVED)[1]
    assert guitar["href"].startswith("guitar?file=") and guitar["download"] is None
    assert guitar["said"] == "Open the Guitar Pro tab of Hotel California, from gtptabs and your inbox, 2 files"
    shown = plays(conn, cfg, tmp_path, "Take It Easy")
    assert [(p["kind"], p["href"], p["marks"]) for p in shown] == [
        ("sheet", "Eagles/Take%20It%20Easy/sheet.html", ["ug"]),
        ("harmonica", "Eagles/Take%20It%20Easy/harmonica-1.html", ["harptabs"])]
    assert shown[1]["said"] == "Open the harmonica tab of Take It Easy, from harptabs"


# --- the title opens the card; a button opens its file --------------------------------------------------------


# --- Fetch now: the download glyph ------------------------------------------------------------------------------


# --- one row, on a phone and on a desktop ------------------------------------------------------------------------


def resting_grounds(conn, cfg):
    """Hollow Knight - Resting Grounds: two game music tabs of gametabs.net."""
    song = add_song(conn, "Hollow Knight", "Resting Grounds")
    for n in (1, 2):
        v = upsert_version(conn, provider="gametabs", tab_id=f"tabs/hk/rg-{n}", song_id=song.id, slot="guitar",
                           kind="gametab", rating=5.0, votes=10, version=1, label=None,
                           url=f"https://gametabs.net/tabs/hk/rg-{n}", raw={}, now="2026-10-28T03:30:00Z")
        keep_file(conn, cfg.library_dir, song=song, version_id=v, name=f"gametab-{n}.txt",
                  data=f"e|--{n}--|".encode(), rank=n)
    update_song(conn, song.id, status="found")
    return song


def test_served_with_alphatab_a_text_tab_and_a_game_music_tab_open_in_the_player(conn, cfg, tmp_path):
    hotel_california(conn, cfg)
    resting_grounds(conn, cfg)
    unserved = plays(conn, cfg, tmp_path, "Hotel California")[2]
    tab = plays(conn, cfg, tmp_path, "Hotel California", controls=SERVED)[2]
    assert (tab["kind"], tab["href"], tab["download"]) == (
        "tab", "guitar?file=Eagles%2FHotel%20California%2Ftab.txt", None)
    assert tab["said"] == unserved["said"]  # the words it has, unchanged
    # Served without alphaTab, and from the file: the text, as before.
    assert plays(conn, cfg, tmp_path, "Hotel California", controls=WebControls(csrf="tok"))[2]["href"] == \
        HOTEL + "tab.txt"
    assert unserved["href"] == HOTEL + "tab.txt"
    [game] = plays(conn, cfg, tmp_path, "Resting Grounds", controls=SERVED)
    assert game["href"] == "guitar?file=Hollow%20Knight%2FResting%20Grounds%2Fgametab-1.txt"


# --- one way to each thing: the card's tiles, never the line's buttons beside them -----------------------------
