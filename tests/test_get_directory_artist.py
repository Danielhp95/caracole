"""A lookup of a song whose tabs only its artist's UG page lists: Daði Freyr's (the owner's report of 2026-12-05: "I
searched for dady freyr, which had songs in ultimate guitar. But when I requested to fetch them, they were not
downloaded and sheets were not made").

The world is the owner's computer's, as ``GET /api/search`` and ``/api/ug/link`` showed it that day: UG lists every
tab of Daði Freyr by a bare ``/tab/{id}`` (a name with a letter outside ASCII), so ``ug_index`` has no row of theirs;
their page is ``https://www.ultimate-guitar.com/artist/530789``, a bare address UG's letter listings alone name
(``ug_directory``), which the directory's pass read into ``ug_artist_tabs``: the rows a search lists, filed under
``dadi-freyr``. No ``[artist_url]``, no kv ``ug:artist_url:dadi-freyr``.

The fetch looks for the artist's page in four places, in order (ug/fetch.py ``_known_artist_page``): ``[artist_url]``,
the address a tab page taught, the page the song's listed tabs name (ug/artist_tabs.py ``artist_page``), the directory
(ug/directory.py ``artist_page_for``). A song picked from a search row whose keys the index doesn't hold is read as an
artist-page song: the lists of the kinds its rows count. With no address at all, Ultimate Guitar is asked nothing and
nothing is marked checked; the stages say so in words of their own (get.py ``UG_PAGE_UNKNOWN``). The phone's port is
held to the same by tests/test_conformance_ug_fetch.py's records.
"""

from __future__ import annotations

import httpx
import pytest
from helpers.ug_pages import make_artist_page_html, make_tab_page_html, version_dict
from test_get import LINES, NOW, TAB, Sites, look_up, sheet, write_cfg

from caracole import db
from caracole.commands import _common
from caracole.get import UG_PAGE_UNKNOWN
from caracole.songs import find_song
from caracole.ug import artist_tabs, directory
from caracole.ug.artist import parse_artist_page
from caracole.ug.bands import ListedArtist, ListingPage
from caracole.ug.fetch import checked_since
from caracole.ug.index import mark_built, upsert_rows

DADI, DADI_ID = "Daði Freyr", 530789
DADI_URL = f"https://www.ultimate-guitar.com/artist/{DADI_ID}"
CHORDS_LIST = f"{DADI_URL}?filter=chords"
TABS_LIST = f"{DADI_URL}?filter=tabs"
UKULELE_LIST = f"{DADI_URL}?filter=ukulele"
TITLE = "Somebody Else Now"


@pytest.fixture
def sites(monkeypatch) -> Sites:
    """test_get.py's fake sites, every provider's transport: no request leaves the process."""
    s = Sites()
    monkeypatch.setattr(_common, "transport_for", lambda provider: httpx.MockTransport(s.handler))
    monkeypatch.setattr(_common, "sleep", lambda seconds: None)
    return s


@pytest.fixture
def cfg(tmp_path):
    return write_cfg(tmp_path)


@pytest.fixture
def conn(cfg):
    c = db.connect(cfg.db_path)
    yield c
    c.close()


def dadi_tab(tab_id: int, song: str, *, kind: str = "Chords", version: int = 1, rating: float = 4.7, votes: int = 15):
    """A tab of theirs as UG lists it: a bare ``/tab/{id}``."""
    return version_dict(tab_id, song=song, artist=DADI, type=kind, version=version, rating=rating, votes=votes,
                        tab_url=f"{TAB}{tab_id}")


CHORDS = [dadi_tab(3635354, "10 Years"), dadi_tab(3756575, TITLE, rating=4.74),
          dadi_tab(3022190, "Think About Things", rating=4.8, votes=120),
          dadi_tab(3022191, "Think About Things", version=2, rating=4.1, votes=6)]
SOLO = dadi_tab(3756580, TITLE, kind="Tabs", rating=4.5, votes=3)
SABADA = dadi_tab(4410001, "Sabada", kind="Tabs", rating=4.2, votes=4)  # a song with a text tab alone
UKULELE = dadi_tab(4410002, "Whole Again", kind="Ukulele Chords", rating=4.6, votes=8)  # ukulele chords alone


