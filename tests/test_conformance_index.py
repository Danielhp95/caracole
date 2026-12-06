"""The index merge, for the phone: what ``index_transfer.merge`` takes of a ``caracole index export`` file into a
database, what ``index_transfer.newest`` says of a database's indexes, and how ``stamps.parse`` reads a time, written
for the Kotlin port's core.index (IndexTransfer, Stamps) to agree with.

**Runtime data**: tests/conformance/data/caracole/schema/fresh_kv.json, ``{"kv": {key: value}}``, the kv records a
freshly migrated caracole database holds once each site's index has made its keys current on its empty tables
(``index_transfer._current_keys`` of every site, as a merge runs it after taking a site): the keys records
(``ug:artist_tabs:keys``, ``ug:directory:keys``, ``lacuerda:index:keys``, ``harptabs:index:keys``, ``harptabs:artists:keys``,
``gametabs:games:keys``), by key. ``IndexTransfer.seedFresh`` puts them in a new phone database, so that its first
merge of an export this caracole made finds the keys records the export holds and re-keys nothing. iReal Pro's forum's
(``ireal:charts:keys``) is none of them: ireal_index.py writes it only once its index holds a chart, so a new
phone's first merge of the forum's charts makes their keys again whole (``fresh-after``'s ``STALE`` chart re-keyed).

**Fixtures** (``vectors/index/fixtures/<name>.jsonl``, helpers.corpus's format), each built with caracole's own
writers (test_index_transfer.py's: the indexes' own stores, at the times below), every stamp caracole writes as now
made ``BUILT``:

- ``full-export``: every site's index on the computer, as ``index_transfer.export`` writes it, a raw fixture (its
  ``CREATE`` lines, then its rows, its ``kv`` and ``caracole_export`` tables among them; ``source`` made a fixed
  path). Some pages and sitemaps read ``EARLY``, some ``LATE``; a record of odd times and numbers
  (``gtptabs:sitemaps``' ``sitemap-tabs-9.xml``: a time that isn't one, ``1.50``, an escaped ``é``); and one row of
  each re-keyed table whose keys no reading of its names gives (``STALE``), which a merge that re-keys nothing keeps.
- ``partial-export``: its gtptabs.com and MuseScore alone. ``rekey-export``: ``full-export`` made by an older
  normalizer: its ``keys`` (META) and its kv keys records ``"1"``, ``harptabs:index:keys`` absent (a merge goes by
  the kv records). ``schema-export``, ``format-export``: META's ``schema`` ``"14"``, ``format`` ``"2"``;
  ``columns-export``: ``gtptabs_index`` with a column more; ``nometa-export``: no ``caracole_export`` table.
  ``rechecked-export``: the sitemap sites of ``full-export`` as the next re-check left their records: some found
  unchanged (``checked_at`` alone moved: merged into ``phone-after``, their records move on and no row of theirs is
  written), the others differing beside it (an etag, no validators, a field lacking: taken), and LaCuerda's listing
  page of e found unchanged too (its record alone moves). ``records-export``: gtptabs.com alone, one sitemap of
  ``full-export`` re-checked and found unchanged: a merge that moves a record alone and backs nothing up.
- ``tonight-export``, ``newer-export``: the computer one night after ``full-export`` (``night``: two sitemaps read
  again, two found unchanged, pages read a page at a time), whole, and partial for ``phone-after``
  (``index_transfer.export(have=)``: its records, ``since`` ``full-export``'s time): merged into ``phone-after`` both
  end alike; ``uncut-export`` the same with no ``since`` (every page read a page at a time sent). ``lying-export``: ``newer-export`` saying it left out two sitemaps it holds otherwise, their rows gone (a
  merge reads neither as gone); ``unreadable-export``: its ``partial`` in no form a merge reads (refused).
- ``fresh-before``: a new phone database, ``fresh_kv.json`` seeded; ``unseeded-before``: the same without it (its
  first merge re-keys every index whole); ``phone-before``: a phone's indexes, some pages read later than the
  computer's, some earlier, some the computer never read, a time written with an offset (``gtptabs:sitemaps``' second
  sitemap, ``LATE`` at +02:00), a record that isn't an object, and its songs (matched, pinned, in review, ignored),
  which new tabs of theirs mark to fetch again.
- ``<case>-after``: the phone after a merge (``dump_fixture``, ``phone:schema`` among its kv, as the replay makes the
  phone's tables).
- ``stamps``, ``overflow``: phones for ``newest`` alone: odd times in every place it reads one; a time a UTC
  conversion takes out of range (``OverflowError``). ``newest-0`` to ``newest-3``: one time in every place newest
  reads one, each site's its own, and each place the single newest of its site in one of them.
- ``reads-before``: ``phone-before``'s phone with the pages its lookups read noted as core.index.Reads notes them
  (kv ``phone:read:<site>:<page>`` = when, ``phone:pushed:<computer id>`` = the last push to that computer): some
  after the last push to ``PEER``, one before it, one at it, one of a page whose rows are gone (UG answered 404);
  ``NEVER`` never pushed to, ``AHEAD`` pushed to after every note.
- ``<case>-export``: the export ``index_transfer.export(pages=)`` makes of it for each case of ``EXPORT_CASES``, a
  raw fixture as ``full-export`` is (its META ``source`` made ``PHONE_SOURCE``).

**Vectors**:

- ``merge.jsonl``: ``{fn: "caracole.index_transfer.merge", fixture: {export, before, after}, kw: {now, sites},
  out | err}``. The export replayed into a file of its own (``Fixtures.loadRaw``), the phone into a new database
  (``Fixtures.load``), then merged at ``now`` (a stamp; a song marked to fetch again takes it as its
  ``updated_at``); ``after`` is the phone's dump then (for a refusal, ``before``: nothing written). ``out``:
  ``{changed, backup, sites: [{site, taken: [[noun, count]…], records: […], rows: {table: [before, after]}, checked}…]}``,
  Python's ``Merged``, ``backup`` whether it backed the database up first (the Kotlin merge's callback, called once,
  before the first change of a row, or never: a merge that moves records alone backs nothing up). ``err``:
  ``"TransferError"``, nothing written. Merged as the phone merges, noting no arrival (``arrivals=False``: the
  computer's own record, for the partial exports it makes, which the phone never does).
- ``have.jsonl``: ``{fn: "core.index.Have.document", note, fixture, kw: {name, computer, sites, cut}, out, text}``:
  the document the phone of ``fixture`` (replayed, kv ``sync:cut:<computer>`` set to ``cut`` when it isn't null)
  asks ``POST /peer/index/newer`` with for ``sites`` (null: every one), ``out``, and ``text`` its bytes as the route
  receives them (``json.dumps(ensure_ascii=False, separators=(",", ":"))``, core.json.PyJson's compact ``dumps``):
  test_index_transfer_newer.have_document, which the route reads (``read_have``) and ``_night``'s partial exports
  are asked with. The Kotlin replay builds ``Have.document`` of the same database and compares it byte for byte.
- ``route.jsonl``: ``{fn: "caracole.web.peer_routes.ROUTES", note, out: {method, path, body, limit, token_header,
  content_type, whole_instead}}``: ``POST /peer/index/newer`` as caracole serve answers it and the phone asks it
  (core.sync.PeerClient.indexNewer and its ``WHOLE_INSTEAD``, held to it by IndexTransferTest).
- ``newest.jsonl``: ``{fn: "caracole.index_transfer.newest", fixture, out | err}``, over each phone fixture replayed.
- ``sites.jsonl``: ``{fn: "caracole.index_transfer.SITES", args: [name], out: {name, title, tables, kv}}``, each site
  in caracole's order.
- ``export.jsonl``: ``{fn: "caracole.index_transfer.export", fixture: {before, export}, kw: {peer, pages, now,
  caracole}, note, out | err}``, the phone's push (lane index-push): ``before`` replayed (``Fixtures.load``), the pages
  ``Reads.since(db, peer)`` gives (``pages``: ``{site: [page, …]}``, sites in code-point order, each site's pages in
  their notes' key order; ``peer`` null for pages named outright), exported at ``now`` by the caracole of version
  ``caracole``; ``export`` is that file dumped raw (its META ``source`` the phone's database, made ``PHONE_SOURCE``).
  ``out``: ``{sites, rows}``, Python's ``Exported`` (the sites in caracole's order, each table's rows). ``err``:
  ``"TransferError"`` (a site with no pages a lookup reads; a site caracole has no index of), no file made.
- ``stamps.jsonl``: ``{fn: "caracole.stamps.parse", args: [value], out | err}``: ``out`` the time in UTC as
  ``datetime.isoformat`` writes it (``"2026-10-18T03:30:00+00:00"``, microseconds when there are any), or null;
  ``err`` ``"OverflowError"`` (a UTC conversion out of range) or ``"TypeError"`` (a value that is neither a string nor
  false, which merge's records may hold). ``datetime.fromisoformat``'s C reading, its edges and a seeded sample
  around them.
"""

from __future__ import annotations

import json
import random
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from caracole import (
    __version__,
    db,
    gametabs_fetch,
    gtptabs_fetch,
    harptabs_fetch,
    index_transfer,
    ireal_fetch,
    ireal_index,
    lacuerda_index,
    musescore_fetch,
    site_index,
    stamps,
)
from helpers.corpus import DATA, VECTORS, check, dump_fixture, jsonl, read_fixture, replay_fixture

MADE_BY = "tests/test_conformance_index.py"
FRESH_KV = DATA / "schema" / "fresh_kv.json"
INDEX = VECTORS / "index"
FIXTURES = INDEX / "fixtures"

