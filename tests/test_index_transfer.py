"""index_transfer.py: the site indexes into a file of their own (``caracole index export``), and such a file into
the database (``caracole index merge``): what each read more recently, page by page or sitemap by sitemap, never a
page or a sitemap lost, the database backed up first, and nothing the second time.

Each test fills two databases, "home" (the file's source) and "live" (``conn``: the one merged into), through the
indexes' own writers, so that their rows and progress records are the ones a read leaves.
"""

from __future__ import annotations

import json
import os
from contextlib import closing
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest
from conftest import add_song, migrated_database
from typer.testing import CliRunner

from caracole import (
    backup,
    db,
    gametabs_fetch,
    gametabs_index,
    gtptabs_fetch,
    harptabs_fetch,
    harptabs_index,
    ireal_fetch,
    ireal_index,
    lacuerda_index,
    musescore_fetch,
    normalize,
    site_index,
)
from caracole import index_transfer as transfer
from caracole.gametabs import GamePage
from caracole.gametabs import ListedTab as GameListed
from caracole.harptabs import ArtistPage
from caracole.harptabs import ListedTab as HarpListed
from caracole.ireal import Post, ThreadPage, Tune, thread_of
from caracole.lacuerda import LCArtist, LCSong, Listing, SearchAnswer, SearchSong
from caracole.ug import artist_tabs, directory
from caracole.ug import index as ug_index
from caracole.ug.bands import ListedArtist, ListingPage
from caracole.ug.sitemap import classify_tab_url

EARLY = datetime(2026, 10, 19, 3, 30, tzinfo=UTC)
LATE = datetime(2026, 10, 28, 3, 30, tzinfo=UTC)
NOW = datetime(2026, 10, 29, 18, 0, tzinfo=UTC)
TAB = "https://tabs.ultimate-guitar.com/tab/"
SITES = ("ug", "lacuerda", "gtptabs", "musescore", "harptabs", "gametabs", "ireal")
IREAL = "https://forums.irealpro.com/"


def database(tmp_path: Path, name: str) -> sqlite3.Connection:
    path = tmp_path / name / "caracole.sqlite"
    path.parent.mkdir(parents=True)
    path.write_bytes(migrated_database())
    return db.connect(path)


@pytest.fixture
def home(tmp_path):
    c = database(tmp_path, "home")
    yield c
    c.close()


# --- what a read leaves, through the indexes' own writers --------------------------------------------------------


def ug_sitemap(conn, name: str, slugs: list[str], at: datetime) -> None:
    rows = [classify_tab_url(TAB + slug) for slug in slugs]
    ug_index._store(conn, name, rows, ug_index.TabCounts(len(rows), len(rows)), {"etag": f'"{name}-{at:%d}"',
                                                                              "last_modified": None}, at)


def ug_listed(conn, names: list[str], at: datetime, *, built: bool = True) -> None:
    db.kv_set_json(conn, ug_index.LISTED_KEY, names)
    db.kv_set(conn, ug_index.REFRESHED_KEY, at.strftime("%Y-%m-%dT%H:%M:%SZ"))
    if built:
        ug_index.mark_built(conn, at)


def artist_tab(conn, page: str, tab_id: int, title: str, read_at: datetime) -> None:
    """A tab of an artist page, as ``artist_tabs.store`` keeps one (its keys and forms its own ``_names``')."""
    artist_key, song_key, _, artist_forms, title_forms, forms = artist_tabs._names("Song Dongye", title)
    artist_tabs.ensure_current_keys(conn)
    conn.execute(
        "INSERT INTO ug_artist_tabs (page, tab_id, type, artist, title, label, rating, votes, url, artist_key, "
        "song_key, artist_forms, title_forms, forms, read_at) VALUES (?, ?, 'chords', 'Song Dongye', ?, NULL, 4.5, "
        "10, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (page, tab_id) DO UPDATE SET title = excluded.title, song_key = "
        "excluded.song_key, title_forms = excluded.title_forms, forms = excluded.forms, read_at = excluded.read_at",
        (page, tab_id, title, f"{TAB}{tab_id}", artist_key, song_key, artist_forms, title_forms, forms,
         read_at.strftime("%Y-%m-%dT%H:%M:%SZ")))
    artist_tabs.refile(conn, [page])  # filed as a read files them


def sitemap(conn, site: site_index.Site, name: str, locs: list[str], at: datetime) -> None:
    rows = [site.row(loc) for loc in locs]
    site_index._store(conn, site, name, rows, {"etag": f'"{name}-{at:%d}"', "last_modified": None}, at)


def game_page(conn, path: str, titles: list[str], at: datetime) -> None:
    listed = tuple(GameListed(f"{path.split('?')[0]}/{normalize.slug_key(t)}", t, composers=("Yuzo Koshiro",))
                   for t in titles)
    gametabs_index.store_game_page(conn, path, GamePage(path.split("/")[1].title(), len(titles), listed), at)


def harp_page(conn, path: str, titles: list[str], at: datetime) -> None:
    listed = tuple(HarpListed(100 + n, f"tab/{100 + n}/{normalize.slug_key(t)}", t) for n, t in enumerate(titles))
    harptabs_index.store_artist_page(conn, path, ArtistPage(path.split("/")[2].title(), len(titles), listed), at)


def ireal_page(conn, path: str, titles: list[str], at: datetime, *, composer: str = "Jones Thad") -> None:
    """A thread page of iReal Pro's forum read at ``at``, as ``ireal_index.store_thread_page`` keeps it: a post of a
    chart each title, by ``composer`` (last name first)."""
    tunes = tuple(Tune(t, composer, "Medium Swing", "C", "1r34LbKcu7[T44C   |") for t in titles)
    ireal_index.store_thread_page(conn, ThreadPage(path, thread_of(path) or 0, path.split("/")[1].split(".")[0],
                                                   "forums/jazz.6/", (Post(1000 + len(titles), tunes),)), at)
    ireal_index.ensure_current_keys(conn)  # its keys record, which the store writes before its first chart (the next)


def ireal_forum(conn, forum: str, sticky: list[str], at: datetime) -> None:
    """A playlist forum's page read at ``at``, as ireal_index.py keeps it (kv ``ireal:forums``)."""
    forums = db.kv_get_json(conn, ireal_index.FORUMS_KEY, default={}) or {}
    db.kv_set_json(conn, ireal_index.FORUMS_KEY, {**forums, forum: {"read_at": db_stamp(at), "sticky": sticky}})


def listing(conn, page: str, artists: list[tuple[str, str]], at: datetime) -> None:
    found = Listing(tuple(LCArtist(slug, name, 3) for slug, name in artists), (page.split("/")[2],), len(artists))
    lacuerda_index._store(conn, page, found, {"etag": f'"{page}-{at:%d}"', "last_modified": None}, at)


def artist_songs(conn, slug: str, name: str, titles: list[str]) -> None:
    lacuerda_index.store_songs(conn, slug, name, [LCSong(normalize.slug_key(t).replace("-", "_"), t, "RA", (1, 2))
                                                  for t in titles])


def directory_page(conn, letter: str, page: int, pages: int, artists: list[tuple[int, str, str, int]], at: datetime,
                   *, started: datetime | None = None) -> None:
    """A listing page of UG's artist directory read at ``at`` (its round begun at ``started``), as a pass stores it:
    each artist ``(id, name, slug, tabs)``."""
    listed = tuple(ListedArtist(i, name, slug, directory.page_address(i, slug), tabs, 1790000000)
                   for i, name, slug, tabs in artists)
    stamp = db_stamp(at)
    directory.store_page(conn, ListingPage(letter, page, pages, len(artists) * pages, listed), seen_at=stamp,
                         started=db_stamp(started or at), now=at)


def db_stamp(at: datetime) -> str:
    return at.strftime("%Y-%m-%dT%H:%M:%SZ")


def rows(conn, table: str, *, schema: str = "main") -> list[tuple]:
    return sorted(tuple(r) for r in conn.execute(f"SELECT * FROM {schema}.{table}"))


def kv(conn, key: str):
    return db.kv_get(conn, key)


def export(conn, tmp_path, sites=None, name="indexes.sqlite") -> Path:
    path = tmp_path / name
    transfer.export(conn, path, sites, now=NOW)
    return path


def merge(conn, path, sites=None, state=None):
    return transfer.merge(conn, path, sites, state_dir=state, now=NOW)


def full(conn) -> None:
    """Every site's index as a few reads left it."""
    ug_sitemap(conn, "1", ["radiohead/creep-chords-4169", "oasis/wonderwall-chords-27596"], EARLY)
    ug_sitemap(conn, "last", ["blur/song-2-chords-1001"], EARLY)
    ug_listed(conn, ["1", "last"], EARLY)
    artist_tab(conn, "https://www.ultimate-guitar.com/artist/634073", 2001, "斑马 斑马", EARLY)
    directory_page(conn, "s", 1, 1, [(634073, "Song Dongye (宋冬野)", "", 42), (274, "Simon & Garfunkel",
                                                                              "simon_garfunkel", 673)], EARLY)
    listing(conn, "tabs/e/index0.html", [("estopa", "Estopa"), ("enanitos_verdes", "Enanitos Verdes")], EARLY)
    db.kv_set(conn, lacuerda_index.COMPLETE_KEY, "2026-10-19T03:30:00Z")
    artist_songs(conn, "estopa", "Estopa", ["Como Camarón", "Vino Tinto"])
    lacuerda_index.store_search(conn, SearchAnswer(songs=(SearchSong("bunbury", "Enrique Bunbury", LCSong(
        "lady_blue", "Lady Blue", "RA", (1,))),)))
    sitemap(conn, gtptabs_fetch.SITE, "sitemap-tabs-1.xml", ["https://gtptabs.com/tabs/2/blur.html",
                                                             "https://gtptabs.com/tabs/2/blur/song-2-2.html"], EARLY)
    db.kv_set(conn, gtptabs_fetch.SITE.complete_key, "2026-10-19T03:30:00Z")
    sitemap(conn, musescore_fetch.SITE, "song-1", ["https://musescore.com/song/wonderwall-1524"], EARLY)
    sitemap(conn, harptabs_fetch.SITE, site_index.ONE, ["https://www.harptabs.com/artist/1178/billy-joel",
                                                         "https://www.harptabs.com/tab/25/piano-man"], EARLY)
    db.kv_set(conn, harptabs_fetch.KEYS_KEY, harptabs_fetch.ROW_KEYS)
    harp_page(conn, "artist/1178/billy-joel", ["Piano Man", "Honesty"], EARLY)
    sitemap(conn, gametabs_fetch.SITE, "sitemap-games.xml", ["https://gametabs.net/tabs/actraiser",
                                                             "https://gametabs.net/tabs/actraiser/fillmore"], EARLY)
    game_page(conn, "tabs/actraiser", ["Fillmore", "Bloodpool"], EARLY)
    sitemap(conn, ireal_fetch.SITE, "sitemap-1", [f"{IREAL}threads/groove-merchant-thad-jones.9518/",
                                                  f"{IREAL}threads/misty-erroll-garner.10/"], EARLY)
    db.kv_set(conn, ireal_fetch.SITE.complete_key, "2026-10-19T03:30:00Z")
    ireal_page(conn, "threads/groove-merchant-thad-jones.9518/", ["Groove Merchant", "A Child Is Born"], EARLY)
    ireal_forum(conn, "forums/jazz.6/", ["threads/jazz-1460-standards.12753/"], EARLY)