def listing(tabs):
    return make_artist_page_html(DADI_ID, DADI, tabs, path=f"/artist/{DADI_ID}",
                                 types=["Chords", "Tabs", "Ukulele Chords"])


def serve_dadi(sites: Sites, conn, *, read: bool) -> None:
    """Their page on UG, the directory's row of them, and (``read``) the tabs read from it: the chords and tabs lists,
    and the ukulele chords an unfiltered page names."""
    sites.pages[CHORDS_LIST] = (200, listing(CHORDS))
    sites.pages[TABS_LIST] = (200, listing([SABADA, SOLO]))
    sites.pages[UKULELE_LIST] = (200, listing([UKULELE]))
    every = [*CHORDS, SOLO, SABADA, UKULELE]
    for tab in every:
        others = [t for t in every if t["song_name"] == tab["song_name"] and t["type"] == tab["type"]
                  and t is not tab]
        sites.pages[tab["tab_url"]] = (200, make_tab_page_html(tab, others, artist_url=DADI_URL,
                                                               content=sheet(f"sheet {tab['id']}", LINES)))
    for title in (TITLE, "Think About Things", "Sabada", "Whole Again"):
        sites.lyrics[(DADI, title)] = "\n".join(LINES)
    # The index is whole and knows nothing of them: another artist's slugged tab alone.
    upsert_rows(conn, [(5263722, "freyr", "nicotine-bunker", "chords", "freyr/nicotine-bunker-chords-5263722")],
                "1", NOW)
    mark_built(conn, NOW)
    named = ListedArtist(DADI_ID, DADI, "", DADI_URL, 19, None)  # a bare page: no slug
    directory.store_page(conn, ListingPage("d", 1, 1, 1, (named,)), seen_at="2026-11-18T05:00:00Z",
                         started="2026-11-18T05:00:00Z", now=NOW)
    if read:
        for url in (CHORDS_LIST, TABS_LIST, UKULELE_LIST):
            page = parse_artist_page(sites.pages[url][1].encode("utf-8"), url=url)
            artist_tabs.store(conn, DADI_URL, page.name, page.tabs, read_at="2026-11-18T06:04:38Z")


def said_of(progress) -> dict[str, tuple[str, str]]:
    return {name: (state, detail) for name, state, detail in progress.said if state != "running"}


def checked(conn, song) -> tuple[str | None, str | None]:
    """What marks the song checked: ``ug_checked_at`` and kv ``ug:artist_page_checked:``."""
    return song.ug_checked_at, db.kv_get(conn, f"ug:artist_page_checked:{song.id}")


def test_the_songs_a_search_lists_are_filed_as_the_owners(cfg, conn, sites):
    serve_dadi(sites, conn, read=True)
    rows = conn.execute("SELECT DISTINCT page, artist_key, song_key FROM ug_artist_tabs WHERE tab_id = 3756575")
    assert [tuple(r) for r in rows] == [(DADI_URL, "dadi-freyr", "somebody-else-now")]
    assert conn.execute("SELECT 1 FROM ug_index WHERE artist_key = 'dadi-freyr'").fetchone() is None
    assert conn.execute("SELECT 1 FROM kv WHERE key LIKE 'ug:artist_url:%'").fetchone() is None
    assert directory.artist_page_for(conn, ["dadi-freyr"]) == DADI_URL


def test_a_search_rows_pick_of_a_song_only_its_artists_page_lists_is_fetched_from_the_page_the_directory_names(
        cfg, conn, sites):
    serve_dadi(sites, conn, read=False)

    result, progress = look_up(cfg, sites=sites, artist=DADI, title=TITLE, ug="dadi-freyr/somebody-else-now")

    said = said_of(progress)
    assert said["match"] == ("done", "matched to dadi-freyr/somebody-else-now")
    assert sites.ug()[:2] == [CHORDS_LIST, f"{TAB}3756575"]  # the page the directory names, then the tab it lists
    assert said["sheet"] == ("done", "tab 3756575 from UG")
    song = find_song(conn, "dadi-freyr/somebody-else-now")
    assert (song.status, song.match_decision, song.match_step) == ("found", "accept", "override")
    assert result.ok and "sheet 3756575" in result.sheet.read_text(encoding="utf-8")