EARLY = datetime(2026, 10, 19, 3, 30, tzinfo=UTC)
MID = datetime(2026, 10, 23, 3, 30, tzinfo=UTC)
LATE = datetime(2026, 10, 28, 3, 30, tzinfo=UTC)
NOW = datetime(2026, 11, 3, 12, 0, tzinfo=UTC)
BUILT = "2026-11-01T00:00:00Z"  # every stamp caracole writes as now, while the fixtures are built
SOURCE = "/var/lib/caracole/state/caracole.sqlite"  # the export's META source, the computer's database
STALE = "stale-key"
PHONE_SOURCE = "/data/user/0/io.github.danielhp95.caracole/files/state/caracole.sqlite"  # an export of the phone's
SONG_DONGYE = "https://www.ultimate-guitar.com/artist/634073"
SODA = "https://www.ultimate-guitar.com/artist/soda-stereo_1186"
GTP = "https://gtptabs.com/tabs/"
IREAL = "https://forums.irealpro.com/"
GROOVE = "threads/groove-merchant-thad-jones.9518/"
MISTY = "threads/misty-erroll-garner.10/"
STANDARDS = "threads/jazz-1460-standards.12753/"
BOSSA = "threads/blue-bossa-kenny-dorham.77/"


def _stamp(at: datetime) -> str:
    return stamps.stamp(at)


# --- the worlds ------------------------------------------------------------------------------------------------------


def computer(conn: sqlite3.Connection) -> None:
    """The computer's indexes, the export's source: every site's, some pages read early, some late."""
    import test_index_transfer as tt
    from caracole.lacuerda import LCSong, SearchAnswer, SearchSong

    tt.ug_sitemap(conn, "1", ["radiohead/creep-chords-4169", "radiohead/creep-acoustic-chords-4170",
                              "oasis/wonderwall-chords-27596"], LATE)
    tt.ug_sitemap(conn, "2", ["blur/song-2-chords-1001"], EARLY)
    tt.ug_sitemap(conn, "3", ["muse/uprising-chords-555"], LATE)
    tt.ug_listed(conn, ["1", "2", "3"], LATE)
    tt.artist_tab(conn, SONG_DONGYE, 2001, "斑马 斑马", LATE)
    tt.artist_tab(conn, SONG_DONGYE, 2002, "安和桥", EARLY)
    tt.artist_tab(conn, SODA, 3001, "De Música Ligera", LATE)
    # UG's artist directory: S read whole late, 0-9 begun early with Кино's page read late, T further on the phone.
    tt.directory_page(conn, "s", 1, 1, [(634073, "Song Dongye (宋冬野)", "", 43),
                                        (274, "Simon & Garfunkel", "simon_garfunkel", 673)], LATE)
    tt.directory_page(conn, "0-9", 1, 2, [(13472, "Кино", "", 411)], EARLY)
    conn.execute("UPDATE ug_directory SET read_at = ?, read_tabs = 411 WHERE artist_id = 13472", (_stamp(LATE),))
    tt.directory_page(conn, "t", 1, 9, [(90, "Toto", "toto", 300)], EARLY)
    tt.listing(conn, "tabs/e/index0.html", [("estopa", "Estopa"), ("enanitos_verdes", "Enanitos Verdes")], LATE)
    tt.listing(conn, "tabs/s/index0.html", [("soda_stereo", "Soda Stereo")], EARLY)
    db.kv_set(conn, lacuerda_index.COMPLETE_KEY, _stamp(LATE))
    tt.artist_songs(conn, "estopa", "Estopa", ["Como Camarón", "Vino Tinto"])
    tt.artist_songs(conn, "soda_stereo", "Soda Stereo", ["De Música Ligera"])
    lacuerda_index.store_search(conn, SearchAnswer(songs=(
        SearchSong("bunbury", "Enrique Bunbury", LCSong("lady_blue", "Lady Blue", "RA", (1,))),
        SearchSong("bunbury", "Enrique Bunbury", LCSong("maldito_duende", "Maldito Duende", "R", (1,))))))
    tt.sitemap(conn, gtptabs_fetch.SITE, "sitemap-tabs-1.xml", [f"{GTP}2/blur.html", f"{GTP}2/blur/song-2-2.html"],
               LATE)
    tt.sitemap(conn, gtptabs_fetch.SITE, "sitemap-tabs-2.xml", [f"{GTP}18/radiohead.html",
                                                                f"{GTP}18/radiohead/creep.html"], EARLY)
    db.kv_set(conn, gtptabs_fetch.SITE.complete_key, _stamp(EARLY))
    tt.sitemap(conn, musescore_fetch.SITE, "song-1", ["https://musescore.com/song/wonderwall-1524"], LATE)
    tt.sitemap(conn, harptabs_fetch.SITE, site_index.ONE, ["https://www.harptabs.com/artist/1178/billy-joel",
                                                           "https://www.harptabs.com/tab/25/piano-man",
                                                           "https://www.harptabs.com/tab/26/can-t-help-falling"], LATE)
    db.kv_set(conn, harptabs_fetch.KEYS_KEY, harptabs_fetch.ROW_KEYS)
    tt.harp_page(conn, "artist/1178/billy-joel", ["Piano Man", "Honesty"], LATE)
    tt.harp_page(conn, "artist/50/the-beatles", ["Yesterday"], EARLY)
    db.kv_set(conn, harptabs_fetch.SITE.complete_key, _stamp(LATE))
    tt.sitemap(conn, gametabs_fetch.SITE, "sitemap-games.xml", ["https://gametabs.net/tabs/actraiser",
                                                                "https://gametabs.net/tabs/actraiser/fillmore"], LATE)
    tt.game_page(conn, "tabs/actraiser", ["Fillmore", "Bloodpool"], LATE)
    tt.game_page(conn, "tabs/hollow-knight", ["Greenpath"], EARLY)
    db.kv_set(conn, gametabs_fetch.SITE.complete_key, _stamp(LATE))
    # iReal Pro's forum: its sitemap, a song's thread read late, the curated playlist early, its forum's page late.
    tt.sitemap(conn, ireal_fetch.SITE, "sitemap-1", [f"{IREAL}{GROOVE}", f"{IREAL}{MISTY}", f"{IREAL}{STANDARDS}"],
               LATE)
    db.kv_set(conn, ireal_fetch.SITE.complete_key, _stamp(LATE))
    tt.ireal_page(conn, GROOVE, ["Groove Merchant", "A Child Is Born"], LATE)
    tt.ireal_page(conn, STANDARDS, ["Misty", "Girl From Ipanema, The"], EARLY, composer="Garner Erroll")
    tt.ireal_forum(conn, "forums/jazz.6/", [STANDARDS], LATE)
    ireal_index.store_gone(conn, "threads/gone-tune.99/", LATE)  # a thread that answered 404: no title, no chart
    # A record a merge reads as Python's json.loads reads it, and writes back as json.dumps writes it.
    records = json.loads(db.kv_get(conn, gtptabs_fetch.SITE.sitemaps_key))
    text = json.dumps(records, ensure_ascii=False)[:-1]
    text += ', "sitemap-tabs-9.xml": {"checked_at": "not a time", "rows": 1.50, "etag": "\\u00e9", "keys": 2}}'
    db.kv_set(conn, gtptabs_fetch.SITE.sitemaps_key, text)
    games = json.loads(db.kv_get(conn, gametabs_fetch.SITE.sitemaps_key))
    db.kv_set_json(conn, gametabs_fetch.SITE.sitemaps_key, {**games, "junk": 5})
    # What a re-key makes again: one row of each such table keyed as no reading of its names keys it.
    conn.execute("UPDATE ug_artist_tabs SET artist_forms = ? WHERE tab_id = 3001", (STALE,))
    conn.execute("UPDATE ug_directory SET forms = ? WHERE artist_id = 90", (STALE,))
    conn.execute("UPDATE lacuerda_index SET artist_key = ? WHERE path = 'enanitos_verdes/'", (STALE,))
    conn.execute("UPDATE harptabs_index SET key = ? WHERE path = 'tab/26/can-t-help-falling'", (STALE,))
    conn.execute("UPDATE harptabs_artist_tabs SET song_key = ? WHERE title = 'Honesty'", (STALE,))
    conn.execute("UPDATE gametabs_game_tabs SET title_key = ? WHERE title = 'Bloodpool'", (STALE,))
    conn.execute("UPDATE ireal_charts SET title_key = ? WHERE title = 'A Child Is Born'", (STALE,))


NIGHT = NOW + timedelta(hours=15)  # one more night's reads on the computer, after full's export
NIGHT_EXPORT = NOW + timedelta(days=1)  # this sync's export