# --- export ------------------------------------------------------------------------------------------------------


def test_an_export_holds_each_sites_tables_and_progress_records_and_nothing_else(home, tmp_path):
    full(home)
    add_song(home)
    db.kv_set(home, "run:last", "{}")
    db.kv_set(home, "lacuerda:search:camaron-como", "{}")

    exported = transfer.export(home, tmp_path / "indexes.sqlite", now=NOW)

    assert exported.sites == SITES
    out = sqlite3.connect(tmp_path / "indexes.sqlite")
    try:
        meta = dict(out.execute(f"SELECT key, value FROM {transfer.META}"))
        tables = {r[0] for r in out.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        keys = {r[0] for r in out.execute("SELECT key FROM kv")}
        out.execute("ATTACH ? AS home", (str(tmp_path / "home" / "caracole.sqlite"),))
        same = {t: rows(out, t) == rows(out, t, schema="home") for t in tables - {"kv", transfer.META}}
    finally:
        out.close()
    assert meta["format"] == str(transfer.FORMAT) and meta["schema"] == str(db.SCHEMA_VERSION)
    assert json.loads(meta["sites"]) == list(SITES) and meta["exported_at"] == "2026-10-29T18:00:00Z"
    assert tables == {transfer.META, "kv", "ug_index", "ug_artist_tabs", "ug_directory", "lacuerda_index",
                      "gtptabs_index",
                      "musescore_index", "harptabs_index", "harptabs_artists", "harptabs_artist_tabs",
                      "gametabs_index", "gametabs_games", "gametabs_game_tabs", "ireal_index", "ireal_threads",
                      "ireal_charts"}
    assert all(same.values()), same
    assert keys == {"ug:sitemaps", "ug:index:listed", "ug:index:built_at", "ug:index:refreshed_at",
                    "ug:artist_tabs:keys", "ug:directory:letters", "ug:directory:keys", "lacuerda:index:pages",
                    "lacuerda:index:complete_at",
                    "lacuerda:index:keys", "gtptabs:sitemaps", "gtptabs:index:complete_at", "musescore:sitemaps",
                    "harptabs:sitemaps", "harptabs:index:keys", "harptabs:artists:keys", "gametabs:sitemaps",
                    "gametabs:games:keys", "ireal:sitemaps", "ireal:index:complete_at", "ireal:charts:keys",
                    "ireal:forums"}
    assert exported.rows["ug_index"] == 3 and exported.rows["harptabs_artist_tabs"] == 2


def test_an_export_tells_each_table_it_copied_and_its_rows_and_when_it_leaves_rows_out(home, tmp_path):
    full(home)
    told = []

    exported = transfer.export(home, tmp_path / "indexes.sqlite", now=NOW, omit=transfer.PUBLIC_OMIT,
                               copied=lambda table, n: told.append((table, n)),
                               omitting=lambda: told.append("omitting"))

    tables = [t for s in SITES for t in transfer.SITES[s].tables]
    assert [t for t, _ in told[:-1]] == tables and told[-1] == "omitting"
    copied = dict(told[:-1])
    assert copied["ug_index"] == 3 and copied["harptabs_artist_tabs"] == 2
    (search,) = home.execute("SELECT count(*) FROM lacuerda_index WHERE page = 'busca.php'").fetchone()
    assert search and copied["lacuerda_index"] == exported.rows["lacuerda_index"] + search  # copied, then left out
    assert all(copied[t] == exported.rows[t] for t in tables if t != "lacuerda_index")


def test_an_export_with_nothing_to_leave_out_says_no_omitting(home, tmp_path):
    full(home)
    told = []
    transfer.export(home, tmp_path / "indexes.sqlite", ["harptabs"], now=NOW,
                    copied=lambda table, n: told.append((table, n)), omitting=lambda: told.append("omitting"))
    assert told == [("harptabs_index", 2), ("harptabs_artists", 1), ("harptabs_artist_tabs", 2)]


def test_an_export_of_some_sites(home, tmp_path):
    full(home)
    exported = transfer.export(home, tmp_path / "indexes.sqlite", ["gametabs", "harptabs"], now=NOW)
    assert exported.sites == ("harptabs", "gametabs")  # in caracole's order
    out = sqlite3.connect(tmp_path / "indexes.sqlite")
    try:
        tables = {r[0] for r in out.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        keys = {r[0] for r in out.execute("SELECT key FROM kv")}
    finally:
        out.close()
    assert tables == {transfer.META, "kv", "harptabs_index", "harptabs_artists", "harptabs_artist_tabs",
                      "gametabs_index", "gametabs_games", "gametabs_game_tabs"}
    assert all(k.startswith(("harptabs:", "gametabs:")) for k in keys)


def test_an_export_never_writes_over_a_file(home, tmp_path):
    there = tmp_path / "indexes.sqlite"
    there.write_bytes(b"mine")
    with pytest.raises(transfer.TransferError, match="already exists"):
        transfer.export(home, there, now=NOW)
    assert there.read_bytes() == b"mine"
    with pytest.raises(transfer.TransferError, match="is the database"):
        transfer.export(home, tmp_path / "home" / "caracole.sqlite", now=NOW)
    assert not list(tmp_path.glob("*.part"))


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores a folder's mode")
def test_an_export_into_a_folder_it_cant_write_is_a_refusal_never_a_crash(home, tmp_path):
    there = tmp_path / "locked"
    there.mkdir()
    there.chmod(0o555)
    try:
        with pytest.raises(transfer.TransferError, match="can't write"):
            transfer.export(home, there / "indexes.sqlite", now=NOW)
        assert list(there.iterdir()) == []
    finally:
        there.chmod(0o755)


def test_an_export_whose_cleanup_fails_too_still_says_why_it_failed(home, tmp_path, monkeypatch):
    from pathlib import Path

    def refuse(self, missing_ok=False):
        raise OSError(30, "Read-only file system")

    monkeypatch.setattr(Path, "unlink", refuse)
    monkeypatch.setattr(transfer, "_write_export", lambda *a: (_ for _ in ()).throw(sqlite3.OperationalError("ro")))
    with pytest.raises(transfer.TransferError, match="can't write"):
        transfer.export(home, tmp_path / "indexes.sqlite", now=NOW)


def test_an_unknown_site_is_refused(home, tmp_path):
    with pytest.raises(transfer.TransferError, match="no site 'spotify'.*ug, lacuerda"):
        transfer.export(home, tmp_path / "x.sqlite", ["spotify"], now=NOW)


# --- export(pages=): what the phone's lookups read, for the computer -------------------------------------------------

SONG_DONGYE = "https://www.ultimate-guitar.com/artist/634073"
SODA = "https://www.ultimate-guitar.com/artist/soda-stereo_1186"


def reads(conn) -> None:
    """A phone's indexes: what its import brought (``full``), and the pages its lookups read since."""
    full(conn)
    artist_tab(conn, SODA, 3001, "De Música Ligera", LATE)
    artist_tab(conn, SODA, 3002, "Persiana Americana", LATE)
    artist_songs(conn, "soda_stereo", "Soda Stereo", ["De Música Ligera"])
    lacuerda_index.store_search(conn, SearchAnswer(songs=(SearchSong("bunbury", "Enrique Bunbury", LCSong(
        "maldito_duende", "Maldito Duende", "R", (1,))),)))
    harp_page(conn, "artist/50/the-beatles", ["Yesterday"], LATE)


def exported_rows(path: Path) -> dict[str, list[tuple]]:
    out = sqlite3.connect(path)
    try:
        tables = [r[0] for r in out.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY rowid")]
        return {t: [tuple(r) for r in out.execute(f"SELECT * FROM {t} ORDER BY rowid")] for t in tables}
    finally:
        out.close()


def test_an_export_of_pages_holds_those_pages_rows_alone_and_how_they_are_keyed(home, tmp_path):
    reads(home)
    pages = {"harptabs": ["artist/50/the-beatles"], "ug": [SODA], "lacuerda": ["soda_stereo/", "busca.php"]}

    exported = transfer.export(home, tmp_path / "reads.sqlite", now=NOW, pages=pages)

    assert exported.sites == ("ug", "lacuerda", "harptabs")  # in caracole's order
    got = exported_rows(tmp_path / "reads.sqlite")
    assert list(got) == ["ug_index", "ug_artist_tabs", "ug_directory", "lacuerda_index", "harptabs_index",
                         "harptabs_artists", "harptabs_artist_tabs", "kv", transfer.META]
    assert got["ug_index"] == [] and got["harptabs_index"] == []  # no sitemap's rows
    assert [r[1] for r in got["ug_artist_tabs"]] == [3001, 3002]
    assert {r[10] for r in got["lacuerda_index"]} == {"soda_stereo/", lacuerda_index.SEARCH_PAGE}
    assert sorted(r[0] for r in got["lacuerda_index"]) == ["bunbury/", "bunbury/lady_blue", "bunbury/maldito_duende",
                                                           "soda_stereo/de_musica_ligera"]
    assert [r[0] for r in got["harptabs_artists"]] == ["artist/50/the-beatles"]
    assert [r[3] for r in got["harptabs_artist_tabs"]] == ["Yesterday"]
    # How the rows are keyed, and nothing of the sitemaps, the listings or how far an index has got.
    assert [r[0] for r in got["kv"]] == ["harptabs:artists:keys", "lacuerda:index:keys", "ug:artist_tabs:keys"]
    assert all(value == str(normalize.KEY_VERSION) for _, value in got["kv"])
    meta = dict(got[transfer.META])
    assert json.loads(meta["sites"]) == ["ug", "lacuerda", "harptabs"] and meta["exported_at"] == "2026-10-29T18:00:00Z"
    assert exported.rows == {"ug_index": 0, "ug_artist_tabs": 2, "ug_directory": 0, "lacuerda_index": 4,
                             "harptabs_index": 0, "harptabs_artists": 1, "harptabs_artist_tabs": 1}


def test_an_export_of_pages_names_no_site_beside_them_and_no_site_without_pages(home, tmp_path):
    with pytest.raises(transfer.TransferError, match="gtptabs.com's index has no pages a lookup reads"):
        transfer.export(home, tmp_path / "x.sqlite", now=NOW, pages={"gtptabs": ["sitemap-tabs-1.xml"]})
    with pytest.raises(transfer.TransferError, match="no site 'spotify'"):
        transfer.export(home, tmp_path / "x.sqlite", now=NOW, pages={"spotify": ["x"]})
    with pytest.raises(transfer.TransferError, match="name no site beside them"):
        transfer.export(home, tmp_path / "x.sqlite", ["ug"], now=NOW, pages={"ug": [SODA]})
    assert not (tmp_path / "x.sqlite").exists()


def test_an_export_of_a_game_page(home, tmp_path):
    reads(home)
    transfer.export(home, tmp_path / "game.sqlite", now=NOW, pages={"gametabs": ["tabs/actraiser"]})
    got = exported_rows(tmp_path / "game.sqlite")
    assert got["gametabs_index"] == [] and [r[0] for r in got["gametabs_games"]] == ["tabs/actraiser"]
    assert sorted(r[3] for r in got["gametabs_game_tabs"]) == ["Bloodpool", "Fillmore"]
    assert [r[0] for r in got["kv"]] == ["gametabs:games:keys"]


def test_an_export_of_no_page_is_of_no_site_and_merges_nothing(home, conn, tmp_path):
    reads(home)
    exported = transfer.export(home, tmp_path / "none.sqlite", now=NOW, pages={})
    assert exported.sites == () and exported.rows == {}
    assert list(exported_rows(tmp_path / "none.sqlite")) == ["kv", transfer.META]

    merged = merge(conn, tmp_path / "none.sqlite", state=tmp_path / "state")

    assert not merged.changed and merged.backup is None and merged.sites == []


def test_the_phones_reads_merge_as_its_rules_take_them_and_move_no_record_of_the_computers(home, conn, tmp_path):
    # The computer (conn): its own indexes, some of the same pages read earlier, some later, some it never read.
    full(conn)
    artist_tab(conn, SODA, 3001, "De Musica Ligera (old)", EARLY)
    artist_tab(conn, SODA, 3002, "Persiana Americana (newer here)", NOW)
    artist_songs(conn, "estopa", "Estopa", ["Como Camarón"])  # LaCuerda: a page it has stays its own
    harp_page(conn, "artist/1178/billy-joel", ["Piano Man"], EARLY)
    # The phone (home): its import, then its lookups' reads; its records of sitemaps and listings newer than the
    # computer's (another computer's import), which a file of pages carries none of.
    reads(home)
    artist_songs(home, "estopa", "Estopa", ["Vino Tinto", "Me Falta el Aliento"])
    harp_page(home, "artist/1178/billy-joel", ["Piano Man", "Honesty", "Vienna"], LATE)
    ug_sitemap(home, "1", ["radiohead/creep-chords-4169"], LATE)
    ug_listed(home, ["1"], LATE)
    listing(home, "tabs/e/index0.html", [("estopa", "Estopa")], LATE)
    sitemap(home, harptabs_fetch.SITE, site_index.ONE, ["https://www.harptabs.com/artist/1178/billy-joel"], LATE)
    db.kv_set(home, harptabs_fetch.SITE.complete_key, "2026-10-28T03:30:00Z")
    records = [k for name in SITES for k in transfer.SITES[name].kv]
    before = {k: kv(conn, k) for k in records}
    sitemaps = {t: rows(conn, t) for t in ("ug_index", "harptabs_index", "gtptabs_index")}
    path = transfer.export(home, tmp_path / "reads.sqlite", now=NOW, pages={
        "ug": [SODA], "lacuerda": ["estopa/", "soda_stereo/", lacuerda_index.SEARCH_PAGE],
        "harptabs": ["artist/1178/billy-joel", "artist/50/the-beatles"]}).path

    merged = merge(conn, path, state=tmp_path / "state")

    assert merged.changed and merged.backup is not None  # backed up first, as any merge
    assert dict(conn.execute("SELECT tab_id, title FROM ug_artist_tabs WHERE page = ?", (SODA,))) == {
        3001: "De Música Ligera", 3002: "Persiana Americana (newer here)"}
    lacuerda = {p for (p,) in conn.execute("SELECT path FROM lacuerda_index WHERE page NOT LIKE 'tabs/%'")}
    assert "estopa/como_camaron" in lacuerda and "estopa/vino_tinto" not in lacuerda  # the computer's page stays
    assert {"soda_stereo/de_musica_ligera", "bunbury/maldito_duende", "bunbury/lady_blue"} <= lacuerda
    harp = dict(conn.execute("SELECT artist, count(*) FROM harptabs_artist_tabs GROUP BY artist"))
    assert harp == {"artist/1178/billy-joel": 3, "artist/50/the-beatles": 1}
    assert {k: kv(conn, k) for k in records} == before  # no progress record moved, either way
    assert {t: rows(conn, t) for t in sitemaps} == sitemaps
    assert merge(conn, path, state=tmp_path / "state").changed is False  # a second merge takes nothing


def _pages_export(home, tmp_path, name="reads.sqlite") -> Path:
    reads(home)
    return transfer.export(home, tmp_path / name, now=NOW, pages={
        "ug": [SODA], "lacuerda": ["soda_stereo/", lacuerda_index.SEARCH_PAGE],
        "harptabs": ["artist/50/the-beatles"]}).path


def _altered(path: Path, *sql: str, params=()) -> Path:
    out = sqlite3.connect(path)
    for statement in sql:
        out.execute(statement, params if "?" in statement else ())
    out.commit()
    out.close()
    return path


def test_a_phones_export_of_pages_is_one_check_pages_takes(home, conn, tmp_path):
    path = _pages_export(home, tmp_path)
    assert transfer.check_pages(conn, path) == ("ug", "lacuerda", "harptabs")
    empty = transfer.export(home, tmp_path / "none.sqlite", now=NOW, pages={}).path
    assert transfer.check_pages(conn, empty) == ()


def test_check_pages_refuses_a_whole_export_whose_records_a_merge_would_take_with_no_rows(home, conn, tmp_path):
    full(home)
    with pytest.raises(transfer.TransferError, match="holds gtptabs.com's index, of which no lookup reads a page"):
        transfer.check_pages(conn, export(home, tmp_path, name="all.sqlite"))
    with pytest.raises(transfer.TransferError, match="ug_index holds rows, and an export of pages none"):
        transfer.check_pages(conn, export(home, tmp_path, ["ug"], name="ug.sqlite"))
    lacuerda = export(home, tmp_path, ["lacuerda"], name="lacuerda.sqlite")
    with pytest.raises(transfer.TransferError, match="kv holds 'lacuerda:index:complete_at', and an export of pages"):
        transfer.check_pages(conn, lacuerda)
    path = _pages_export(home, tmp_path)  # a phone's, with a listing's record slipped in
    _altered(path, "INSERT INTO kv (key, value) VALUES (?, ?)", params=(lacuerda_index.PAGES_KEY, "{}"))
    with pytest.raises(transfer.TransferError, match="kv holds 'lacuerda:index:pages'"):
        transfer.check_pages(conn, path)


def test_check_pages_tells_another_version_apart(home, conn, tmp_path):
    path = _altered(_pages_export(home, tmp_path), f"UPDATE {transfer.META} SET value = ? WHERE key = 'schema'",
                    params=(str(db.SCHEMA_VERSION + 1),))
    with pytest.raises(transfer.OtherVersion, match=f"schema version {db.SCHEMA_VERSION + 1}"):
        transfer.check_pages(conn, path)
    path = _altered(_pages_export(home, tmp_path, "cols.sqlite"), "ALTER TABLE harptabs_artists ADD COLUMN x TEXT")
    with pytest.raises(transfer.OtherVersion, match="harptabs_artists has the columns"):
        transfer.check_pages(conn, path)
    path = _altered(_pages_export(home, tmp_path, "generated.sqlite"),
                    "ALTER TABLE harptabs_artists ADD COLUMN y TEXT GENERATED ALWAYS AS (upper(name)) VIRTUAL")
    with pytest.raises(transfer.OtherVersion, match="harptabs_artists has the columns.*y"):
        transfer.check_pages(conn, path)
    path = _altered(_pages_export(home, tmp_path, "more.sqlite"), "CREATE TABLE songs (id INTEGER)")
    with pytest.raises(transfer.TransferError, match="holds the tables .*songs"):
        transfer.check_pages(conn, path)


@pytest.mark.parametrize("sql", [
    "CREATE VIEW sneaky AS SELECT 1",
    "CREATE TRIGGER t AFTER INSERT ON kv BEGIN SELECT 1; END",
    "CREATE INDEX lookups ON kv (value)",
    "CREATE VIRTUAL TABLE words USING fts5(word)",
])
def test_a_merge_refuses_a_file_that_holds_more_than_tables_and_changes_nothing(home, conn, tmp_path, sql):
    full(home)
    path = _altered(export(home, tmp_path), sql)
    before = snapshot(conn)

    with pytest.raises(transfer.TransferError, match="an index export of caracole's holds tables alone"):
        merge(conn, path, state=tmp_path / "state")
    with pytest.raises(transfer.TransferError, match="holds tables alone"):
        transfer.check_pages(conn, path)

    assert snapshot(conn) == before
    assert backup.backups(tmp_path / "state") == []


ENDLESS = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT 'format' AS key, i AS value FROM n"


def refused_within(seconds: float, call) -> BaseException | None:
    """What ``call()`` raised, once it ended within ``seconds``; a call still running then fails the test (its
    thread a daemon, so a hung read never holds the process up)."""
    import threading

    raised: list[BaseException | None] = []

    def run() -> None:
        try:
            call()
        except BaseException as e:  # noqa: BLE001 (handed back to the test)
            raised.append(e)
        else:
            raised.append(None)

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(seconds)
    assert not worker.is_alive(), f"still reading the file after {seconds} s"
    return raised[0]


@pytest.mark.parametrize("sql", [
    # META itself a view over an endless query: refused before it is read.
    [f"DROP TABLE {transfer.META}", f"CREATE VIEW {transfer.META} AS {ENDLESS}"],
    # a table a merge reads made such a view: refused before any table is read.
    ["DROP TABLE gtptabs_index", f"CREATE VIEW gtptabs_index AS {ENDLESS}"],
])
def test_a_file_whose_views_never_end_is_refused_promptly_never_read(home, conn, tmp_path, sql):
    full(home)
    path = _altered(export(home, tmp_path), *sql)
    before = snapshot(conn)

    def in_its_thread(act):  # a connection of the calling thread's own, as sqlite3 asks
        def call() -> None:
            mine = db.connect(tmp_path / "state" / "caracole.sqlite")
            try:
                act(mine)
            finally:
                mine.close()
        return call

    for act in (lambda c: merge(c, path, state=tmp_path / "state"), lambda c: transfer.check_pages(c, path)):
        e = refused_within(10, in_its_thread(act))
        assert isinstance(e, transfer.TransferError) and "holds tables alone" in str(e), e

    assert snapshot(conn) == before
    assert backup.backups(tmp_path / "state") == []


def test_a_merge_trusts_no_function_of_the_files_schema_and_leaves_the_connection_as_it_was(home, conn, tmp_path):
    full(home)
    path = export(home, tmp_path)
    seen = []
    conn.set_trace_callback(lambda sql: seen.append(sql) if "trusted_schema" in sql else None)
    try:
        merge(conn, path, state=tmp_path / "state")
    finally:
        conn.set_trace_callback(None)
    assert "PRAGMA trusted_schema = OFF" in seen
    assert conn.execute("PRAGMA trusted_schema").fetchone()[0] == 1  # as it was before


# --- merge: round trips --------------------------------------------------------------------------------------------

TABLES = {
    "ug": ("ug_index", "ug_artist_tabs", "ug_directory"),
    "lacuerda": ("lacuerda_index",),
    "gtptabs": ("gtptabs_index",),
    "musescore": ("musescore_index",),
    "harptabs": ("harptabs_index", "harptabs_artists", "harptabs_artist_tabs"),
    "gametabs": ("gametabs_index", "gametabs_games", "gametabs_game_tabs"),
    "ireal": ("ireal_index", "ireal_threads", "ireal_charts"),
}


@pytest.mark.parametrize("site", SITES)
def test_an_empty_database_takes_a_sites_whole_index_and_a_second_merge_changes_nothing(home, conn, tmp_path, site):
    full(home)
    path = export(home, tmp_path, [site])

    merged = merge(conn, path, state=tmp_path / "state")

    [done] = merged.sites
    assert done.site == site and done.changed
    for table in TABLES[site]:
        assert rows(conn, table) == rows(home, table), table
    for key in transfer.SITES[site].kv:
        assert kv(conn, key) == kv(home, key), key
    assert merged.backup is not None and merged.backup.name.endswith("-before-merge.sqlite")
    before = {t: rows(conn, t) for t in TABLES[site]}

    again = merge(conn, path, state=tmp_path / "state")

    assert not again.changed and again.backup is None
    assert {t: rows(conn, t) for t in TABLES[site]} == before
    assert len(backup.backups(tmp_path / "state")) == 1


def test_every_site_at_once(home, conn, tmp_path):
    full(home)
    merged = merge(conn, export(home, tmp_path), state=tmp_path / "state")
    assert [s.site for s in merged.sites] == list(SITES) and merged.changed
    for tables in TABLES.values():
        for table in tables:
            assert rows(conn, table) == rows(home, table), table


# --- merge: what was read more recently wins ---------------------------------------------------------------------


def test_gametabs_takes_each_game_page_read_more_recently_and_keeps_the_rest(home, conn, tmp_path):
    game_page(home, "tabs/actraiser", ["Fillmore", "Bloodpool", "Kasandora"], LATE)  # read again since
    game_page(conn, "tabs/actraiser", ["Fillmore"], EARLY)
    game_page(home, "tabs/ys", ["Feena"], EARLY)  # read earlier than the database's
    game_page(conn, "tabs/ys", ["Feena", "First Step Towards Wars"], LATE)
    game_page(conn, "tabs/hollow-knight", ["Resting Grounds"], EARLY)  # the database's alone
    game_page(home, "tabs/celeste", ["Resurrections"], EARLY)  # the file's alone

    merged = merge(conn, export(home, tmp_path, ["gametabs"]), state=tmp_path / "state")

    titles = {page: sorted(r[0] for r in conn.execute("SELECT title FROM gametabs_game_tabs WHERE page = ?", (page,)))
              for page in ("tabs/actraiser", "tabs/ys", "tabs/hollow-knight", "tabs/celeste")}
    assert titles == {"tabs/actraiser": ["Bloodpool", "Fillmore", "Kasandora"],
                      "tabs/ys": ["Feena", "First Step Towards Wars"],
                      "tabs/hollow-knight": ["Resting Grounds"], "tabs/celeste": ["Resurrections"]}
    read = dict(conn.execute("SELECT path, read_at FROM gametabs_games"))
    assert read == {"tabs/actraiser": "2026-10-28T03:30:00Z", "tabs/ys": "2026-10-28T03:30:00Z",
                    "tabs/hollow-knight": "2026-10-19T03:30:00Z", "tabs/celeste": "2026-10-19T03:30:00Z"}
    [done] = merged.sites
    assert ("game page", 2) in done.taken
    assert done.rows["gametabs_game_tabs"] == (4, 7)


GROOVE = "threads/groove-merchant-thad-jones.9518/"
MISTY = "threads/misty-erroll-garner.10/"
STANDARDS = "threads/jazz-1460-standards.12753/"


def test_ireal_takes_each_thread_page_read_more_recently_and_its_forums_rounds_never_back(home, conn, tmp_path):
    ireal_page(home, GROOVE, ["Groove Merchant", "A Child Is Born"], LATE)  # read again since
    ireal_page(conn, GROOVE, ["Groove Merchant"], EARLY)
    ireal_page(home, MISTY, ["Misty"], EARLY, composer="Garner Erroll")  # read earlier than the database's
    ireal_page(conn, MISTY, ["Misty", "Misty (2)"], LATE, composer="Garner Erroll")
    ireal_page(home, STANDARDS, ["Autumn Leaves", "Blue Bossa"], EARLY)  # the file's alone
    ireal_forum(home, "forums/jazz.6/", [STANDARDS], LATE)  # read later in the file
    ireal_forum(conn, "forums/gypsy.9/", [], LATE)  # the database's alone
    ireal_forum(home, "forums/gypsy.9/", ["threads/x.1/"], EARLY)  # read earlier in the file: the database's stays

    merged = merge(conn, export(home, tmp_path, ["ireal"]), state=tmp_path / "state")

    titles = {page: sorted(t for (t,) in conn.execute("SELECT title FROM ireal_charts WHERE page = ?", (page,)))
              for page in (GROOVE, MISTY, STANDARDS)}
    assert titles == {GROOVE: ["A Child Is Born", "Groove Merchant"], MISTY: ["Misty", "Misty (2)"],
                      STANDARDS: ["Autumn Leaves", "Blue Bossa"]}
    assert dict(conn.execute("SELECT path, read_at FROM ireal_threads")) == {
        GROOVE: "2026-10-28T03:30:00Z", MISTY: "2026-10-28T03:30:00Z", STANDARDS: "2026-10-19T03:30:00Z"}
    forums = db.kv_get_json(conn, ireal_index.FORUMS_KEY)
    assert forums == {"forums/gypsy.9/": {"read_at": "2026-10-28T03:30:00Z", "sticky": []},
                      "forums/jazz.6/": {"read_at": "2026-10-28T03:30:00Z", "sticky": [STANDARDS]}}
    [done] = merged.sites
    assert done.taken == [("thread page", 2)] and done.records == ["its playlist forums"]
    assert done.rows["ireal_charts"] == (3, 6)
    assert kv(conn, ireal_index.KEYS_KEY) == str(normalize.KEY_VERSION)  # its charts' keys made current
    assert not merge(conn, export(home, tmp_path, ["ireal"], name="again.sqlite"), state=tmp_path / "state").changed


def test_an_ireal_sitemap_read_more_recently_replaces_its_threads_and_a_thread_gone_since_loses_its_charts(
        home, conn, tmp_path):
    sitemap(home, ireal_fetch.SITE, "sitemap-1", [f"{IREAL}{GROOVE}", f"{IREAL}{MISTY}"], LATE)
    sitemap(conn, ireal_fetch.SITE, "sitemap-1", [f"{IREAL}{GROOVE}"], EARLY)
    ireal_page(conn, GROOVE, ["Groove Merchant"], EARLY)
    ireal_index.store_gone(home, GROOVE, LATE)  # answered 404 when read again

    merge(conn, export(home, tmp_path, ["ireal"]), state=tmp_path / "state")

    assert [p for (p,) in conn.execute("SELECT path FROM ireal_index ORDER BY path")] == [GROOVE, MISTY]
    assert rows(conn, "ireal_threads") == [(GROOVE, 9518, "", "", 0, "2026-10-28T03:30:00Z")]
    assert rows(conn, "ireal_charts") == []


def test_an_export_of_an_ireal_thread_page_a_lookup_read(home, conn, tmp_path):
    full(home)
    path = transfer.export(home, tmp_path / "thread.sqlite", now=NOW, pages={"ireal": [GROOVE]}).path
    got = exported_rows(path)
    assert got["ireal_index"] == [] and [r[0] for r in got["ireal_threads"]] == [GROOVE]
    assert sorted(r[3] for r in got["ireal_charts"]) == ["A Child Is Born", "Groove Merchant"]
    assert [r[0] for r in got["kv"]] == ["ireal:charts:keys"]  # how its rows are keyed, never its sitemaps' record
    assert transfer.check_pages(conn, path) == ("ireal",)
    merged = merge(conn, path, state=tmp_path / "state")
    assert merged.sites[0].taken == [("thread page", 1)]
    assert rows(conn, "ireal_index") == [] and kv(conn, ireal_fetch.SITE.sitemaps_key) is None


def _before_ireal(monkeypatch) -> None:
    """This caracole as an older one was, before iReal Pro's index crossed: its sites and pages without it."""
    monkeypatch.setattr(transfer, "SITES", {k: v for k, v in transfer.SITES.items() if k != "ireal"})
    monkeypatch.setattr(transfer, "PAGES", {k: v for k, v in transfer.PAGES.items() if k != "ireal"})


def test_a_caracole_that_knows_no_ireal_index_merges_a_file_that_holds_it_passing_its_tables_over(
        home, conn, tmp_path, monkeypatch):
    # Old and new together: an older caracole (and the phone's 1.0.1, whose merge reads a file's sites alike: core.index
    # IndexTransfer's mergedSites) takes every site it knows of a file that lists one more, and leaves its tables.
    full(home)
    path = export(home, tmp_path)
    _before_ireal(monkeypatch)

    merged = merge(conn, path, state=tmp_path / "state")

    assert [s.site for s in merged.sites] == list(SITES[:-1]) and merged.changed
    assert rows(conn, "ireal_index") == [] and rows(conn, "ireal_charts") == []
    assert kv(conn, ireal_fetch.SITE.sitemaps_key) is None


def test_an_older_computer_refuses_a_file_of_pages_that_holds_ireal_whose_pages_the_phone_sends_it_none_of(
        home, conn, tmp_path, monkeypatch):
    # Why the phone gives iReal Pro's pages only to a computer whose count names the site (core.sync's push): an
    # older one's check_pages refuses the whole file for its tables.
    full(home)
    path = transfer.export(home, tmp_path / "thread.sqlite", now=NOW,
                           pages={"ireal": [GROOVE], "gametabs": ["tabs/actraiser"]}).path
    _before_ireal(monkeypatch)
    with pytest.raises(transfer.TransferError, match="holds the tables"):
        transfer.check_pages(conn, path)
    without = transfer.export(home, tmp_path / "games.sqlite", now=NOW, pages={"gametabs": ["tabs/actraiser"]}).path
    assert transfer.check_pages(conn, without) == ("gametabs",)


def test_newest_of_an_older_caracoles_export_holding_no_ireal_tables_leaves_ireal_out(home, tmp_path):
    full(home)
    path = export(home, tmp_path)
    with closing(sqlite3.connect(path)) as out:
        for table in transfer.SITES["ireal"].tables:
            out.execute(f"DROP TABLE {table}")
        out.commit()
    with closing(sqlite3.connect(path)) as file:
        newest = transfer.newest(file)
    assert "ireal" not in newest and list(newest) == list(SITES[:-1])


def test_a_public_copy_keeps_irealpros_index_whole(home, tmp_path):
    full(home)
    exported = transfer.export(home, tmp_path / "public.sqlite", now=NOW, omit=transfer.PUBLIC_OMIT)
    assert {t: exported.rows[t] for t in TABLES["ireal"]} == {t: len(rows(home, t)) for t in TABLES["ireal"]}


def test_a_page_gone_since_is_gone_from_the_database_too(home, conn, tmp_path):
    game_page(conn, "tabs/actraiser", ["Fillmore"], EARLY)
    gametabs_index.store_gone(home, "tabs/actraiser", LATE)  # answered 404 when read again

    merge(conn, export(home, tmp_path, ["gametabs"]), state=tmp_path / "state")

    assert [tuple(r) for r in conn.execute("SELECT name FROM gametabs_games")] == [("",)]
    assert rows(conn, "gametabs_game_tabs") == []


def test_harptabs_takes_each_artist_page_read_more_recently(home, conn, tmp_path):
    harp_page(home, "artist/1178/billy-joel", ["Piano Man", "Honesty", "Vienna"], LATE)
    harp_page(conn, "artist/1178/billy-joel", ["Piano Man"], EARLY)
    harp_page(conn, "artist/9/bob-dylan", ["Blowin' in the Wind"], LATE)
    harp_page(home, "artist/9/bob-dylan", [], EARLY)

    merged = merge(conn, export(home, tmp_path, ["harptabs"]), state=tmp_path / "state")

    assert merged.sites[0].checked == 0  # no sitemap taken: no row of its sitemaps' table read
    titles = dict(conn.execute("SELECT artist, group_concat(title, '|') FROM (SELECT * FROM harptabs_artist_tabs "
                               "ORDER BY place) GROUP BY artist"))
    assert titles == {"artist/1178/billy-joel": "Piano Man|Honesty|Vienna", "artist/9/bob-dylan": "Blowin' in the Wind"}


def test_a_sitemap_read_more_recently_replaces_its_rows_and_the_others_stay(home, conn, tmp_path):
    site = gtptabs_fetch.SITE
    sitemap(home, site, "sitemap-tabs-1.xml", ["https://gtptabs.com/tabs/2/blur.html",
                                               "https://gtptabs.com/tabs/2/blur/beetlebum.html"], LATE)
    sitemap(conn, site, "sitemap-tabs-1.xml", ["https://gtptabs.com/tabs/2/blur.html"], EARLY)
    sitemap(home, site, "sitemap-tabs-2.xml", ["https://gtptabs.com/tabs/3/oasis.html"], EARLY)
    sitemap(conn, site, "sitemap-tabs-2.xml", ["https://gtptabs.com/tabs/3/oasis.html",
                                               "https://gtptabs.com/tabs/3/oasis/wonderwall.html"], LATE)
    sitemap(conn, site, "sitemap-tabs-3.xml", ["https://gtptabs.com/tabs/4/pulp.html"], EARLY)
    db.kv_set(conn, site.complete_key, "2026-10-19T03:30:00Z")
    db.kv_set(home, site.complete_key, "2026-10-28T03:30:00Z")

    merged = merge(conn, export(home, tmp_path, ["gtptabs"]), state=tmp_path / "state")

    paths = {r[0] for r in conn.execute("SELECT path FROM gtptabs_index")}
    assert paths == {"tabs/2/blur.html", "tabs/2/blur/beetlebum.html", "tabs/3/oasis.html",
                     "tabs/3/oasis/wonderwall.html", "tabs/4/pulp.html"}
    records = site_index.sitemaps(conn, site)
    assert records["sitemap-tabs-1.xml"]["etag"] == '"sitemap-tabs-1.xml-28"'
    assert records["sitemap-tabs-2.xml"]["etag"] == '"sitemap-tabs-2.xml-28"'
    assert set(records) == {"sitemap-tabs-1.xml", "sitemap-tabs-2.xml", "sitemap-tabs-3.xml"}
    assert kv(conn, site.complete_key) == "2026-10-28T03:30:00Z"
    assert ("sitemap", 1) in merged.sites[0].taken
    assert merged.sites[0].checked == 2  # the rows of the one sitemap taken, read from the file
    assert merged.sites[0].rows["gtptabs_index"] == (4, 5)


def rechecked(conn, site: site_index.Site, name: str, at: datetime) -> None:
    """A sitemap found unchanged (a 304) at its re-check: only its record's ``checked_at`` moves (site_index.py)."""
    site_index._record(conn, site, name, {**site_index.sitemaps(conn, site)[name], "checked_at": db_stamp(at)})


def test_a_sitemap_rechecked_and_found_unchanged_moves_its_record_alone_and_is_no_site_taken(home, conn, tmp_path):
    from caracole.commands.peer import _taken_entries

    site = gtptabs_fetch.SITE
    locs = [f"https://gtptabs.com/tabs/2/blur/song-{i}.html" for i in range(1, 51)]
    sitemap(home, site, "sitemap-tabs-1.xml", locs, EARLY)
    merge(conn, export(home, tmp_path, ["gtptabs"], name="first.sqlite"), state=tmp_path / "state")
    before = rows(conn, "gtptabs_index")
    rechecked(home, site, "sitemap-tabs-1.xml", LATE)
    path = export(home, tmp_path, ["gtptabs"], name="week.sqlite")
    changes = conn.total_changes

    merged, told = told_merge(conn, path, state=tmp_path / "state")

    assert conn.total_changes - changes == 1  # its record alone: no row deleted or inserted
    assert rows(conn, "gtptabs_index") == before
    assert site_index.sitemaps(conn, site) == site_index.sitemaps(home, site)  # the record moved on
    done = merged.sites[0]
    assert (done.taken, done.checked, done.rows["gtptabs_index"]) == ([], 0, (50, 50))
    assert done.records == ["sitemaps found unchanged"]
    assert ("gtptabs", "sitemap", 0, 1) not in told  # no action told for it
    assert _taken_entries(merged, {}) == []  # no site of a sync's report
    assert not merge(conn, path, state=tmp_path / "state").changed  # and a second merge writes nothing


@pytest.mark.parametrize("change", ["etag", "last_modified", "rows", "keys", "no validators", "older record"])
def test_a_sitemap_whose_record_differs_beside_its_time_is_taken_as_before(home, conn, tmp_path, change):
    site = gtptabs_fetch.SITE
    sitemap(home, site, "sitemap-tabs-1.xml", ["https://gtptabs.com/tabs/2/blur.html"], EARLY)
    merge(conn, export(home, tmp_path, ["gtptabs"], name="first.sqlite"), state=tmp_path / "state")
    entry = {**site_index.sitemaps(conn, site)["sitemap-tabs-1.xml"], "checked_at": db_stamp(LATE)}
    if change == "no validators":  # a site that sends none: a re-read with the same count may hold other rows
        site_index._record(conn, site, "sitemap-tabs-1.xml", {**entry, "etag": None, "checked_at": db_stamp(EARLY)})
        entry = {**entry, "etag": None}
    elif change == "older record":  # a record written without a field the other side's has
        entry.pop("keys")
    else:
        entry[change] = {"etag": '"other"', "last_modified": "Wed, 28 Oct 2026 03:30:00 GMT", "rows": 2,
                         "keys": normalize.KEY_VERSION - 1}[change]
    site_index._record(home, site, "sitemap-tabs-1.xml", entry)

    merged = merge(conn, export(home, tmp_path, ["gtptabs"], name="week.sqlite"), state=tmp_path / "state")

    assert merged.sites[0].taken == [("sitemap", 1)] and merged.sites[0].checked == 1
    assert site_index.sitemaps(conn, site)["sitemap-tabs-1.xml"] == entry


def test_ug_takes_each_sitemap_indexed_more_recently_and_marks_the_songs_its_new_tabs_are_for(home, conn, tmp_path):
    from caracole.songs import get_song, update_song

    ug_sitemap(conn, "1", ["radiohead/creep-chords-4169"], EARLY)
    ug_sitemap(conn, "last", ["blur/song-2-chords-1001"], LATE)
    ug_listed(conn, ["1", "last"], EARLY, built=False)
    ug_sitemap(home, "1", ["radiohead/creep-chords-4169", "radiohead/creep-chords-5000"], LATE)
    ug_sitemap(home, "last", ["blur/song-2-chords-1001", "blur/beetlebum-chords-1002"], EARLY)
    ug_sitemap(home, "2", ["oasis/wonderwall-chords-27596"], LATE)
    ug_listed(home, ["1", "2", "last"], LATE)
    song = add_song(conn, "Radiohead", "Creep")
    update_song(conn, song.id, match_decision="accept", match_artist_key="radiohead", match_song_key="creep",
                ug_dirty=False)

    merged = merge(conn, export(home, tmp_path, ["ug"]), state=tmp_path / "state")

    assert {r[0] for r in conn.execute("SELECT tab_id FROM ug_index")} == {4169, 5000, 1001, 27596}  # not 1002
    assert get_song(conn, song.id).ug_dirty  # a new tab of its song: fetched again
    records = ug_index._indexed(conn)
    assert records["1"]["indexed_at"] == records["2"]["indexed_at"] == "2026-10-28T03:30:00Z"
    assert records["last"]["indexed_at"] == "2026-10-28T03:30:00Z"  # the database's own
    assert kv(conn, ug_index.BUILT_KEY) == "2026-10-28T03:30:00Z"
    assert db.kv_get_json(conn, ug_index.LISTED_KEY) == ["1", "2", "last"]
    assert ug_index.index_state(conn) == "complete"
    assert ("sitemap", 2) in merged.sites[0].taken
    assert merged.sites[0].checked == 3  # the rows of sitemaps 1 and 2, read from the file
    # Its search tables follow the rows, by their triggers.
    assert conn.execute("SELECT 1 FROM ug_artists WHERE artist_key = 'oasis'").fetchone() is not None


def test_a_tab_the_file_names_anew_in_words_the_database_knows_is_merged(home, conn, tmp_path):
    ug_sitemap(conn, "1", ["blur/hello-world-chords-1", "blur/moon-chords-2"], EARLY)
    ug_listed(conn, ["1"], EARLY)
    ug_sitemap(home, "1", ["blur/hello-moon-chords-1", "blur/moon-chords-2"], LATE)
    ug_listed(home, ["1"], LATE)

    merge(conn, export(home, tmp_path, ["ug"]), state=tmp_path / "state")

    assert [r[2] for r in rows(conn, "ug_index")] == ["hello-moon", "moon"]


def test_ug_artist_pages_tabs_are_taken_where_read_more_recently(home, conn, tmp_path):
    page = "https://www.ultimate-guitar.com/artist/634073"
    artist_tab(conn, page, 2001, "Banma", EARLY)
    artist_tab(home, page, 2001, "斑马 斑马", LATE)
    artist_tab(conn, page, 2002, "Ai Ni", LATE)
    artist_tab(home, page, 2002, "old name", EARLY)
    artist_tab(home, page, 2003, "Moscow", EARLY)

    merge(conn, export(home, tmp_path, ["ug"]), state=tmp_path / "state")

    assert dict(conn.execute("SELECT tab_id, title FROM ug_artist_tabs")) == {2001: "斑马 斑马", 2002: "Ai Ni",
                                                                             2003: "Moscow"}


def test_lacuerda_takes_listing_pages_read_more_recently_and_the_artist_pages_it_lacks(home, conn, tmp_path):
    listing(home, "tabs/e/index0.html", [("estopa", "Estopa"), ("el_canto_del_loco", "El Canto del Loco")], LATE)
    listing(conn, "tabs/e/index0.html", [("estopa", "Estopa")], EARLY)
    listing(home, "tabs/m/index0.html", [("mana", "Maná")], EARLY)
    listing(conn, "tabs/m/index0.html", [("mana", "Maná"), ("mecano", "Mecano")], LATE)
    artist_songs(home, "estopa", "Estopa", ["Como Camarón", "Vino Tinto"])
    artist_songs(conn, "mana", "Maná", ["Rayando el Sol"])
    artist_songs(home, "mana", "Maná", ["Oye Mi Amor"])  # no time to tell which is newer: the database's stays
    lacuerda_index.store_search(home, SearchAnswer(songs=(SearchSong("bunbury", "Enrique Bunbury", LCSong(
        "lady_blue", "Lady Blue", "RA", (1,))),)))

    merged = merge(conn, export(home, tmp_path, ["lacuerda"]), state=tmp_path / "state")

    assert merged.sites[0].checked == 6  # a listing page's 2 rows, an artist page's 2, its search's 2
    by_page: dict[str, set[str]] = {}
    for path, page in conn.execute("SELECT path, page FROM lacuerda_index"):
        by_page.setdefault(page, set()).add(path)
    assert by_page == {
        "tabs/e/index0.html": {"estopa/", "el_canto_del_loco/"},
        "tabs/m/index0.html": {"mana/", "mecano/"},
        "estopa/": {"estopa/como_camaron", "estopa/vino_tinto"},
        "mana/": {"mana/rayando_el_sol"},
        lacuerda_index.SEARCH_PAGE: {"bunbury/lady_blue", "bunbury/"},
    }


# --- keys ----------------------------------------------------------------------------------------------------------


def test_rows_keyed_by_another_caracole_are_keyed_again(home, conn, tmp_path):
    game_page(home, "tabs/actraiser", ["Fillmore"], LATE)
    home.execute("UPDATE gametabs_game_tabs SET title_key = 'keyed-the-old-way'")
    db.kv_set(home, gametabs_index.KEYS_KEY, "0")

    merge(conn, export(home, tmp_path, ["gametabs"]), state=tmp_path / "state")

    assert [tuple(r) for r in conn.execute("SELECT title_key FROM gametabs_game_tabs")] == [("fillmore",)]
    assert kv(conn, gametabs_index.KEYS_KEY) == str(normalize.KEY_VERSION)


# --- what is refused -------------------------------------------------------------------------------------------------


def snapshot(conn) -> list:
    return [rows(conn, t) for tables in TABLES.values() for t in tables] + [rows(conn, "kv")]


def test_a_file_of_another_schema_is_refused_and_nothing_changes(home, conn, tmp_path):
    full(home)
    path = export(home, tmp_path)
    out = sqlite3.connect(path)
    out.execute(f"UPDATE {transfer.META} SET value = ? WHERE key = 'schema'", (str(db.SCHEMA_VERSION + 1),))
    out.commit()
    out.close()
    before = snapshot(conn)

    with pytest.raises(transfer.TransferError, match=f"schema version {db.SCHEMA_VERSION + 1}"):
        merge(conn, path, state=tmp_path / "state")

    assert snapshot(conn) == before
    assert backup.backups(tmp_path / "state") == []


def test_a_table_whose_columns_differ_is_refused_and_nothing_changes(home, conn, tmp_path):
    full(home)
    path = export(home, tmp_path)
    out = sqlite3.connect(path)
    out.execute("ALTER TABLE gametabs_games ADD COLUMN platform TEXT")
    out.commit()
    out.close()
    before = snapshot(conn)

    with pytest.raises(transfer.TransferError, match="gametabs_games.*platform"):
        merge(conn, path, state=tmp_path / "state")

    assert snapshot(conn) == before
    assert backup.backups(tmp_path / "state") == []


def test_a_file_that_is_no_export_is_refused(conn, tmp_path):
    other = tmp_path / "other.sqlite"
    sqlite3.connect(other).close()
    with pytest.raises(transfer.TransferError, match="no index export"):
        merge(conn, other, state=tmp_path / "state")
    junk = tmp_path / "junk.sqlite"
    junk.write_bytes(b"not a database, not at all" * 100)
    with pytest.raises(transfer.TransferError, match="no index export"):
        merge(conn, junk, state=tmp_path / "state")
    with pytest.raises(transfer.TransferError, match="no such file"):
        merge(conn, tmp_path / "missing.sqlite", state=tmp_path / "state")


def test_a_site_the_file_lacks_is_refused(home, conn, tmp_path):
    path = export(home, tmp_path, ["gametabs"])
    with pytest.raises(transfer.TransferError, match="holds no harptabs index.*gametabs"):
        merge(conn, path, ["harptabs"], state=tmp_path / "state")


def test_merging_some_sites_of_a_file(home, conn, tmp_path):
    full(home)
    merged = merge(conn, export(home, tmp_path), ["harptabs"], state=tmp_path / "state")
    assert [s.site for s in merged.sites] == ["harptabs"]
    assert rows(conn, "harptabs_artists") == rows(home, "harptabs_artists")
    assert rows(conn, "gametabs_games") == []


# --- merge: its progress, and UG's sitemap rows a chunk at a time ---------------------------------------------------


def told_merge(conn, path, sites=None, state=None, told=None):
    """A merge, with what it told as it went (into ``told``): each progress call as a tuple, the backup as
    "backup"."""
    told = [] if told is None else told
    merged = transfer.merge(conn, path, sites, state_dir=state, now=NOW,
                            progress=lambda site, action, done, total: told.append((site, action, done, total)),
                            backing_up=lambda: told.append("backup"))
    return merged, told


def test_a_merge_tells_before_planning_the_backup_each_site_each_action_and_each_chunk_of_ugs_sitemap_rows(
        home, conn, tmp_path, monkeypatch):
    monkeypatch.setattr(transfer, "UG_CHUNK", 2)
    ug_sitemap(home, "1", ["radiohead/creep-chords-4169", "radiohead/creep-chords-5000", "oasis/live-forever-chords-3"],
               LATE)
    ug_sitemap(home, "last", ["blur/song-2-chords-1001", "blur/beetlebum-chords-1002"], LATE)
    ug_listed(home, ["1", "last"], LATE)
    artist_tab(home, SONG_DONGYE, 2001, "斑马 斑马", LATE)
    harp_page(home, "artist/1178/billy-joel", ["Piano Man", "Honesty"], LATE)
    path = export(home, tmp_path, ["ug", "harptabs"])

    merged, told = told_merge(conn, path, state=tmp_path / "state")

    assert told == [
        ("", transfer.PLANNING, 0, 2),
        "backup",
        ("ug", "", 0, 2),
        ("ug", "sitemap", 0, 2),
        ("ug", transfer.UG_TABS, 2, 5), ("ug", transfer.UG_TABS, 4, 5), ("ug", transfer.UG_TABS, 5, 5),
        ("ug", "tab of its artist pages", 0, 1),
        ("harptabs", "", 1, 2),
        ("harptabs", "artist page", 0, 1),
    ]
    assert merged.changed and rows(conn, "ug_index") == rows(home, "ug_index")


def test_a_merges_words_say_each_step_and_a_syncs_say_what_is_newer_of_a_site_this_side_holds():
    words = transfer.MergeWords()
    assert [words("", transfer.PLANNING, 0, 2), words("ug", "", 0, 2), words("ug", "sitemap", 0, 41),
            words("ug", transfer.UG_TABS, 600_000, 1_367_059), words("harptabs", "artist page", 0, 1)] == [
        "Comparing with this database's catalogues", "Ultimate Guitar", "Ultimate Guitar · 41 sitemaps",
        "Ultimate Guitar · 41 sitemaps · 600,000 of 1,367,059 tabs", "harptabs.com · 1 artist page"]
    # A sync's, of the sites this side held rows of before it: what is newer there, and the rows checked; a site it
    # held none of as any merge says it.
    words = transfer.MergeWords(held={"ug"}, there="on the other side")
    assert [words("ug", "", 0, 2), words("ug", "sitemap", 0, 3), words("ug", transfer.UG_TABS, 50_000, 117_701),
            words("ug", "tab of its artist pages", 0, 12), words("gtptabs", "", 1, 2),
            words("gtptabs", "sitemap", 0, 1)] == [
        "Ultimate Guitar", "Ultimate Guitar · 3 sitemaps newer on the other side",
        "Ultimate Guitar · 3 sitemaps newer on the other side · 50,000 of 117,701 tabs checked",
        "Ultimate Guitar · 12 tabs of its artist pages newer on the other side", "gtptabs.com",
        "gtptabs.com · 1 sitemap"]


def test_held_is_the_sites_whose_first_table_holds_a_row(home):
    assert transfer.held(home) == set()
    sitemap(home, gtptabs_fetch.SITE, "sitemap-tabs-1.xml", ["https://gtptabs.com/tabs/2/blur.html"], EARLY)
    artist_tab(home, SONG_DONGYE, 2001, "斑马 斑马", EARLY)  # an artist page's tab: no row of UG's sitemaps
    assert transfer.held(home) == {"gtptabs"}


def test_a_merge_that_takes_nothing_tells_its_planning_alone(home, conn, tmp_path):
    full(home)
    path = export(home, tmp_path)
    merge(conn, path, state=tmp_path / "state")

    again, told = told_merge(conn, path, state=tmp_path / "state")

    assert not again.changed and told == [("", transfer.PLANNING, 0, len(SITES))]


def test_a_refused_merge_tells_nothing(home, conn, tmp_path):
    told: list = []
    with pytest.raises(transfer.TransferError):
        told_merge(conn, tmp_path / "gone.sqlite", state=tmp_path / "state", told=told)
    path = tmp_path / "no-export.sqlite"
    sqlite3.connect(path).close()
    with pytest.raises(transfer.TransferError):
        told_merge(conn, path, state=tmp_path / "state", told=told)
    assert told == []


@pytest.mark.parametrize("chunk", [1, 2, 3, 4, 7, 8])
def test_ugs_sitemap_rows_taken_a_chunk_at_a_time_leave_the_database_as_one_statement_does(
        home, tmp_path, monkeypatch, chunk):
    """The chunks go in tab_id order, as the one statement did, in the same savepoint: every table, its search
    tables, the songs marked and kv come out the same, row for row (8 rows: one chunk of 8, chunks that divide it
    and chunks that don't)."""
    from caracole import songs
    from caracole.songs import get_song, update_song

    monkeypatch.setattr(songs, "utc_now_iso", lambda: "2026-10-29T18:00:00Z")  # a song marked: one clock for both
    ug_sitemap(home, "1", ["radiohead/creep-chords-4169", "oasis/wonderwall-chords-27596", "blur/tender-chords-8"],
               LATE)
    ug_sitemap(home, "2", ["radiohead/creep-chords-5000", "oasis/live-forever-chords-3", "blur/song-2-chords-1001"],
               LATE)
    ug_sitemap(home, "last", ["radiohead/karma-police-chords-7", "oasis/wonderwall-intro-tabs-27597"], LATE)
    ug_listed(home, ["1", "2", "last"], LATE)
    path = export(home, tmp_path, ["ug"])

    def merged_with(size: int, name: str):
        live = database(tmp_path, name)
        ug_sitemap(live, "1", ["radiohead/creep-chords-4169", "blur/tender-acoustic-chords-8"], EARLY)  # renamed since
        ug_listed(live, ["1"], EARLY)
        song = add_song(live, "Oasis", "Wonderwall")
        update_song(live, song.id, match_decision="accept", match_artist_key="oasis", match_song_key="wonderwall",
                    ug_dirty=False)
        monkeypatch.setattr(transfer, "UG_CHUNK", size)
        merge(live, path, state=tmp_path / name / "state")
        tables = [r[0] for r in live.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        shadows = ("_data", "_idx", "_config", "_docsize", "_content")
        dumped = {t: [tuple(r) for r in live.execute(f"SELECT rowid, * FROM {t} ORDER BY rowid")]
                  for t in tables if not ("_fts" in t and t.endswith(shadows))}
        dumped["kv"] = [r for r in dumped["kv"] if r[1] != "sync:id"]
        found = {q: [r[0] for r in live.execute("SELECT rowid FROM ug_index_fts WHERE ug_index_fts MATCH ? "
                                                "ORDER BY rowid", (q,))]
                 for q in ("oasis", "wonderwall", "creep", "tender", "acoustic", "song")}
        live.execute("INSERT INTO ug_index_fts(ug_index_fts) VALUES ('integrity-check')")
        dirty = get_song(live, song.id).ug_dirty
        live.close()
        return dumped, found, dirty

    whole = merged_with(50_000, "whole")
    chunked = merged_with(chunk, f"chunked-{chunk}")

    assert chunked == whole
    assert whole[2] and whole[1]["acoustic"] == []  # a new tab of its song marked it; a row renamed took the file's


@pytest.mark.parametrize("chunk", [1, 2, 3])
def test_a_hand_made_file_repeating_a_tab_id_merges_a_chunk_at_a_time_as_one_statement_does(
        home, tmp_path, monkeypatch, chunk):
    """A file whose ug_index has no key of its own and holds a tab_id five times (made by hand, never by an export):
    its chunks count rows, not tab ids, so a chunk's end may fall past its last tab id; the rest is then one chunk,
    and the database comes out as one statement leaves it, never a TypeError half-way."""
    ug_sitemap(home, "1", ["radiohead/creep-chords-4169", "oasis/wonderwall-chords-27596", "blur/tender-chords-8"],
               LATE)
    ug_listed(home, ["1"], LATE)
    path = export(home, tmp_path, ["ug"])
    cols = "tab_id, artist_key, song_key, type, sitemap, first_seen, path"
    first = f"SELECT {cols} FROM ug_index WHERE tab_id = (SELECT MIN(tab_id) FROM ug_index)"
    f = sqlite3.connect(path)
    f.executescript(f"""
        CREATE TABLE loose (tab_id INTEGER, artist_key TEXT NOT NULL, song_key TEXT NOT NULL, type TEXT NOT NULL,
                            sitemap TEXT NOT NULL, first_seen TEXT NOT NULL, path TEXT NOT NULL DEFAULT '');
        INSERT INTO loose ({cols}) SELECT {cols} FROM ug_index ORDER BY tab_id;
        INSERT INTO loose ({cols}) {first};
        INSERT INTO loose ({cols}) {first};
        INSERT INTO loose ({cols}) {first};
        INSERT INTO loose ({cols}) {first};
        DROP TABLE ug_index;
        ALTER TABLE loose RENAME TO ug_index;
    """)
    assert f.execute("SELECT COUNT(*), COUNT(DISTINCT tab_id) FROM ug_index").fetchone() == (7, 3)
    f.close()

    def merged_with(size: int, name: str):
        live = database(tmp_path, name)
        monkeypatch.setattr(transfer, "UG_CHUNK", size)
        merge(live, path, state=tmp_path / name / "state")
        taken = rows(live, "ug_index"), kv(live, ug_index.LISTED_KEY)
        live.close()
        return taken

    whole = merged_with(50_000, "whole")
    assert len(whole[0]) == 3
    assert merged_with(chunk, f"chunked-{chunk}") == whole


def test_no_room_for_the_backup_no_merge(home, conn, tmp_path, monkeypatch):
    from types import SimpleNamespace

    full(home)
    path = export(home, tmp_path)
    monkeypatch.setattr(backup, "disk_usage", lambda p: SimpleNamespace(total=1, used=1, free=1))
    before = snapshot(conn)

    with pytest.raises(transfer.TransferError, match="no room"):
        merge(conn, path, state=tmp_path / "state")

    assert snapshot(conn) == before


# --- the commands --------------------------------------------------------------------------------------------------


def invoke(tmp_path, *args):
    from caracole.cli import build_app

    config = tmp_path / "caracole.toml"
    config.write_text(f'data_dir = "{tmp_path / "data"}"\n', encoding="utf-8")
    return CliRunner().invoke(build_app(), ["--config", str(config), "index", *args])


def test_the_commands_export_and_merge_and_say_what_changed(tmp_path, monkeypatch):
    monkeypatch.delenv("CARACOLE_CONFIG", raising=False)
    state = tmp_path / "data" / "state"
    state.mkdir(parents=True)
    source = db.connect(state / "caracole.sqlite")
    try:
        game_page(source, "tabs/actraiser", ["Fillmore", "Bloodpool"], LATE)
    finally:
        source.close()
    path = tmp_path / "out" / "indexes.sqlite"
    path.parent.mkdir()

    exported = invoke(tmp_path, "export", str(path), "--site", "gametabs")

    assert exported.exit_code == 0, exported.output
    assert exported.stdout.splitlines()[0].startswith(f"Exported gametabs.net's index to {path} (")
    assert "gametabs_game_tabs 2" in exported.stdout
    os.remove(state / "caracole.sqlite")
    for extra in ("-wal", "-shm"):
        (state / f"caracole.sqlite{extra}").unlink(missing_ok=True)

    merged = invoke(tmp_path, "merge", str(path))

    assert merged.exit_code == 0, merged.output
    lines = merged.stdout.splitlines()
    assert lines[0].startswith(f"Backed up the database to {state / 'backups'}/caracole-")
    assert lines[1] == f"Merged {path} into {state / 'caracole.sqlite'}:"
    assert lines[2] == ("  gametabs.net: 1 game page; gametabs_index 0 rows (unchanged), gametabs_games 0 → 1, "
                        "gametabs_game_tabs 0 → 2.")

    again = invoke(tmp_path, "merge", str(path))

    assert again.exit_code == 0, again.output
    assert again.stdout == (f"Nothing to merge: {state / 'caracole.sqlite'} holds everything {path} does, "
                            "read as recently.\n")


def test_the_merge_command_refuses_a_mismatch_with_status_2(tmp_path, monkeypatch):
    monkeypatch.delenv("CARACOLE_CONFIG", raising=False)
    other = tmp_path / "other.sqlite"
    sqlite3.connect(other).close()
    result = invoke(tmp_path, "merge", str(other))
    assert result.exit_code == 2
    assert "no index export" in result.stderr


def test_an_export_into_no_folder_is_refused(home, tmp_path):
    with pytest.raises(transfer.TransferError, match="is no folder"):
        transfer.export(home, tmp_path / "nowhere" / "indexes.sqlite", now=NOW)


# --- the newest read of each index (a sync's state document: peer_sync.state_document's "indexes") ----------------


def test_newest_is_each_sites_latest_read_of_its_rows_and_progress_records(home):
    assert transfer.newest(home) == {}
    full(home)
    early = "2026-10-19T03:30:00Z"
    assert transfer.newest(home) == {site: early for site in SITES}
    # Each kind of read moves its site's stamp on, and no other site's.
    late = "2026-10-28T03:30:00Z"
    artist_tab(home, "https://www.ultimate-guitar.com/artist/634073", 2002, "董小姐", LATE)  # an artist page's tabs
    harp_page(home, "artist/1178/billy-joel", ["Piano Man"], LATE)  # an artist page read again
    listing(home, "tabs/e/index1.html", [("el_canto_del_loco", "El Canto del Loco")], LATE)  # a listing page
    db.kv_set(home, gtptabs_fetch.SITE.complete_key, late)  # a site's sitemaps read whole
    assert transfer.newest(home) == {"ug": late, "lacuerda": late, "gtptabs": late, "musescore": early,
                                     "harptabs": late, "gametabs": early, "ireal": early}
    sitemap(home, musescore_fetch.SITE, "song-2", ["https://musescore.com/song/creep-1"], LATE)  # a sitemap read
    game_page(home, "tabs/actraiser", ["Fillmore"], LATE)  # a game page
    db.kv_set(home, ug_index.REFRESHED_KEY, "2026-10-29T03:30:00+00:00")  # any time stamps.parse reads
    assert transfer.newest(home) == {"ug": "2026-10-29T03:30:00Z", "lacuerda": late, "gtptabs": late,
                                     "musescore": late, "harptabs": late, "gametabs": late, "ireal": early}
    ireal_page(home, MISTY, ["Misty"], LATE)  # a thread page
    assert transfer.newest(home)["ireal"] == late
    ireal_forum(home, "forums/jazz.6/", [], datetime(2026, 10, 30, tzinfo=UTC))  # a playlist forum's page
    assert transfer.newest(home)["ireal"] == "2026-10-30T00:00:00Z"
    assert list(transfer.newest(home)) == list(SITES)


def test_tab_counts_are_the_rows_of_each_sites_first_table(home):
    assert transfer.tab_counts(home) == {site: 0 for site in SITES}
    full(home)
    counts = transfer.tab_counts(home)
    assert list(counts) == list(SITES)
    assert counts == {site: len(rows(home, transfer.SITES[site].tables[0])) for site in SITES}
    assert (counts["ug"], counts["harptabs"]) == (3, 2)  # UG's tabs of its sitemaps, never its artist pages'


def test_newest_reads_no_time_it_cant_and_names_no_site_with_none(home):
    db.kv_set(home, ug_index.BUILT_KEY, "not a time")
    db.kv_set(home, lacuerda_index.COMPLETE_KEY, "2026-10-19T03:30:00Z")
    db.kv_set_json(home, ug_index.SITEMAPS_KEY, {"1": {"indexed_at": None}, "2": "odd", "3": {"rows": 1}})
    assert transfer.newest(home) == {"lacuerda": "2026-10-19T03:30:00Z"}


def test_newest_agrees_with_what_a_merge_takes(home, conn, tmp_path):
    full(home)
    path = export(home, tmp_path)
    assert transfer.newest(conn) == {}
    merge(conn, path, state=tmp_path / "state")
    assert transfer.newest(conn) == transfer.newest(home)


def test_the_directory_takes_each_artist_seen_later_each_page_read_later_and_each_listing_further_on(home, conn,
                                                                                                    tmp_path):
    # The file saw Song Dongye later, read Кино's page, and read S whole; the database saw Simon & Garfunkel later,
    # holds an artist the file lacks, and is further on in T: each side's later, nothing lost.
    directory_page(home, "s", 1, 1, [(634073, "Song Dongye (宋冬野)", "", 43), (274, "Simon & Garfunkel",
                                                                             "simon_garfunkel", 600)], LATE)
    directory_page(home, "0-9", 1, 2, [(13472, "Кино", "", 411)], EARLY)
    home.execute("UPDATE ug_directory SET read_at = ?, read_tabs = 411 WHERE artist_id = 13472", (db_stamp(LATE),))
    directory_page(home, "t", 1, 9, [(90, "Toto", "toto", 300)], EARLY)
    directory_page(conn, "s", 1, 2, [(634073, "Song Dongye (宋冬野)", "", 40), (274, "Simon & Garfunkel",
                                                                             "simon_garfunkel", 673)], EARLY)
    conn.execute("UPDATE ug_directory SET seen_at = ? WHERE artist_id = 274", (db_stamp(NOW),))
    directory_page(conn, "0-9", 1, 2, [(13472, "Кино", "", 411), (7, "7 Seconds", "7_seconds", 9)], EARLY)
    directory_page(conn, "t", 1, 9, [(90, "Toto", "toto", 300)], EARLY)
    directory_page(conn, "t", 2, 9, [(91, "Tool", "tool", 200)], EARLY)

    merged = transfer.merge(conn, export(home, tmp_path, ["ug"]), state_dir=tmp_path / "state", now=NOW)

    [ug] = merged.sites
    assert ("artist of its directory", 1) in ug.taken and ("artist page read of its directory", 1) in ug.taken
    assert "its directory's listings" in ug.records
    held = {r[0]: r[1:] for r in conn.execute("SELECT artist_id, tabs, read_at FROM ug_directory")}
    assert held[634073] == (43, "") and held[274] == (673, "") and held[13472] == (411, db_stamp(LATE))
    assert 7 in held and 91 in held  # what the file lacks stays
    letters = directory.letters(conn)
    assert letters["s"].done == db_stamp(LATE) and letters["t"].next == 3  # S read whole there; T further on here
    again = transfer.merge(conn, export(home, tmp_path, ["ug"], name="again.sqlite"), state_dir=tmp_path / "state",
                           now=NOW)
    assert not again.changed


# --- a public export -----------------------------------------------------------------------------------------------


def seed_lacuerda(conn, rows_: list[tuple[str, str]]) -> None:
    """LaCuerda index rows ``(path, page)``."""
    for path, page in rows_:
        conn.execute("INSERT INTO lacuerda_index (path, artist_slug, artist, artist_key, title, title_key, songs, "
                     "versions, acordes, popular, page) VALUES (?, 'a', 'A', 'a', 'T', 't', 1, 1, 1, 1, ?)",
                     (path, page))


def test_a_public_export_holds_no_source_and_no_lacuerda_search_rows(home, tmp_path):
    seed_lacuerda(home, [("a/x", "a/"), ("b/y", "busca.php")])
    out = transfer.export(home, tmp_path / "p.sqlite", now=NOW, omit=transfer.PUBLIC_OMIT)
    f = sqlite3.connect(out.path)
    try:
        assert "source" not in dict(f.execute(f"SELECT key, value FROM {transfer.META}"))
        assert [r[0] for r in f.execute("SELECT path FROM lacuerda_index")] == ["a/x"]
    finally:
        f.close()
    assert out.rows["lacuerda_index"] == 1


def test_a_public_export_of_some_sites_skips_a_rule_for_a_table_it_doesnt_hold(home, tmp_path):
    out = transfer.export(home, tmp_path / "p.sqlite", ["ug"], now=NOW, omit=transfer.PUBLIC_OMIT)
    f = sqlite3.connect(out.path)
    try:
        assert "source" not in dict(f.execute(f"SELECT key, value FROM {transfer.META}"))
    finally:
        f.close()
    assert list(out.sites) == ["ug"]


def test_an_export_of_pages_omits_nothing(home, tmp_path):
    with pytest.raises(transfer.TransferError, match="omits nothing"):
        transfer.export(home, tmp_path / "p.sqlite", now=NOW, pages={"lacuerda": ["a/"]}, omit=transfer.PUBLIC_OMIT)


def test_a_public_export_merges_as_any_export(home, conn, tmp_path):
    seed_lacuerda(home, [("a/x", "a/")])
    out = transfer.export(home, tmp_path / "p.sqlite", now=NOW, omit=transfer.PUBLIC_OMIT)
    assert merge(conn, out.path, state=tmp_path / "state").sites


@pytest.mark.parametrize("sites", ["5", "null", '[["ug"]]', '"ug"', "{not json"])
def test_meta_sites_that_arent_a_list_of_names_are_refused_never_a_crash(home, conn, tmp_path, sites):
    path = _altered(_pages_export(home, tmp_path), f"UPDATE {transfer.META} SET value = ? WHERE key = 'sites'",
                    params=(sites,))
    with pytest.raises(transfer.TransferError, match="sites aren't a list of names"):
        transfer.check_pages(conn, path)
    with pytest.raises(transfer.TransferError, match="sites aren't a list of names"):
        merge(conn, path, state=tmp_path / "state")