def test_a_picked_song_is_read_at_the_page_its_listed_tabs_name_with_no_directory_row(cfg, conn, sites):
    # A page read from a pasted artist link, or merged from another caracole, before the listings named the artist.
    serve_dadi(sites, conn, read=True)
    conn.execute("DELETE FROM ug_directory")

    result, progress = look_up(cfg, sites=sites, artist=DADI, title=TITLE, ug="dadi-freyr/somebody-else-now")

    assert sites.ug()[:2] == [CHORDS_LIST, f"{TAB}3756575"]
    assert said_of(progress)["sheet"] == ("done", "tab 3756575 from UG")
    assert result.ok and "sheet 3756575" in result.sheet.read_text(encoding="utf-8")


def test_a_picked_songs_text_tab_its_rows_count_is_fetched_beside_its_sheet(cfg, conn, sites):
    serve_dadi(sites, conn, read=True)

    look_up(cfg, sites=sites, artist=DADI, title=TITLE, ug="dadi-freyr/somebody-else-now")

    # The sheet pass reads the chords list alone; the ug pass the tabs list its rows count, then the tab.
    assert sites.ug() == [CHORDS_LIST, f"{TAB}3756575", TABS_LIST, f"{TAB}3756580"]
    assert (cfg.library_dir / DADI / TITLE / "tab.txt").exists()


def test_a_picked_song_with_a_text_tab_alone_asks_the_tabs_list_alone(cfg, conn, sites):
    serve_dadi(sites, conn, read=True)

    _, progress = look_up(cfg, sites=sites, artist=DADI, title="Sabada", ug="dadi-freyr/sabada")

    assert sites.ug() == [TABS_LIST, f"{TAB}4410001"]  # no chords list: its rows count none
    assert said_of(progress)["ug"] == ("done", "no UG sheet · tab 4410001")
    assert (cfg.library_dir / DADI / "Sabada" / "tab.txt").exists()


def test_a_picked_song_with_ukulele_chords_alone_gets_them_as_its_sheet(cfg, conn, sites):
    serve_dadi(sites, conn, read=True)

    result, progress = look_up(cfg, sites=sites, artist=DADI, title="Whole Again", ug="dadi-freyr/whole-again")

    assert sites.ug()[:2] == [UKULELE_LIST, f"{TAB}4410002"]
    assert said_of(progress)["sheet"] == ("done", "tab 4410002 from UG")
    assert result.ok and "sheet 4410002" in result.sheet.read_text(encoding="utf-8")


def slugged(conn, sites: Sites, tab_id: int, song: str, song_key: str, kind: str) -> str:
    """A slugged tab of theirs the index holds (a song UG's sitemaps list by name, its other tabs bare ids their page
    alone lists): its row and its page; its URL."""
    path = f"dadi-freyr/{song_key}-{kind.lower()}-{tab_id}"
    tab = version_dict(tab_id, song=song, artist=DADI, type=kind, version=1, rating=4.0, votes=5,
                       tab_url=f"{TAB}{path}")
    sites.pages[tab["tab_url"]] = (200, make_tab_page_html(tab, [], artist_url=DADI_URL,
                                                           content=sheet(f"sheet {tab_id}", LINES)))
    upsert_rows(conn, [(tab_id, "dadi-freyr", song_key, kind.lower(), path)], "2", NOW)
    return tab["tab_url"]


def test_a_text_tab_its_rows_count_and_the_index_lacks_is_fetched_beside_the_indexs_chords(cfg, conn, sites):
    # The index holds the song's chords (a slugged tab); its text tab is a bare id its artist's page alone lists, which
    # a search's row counts ("chords 2, tabs 1"): the tabs list is read in the pass that fills the tab slot, never the
    # chords list (the index gives chords).
    serve_dadi(sites, conn, read=True)
    chords = slugged(conn, sites, 3756599, TITLE, "somebody-else-now", "Chords")

    result, progress = look_up(cfg, sites=sites, artist=DADI, title=TITLE, ug="dadi-freyr/somebody-else-now")

    assert sites.ug() == [chords, TABS_LIST, f"{TAB}3756580"]
    assert said_of(progress)["sheet"] == ("done", "tab 3756599 from UG")
    assert result.ok and (cfg.library_dir / DADI / TITLE / "tab.txt").exists()