def night(conn: sqlite3.Connection) -> None:
    """One more night on the computer after ``full``'s export: UG's sitemap 3 and gtptabs.com's second read again,
    gtptabs.com's first and LaCuerda's listing page of e re-checked and found unchanged (a 304), a tab of Soda
    Stereo's page, Toto's listing and Billy Joel's page read again."""
    import test_index_transfer as tt

    tt.ug_sitemap(conn, "3", ["muse/uprising-chords-555", "muse/starlight-chords-556"], NIGHT)
    tt.sitemap(conn, gtptabs_fetch.SITE, "sitemap-tabs-2.xml", [f"{GTP}18/radiohead.html",
                                                                f"{GTP}18/radiohead/creep.html",
                                                                f"{GTP}18/radiohead/karma-police.html"], NIGHT)
    tt.rechecked(conn, gtptabs_fetch.SITE, "sitemap-tabs-1.xml", NIGHT)
    pages = lacuerda_index.pages(conn)
    lacuerda_index._record(conn, "tabs/e/index0.html", {**pages["tabs/e/index0.html"], "checked_at": _stamp(NIGHT)})
    tt.artist_tab(conn, SODA, 3002, "Persiana Americana", NIGHT)
    tt.directory_page(conn, "t", 1, 9, [(90, "Toto", "toto", 301)], NIGHT)
    tt.harp_page(conn, "artist/1178/billy-joel", ["Piano Man", "Honesty", "Vienna"], NIGHT)
    tt.ireal_page(conn, GROOVE, ["Groove Merchant", "A Child Is Born", "Groove Merchant (2)"], NIGHT)
    tt.ireal_forum(conn, "forums/jazz.6/", [STANDARDS, BOSSA], NIGHT)


def _patch_lying(c: sqlite3.Connection) -> None:
    """``newer`` saying it left out gtptabs.com's second sitemap and UG's sitemap 3, which it read again, their rows
    deleted: a merge reads neither as gone, nor takes their records."""
    cut = json.loads(c.execute(f"SELECT value FROM {index_transfer.META} WHERE key = 'partial'").fetchone()[0])
    cut["gtptabs"]["same"].append("sitemap-tabs-2.xml")
    cut["ug"]["same"].append("3")
    c.execute(f"UPDATE {index_transfer.META} SET value = ? WHERE key = 'partial'", (json.dumps(cut),))
    c.execute("DELETE FROM gtptabs_index WHERE sitemap = 'sitemap-tabs-2.xml'")
    c.execute("DELETE FROM ug_index WHERE sitemap = '3'")


def _patch_unreadable(c: sqlite3.Connection) -> None:
    """``newer`` whose ``partial`` says what it left out in no form a merge reads: refused."""
    c.execute(f"UPDATE {index_transfer.META} SET value = ? WHERE key = 'partial'", ('{"ug": {"same": "3"}}',))


def phone(conn: sqlite3.Connection) -> None:
    """The phone's indexes, merged into, and its songs."""
    import test_index_transfer as tt
    from caracole.lacuerda import LCSong, SearchAnswer, SearchSong
    from conftest import add_song

    from caracole.songs import update_song

    for key, value in json.loads(fresh_kv_text())["kv"].items():
        db.kv_set(conn, key, value)
    # Ultimate Guitar: sitemap 1 read before the computer's read (taken), 2 after (kept), 4 the phone's own.
    tt.ug_sitemap(conn, "1", ["radiohead/creep-chords-4169", "radiohead/creep-live-chords-4171"], MID)
    tt.ug_sitemap(conn, "2", ["blur/song-2-chords-1001", "blur/parklife-chords-1002"], MID)
    tt.ug_sitemap(conn, "4", ["radiohead/karma-police-chords-9001"], MID)
    conn.execute("UPDATE ug_index SET path = 'radiohead/creep-old-chords-4169', song_key = 'creep-old' "
                 "WHERE tab_id = 4169")
    tt.ug_listed(conn, ["1", "2", "4"], MID)
    tt.artist_tab(conn, SONG_DONGYE, 2001, "斑马 斑马", MID)
    tt.artist_tab(conn, SONG_DONGYE, 2002, "安和桥 (live)", LATE)
    tt.artist_tab(conn, "https://www.ultimate-guitar.com/artist/12", 4001, "春天里", MID)
    # UG's artist directory: S seen before the computer's read (taken), Simon & Garfunkel seen after (kept); Кино seen
    # alike, their page unread here (its read taken); T further on here (kept); 7 Seconds the phone's own.
    tt.directory_page(conn, "s", 1, 2, [(634073, "Song Dongye (宋冬野)", "", 40),
                                        (274, "Simon & Garfunkel", "simon_garfunkel", 600)], MID)
    conn.execute("UPDATE ug_directory SET seen_at = ? WHERE artist_id = 274", (_stamp(LATE + timedelta(days=1)),))
    tt.directory_page(conn, "0-9", 1, 2, [(13472, "Кино", "", 411), (7, "7 Seconds", "7_seconds", 9)], EARLY)
    tt.directory_page(conn, "t", 1, 9, [(90, "Toto", "toto", 300)], EARLY)
    tt.directory_page(conn, "t", 2, 9, [(91, "Tool", "tool", 200)], EARLY)
    # LaCuerda: e read before (taken), s after (kept), b the phone's own; Estopa's page its own (theirs not taken).
    tt.listing(conn, "tabs/e/index0.html", [("estopa", "Estopa")], MID)
    tt.listing(conn, "tabs/s/index0.html", [("soda_stereo", "Soda Stereo"), ("sabina", "Joaquín Sabina")], LATE)
    tt.listing(conn, "tabs/b/index0.html", [("bunbury", "Enrique Bunbury")], MID)
    db.kv_set(conn, lacuerda_index.COMPLETE_KEY, _stamp(MID))
    tt.artist_songs(conn, "estopa", "Estopa", ["Como Camarón"])
    lacuerda_index.store_search(conn, SearchAnswer(songs=(
        SearchSong("bunbury", "Enrique Bunbury", LCSong("lady_blue", "Lady Blue", "RA", (1,))),)))
    # gtptabs.com: 1 read before (taken), 2 after, its time written at +02:00 (kept); read whole later than theirs.
    tt.sitemap(conn, gtptabs_fetch.SITE, "sitemap-tabs-1.xml", [f"{GTP}2/blur.html"], MID)
    tt.sitemap(conn, gtptabs_fetch.SITE, "sitemap-tabs-2.xml", [f"{GTP}18/radiohead.html"], LATE)
    records = json.loads(db.kv_get(conn, gtptabs_fetch.SITE.sitemaps_key))
    records["sitemap-tabs-2.xml"]["checked_at"] = "2026-10-28T05:30:00+02:00"
    db.kv_set_json(conn, gtptabs_fetch.SITE.sitemaps_key, records)
    db.kv_set(conn, gtptabs_fetch.SITE.complete_key, _stamp(MID))
    # harptabs.com: its sitemap read before (taken), Billy Joel's page before (taken), the Beatles' after (kept).
    tt.sitemap(conn, harptabs_fetch.SITE, site_index.ONE, ["https://www.harptabs.com/artist/1178/billy-joel"], MID)
    records = json.loads(db.kv_get(conn, harptabs_fetch.SITE.sitemaps_key))
    db.kv_set_json(conn, harptabs_fetch.SITE.sitemaps_key, {"old": "x", **records})
    tt.harp_page(conn, "artist/1178/billy-joel", ["Piano Man"], MID)
    tt.harp_page(conn, "artist/50/the-beatles", ["Yesterday", "Let It Be"], LATE)
    tt.harp_page(conn, "artist/7/bob-dylan", ["Blowin' in the Wind"], MID)
    # gametabs.net: its sitemap before (taken), Actraiser's page before (taken), Hollow Knight's after (kept).
    tt.sitemap(conn, gametabs_fetch.SITE, "sitemap-games.xml", ["https://gametabs.net/tabs/actraiser"], MID)
    tt.game_page(conn, "tabs/actraiser", ["Fillmore"], MID)
    tt.game_page(conn, "tabs/hollow-knight", ["Greenpath", "Dirtmouth"], LATE)
    db.kv_set(conn, gametabs_fetch.SITE.complete_key, _stamp(LATE))
    # iReal Pro's forum: its sitemap read before (taken), Thad Jones's thread before (taken), the curated playlist
    # after (kept), a thread its own lookup read; a forum's page the computer never read.
    tt.sitemap(conn, ireal_fetch.SITE, "sitemap-1", [f"{IREAL}{GROOVE}"], MID)
    tt.ireal_page(conn, GROOVE, ["Groove Merchant"], MID)
    tt.ireal_page(conn, STANDARDS, ["Misty", "Girl From Ipanema, The", "Autumn Leaves"], LATE + timedelta(days=1),
                  composer="Garner Erroll")
    tt.ireal_page(conn, BOSSA, ["Blue Bossa"], MID, composer="Dorham Kenny")
    tt.ireal_forum(conn, "forums/gypsy.9/", [], MID)
    # Songs: new tabs of theirs mark the matched and the pinned to fetch again, never one in review or ignored.
    for artist, title, decision, keys, ignored in (
            ("Oasis", "Wonderwall", "accept", ("oasis", "wonderwall"), False),
            ("Radiohead", "Creep", "pinned", ("radiohead", "creep"), False),
            ("Blur", "Song 2", "accept", ("blur", "song-2"), False),
            ("Muse", "Uprising", "accept", ("muse", "uprising"), True),
            ("Oasis", "Champagne Supernova", "review", ("oasis", "wonderwall"), False)):
        song = add_song(conn, artist, title)
        update_song(conn, song.id, match_decision=decision, match_artist_key=keys[0], match_song_key=keys[1],
                    ug_dirty=False, **({"status": "ignored"} if ignored else {}))


READ, PUSHED = "phone:read:", "phone:pushed:"  # core.index.Reads' kv records
PEER, NEVER, AHEAD = "0123456789abcdef", "fedcba9876543210", "ffffffffffffffff"  # computers the phone pushes to
GONE = "https://www.ultimate-guitar.com/artist/999"  # a page UG answered 404 for: its rows forgotten, its read noted


