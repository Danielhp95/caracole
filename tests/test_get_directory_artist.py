"""A lookup of a song whose artist only UG's artist directory names a page for: Daði Freyr's (the owner's report of
2026-12-05: "I searched for dady freyr, which had songs in ultimate guitar. But when I requested to fetch them, they
were not downloaded and sheets were not made").

The world is the owner's computer's, as ``GET /api/search`` and ``/api/ug/link`` showed it that day: UG lists every
tab of Daði Freyr by a bare ``/tab/{id}`` (a name with a letter outside ASCII), so ``ug_index`` has no row of theirs;
their page is ``https://www.ultimate-guitar.com/artist/530789``, a bare address UG's letter listings alone name
(``ug_directory``), which the directory's pass read into ``ug_artist_tabs``: the rows a search lists, filed under
``dadi-freyr``. No ``[artist_url]``, no kv ``ug:artist_url:dadi-freyr``.

The first three pass: the computer finds the page through ``ug/directory.py``'s ``artist_page_for`` (ug/fetch.py
``_known_artist_page`` and ``artist_is_known``). They are the reference the phone is held to: its port of the fetch
(android core's ``ArtistPages.knownArtistPage``, ``ArtistRoute.artistIsKnown``) never reads the directory, which
tests/test_conformance_ug_fetch.py's ``directory`` records state as data (vectors/lookup/ug_artist.jsonl), and
ArtistRouteTest replays.

The last is expected to fail (``xfail(strict=True)``), on the computer and the phone alike: with no address known for
the artist's page, a matched song's fetch asks Ultimate Guitar nothing and still marks the song checked, so the
Journal says "Not on the sites · UG has no chords for it" of a song UG was never asked about (the phone's Journal of
2026-12-05, to the word).
"""

from __future__ import annotations

import httpx
import pytest
from helpers.ug_pages import make_artist_page_html, make_tab_page_html, version_dict
from test_get import LINES, NOW, TAB, Sites, look_up, sheet, write_cfg

from caracole import db
from caracole.commands import _common
from caracole.songs import find_song
from caracole.ug import artist_tabs, directory
from caracole.ug.artist import parse_artist_page
from caracole.ug.bands import ListedArtist, ListingPage
from caracole.ug.fetch import checked_since
from caracole.ug.index import mark_built, upsert_rows

DADI, DADI_ID = "Daði Freyr", 530789
DADI_URL = f"https://www.ultimate-guitar.com/artist/{DADI_ID}"
CHORDS_LIST = f"{DADI_URL}?filter=chords"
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


def serve_dadi(sites: Sites, conn, *, read: bool) -> None:
    """Their page on UG, the directory's row of them, and (``read``) the tabs the directory's pass read from it."""
    def listing(tabs):
        return make_artist_page_html(DADI_ID, DADI, tabs, path=f"/artist/{DADI_ID}", types=["Chords", "Tabs"])

    sites.pages[CHORDS_LIST] = (200, listing(CHORDS))
    sites.pages[f"{DADI_URL}?filter=tabs"] = (200, listing([SOLO]))
    for tab in [*CHORDS, SOLO]:
        others = [t for t in [*CHORDS, SOLO] if t["song_name"] == tab["song_name"] and t["type"] == tab["type"]
                  and t is not tab]
        sites.pages[tab["tab_url"]] = (200, make_tab_page_html(tab, others, artist_url=DADI_URL,
                                                               content=sheet(f"sheet {tab['id']}", LINES)))
    sites.lyrics[(DADI, TITLE)] = "\n".join(LINES)
    sites.lyrics[(DADI, "Think About Things")] = "\n".join(LINES)
    # The index is whole and knows nothing of them: another artist's slugged tab alone.
    upsert_rows(conn, [(5263722, "freyr", "nicotine-bunker", "chords", "freyr/nicotine-bunker-chords-5263722")],
                "1", NOW)
    mark_built(conn, NOW)
    named = ListedArtist(DADI_ID, DADI, "", DADI_URL, 19, None)  # a bare page: no slug
    directory.store_page(conn, ListingPage("d", 1, 1, 1, (named,)), seen_at="2026-11-18T05:00:00Z",
                         started="2026-11-18T05:00:00Z", now=NOW)
    if read:
        for url in (CHORDS_LIST, f"{DADI_URL}?filter=tabs"):
            page = parse_artist_page(sites.pages[url][1].encode("utf-8"), url=url)
            artist_tabs.store(conn, DADI_URL, page.name, page.tabs, read_at="2026-11-18T06:04:38Z")