def test_ukulele_chords_its_rows_count_are_the_sheet_of_a_song_the_index_holds_a_text_tab_of_alone(cfg, conn, sites):
    # The index holds a text tab of the song alone; its artist's page lists ukulele chords of it, no chords: the chords
    # list is read as for any song whose index tabs hold no chords, then the ukulele chords list its rows count.
    serve_dadi(sites, conn, read=True)
    slugged(conn, sites, 4410099, "Whole Again", "whole-again", "Tabs")

    result, progress = look_up(cfg, sites=sites, artist=DADI, title="Whole Again", ug="dadi-freyr/whole-again")

    assert sites.ug()[:3] == [CHORDS_LIST, UKULELE_LIST, f"{TAB}4410002"]
    assert said_of(progress)["sheet"] == ("done", "tab 4410002 from UG")
    assert result.ok and "sheet 4410002" in result.sheet.read_text(encoding="utf-8")


def test_a_song_of_theirs_typed_by_name_is_found_on_the_page_the_directory_names(cfg, conn, sites):
    serve_dadi(sites, conn, read=False)

    result, progress = look_up(cfg, sites=sites, artist=DADI, title="Think About Things")

    # Not in the index: both lists of the page the directory names are read for the title, then the tab it lists.
    assert sites.ug()[:3] == [CHORDS_LIST, TABS_LIST, f"{TAB}3022190"]
    song = find_song(conn, "dadi-freyr/think-about-things")
    assert (song.status, song.match_decision, song.match_step) == ("found", "accept", "artist_page")
    assert result.ok and "sheet 3022190" in result.sheet.read_text(encoding="utf-8")


def test_a_song_of_theirs_typed_by_name_is_found_on_the_page_its_listed_tabs_name(cfg, conn, sites):
    serve_dadi(sites, conn, read=True)
    conn.execute("DELETE FROM ug_directory")

    result, _ = look_up(cfg, sites=sites, artist=DADI, title="Think About Things")

    assert sites.ug()[:3] == [CHORDS_LIST, TABS_LIST, f"{TAB}3022190"]
    assert result.ok and "sheet 3022190" in result.sheet.read_text(encoding="utf-8")


def test_a_picked_song_ug_was_asked_nothing_about_is_never_said_to_be_missing_there(cfg, conn, sites):
    # Nothing names the artist's page: no directory row, no listed tabs, no [artist_url], nothing to learn it from.
    serve_dadi(sites, conn, read=False)
    conn.execute("DELETE FROM ug_directory")

    _, progress = look_up(cfg, sites=sites, artist=DADI, title=TITLE, ug="dadi-freyr/somebody-else-now")

    said = said_of(progress)
    assert sites.ug() == []
    assert said["sheet"] == ("skipped", UG_PAGE_UNKNOWN) and said["ug"] == ("skipped", UG_PAGE_UNKNOWN)
    song = find_song(conn, "dadi-freyr/somebody-else-now")
    assert checked(conn, song) == (None, None) and song.ug_dirty  # nothing asked, nothing marked: still owed
    assert not checked_since(conn, song, NOW)