def reads(conn: sqlite3.Connection) -> None:
    """The phone of ``phone``, with the pages its lookups read noted as core.index.Reads notes them."""
    phone(conn)
    pushed = "2026-11-01T00:00:00Z"
    for site, page, at in (
            ("ug", SONG_DONGYE, "2026-11-02T10:00:00Z"),
            ("ug", "https://www.ultimate-guitar.com/artist/12", "2026-10-31T00:00:00Z"),  # before the last push
            ("ug", GONE, "2026-11-02T11:00:00Z"),
            ("lacuerda", "estopa/", "2026-11-02T10:00:01Z"),
            ("lacuerda", lacuerda_index.SEARCH_PAGE, "2026-11-02T10:00:02Z"),
            ("harptabs", "artist/1178/billy-joel", "2026-11-02T10:00:03Z"),
            ("harptabs", "artist/50/the-beatles", pushed),  # at the last push: sent with it
            ("ireal", BOSSA, "2026-11-02T10:00:04Z")):
        db.kv_set(conn, f"{READ}{site}:{page}", at)
    db.kv_set(conn, PUSHED + PEER, pushed)
    db.kv_set(conn, PUSHED + AHEAD, "2099-01-01T00:00:00Z")


def noted_since(conn: sqlite3.Connection, peer: str) -> dict[str, list[str]]:
    """core.index.Reads.since: the pages noted after the last push to ``peer`` (every one before the first), by
    site in code-point order, each site's in their notes' key order."""
    pushed = db.kv_get(conn, PUSHED + peer)
    found: dict[str, list[str]] = {}
    for key, at in conn.execute("SELECT key, value FROM kv WHERE key >= ? AND key < ? ORDER BY key",
                                (READ, READ[:-1] + ";")):
        if pushed is not None and at <= pushed:
            continue
        site, _, page = key[len(READ):].partition(":")
        found.setdefault(site, []).append(page)
    return dict(sorted(found.items()))


# Each export of the phone's reads: its name (its export fixture's), the computer it goes to (its notes since the
# last push to it) or the pages named outright, and what the record says.
EXPORT_CASES: list[tuple[str, str | None, dict[str, list[str]] | None, str]] = [
    ("reads", PEER, None, "the pages noted since the last push to that computer"),
    ("reads-all", NEVER, None, "a computer never pushed to: every page noted"),
    ("reads-none", AHEAD, None, "nothing noted since the last push: an export of no site"),
    ("reads-game", None, {"gametabs": ["tabs/actraiser", "tabs/actraiser"]}, "a game page, named twice"),
    ("reads-sitemaps", None, {"gtptabs": ["sitemap-tabs-1.xml"]}, "a site whose index has no pages: refused"),
    ("reads-unknown", None, {"spotify": ["x"]}, "a site caracole has no index of: refused"),
]


def newest_stamps(conn: sqlite3.Connection) -> None:
    """Odd times in each place newest reads one."""
    from caracole.ug import index as ug

    db.kv_set_json(conn, ug.SITEMAPS_KEY, {
        "a": {"indexed_at": "2026-10-20T05:00:00+02:00"}, "b": {"indexed_at": 5}, "c": "x",
        "d": {"indexed_at": "garbage"}, "e": {"indexed_at": "2026-10-20T03:00:00.999999Z"}, "f": {}})
    conn.execute(
        "INSERT INTO ug_artist_tabs (page, tab_id, type, artist, title, url, artist_key, song_key, artist_forms, "
        "title_forms, forms, read_at) VALUES ('p', 1, 'chords', 'A', 'B', 'u', 'a', 'b', 'a', 'b', 'a b', "
        "'2026-10-19')")
    db.kv_set(conn, ug.REFRESHED_KEY, "2026-10-19T23:00:00-05:00")
    db.kv_set_json(conn, lacuerda_index.PAGES_KEY, {"tabs/a/index0.html": {"checked_at": "2026-W43-2"}})
    db.kv_set(conn, lacuerda_index.COMPLETE_KEY, "")
    db.kv_set(conn, gtptabs_fetch.SITE.complete_key, "2026-10-18 23:00:00-05:00")
    db.kv_set_json(conn, gtptabs_fetch.SITE.sitemaps_key, {"x": {"checked_at": "20261017T120000,5+0130"}})
    db.kv_set_json(conn, musescore_fetch.SITE.sitemaps_key, {"x": {"checked_at": None}})
    conn.execute("INSERT INTO harptabs_artists (path, page_id, key, name, tabs, read_at) "
                 "VALUES ('artist/1/a', 1, 'a', 'A', 0, 'garbage')")
    conn.execute("INSERT INTO gametabs_games (path, game, name, tabs, read_at) "
                 "VALUES ('tabs/a', 'a', 'A', 0, '2026-10-22T24:00:00')")
    db.kv_set(conn, gametabs_fetch.SITE.complete_key, "2026-10-22T23:59:59.999999")
    conn.execute("INSERT INTO ireal_threads (path, thread, read_at) VALUES ('threads/a.1/', 1, 'garbage')")
    db.kv_set_json(conn, ireal_index.FORUMS_KEY, {"forums/a.1/": {"read_at": 5}, "forums/b.2/": "x",
                                                  "forums/c.3/": {"read_at": "2026-10-21T01:00:00+01:00"}})


def newest_overflow(conn: sqlite3.Connection) -> None:
    """A time whose UTC is before the first day: datetime's OverflowError, newest's too."""
    db.kv_set(conn, gtptabs_fetch.SITE.complete_key, "0001-01-01T00:00:00+01:00")


def _record(key: str, stamp: str) -> Any:
    return lambda conn, at: db.kv_set_json(conn, key, {"s": {stamp: at}})


def _kv_time(key: str) -> Any:
    return lambda conn, at: db.kv_set(conn, key, at)


def _read_at(insert: str) -> Any:
    return lambda conn, at: conn.execute(insert, (at,))


def _letter_started(conn: sqlite3.Connection, at: str) -> None:
    """A listing's round begun at ``at`` in UG's artist directory's record (kv ``ug:directory:letters``), beside the
    entry ``_record`` may have written: a letter's ``started``."""
    from caracole.ug import directory

    held = json.loads(db.kv_get(conn, directory.LETTERS_KEY) or "{}")
    held["t"] = {"started": at}
    db.kv_set_json(conn, directory.LETTERS_KEY, held)


def _newest_sources() -> dict[str, list[Any]]:
    """Each place newest reads a time of a site's, in its order: each a writer of that one time."""
    from caracole.ug import directory
    from caracole.ug import index as ug

    def site_index(site: Any) -> list[Any]:
        return [_record(site.sitemaps_key, "checked_at"), _kv_time(site.complete_key)]

    return {
        "ug": [_record(ug.SITEMAPS_KEY, "indexed_at"),
               _read_at("INSERT INTO ug_artist_tabs (page, tab_id, type, artist, title, url, artist_key, song_key, "
                        "artist_forms, title_forms, forms, read_at) VALUES ('p', 1, 'chords', 'A', 'B', 'u', 'a', "
                        "'b', 'a', 'b', 'a b', ?)"),
               _kv_time(ug.REFRESHED_KEY), _kv_time(ug.BUILT_KEY),
               _read_at("INSERT INTO ug_directory (artist_id, name, letter, artist_key, forms, seen_at) "
                        "VALUES (1, 'A', 'a', 'a', 'a', ?)"),
               _read_at("INSERT INTO ug_directory (artist_id, name, letter, artist_key, forms, seen_at, read_at) "
                        "VALUES (2, 'B', 'b', 'b', 'b', '2026-01-01T00:00:00Z', ?)"),
               _record(directory.LETTERS_KEY, "done"), _letter_started],
        "lacuerda": [_record(lacuerda_index.PAGES_KEY, "checked_at"), _kv_time(lacuerda_index.COMPLETE_KEY)],
        "gtptabs": site_index(gtptabs_fetch.SITE),
        "musescore": site_index(musescore_fetch.SITE),
        "harptabs": [*site_index(harptabs_fetch.SITE),
                     _read_at("INSERT INTO harptabs_artists (path, page_id, key, name, tabs, read_at) "
                              "VALUES ('artist/1/a', 1, 'a', 'A', 0, ?)")],
        "gametabs": [*site_index(gametabs_fetch.SITE),
                     _read_at("INSERT INTO gametabs_games (path, game, name, tabs, read_at) "
                              "VALUES ('tabs/a', 'a', 'A', 0, ?)")],
        "ireal": [*site_index(ireal_fetch.SITE),
                  _read_at("INSERT INTO ireal_threads (path, thread, read_at) VALUES ('threads/a.1/', 1, ?)"),
                  _record(ireal_index.FORUMS_KEY, "read_at")],
    }


NEWEST_SOURCES = 8  # the most places a site has a time (UG's), so that each is the newest of its site in one phone


def newest_source(k: int) -> Any:
    """A phone where each site's k-th place (round its list) holds its newest time and every other place an earlier
    one, each site's times its own: a port of newest that drops a place, or reads it for another site, answers
    otherwise."""
    def build(conn: sqlite3.Connection) -> None:
        sources = _newest_sources()
        assert list(sources) == list(index_transfer.SITES)
        assert max(map(len, sources.values())) == NEWEST_SOURCES
        for j, places in enumerate(sources.values()):
            for i, write in enumerate(places):
                at = LATE + timedelta(hours=j) if i == k % len(places) else EARLY + timedelta(hours=j, minutes=i)
                write(conn, _stamp(at))
    return build


# --- the exports -----------------------------------------------------------------------------------------------------