def test_the_songs_a_search_lists_are_filed_as_the_owners(cfg, conn, sites):
    serve_dadi(sites, conn, read=True)
    rows = conn.execute("SELECT DISTINCT page, artist_key, song_key FROM ug_artist_tabs WHERE tab_id = 3756575")
    assert [tuple(r) for r in rows] == [(DADI_URL, "dadi-freyr", "somebody-else-now")]
    assert conn.execute("SELECT 1 FROM ug_index WHERE artist_key = 'dadi-freyr'").fetchone() is None
    assert conn.execute("SELECT 1 FROM kv WHERE key LIKE 'ug:artist_url:%'").fetchone() is None
    assert directory.artist_page_for(conn, ["dadi-freyr"]) == DADI_URL


def test_a_search_rows_pick_of_a_song_only_its_artists_page_lists_is_fetched_from_the_page_the_directory_names(
        cfg, conn, sites):
    serve_dadi(sites, conn, read=True)

    result, progress = look_up(cfg, sites=sites, artist=DADI, title=TITLE, ug="dadi-freyr/somebody-else-now")

    said = {name: detail for name, state, detail in progress.said if state != "running"}
    assert said["match"] == "matched to dadi-freyr/somebody-else-now"
    assert sites.ug()[:2] == [CHORDS_LIST, f"{TAB}3756575"]  # the page the directory names, then the tab it lists
    assert said["sheet"] == "tab 3756575 from UG"
    song = find_song(conn, "dadi-freyr/somebody-else-now")
    assert (song.status, song.match_decision, song.match_step) == ("found", "accept", "override")
    assert result.ok and "sheet 3756575" in result.sheet.read_text(encoding="utf-8")


def test_a_song_of_theirs_typed_by_name_is_found_on_the_page_the_directory_names(cfg, conn, sites):
    serve_dadi(sites, conn, read=False)

    result, progress = look_up(cfg, sites=sites, artist=DADI, title="Think About Things")

    # Not in the index: both lists of the page the directory names are read for the title, then the tab it lists.
    assert sites.ug()[:3] == [CHORDS_LIST, f"{DADI_URL}?filter=tabs", f"{TAB}3022190"]
    song = find_song(conn, "dadi-freyr/think-about-things")
    assert (song.status, song.match_decision, song.match_step) == ("found", "accept", "artist_page")
    assert result.ok and "sheet 3022190" in result.sheet.read_text(encoding="utf-8")


@pytest.mark.xfail(strict=True, reason=(
    "ug/fetch.py _artist_page_versions: with no address known for the artist's page (base is None) it marks the song "
    "checked all the same, and _finish sets ug_checked_at, so checked_since says UG lacks a song UG was never asked "
    "about; the phone's port (ArtistPages.versions) alike. The rows a search lists (ug_artist_tabs) name the page and "
    "the tab."))
def test_a_picked_song_ug_was_asked_nothing_about_is_never_said_to_be_missing_there(cfg, conn, sites):
    # The artist's tabs as a search lists them, and nothing the fetch reads names their page: here no directory row
    # (a page read from a pasted artist link, or merged from another caracole, before the listings named the artist);
    # on the phone, any artist only the directory names, as its fetch never reads the directory.
    serve_dadi(sites, conn, read=True)
    conn.execute("DELETE FROM ug_directory")

    _, progress = look_up(cfg, sites=sites, artist=DADI, title=TITLE, ug="dadi-freyr/somebody-else-now")

    said = {name: (state, detail) for name, state, detail in progress.said if state != "running"}
    assert said["sheet"] == ("skipped", "UG has no sheet to keep") and said["ug"] == ("done", "no UG sheet")  # today's
    song = find_song(conn, "dadi-freyr/somebody-else-now")
    # Either Ultimate Guitar was asked (the page ug_artist_tabs names, or the tab's own), or the song isn't settled:
    # the Journal's "UG has no chords for it" is checked_since (web/jobs_routes.py, outcome.py NO_CHORDS).
    assert sites.ug() or not checked_since(conn, song, NOW)