def test_the_owners_songs_marked_by_the_faulty_pass_are_fetched_at_the_next_lookup(cfg, conn, sites):
    """The phone's state of 2026-12-05: the song in the library with its [match], a fetch done with nothing asked
    (``ug_checked_at`` and the artist page's check set, ``ug_dirty`` clear), no version, no file; then a Fetch."""
    from caracole.overrides import add_match
    from caracole.songs import update_song, upsert_song
    from caracole.wanted import append_wanted

    bitter = dadi_tab(5160763, "Im Not Bitter")
    sites.pages[bitter["tab_url"]] = (200, make_tab_page_html(bitter, [], artist_url=DADI_URL,
                                                              content=sheet("sheet 5160763", LINES)))
    serve_dadi(sites, conn, read=False)
    sites.pages[CHORDS_LIST] = (200, listing([*CHORDS, bitter]))
    sites.lyrics[(DADI, "Im Not Bitter")] = "\n".join(LINES)
    page = parse_artist_page(sites.pages[CHORDS_LIST][1].encode("utf-8"), url=CHORDS_LIST)
    artist_tabs.store(conn, DADI_URL, page.name, page.tabs, read_at="2026-11-18T06:04:38Z")
    append_wanted(cfg.wanted_file, DADI, "Im Not Bitter")
    add_match(cfg.overrides_file, f"{DADI} - Im Not Bitter", "dadi-freyr/im-not-bitter")
    song_id, _ = upsert_song(conn, artists=[DADI], title="Im Not Bitter", album=None, duration_ms=None, isrc=None,
                             source="wanted", source_id="dadi-freyr/im-not-bitter", added_at="2026-12-05T17:33:00Z")
    update_song(conn, song_id, match_decision="accept", match_step="override", match_score=100.0,
                match_artist_key="dadi-freyr", match_song_key="im-not-bitter", ug_dirty=False,
                ug_checked_at="2026-11-30T17:33:01Z")
    db.kv_set(conn, f"ug:artist_page_checked:{song_id}", "2026-11-30T17:33:01Z")

    result, progress = look_up(cfg, sites=sites, artist=DADI, title="Im Not Bitter", ug="dadi-freyr/im-not-bitter")

    assert sites.ug()[:2] == [CHORDS_LIST, f"{TAB}5160763"]
    assert said_of(progress)["sheet"] == ("done", "tab 5160763 from UG")
    assert result.ok and "sheet 5160763" in result.sheet.read_text(encoding="utf-8")


def test_a_song_typed_by_name_whose_namesake_the_directory_chose_doesnt_list_it(cfg, conn, sites):
    # Place 9 of the spec of 2026-12-05, pinned, nothing changed: two artists UG's directory files under one key, the
    # one with more tabs chosen (directory.artist_page_for); their page, asked and answered, doesn't list the title.
    # UG was asked: what it answered is a miss of that page, and the words say what was asked.
    upsert_rows(conn, [(5263722, "freyr", "nicotine-bunker", "chords", "freyr/nicotine-bunker-chords-5263722")],
                "1", NOW)
    mark_built(conn, NOW)
    ours, theirs = (ListedArtist(DADI_ID, DADI, "", DADI_URL, 19, None),
                    ListedArtist(777001, "Dadi Freyr", "", "https://www.ultimate-guitar.com/artist/777001", 90, None))
    directory.store_page(conn, ListingPage("d", 1, 1, 1, (ours, theirs)), seen_at="2026-11-18T05:00:00Z",
                         started="2026-11-18T05:00:00Z", now=NOW)
    other = "https://www.ultimate-guitar.com/artist/777001"
    assert directory.artist_page_for(conn, ["dadi-freyr"]) == other  # the namesake with more tabs
    namesake = [version_dict(9100001, song="Other Song", artist="Dadi Freyr", type="Chords", rating=4.0, votes=3,
                             tab_url=f"{TAB}9100001")]
    for kind in ("chords", "tabs"):
        sites.pages[f"{other}?filter={kind}"] = (200, make_artist_page_html(777001, "Dadi Freyr", namesake,
                                                                            path="/artist/777001"))

    result, progress = look_up(cfg, sites=sites, artist=DADI, title="Think About Things")

    said = said_of(progress)
    assert sites.ug() == [f"{other}?filter=chords"]  # the namesake's page alone (its list of chords), answered
    assert said["match"] == ("done", "not in UG's catalogue")
    assert said["sheet"] == ("skipped", "UG has no sheet to keep") and said["ug"] == ("done", "no UG sheet")
    song = find_song(conn, "dadi-freyr/think-about-things")
    assert (song.match_decision, song.match_step, song.ug_dirty) == ("not_found", None, True)
    # the artist's page checked: UG answered (the namesake's page), so the check has its witness; ug_checked_at not
    assert checked(conn, song) == (None, "2026-10-19T12:00:00Z")