def _patch_records(c: sqlite3.Connection) -> None:
    """gtptabs.com's first sitemap re-checked and found unchanged a week after ``full``'s, nothing else: a merge that
    moves a record alone, and backs nothing up."""
    (text,) = c.execute("SELECT value FROM kv WHERE key = ?", (gtptabs_fetch.SITE.sitemaps_key,)).fetchone()
    records = json.loads(text)
    records["sitemap-tabs-1.xml"]["checked_at"] = "2026-11-01T03:30:00Z"
    c.execute("UPDATE kv SET value = ? WHERE key = ?", (json.dumps(records, ensure_ascii=False),
                                                        gtptabs_fetch.SITE.sitemaps_key))


def _patch_rekey(c: sqlite3.Connection) -> None:
    c.execute(f"UPDATE {index_transfer.META} SET value = '1' WHERE key = 'keys'")
    c.execute("UPDATE kv SET value = '1' WHERE key IN ('ug:artist_tabs:keys', 'ug:directory:keys', "
              "'lacuerda:index:keys', 'harptabs:artists:keys', 'gametabs:games:keys', 'ireal:charts:keys')")
    c.execute("DELETE FROM kv WHERE key = 'harptabs:index:keys'")


def _patch_rechecked(c: sqlite3.Connection) -> None:
    """The sitemap sites' records as the computer's next re-check left them, a week after ``full``'s: gtptabs.com's
    first sitemap, MuseScore's (its rows written ``1.0``, which json.loads reads equal to 1) found unchanged, only their
    ``checked_at`` moved; gtptabs.com's second checked too (its etag the computer's, the phone's own another);
    harptabs.com's re-read with no validators, and gametabs.net's record written without its ``keys``; LaCuerda's
    listing page of e re-checked and found unchanged too, its ``checked_at`` alone moved."""
    def recheck(key: str, edit) -> None:
        (text,) = c.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
        records = json.loads(text)
        edit(records)
        c.execute("UPDATE kv SET value = ? WHERE key = ?", (json.dumps(records, ensure_ascii=False), key))

    later = "2026-11-01T03:30:00Z"

    def gtptabs(r: dict) -> None:
        r["sitemap-tabs-1.xml"]["checked_at"] = r["sitemap-tabs-2.xml"]["checked_at"] = later

    def musescore(r: dict) -> None:
        r["song-1"].update(checked_at=later, rows=1.0)

    def harptabs(r: dict) -> None:
        r[site_index.ONE].update(checked_at=later, etag=None)

    def gametabs(r: dict) -> None:
        r["sitemap-games.xml"]["checked_at"] = later
        del r["sitemap-games.xml"]["keys"]

    def lacuerda(r: dict) -> None:
        r["tabs/e/index0.html"]["checked_at"] = later

    recheck(gtptabs_fetch.SITE.sitemaps_key, gtptabs)
    recheck(lacuerda_index.PAGES_KEY, lacuerda)
    recheck(musescore_fetch.SITE.sitemaps_key, musescore)
    recheck(harptabs_fetch.SITE.sitemaps_key, harptabs)
    recheck(gametabs_fetch.SITE.sitemaps_key, gametabs)


EXPORTS: dict[str, tuple[tuple[str, ...] | None, Any]] = {
    "full": (None, None),
    "rechecked": (("lacuerda", "gtptabs", "musescore", "harptabs", "gametabs"), _patch_rechecked),
    "records": (("gtptabs",), _patch_records),
    "partial": (("gtptabs", "musescore"), None),
    "rekey": (None, _patch_rekey),
    "schema": (None, lambda c: c.execute(f"UPDATE {index_transfer.META} SET value = '14' WHERE key = 'schema'")),
    "format": (None, lambda c: c.execute(f"UPDATE {index_transfer.META} SET value = '2' WHERE key = 'format'")),
    "columns": (None, lambda c: c.execute("ALTER TABLE gtptabs_index ADD COLUMN extra TEXT")),
    "nometa": (None, lambda c: c.execute(f"DROP TABLE {index_transfer.META}")),
}

PHONES: dict[str, Any] = {
    "fresh": lambda conn: [db.kv_set(conn, k, v) for k, v in json.loads(fresh_kv_text())["kv"].items()],
    "unseeded": lambda conn: None,
    "phone": phone,
    "reads": reads,
    "stamps": newest_stamps,
    "overflow": newest_overflow,
    **{f"newest-{k}": newest_source(k) for k in range(NEWEST_SOURCES)},
}

# Each merge: its name (its after's), the export, the phone before (a fixture), the sites asked for.
MERGES: list[tuple[str, str, str, list[str] | None]] = [
    ("fresh", "full", "fresh-before", None),
    ("unseeded", "full", "unseeded-before", None),
    ("phone", "full", "phone-before", None),
    ("again", "full", "phone-after", None),
    ("rechecked", "rechecked", "phone-after", None),
    ("records", "records", "phone-after", None),
    ("phone-sites", "full", "phone-before", ["musescore", "gtptabs"]),
    ("rekey", "rekey", "phone-before", None),
    ("fresh-rekey", "rekey", "fresh-before", None),
    ("partial", "partial", "phone-before", None),
    ("partial-gtptabs", "partial", "phone-before", ["gtptabs"]),
    ("schema", "schema", "phone-before", None),
    ("format", "format", "phone-before", None),
    ("columns", "columns", "phone-before", None),
    ("nometa", "nometa", "phone-before", None),
    ("not-held", "partial", "phone-before", ["ug"]),
    ("unknown", "partial", "phone-before", ["spotify"]),
]

# A night after ``full``'s export: the computer's exports of it merged into the phone that merged ``full``.
NIGHT_MERGES: list[tuple[str, str, str, list[str] | None]] = [
    ("tonight", "tonight", "phone-after", None),
    ("newer", "newer", "phone-after", None),
    ("uncut", "uncut", "phone-after", None),
    ("lying", "lying", "phone-after", None),
    ("unreadable", "unreadable", "phone-after", None),
]

# Each phone's document of what it holds (have.jsonl): its name, the phone fixture, the sites asked (None: every
# one, as the sync asks for the newer ones), its kv sync:cut:PEER (None: no record), and what it is.
HAVE_CASES: list[tuple[str, str, list[str] | None, dict[str, Any] | None, str]] = [
    ("whole", "phone-after", None, None, "a phone that merged the computer's whole export: no cut"),
    ("whole-cut", "phone-after", None, {s: "2026-11-03T12:00:00Z" for s in index_transfer.SITES},
     "the same phone with a cut of every site: newer-export's request"),
    ("cut", "newer-after", None, {s: "2026-11-04T12:00:00Z" for s in index_transfer.SITES},
     "a phone that merged a partial export of a cut"),
    ("nothing", "fresh-before", None, None, "a phone that holds nothing of any site"),
    ("no-validators", "rechecked-after", ["harptabs", "gametabs"], None,
     "some sites; harptabs.com's sitemap with no validators, gametabs.net's with no keys"),
    ("odd", "phone-before", ["gtptabs", "harptabs"], {"gtptabs": 5, "harptabs": "2026-11-01T00:00:00Z"},
     "a record that isn't an object (left out), a time at +02:00, a cut that isn't a text (null)"),
]

NEWEST = ["fresh-before", "unseeded-before", "phone-before", "phone-after", "fresh-after", "unseeded-after",
          "rekey-after", "partial-after", "phone-sites-after", "stamps-before", "overflow-before",
          *(f"newest-{k}-before" for k in range(NEWEST_SOURCES))]


# --- making them -----------------------------------------------------------------------------------------------------


def fresh_kv_text() -> str:
    """fresh_kv.json: what each site's ensure_current_keys sets in a new database."""
    import tempfile

    with tempfile.TemporaryDirectory() as tmp, closing(db.connect(Path(tmp) / "caracole.sqlite")) as conn:
        before = dict(conn.execute("SELECT key, value FROM kv").fetchall())
        for name in index_transfer.SITES:
            index_transfer._current_keys(conn, name)
        after = dict(conn.execute("SELECT key, value FROM kv").fetchall())
    made = {key: after[key] for key in sorted(after) if before.get(key) != after[key]}
    return json.dumps({"kv": made}, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def _fresh(path: Path) -> sqlite3.Connection:
    from conftest import migrated_database

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(migrated_database())
    return db.connect(path)


def _settled(conn: sqlite3.Connection) -> None:
    conn.execute("UPDATE songs SET created_at = ?, updated_at = ?", (BUILT, BUILT))


def _fixture(records: list[dict[str, Any]], name: str) -> str:
    return jsonl(records, corpus=f"index/fixtures/{name}", made_by=MADE_BY)


def _report(merged: index_transfer.Merged) -> dict[str, Any]:
    return {"changed": merged.changed, "backup": merged.backup is not None,
            "sites": [{"site": s.site, "taken": [list(t) for t in s.taken], "records": list(s.records),
                       "rows": {t: list(r) for t, r in s.rows.items()}, "checked": s.checked}
                      for s in merged.sites]}


class Corpus:
    """Every file of the corpus, made in ``workdir`` once."""

    def __init__(self, workdir: Path, monkeypatch: pytest.MonkeyPatch):
        self.workdir = workdir
        self.monkeypatch = monkeypatch
        self.texts: dict[str, str] = {}
        self.merges: list[dict[str, Any]] = []
        self.exports: list[dict[str, Any]] = []
        self._made = False

    def _clock(self, stamp: str) -> None:
        from caracole import songs

        self.monkeypatch.setattr(songs, "utc_now_iso", lambda: stamp)

    def make(self) -> None:
        if self._made:
            return
        self._made = True
        self._clock(BUILT)
        with closing(_fresh(self.workdir / "computer" / "caracole.sqlite")) as conn:
            computer(conn)
            for name, (sites, patch) in EXPORTS.items():
                path = self.workdir / "exports" / f"{name}.sqlite"
                path.parent.mkdir(parents=True, exist_ok=True)
                index_transfer.export(conn, path, sites, now=NOW)
                with closing(sqlite3.connect(path, isolation_level=None)) as out:
                    out.execute(f"UPDATE {index_transfer.META} SET value = ? WHERE key = 'source'", (SOURCE,))
                    if patch is not None:
                        patch(out)
                    out.execute("VACUUM")
                    self.texts[f"{name}-export"] = _fixture(dump_fixture(out, raw=True), f"{name}-export")
        for name, build in PHONES.items():
            with closing(_fresh(self.workdir / "phones" / name / "caracole.sqlite")) as conn:
                build(conn)
                _settled(conn)
                self.texts[f"{name}-before"] = _fixture(dump_fixture(conn), f"{name}-before")
        for name, export, before, sites in MERGES:
            self._merge(name, export, before, sites)
        self._night()
        for name, export, before, sites in NIGHT_MERGES:
            self._merge(name, export, before, sites)
        for name, peer, pages, note in EXPORT_CASES:
            self._export(name, peer, pages, note)

    def _night(self) -> None:
        """One more night on the computer (``night``), then its exports for the phone that merged ``full``
        (``phone-after``): ``tonight`` whole, ``newer`` partial (its ``have`` that phone's records, its ``since`` the
        full export's time), ``uncut`` partial with no ``since`` (a phone that took the site catalogues), and ``newer`` as a file that lies about what it left out (``lying``) or can't say it
        (``unreadable``)."""
        where = self.workdir / "night"
        where.mkdir()
        # The phone's own documents (have.jsonl's "whole-cut" and "whole"), read as the route reads them.
        cut = index_transfer.read_have(self.have_document("phone-after", {s: _stamp(NOW) for s in index_transfer.SITES},
                                                          None))[1]
        uncut = index_transfer.read_have(self.have_document("phone-after", None, None))[1]
        with closing(db.connect(self.workdir / "computer" / "caracole.sqlite")) as conn:
            night(conn)
            for name, have, patch in (("tonight", None, None), ("newer", cut, None), ("uncut", uncut, None),
                                      ("lying", cut, _patch_lying), ("unreadable", cut, _patch_unreadable)):
                path = where / f"{name}.sqlite"
                index_transfer.export(conn, path, now=NIGHT_EXPORT, have=have)
                with closing(sqlite3.connect(path, isolation_level=None)) as out:
                    out.execute(f"UPDATE {index_transfer.META} SET value = ? WHERE key = 'source'", (SOURCE,))
                    if patch is not None:
                        patch(out)
                    out.execute("VACUUM")
                    self.texts[f"{name}-export"] = _fixture(dump_fixture(out, raw=True), f"{name}-export")

    def have_document(self, fixture: str, cut: dict[str, Any] | None, sites: list[str] | None) -> dict[str, Any]:
        """The document the phone of ``fixture`` asks ``PEER`` with (test_index_transfer_newer.have_document), its kv
        ``sync:cut:PEER`` ``cut`` (none: no record)."""
        import tempfile

        import test_index_transfer_newer as tn

        with tempfile.TemporaryDirectory(dir=self.workdir) as tmp, closing(self.replayed(fixture, Path(tmp))) as conn:
            if cut is not None:
                db.kv_set_json(conn, tn.CUT + PEER, cut)
            return tn.have_document(conn, PEER, sites)

    def haves(self) -> list[dict[str, Any]]:
        out = []
        for name, fixture, sites, cut, note in HAVE_CASES:
            doc = self.have_document(fixture, cut, sites)
            out.append({"fn": "core.index.Have.document", "note": note, "fixture": fixture,
                        "kw": {"name": name, "computer": PEER, "sites": sites, "cut": cut}, "out": doc,
                        "text": json.dumps(doc, ensure_ascii=False, separators=(",", ":"))})
        return out

    def replayed_export(self, name: str, where: Path) -> Path:
        path = where / "export.sqlite"
        with closing(sqlite3.connect(path, isolation_level=None)) as out:
            replay_fixture(out, read_fixture(self.texts[f"{name}-export"]))
        return path

    def replayed(self, fixture: str, where: Path) -> sqlite3.Connection:
        conn = _fresh(where / "state" / "caracole.sqlite")
        replay_fixture(conn, read_fixture(self.texts[fixture]))
        return conn

    def _merge(self, name: str, export: str, before: str, sites: list[str] | None) -> None:
        where = self.workdir / "merges" / name
        where.mkdir(parents=True)
        path = self.replayed_export(export, where)
        record: dict[str, Any] = {"fn": "caracole.index_transfer.merge", "kw": {"now": _stamp(NOW), "sites": sites}}
        with closing(self.replayed(before, where)) as conn:
            self._clock(_stamp(NOW))
            replayed = dump_fixture(conn)
            try:
                merged = index_transfer.merge(conn, path, sites, state_dir=where / "state", now=NOW, arrivals=False)
            except index_transfer.TransferError:
                record["err"] = "TransferError"
                after = before
                assert dump_fixture(conn) == replayed  # nothing written
                assert not (where / "state" / "backups").exists() or not list((where / "state" / "backups").iterdir())
            else:
                record["out"] = _report(merged)
                after = f"{name}-after"
                self.texts[after] = _fixture(dump_fixture(conn), after)
            finally:
                self._clock(BUILT)
        record["fixture"] = {"export": f"{export}-export", "before": before, "after": after}
        self.merges.append(record)

    def _export(self, name: str, peer: str | None, pages: dict[str, list[str]] | None, note: str) -> None:
        where = self.workdir / "exports-of-reads" / name
        where.mkdir(parents=True)
        path = where / "reads.sqlite"
        with closing(self.replayed("reads-before", where)) as conn:
            if peer is not None:
                pages = noted_since(conn, peer)
            record: dict[str, Any] = {"fn": "caracole.index_transfer.export", "note": note,
                                      "kw": {"peer": peer, "pages": pages, "now": _stamp(NOW),
                                             "caracole": __version__}}
            try:
                exported = index_transfer.export(conn, path, now=NOW, pages=pages)
            except index_transfer.TransferError:
                record["err"] = "TransferError"
                assert not path.exists()
                record["fixture"] = {"before": "reads-before", "export": None}
            else:
                record["out"] = {"sites": list(exported.sites), "rows": exported.rows}
                with closing(sqlite3.connect(path, isolation_level=None)) as out:
                    (source,) = out.execute(f"SELECT value FROM {index_transfer.META} WHERE key = 'source'").fetchone()
                    assert Path(source) == where / "state" / "caracole.sqlite"
                    out.execute(f"UPDATE {index_transfer.META} SET value = ? WHERE key = 'source'", (PHONE_SOURCE,))
                    self.texts[f"{name}-export"] = _fixture(dump_fixture(out, raw=True), f"{name}-export")
                record["fixture"] = {"before": "reads-before", "export": f"{name}-export"}
        self.exports.append(record)

    def newest(self) -> list[dict[str, Any]]:
        out = []
        for fixture in NEWEST:
            where = self.workdir / "newest" / fixture
            where.mkdir(parents=True)
            record: dict[str, Any] = {"fn": "caracole.index_transfer.newest", "fixture": fixture}
            with closing(self.replayed(fixture, where)) as conn:
                try:
                    record["out"] = index_transfer.newest(conn)
                except OverflowError:
                    record["err"] = "OverflowError"
            out.append(record)
        return out


@pytest.fixture(scope="module")
def corpus(tmp_path_factory) -> Corpus:
    with pytest.MonkeyPatch.context() as monkeypatch:
        made = Corpus(tmp_path_factory.mktemp("index-corpus"), monkeypatch)
        made.make()
        yield made


# --- stamps.parse ------------------------------------------------------------------------------------------------

STAMPS = [
    "2026-10-18T03:30:00Z", "2026-10-18T03:30:00", "2026-10-18", "20261018", "2026-W42-7", "2026W427", "2026-W42",
    "2026W42", "2026-W53-1", "2020-W53-7", "2026-W00-1", "2026-W01-0", "2026-W01-8", "0001-W01-1", "9999-W52-5",
    "9999-W52-6", "2026-10-18 03:30", "2026-10-18T03", "2026-10-18T0330", "2026-10-18T033000", "20261018T033000Z",
    "2026-10-18T03:30:00.5", "2026-10-18T03:30:00,5", "2026-10-18T03:30:00.123456789123", "2026-10-18T033000,5",
    "2026-10-18T03:30:00+02:00", "2026-10-18T03:30:00-05:30", "2026-10-18T03:30:00+0530", "2026-10-18T03:30:00+05",
    "2026-10-18T03:30:00-00:00", "2026-10-18T03:30:00+23:59:59.999999", "2026-10-18T03:30:00-23:59:59.999999",
    "2026-10-18T03:30:00+24:00", "2026-10-18T03:30:00+05:60", "2026-10-18T03:30:00+05:30:60",
    "2026-10-18T03:30:00+00:00:00.000001", "2026-10-18T03:30:00+0", "2026-10-18T03:30:00+053",
    "2026-10-18T24:00:00", "2026-10-18T24:00", "2026-10-18T24", "2026-12-31T24:00", "2026-02-28T24:00Z",
    "2024-02-29T24:00:00-00:00", "2026-02-29T24:00", "2026-10-00T24:00", "2026-00-00T24:00:00", "2026-13-01T24:00",
    "9999-12-31T24:00", "2026-10-18T24:00:01", "2026-10-18T24:00:00.0000001", "2026-10-18T25:00",
    "2026-10-18T03:60", "2026-10-18T03:30:60", "2026-10-18T", "2026-10-18T03:30:00.", "2026-10-18T03:30:00.Z",
    "2026-10-18T03:30:00+", "2026-10-18T03:30:00-", "2026-10-18T03:30:00ZZ", "2026-10-18T03:30:00Z+05",
    "2026-10-18T03:30:00Z ", "2026-10-18T03:30:00 ", "2026-10-18T3:30", "2026-10-18T0330:00", "2026-10-18T03:3000",
    "2026-10-18T03:30:00.12a", "2026-10-18T03,5", "2026-10-18T03:30,5", "2026-10-18T03:30:00x+05:00",
    "2026-10-18T03:30:00xZ", "2026-10-18T03:30:00x", "2026-10-18T03x+05", "2026-10-18T03:30:001Z",
    "2026-10-18T03:30:00ab+05:00", "2026-10-18 03:30:00.123456T+05:30", "20261018T03300005-0130",
    "2026-10-18é03:30", "2026-10-18€03:30", "2026-10-18𝄞03:30", "20261018é0330", "2026W42é03", "2026-W42-7é03",
    "2026-10-18T03:30:00é+05:00", "2026-10-18T03:30:00.5é+05:00", "2026-10-18 03:30:00.123456٣+0530",
    "2026-10-18é", "２０２６-10-18", "2026-10-1٨", "2026-291", "2026-1018", "2026101", "2261018", "0000-01-01",
    "0001-01-01T00:00:00", "0001-01-01T00:00:00+01:00", "0001-01-01T00:59:59.999999-00:00:00.000001",
    "9999-12-31T23:59:59.999999", "9999-12-31T23:59:59-01:00", "9999-12-31T23:59:59+01:00", "", "x", "2026",
    "2026-10", "2026-1-1", " 2026-10-18", "+2026-10-18", "2026_10_18", "2026-10-18\x00", "2026-10-18T03:30\x00Z",
]
NOT_STRINGS: list[Any] = [None, 0, 0.0, -0.0, False, [], {}, 5, 1.5, True, [1], {"a": 1}]
FUZZ_SEEDS = ["2026-10-18T03:30:00Z", "2026-W42-7T03:30:00.123+01:00", "20261018T0330", "2026W427 0330,1234567-0100",
              "2026-12-31T24:00:00", "2026W53", "2026-10-18 03:30:00.123456+05:30", "20261018T033000.5-0130"]
FUZZ_ALPHABET = "0123456789" * 3 + "-:T Z+.,W é ٣１_x\x00"


def _fuzzed(n: int) -> list[str]:
    """Mutations of times, seeded: the edges of the reading, a sample around them."""
    rng = random.Random(20261103)
    out: list[str] = []
    while len(out) < n:
        s = list(rng.choice(FUZZ_SEEDS))
        for _ in range(rng.randint(1, 3)):
            i, op = rng.randint(0, len(s)), rng.randint(0, 2)
            if op == 0 and s:
                s.pop(min(i, len(s) - 1))
            elif op == 1:
                s.insert(i, rng.choice(FUZZ_ALPHABET))
            elif s:
                s[min(i, len(s) - 1)] = rng.choice(FUZZ_ALPHABET)
        text = "".join(s)
        if text not in out:
            out.append(text)
    return out


def _parsed(value: Any) -> dict[str, Any]:
    record: dict[str, Any] = {"fn": "caracole.stamps.parse", "args": [value]}
    try:
        when = stamps.parse(value)
    except (OverflowError, TypeError) as e:
        record["err"] = type(e).__name__
    else:
        record["out"] = None if when is None else when.isoformat()
    return record


def stamps_text() -> str:
    values = [*STAMPS, *[f for f in _fuzzed(1500) if f not in STAMPS], *NOT_STRINGS]
    return jsonl([_parsed(v) for v in values], corpus="index/stamps", made_by=MADE_BY)


# --- the tests ---------------------------------------------------------------------------------------------------


def test_fresh_kv_json_is_what_a_new_database_holds_once_each_index_made_its_keys_current():
    text = fresh_kv_text()
    check(FRESH_KV, text)
    assert set(json.loads(text)["kv"]) == {"ug:artist_tabs:keys", "ug:directory:keys", "lacuerda:index:keys",
                                           "harptabs:index:keys", "harptabs:artists:keys", "gametabs:games:keys"}


@pytest.mark.parametrize("name", [*(f"{e}-export" for e in EXPORTS), *(f"{p}-before" for p in PHONES),
                                  *(f"{c[0]}-export" for c in EXPORT_CASES if c[0] not in ("reads-sitemaps",
                                                                                             "reads-unknown")),
                                  *(f"{m[0]}-after" for m in MERGES if m[0] not in
                                    ("schema", "format", "columns", "nometa", "not-held", "unknown")),
                                  *(f"{m[0]}-export" for m in NIGHT_MERGES),
                                  *(f"{m[0]}-after" for m in NIGHT_MERGES if m[0] != "unreadable")])
def test_a_fixture_is_its_database_dumped(corpus, name):
    check(FIXTURES / f"{name}.jsonl", corpus.texts[name])


def test_merge_jsonl_is_what_index_transfer_merge_takes(corpus):
    check(INDEX / "merge.jsonl", jsonl(corpus.merges, corpus="index/merge", made_by=MADE_BY))


def test_export_jsonl_is_what_index_transfer_export_makes_of_the_phones_reads(corpus):
    check(INDEX / "export.jsonl", jsonl(corpus.exports, corpus="index/export", made_by=MADE_BY))


def test_the_phones_export_holds_the_pages_noted_since_the_last_push_and_how_their_rows_are_keyed(corpus):
    by_name = {r["fixture"]["export"]: r for r in corpus.exports if "out" in r}
    assert by_name["reads-export"]["kw"]["pages"] == {
        "harptabs": ["artist/1178/billy-joel"], "ireal": [BOSSA], "lacuerda": ["busca.php", "estopa/"],
        "ug": [SONG_DONGYE, GONE]}
    assert by_name["reads-all-export"]["kw"]["pages"]["harptabs"] == ["artist/1178/billy-joel",
                                                                       "artist/50/the-beatles"]
    assert by_name["reads-none-export"]["out"] == {"sites": [], "rows": {}}
    rows = read_fixture(corpus.texts["reads-export"])
    tables = {r["table"] for r in rows if "table" in r}
    assert "ug_index" not in tables and "harptabs_index" not in tables  # made, but no sitemap's row
    assert {r["row"]["key"] for r in rows if r.get("table") == "kv"} == {
        "ug:artist_tabs:keys", "lacuerda:index:keys", "harptabs:artists:keys", "ireal:charts:keys"}
    assert {r["row"]["path"] for r in rows if r.get("table") == "ireal_threads"} == {BOSSA}
    assert {r["row"]["page"] for r in rows if r.get("table") == "ug_artist_tabs"} == {SONG_DONGYE}
    assert by_name["reads-export"]["out"]["rows"]["ug_artist_tabs"] == 2
    assert {m["note"] for m in corpus.exports if "err" in m} == {c[3] for c in EXPORT_CASES[-2:]}


def test_have_jsonl_is_the_document_a_phone_asks_for_the_part_it_lacks_with(corpus):
    check(INDEX / "have.jsonl", jsonl(corpus.haves(), corpus="index/have", made_by=MADE_BY))


def test_each_have_document_is_read_by_the_route_and_a_computer_holding_the_same_sends_no_sitemap(corpus, tmp_path):
    for record in corpus.haves():
        name = record["kw"]["name"]
        sites, have = index_transfer.read_have(json.loads(record["text"]))  # as the route reads its body
        assert list(sites) == record["out"]["sites"], name
        with closing(corpus.replayed(record["fixture"], tmp_path / name)) as conn:  # a computer whose index is its
            path = tmp_path / name / "export.sqlite"
            index_transfer.export(conn, path, sites, now=NIGHT_EXPORT, have=have)
            with closing(sqlite3.connect(path)) as out:
                cut = json.loads(out.execute(f"SELECT value FROM {index_transfer.META} WHERE key = 'partial'")
                                 .fetchone()[0])
                for site in sites:
                    mapped = index_transfer.SITEMAPPED[site]
                    records = index_transfer._records(conn, "main", mapped.key)
                    named = {n for n, r in records.items() if isinstance(r, dict)}
                    validated = {n for n in named if records[n].get("etag") is not None
                                 or records[n].get("last_modified") is not None}
                    assert set(cut[site]["same"]) == validated, (name, site)  # every one it can tell left out
                    sent = {r[0] for r in out.execute(f"SELECT DISTINCT {mapped.column} FROM {mapped.table}")}
                    if site == "lacuerda":
                        sent = {p for p in sent if p.startswith("tabs/")}
                    assert sent <= named - validated, (name, site, sent)  # rows of those with no validators alone
    whole = next(r for r in corpus.haves() if r["kw"]["name"] == "whole-cut")
    assert whole["out"]["have"]["ug"]["since"] == _stamp(NOW)  # newer-export was asked with it (_night)


# The HTTP seam the phone asks the part it lacks over (web/peer_routes.py; core.sync.PeerClient.indexNewer): stated
# once, so that a route moved or a fallback widened shows on both sides, never as a silent whole download.
NEWER_ROUTE = {"method": "POST", "path": "/peer/index/newer", "body": "json", "limit": 1024 * 1024,
               "token_header": "X-Caracole-Form-Token", "content_type": "application/json",
               "whole_instead": [404, 405, 413]}


def test_route_jsonl_states_the_route_the_phone_asks_its_part_over():
    record = {"fn": "caracole.web.peer_routes.ROUTES", "note": "POST /peer/index/newer: the phone asks the part of "
              "the indexes it lacks; whole_instead, the statuses after which it asks for the whole", "out": NEWER_ROUTE}
    check(INDEX / "route.jsonl", jsonl([record], corpus="index/route", made_by=MADE_BY))


def test_the_route_is_where_the_record_says_and_never_answers_a_fallback_status_but_for_its_own_reason(cfg, conn):
    from caracole.web import app as web_app
    from caracole.web import peer_routes
    from caracole.web.app import WebApp
    from caracole.web.jobs import JobQueue

    from test_web_app import ALLOWED, Recorder

    [route] = [r for r in peer_routes.ROUTES if r.path == NEWER_ROUTE["path"]]
    assert (route.method, route.body, route.limit) == (NEWER_ROUTE["method"], NEWER_ROUTE["body"],
                                                       NEWER_ROUTE["limit"])
    assert web_app.TOKEN_HEADER == NEWER_ROUTE["token_header"].lower()
    app = WebApp(cfg, JobQueue(Recorder(), limit=3), allowed=ALLOWED, csrf="tok")
    assert app.body_limit("POST", NEWER_ROUTE["path"]) == NEWER_ROUTE["limit"]  # past it, 413: the whole instead
    # A document it can't read is a 400, never a status the phone reads as an older computer's.
    answer = peer_routes.index_newer(app, {"sites": ["spotify"]})
    assert answer.status == 400 and answer.status not in NEWER_ROUTE["whole_instead"]


def test_newest_jsonl_is_what_index_transfer_newest_says(corpus):
    check(INDEX / "newest.jsonl", jsonl(corpus.newest(), corpus="index/newest", made_by=MADE_BY))


@pytest.mark.parametrize("k", range(NEWEST_SOURCES))
def test_each_place_newest_reads_is_the_newest_of_its_site_in_one_phone(tmp_path, k):
    with closing(_fresh(tmp_path / "caracole.sqlite")) as conn:
        newest_source(k)(conn)
        assert index_transfer.newest(conn) == {name: _stamp(LATE + timedelta(hours=j))
                                               for j, name in enumerate(index_transfer.SITES)}


def test_stamps_jsonl_is_how_stamps_parse_reads_a_time():
    check(INDEX / "stamps.jsonl", stamps_text())


def test_sites_jsonl_is_index_transfers_sites():
    records = [{"fn": "caracole.index_transfer.SITES", "args": [name], "out": site}
               for name, site in index_transfer.SITES.items()]
    check(INDEX / "sites.jsonl", jsonl(records, corpus="index/sites", made_by=MADE_BY))


def test_a_fresh_phone_seeded_merges_an_export_and_re_keys_nothing(corpus):
    # The done_when the Kotlin side checks too: the keys records as fresh_kv.json made them, every stale row as the
    # export holds it; the unseeded phone re-keys them all.
    def rows(fixture: str) -> list[dict[str, Any]]:
        return read_fixture(corpus.texts[fixture])

    seeded = json.loads(fresh_kv_text())["kv"]
    after = {r["kv"]: r["value"] for r in rows("fresh-after") if "kv" in r}
    assert all(after[k] == v for k, v in seeded.items())
    stale = [r for r in rows("fresh-after") if "row" in r and STALE in r["row"].values()]
    assert {r["table"] for r in stale} == {"ug_artist_tabs", "ug_directory", "lacuerda_index", "harptabs_index",
                                           "harptabs_artist_tabs", "gametabs_game_tabs"}
    assert not [r for r in rows("unseeded-after") if "row" in r and STALE in r["row"].values()]
    assert not [r for r in rows("rekey-after") if "row" in r and STALE in r["row"].values()]


def test_the_phone_merge_takes_what_was_read_later_and_marks_the_songs_new_tabs_are_for(corpus):
    merged = next(m for m in corpus.merges if m["fixture"]["after"] == "phone-after")["out"]
    taken = {s["site"]: dict(map(tuple, s["taken"])) for s in merged["sites"]}
    assert taken["ug"] == {"sitemap": 2, "tab of its artist pages": 2, "artist of its directory": 1,
                           "artist page read of its directory": 1}
    assert taken["lacuerda"] == {"listing page": 1, "artist page": 1, "row of its search's answers": 1}
    assert taken["gtptabs"] == {"sitemap": 2} and taken["musescore"] == {"sitemap": 1}
    assert taken["harptabs"] == {"sitemap": 1, "artist page": 1} and taken["gametabs"] == {"sitemap": 1,
                                                                                            "game page": 1}
    assert taken["ireal"] == {"sitemap": 1, "thread page": 2}  # Thad Jones's, and one gone since
    ireal = next(s for s in merged["sites"] if s["site"] == "ireal")
    assert ireal["records"] == ["sitemaps read whole", "its playlist forums"]
    songs = {r["row"]["title"]: r["row"] for r in read_fixture(corpus.texts["phone-after"]) if r.get("table") == "songs"}
    assert {t for t, s in songs.items() if s["ug_dirty"]} == {"Wonderwall", "Creep"}
    assert songs["Creep"]["updated_at"] == _stamp(NOW) and songs["Song 2"]["updated_at"] == BUILT
    again = next(m for m in corpus.merges if m["fixture"]["before"] == "phone-after")["out"]
    assert not again["changed"] and not again["backup"]


def test_each_refusal_changes_nothing(corpus):
    refused = {m["fixture"]["export"] + str(m["kw"]["sites"]) for m in corpus.merges if "err" in m}
    assert refused == {"schema-exportNone", "format-exportNone", "columns-exportNone", "nometa-exportNone",
                       "partial-export['ug']", "partial-export['spotify']", "unreadable-exportNone"}


def _tables(corpus, fixture: str) -> list[dict[str, Any]]:
    """A phone fixture's index tables' rows and its sites' progress records (its songs, which a merge of new tabs
    marks, and kv apart)."""
    tables = {t for site in index_transfer.SITES.values() for t in site.tables}
    keys = {k for site in index_transfer.SITES.values() for k in site.kv}
    return [r for r in read_fixture(corpus.texts[fixture])
            if r.get("table") in tables or r.get("kv") in keys]


def test_the_phone_merging_the_computers_newer_part_ends_where_its_whole_export_takes_it(corpus):
    assert _tables(corpus, "newer-after") == _tables(corpus, "tonight-after")
    assert _tables(corpus, "uncut-after") == _tables(corpus, "tonight-after")
    rows = read_fixture(corpus.texts["newer-export"])
    # UG's 3, read again tonight, and its 2, which the phone holds a later read of (a record unlike the computer's: sent,
    # and the merge keeps the phone's): never 1, which the phone holds alike.
    assert {r["row"]["sitemap"] for r in rows if r.get("table") == "ug_index"} == {"2", "3"}
    assert {r["row"]["sitemap"] for r in rows if r.get("table") == "gtptabs_index"} == {"sitemap-tabs-2.xml"}
    newer = next(m for m in corpus.merges if m["fixture"]["export"] == "newer-export")["out"]
    tonight = next(m for m in corpus.merges if m["fixture"]["export"] == "tonight-export")["out"]
    assert [s["taken"] for s in newer["sites"]] == [s["taken"] for s in tonight["sites"]]


def test_a_sitemap_a_partial_export_says_it_left_out_is_never_read_as_gone(corpus):
    def of(fixture: str, table: str, sitemap: str) -> list[dict[str, Any]]:
        return [r for r in read_fixture(corpus.texts[fixture])
                if r.get("table") == table and r["row"]["sitemap"] == sitemap]

    assert of("lying-after", "gtptabs_index", "sitemap-tabs-2.xml") == of("phone-after", "gtptabs_index",
                                                                           "sitemap-tabs-2.xml")
    assert of("lying-after", "ug_index", "3") == of("phone-after", "ug_index", "3")
    records = {r["kv"]: json.loads(r["value"]) for r in read_fixture(corpus.texts["lying-after"])
               if r.get("kv") in ("ug:sitemaps", gtptabs_fetch.SITE.sitemaps_key)}
    before = {r["kv"]: json.loads(r["value"]) for r in read_fixture(corpus.texts["phone-after"])
              if r.get("kv") in ("ug:sitemaps", gtptabs_fetch.SITE.sitemaps_key)}
    assert records["ug:sitemaps"]["3"] == before["ug:sitemaps"]["3"]
    assert records[gtptabs_fetch.SITE.sitemaps_key]["sitemap-tabs-2.xml"] == \
        before[gtptabs_fetch.SITE.sitemaps_key]["sitemap-tabs-2.xml"]


def test_a_merge_that_moves_records_alone_backs_nothing_up(corpus):
    merged = next(m for m in corpus.merges if m["fixture"]["export"] == "records-export")["out"]
    assert merged["changed"] and not merged["backup"]
    assert merged["sites"] == [{"site": "gtptabs", "taken": [], "records": ["sitemaps found unchanged"],
                                "rows": {"gtptabs_index": [3, 3]}, "checked": 0}]
