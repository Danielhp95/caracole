import json
import random
import re
import socket
import sqlite3
from pathlib import Path

import pytest
from helpers.reads import Reads
from typer.testing import CliRunner

from caracole import db
from caracole.cli import build_app
from caracole.library import keep_file
from caracole.search import bare_id_hint, display_from_keys, search_index, search_library
from caracole.songs import find_song, update_song
from caracole.versions import upsert_version

from conftest import add_song

# (tab_id, artist_key, song_key, type); paths are built the way the sitemaps write them.
ROWS = [
    (4169, "radiohead", "creep", "chords"),
    (4170, "radiohead", "creep", "chords"),
    (4171, "radiohead", "creep", "chords"),
    (4172, "radiohead", "creep", "tabs"),
    (4173, "radiohead", "creep", "tabs"),
    (5001, "stone-temple-pilots", "creep", "chords"),
    (6002, "metallica", "creeping-death", "tabs"),
    (7001, "radiohead", "karma-police", "chords"),
    (1081460, "soda-stereo", "persiana-americana", "chords"),
    (1081462, "soda-stereo", "persiana-americana", "tabs"),
    (1081470, "soda-stereo", "persiana-americana-intro", "tabs"),
    (9001, "acdc", "highway-to-hell", "chords"),
    (9101, "r-e-m", "losing-my-religion", "chords"),
]
PINYIN_ROWS = [(8001, "song-dongye", "ban-ma-ban-ma", "chords")]


def index(conn, rows):
    conn.executemany(
        "INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) "
        "VALUES (?, ?, ?, ?, '1', 'x', ?)",
        [(tid, a, s, t, f"{a}/{s}-{t}-{tid}") for tid, a, s, t in rows],
    )


def keys(hits):
    return [(h.artist_key, h.song_key) for h in hits]


# --- display_from_keys -------------------------------------------------------------


@pytest.mark.parametrize("artist_key,song_key,expected", [
    ("soda-stereo", "de-musica-ligera", ("Soda Stereo", "De Musica Ligera")),
    ("matchbox-twenty", "3am", ("Matchbox Twenty", "3am")),
    ("r-e-m", "losing-my-religion", ("R E M", "Losing My Religion")),
])
def test_display_from_keys_title_cases_words(artist_key, song_key, expected):
    assert display_from_keys(artist_key, song_key) == expected


# --- search_index ------------------------------------------------------------------


def test_exact_title_ranks_first_and_popular_songs_lead_ties(conn):
    index(conn, ROWS)
    hits = search_index(conn, "creep")
    assert keys(hits)[:3] == [
        ("radiohead", "creep"), ("stone-temple-pilots", "creep"), ("metallica", "creeping-death"),
    ]
    assert hits[0].score == 100


def test_index_hit_groups_variant_slugs_and_counts_types(conn):
    index(conn, ROWS)
    top = search_index(conn, "creep")[0]
    assert dict(top.counts) == {"chords": 3, "tabs": 2}
    assert list(top.counts) == ["chords", "tabs"]
    assert top.labels == ()
    assert top.url == "https://tabs.ultimate-guitar.com/tab/radiohead/creep-chords-4169"


def test_variant_only_match_is_grouped_under_its_song(conn):
    index(conn, ROWS)
    top = search_index(conn, "Persiana Américana")[0]
    assert (top.artist_key, top.song_key) == ("soda-stereo", "persiana-americana")
    assert dict(top.counts) == {"chords": 1, "tabs": 2}
    assert top.labels == ("intro",)
    assert top.url == "https://tabs.ultimate-guitar.com/tab/soda-stereo/persiana-americana-chords-1081460"


def test_artist_and_title_beats_title_alone(conn):
    index(conn, ROWS)
    hits = search_index(conn, "stone temple pilots creep")
    assert keys(hits)[0] == ("stone-temple-pilots", "creep")
    assert hits[0].score == 100


def test_typo_in_the_longest_word_still_finds_the_song(conn):
    index(conn, ROWS)
    assert keys(search_index(conn, "radiohed creep"))[0] == ("radiohead", "creep")


@pytest.mark.parametrize("query,expected", [
    ("AC/DC", ("acdc", "highway-to-hell")),
    ("R.E.M.", ("r-e-m", "losing-my-religion")),
])
def test_names_made_of_initials(conn, query, expected):
    index(conn, ROWS)
    assert keys(search_index(conn, query))[0] == expected


def test_hit_names_come_from_ugs_slugs_which_keep_the_and_and(conn):
    conn.executemany(
        "INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) "
        "VALUES (?, ?, ?, 'chords', '1', 'x', ?)",
        [(389691, "rifles", "local-boy", "the-rifles/local-boy-chords-389691"),
         (767025, "adam-the-ants", "stand-deliver", "adam-and-the-ants/stand-and-deliver-chords-767025")],
    )
    hit = search_index(conn, "the rifles local boy")[0]
    assert (hit.artist, hit.title) == ("The Rifles", "Local Boy")
    hit = search_index(conn, "adam and the ants stand and deliver")[0]
    assert (hit.artist, hit.title) == ("Adam And The Ants", "Stand And Deliver")


def test_a_song_listed_only_by_its_variant_is_named_without_the_label(conn):
    index(conn, [(6236009, "misc-traditional", "froggy-went-a-courtin-intro", "chords")])
    hit = search_index(conn, "froggy went a courtin")[0]
    assert (hit.song_key, hit.labels) == ("froggy-went-a-courtin", ("intro",))
    assert hit.title == "Froggy Went A Courtin"


def test_limit_and_unrelated_rows_left_out(conn):
    index(conn, ROWS)
    hits = search_index(conn, "creep", limit=2)
    assert keys(hits) == [("radiohead", "creep"), ("stone-temple-pilots", "creep")]
    assert ("radiohead", "karma-police") not in keys(search_index(conn, "creep"))


@pytest.mark.parametrize("query", ["宋冬野", "斑马，斑马", "宋冬野 斑马"])
def test_chinese_queries_try_romanized_keys(conn, query):
    index(conn, ROWS + PINYIN_ROWS)
    assert keys(search_index(conn, query))[0] == ("song-dongye", "ban-ma-ban-ma")


@pytest.mark.parametrize("artist_key", ["song-dongye", "songdongye", "song-dong-ye"])
def test_pinyin_syllables_match_however_ug_hyphenates_them(conn, artist_key):
    index(conn, ROWS + [(8001, artist_key, "ban-ma-ban-ma", "chords")])
    assert keys(search_index(conn, "宋冬野"))[0] == (artist_key, "ban-ma-ban-ma")


def test_chinese_query_without_pinyin_rows_finds_nothing_and_hints_at_artist_url(conn):
    index(conn, ROWS)
    hits = search_index(conn, "宋冬野")
    assert hits == []
    hint = bare_id_hint("宋冬野", hits)
    assert hint is not None and "[artist_url]" in hint and "bare" in hint
    # It follows LaCuerda's hits too, which may match well: it names the index it means.
    assert hint.startswith("Nothing in Ultimate Guitar's offline catalogue matches well.")


def test_no_hint_for_a_plain_query_with_a_good_hit(conn):
    index(conn, ROWS)
    assert bare_id_hint("creep", search_index(conn, "creep")) is None


def test_no_hint_for_typographic_punctuation_around_a_strong_hit(conn):
    index(conn, ROWS)
    query = "AC/DC — “Highway to Hell”"
    hits = search_index(conn, query)
    assert keys(hits)[0] == ("acdc", "highway-to-hell") and hits[0].score >= 90
    assert bare_id_hint(query, hits) is None


def test_hint_for_an_accented_name_without_a_strong_hit(conn):
    index(conn, ROWS)
    hits = search_index(conn, "Joaquín Sabina")
    assert all(h.score < 90 for h in hits)
    assert "[artist_url]" in bare_id_hint("Joaquín Sabina", hits)


def test_accented_query_with_a_strong_hit_still_mentions_bare_ids_briefly(conn):
    index(conn, ROWS)
    hits = search_index(conn, "Persiana Américana")
    assert hits[0].score == 100
    brief = bare_id_hint("Persiana Américana", hits)
    assert "[artist_url]" in brief and "bare" in brief
    assert len(brief) < len(bare_id_hint("Persiana Américana", []))


def test_hint_says_the_paste_lines_key_is_the_artist():
    assert "artist's name" in bare_id_hint("joaquin sabina 19 dias", [])


def test_hint_paste_line_names_the_artist():
    hint = bare_id_hint("宋冬野 斑马", [], artist="宋冬野")
    assert '"宋冬野" = "https://www.ultimate-guitar.com/artist/…"' in hint and "<name>" not in hint
    assert '"Joaquín Sabina" = "https://www.ultimate-guitar.com/artist/' in bare_id_hint("Joaquín Sabina", [])


def test_hint_takes_a_tab_page_of_the_artist_too():
    for hint in (bare_id_hint("宋冬野", []), bare_id_hint("Persiana Américana", [], artist="Soda Stereo")):
        assert "or one of their tab pages" in hint


def test_hint_knows_an_entry_written_as_ug_names_the_artist():
    from caracole.overrides import Overrides

    o = Overrides(artist_url={"song-dongye-宋冬野": "https://tabs.ultimate-guitar.com/tab/4180894"},
                  artist_url_names={"song-dongye-宋冬野": "Song Dongye (宋冬野)"})  # as load_overrides keeps it
    hint = bare_id_hint("宋冬野", [], overrides=o)
    assert "overrides.toml has 宋冬野's page already (https://tabs.ultimate-guitar.com/tab/4180894)" in hint


MANA = '[artist_url]\n"Maná" = "https://www.ultimate-guitar.com/artist/mana_98"\n'


@pytest.mark.parametrize("query,hits", [("Joaquín Sabina", []), ("Persiana Américana", None)])
def test_hint_leaves_the_header_out_when_overrides_has_the_table(conn, query, hits):
    # A second [artist_url] header would make overrides.toml unreadable, as on the to-do page.
    from caracole.overrides import Overrides

    index(conn, ROWS)
    hits = search_index(conn, query) if hits is None else hits
    o = Overrides(artist_url={"mana": "https://www.ultimate-guitar.com/artist/mana_98"})
    hint = bare_id_hint(query, hits, overrides=o)
    assert "    [artist_url]\n" not in hint and "under the [artist_url] table it has already" in hint
    assert "    [artist_url]\n" in bare_id_hint(query, hits, overrides=Overrides())
    assert "    [artist_url]\n" in bare_id_hint(query, hits)


def test_hint_leaves_the_header_out_when_overrides_has_the_table_with_no_entry(tmp_path):
    # Its one line commented out: the file has the table still, and a second header would make it unreadable.
    from caracole.overrides import load_overrides

    path = tmp_path / "overrides.toml"
    path.write_text('[artist_url]\n# "Maná" = "https://www.ultimate-guitar.com/artist/mana_98"\n', encoding="utf-8")
    hint = bare_id_hint("Joaquín Sabina", [], overrides=load_overrides(path))
    assert "    [artist_url]\n" not in hint and "under the [artist_url] table it has already" in hint
    line = hint.split("\n\n")[1].strip().replace("…", "joaquin_sabina_1")
    path.write_text(path.read_text(encoding="utf-8") + line + "\n", encoding="utf-8")  # as the hint says
    assert set(load_overrides(path).artist_url) == {"joaquin-sabina"}


def test_empty_query_finds_nothing(conn):
    index(conn, ROWS)
    assert search_index(conn, " — ") == []
    assert search_library(conn, "") == []


WORDS = (
    "love night heart blue fire rain summer dance dream girl road home light world time river moon "
    "song wild sweet black white angel city stone gold sun star money baby kiss tears ghost queen "
    "king band boys club hotel radio electric velvet silver paper glass iron sugar honey diamond"
).split()
TYPES = ("chords", "tabs")


def synthetic_rows(n, seed=7):
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        artist = "-".join(rng.sample(WORDS, 2)) + f"-{i % 997}"
        song = "-".join(rng.sample(WORDS, rng.randint(1, 4)))
        rows.append((10_000_000 + i, artist, song, rng.choice(TYPES)))
    return rows


@pytest.mark.parametrize("patterns", [
    ["%love%"], ["%love%", "%night%"], ["%creep%"], ["%u2%"], ["%r-e-m%", "%rem%"], ["%ban%ma%ban%ma%"],
    ["%song%dong%ye%"], ["%acdc%"], ["%nothing-at-all%"],
])
def test_the_prefilter_finds_through_the_key_index_what_a_scan_of_every_row_finds(conn, patterns):
    from caracole.ug.key_search import rows_like

    index(conn, synthetic_rows(3_000) + ROWS + PINYIN_ROWS)
    where = " OR ".join(f"artist_key LIKE ?{i} OR song_key LIKE ?{i}" for i in range(1, len(patterns) + 1))
    scan = conn.execute(f"SELECT artist_key, song_key, COUNT(*) FROM ug_index WHERE {where} "
                        "GROUP BY artist_key, song_key", patterns).fetchall()
    assert sorted(rows_like(conn, patterns)) == sorted(tuple(r) for r in scan)


def test_a_common_word_brings_in_its_shortest_keys_and_those_every_word_is_in(conn, monkeypatch):
    # "the" or "love" is in tens of thousands of keys: ranking them all took a second a keystroke.
    from caracole.ug import key_search

    monkeypatch.setattr(key_search, "KEYS_PER_PATTERN", 2)
    index(conn, [(1, "x", "love", "chords"), (2, "y", "lovely", "chords"), (3, "z", "glove-box", "chords"),
                 (4, "w", "i-love-you-baby", "chords"), (5, "v", "baby", "chords"), (6, "u", "babylon", "chords")])
    found = {song for _, song, _ in key_search.rows_like(conn, ["%love%"])}
    assert found == {"love", "lovely"}  # the two shortest
    both = {song for _, song, _ in key_search.rows_like(conn, ["%love%", "%baby%"])}
    assert both == {"love", "lovely", "baby", "babylon", "i-love-you-baby"}  # and the one with both words


def test_the_prefilter_reads_the_trigram_index_not_every_row(conn):
    from caracole.ug import key_search

    plans = []
    real = conn.execute

    class Spy:
        def execute(self, sql, *args):
            if "ug_keys_fts" in sql:
                plans.append(" ".join(r[3] for r in real(f"EXPLAIN QUERY PLAN {sql}", *args)))
            return real(sql, *args)

    index(conn, ROWS)
    key_search.rows_like(Spy(), ["%creep%"])
    assert plans and all("VIRTUAL TABLE INDEX" in p for p in plans)


def test_index_search_reads_no_more_than_it_needs_on_a_large_index(conn):
    conn.execute("BEGIN")
    index(conn, synthetic_rows(50_000) + ROWS + PINYIN_ROWS)
    conn.execute("COMMIT")
    for query in ("radiohead creep", "radiohed creep", "persiana americana", "宋冬野 斑马", "love", "AC/DC"):
        with Reads(conn) as read:
            hits = search_index(conn, query)
        assert hits, query
        # Its rows come by the keys' trigram index (ug/key_search.py), never a pass over every row or key; and into
        # Python a few of them, never all a common word is in ("love" is in thousands here).
        assert read.scans("ug_index", "ug_keys") == [], query
        assert read.rows <= 50_000 // 10, (query, read.rows)
    assert keys(search_index(conn, "radiohead creep"))[0] == ("radiohead", "creep")


# --- search_library ----------------------------------------------------------------


def test_library_search_ignores_accents_and_case(conn):
    add_song(conn, "Soda Stereo", "De Música Ligera")
    add_song(conn, "Radiohead", "Creep")
    assert [h.song.title for h in search_library(conn, "MUSICA")] == ["De Música Ligera"]


@pytest.mark.parametrize("query", ["ban ma", "banma", "song dongye", "斑马斑马", "宋冬野"])
def test_library_search_matches_han_text_and_pinyin(conn, query):
    add_song(conn, "宋冬野", "斑马，斑马")
    add_song(conn, "Radiohead", "Creep")
    hits = search_library(conn, query)
    assert [h.song.artist for h in hits] == ["宋冬野"]


def test_library_search_finds_simplified_titles_from_traditional_characters(conn):
    add_song(conn, "宋冬野", "斑马，斑马")
    add_song(conn, "Radiohead", "Creep")
    assert [h.song.artist for h in search_library(conn, "斑馬")] == ["宋冬野"]


def test_library_search_matches_any_of_a_songs_artists(conn):
    add_song(conn, "Shakira", "La Tortura", artists=["Shakira", "Alejandro Sanz"])
    add_song(conn, "Radiohead", "Creep")
    assert [h.song.title for h in search_library(conn, "alejandro sanz")] == ["La Tortura"]


def test_library_search_finds_songs_of_any_status(conn):
    s = add_song(conn, "Radiohead", "Creep")
    update_song(conn, s.id, status="ignored")
    assert [h.song.id for h in search_library(conn, "creep")] == [s.id]


def test_library_search_ranks_exact_titles_first_and_limits(conn):
    add_song(conn, "Metallica", "Creeping Death")
    add_song(conn, "Radiohead", "Creep")
    add_song(conn, "TLC", "Creep")
    hits = search_library(conn, "creep", limit=2)
    assert sorted(h.song.artist for h in hits) == ["Radiohead", "TLC"]
    assert [h.song.artist for h in search_library(conn, "creep")][-1] == "Metallica"


def test_library_search_artist_with_typo(conn):
    add_song(conn, "Radiohead", "Creep")
    add_song(conn, "Soda Stereo", "Persiana Americana")
    assert [h.song.artist for h in search_library(conn, "radiohed")] == ["Radiohead"]


def test_library_search_without_a_match(conn):
    add_song(conn, "Radiohead", "Creep")
    assert search_library(conn, "zzzz qqqq") == []


# --- gtptabs.com's and MuseScore's offline indexes -------------------------------------------


def gtptabs_pages(conn, *urls):
    """gtptabs.com's song pages, as its sitemaps list them (gtptabs.parse_page_url makes the rows)."""
    from caracole.gtptabs import parse_page_url

    rows = [parse_page_url(u) for u in urls]
    conn.executemany("INSERT INTO gtptabs_index (path, artist_path, artist_key, title_key, base_key, sitemap) "
                     "VALUES (?, ?, ?, ?, ?, '1')", [tuple(r) for r in rows])


def musescore_pages(conn, *urls):
    from caracole.musescore import parse_song_url

    conn.executemany("INSERT INTO musescore_index (page_id, path, title_key, sitemap) VALUES (?, ?, ?, '1')",
                     [tuple(parse_song_url(u)) for u in urls])


GTP = "https://gtptabs.com/tabs/"


def test_gtptabs_pages_are_found_by_artist_and_title_or_either_alone(conn):
    from caracole.search import search_gtptabs

    gtptabs_pages(conn, GTP + "18/radiohead/creep.html", GTP + "18/radiohead/creep-2.html",
                  GTP + "18/radiohead/karma-police.html", GTP + "20/stone-temple-pilots/creep.html",
                  GTP + "13/metallica/creeping-death.html", GTP + "18/radiohead.html")
    hits = search_gtptabs(conn, "radiohead creep")
    assert [(h.artist_key, h.title_key) for h in hits][:1] == [("radiohead", "creep")]
    first = hits[0]
    assert (first.source, first.artist, first.title, first.uploads) == ("gtptabs", "Radiohead", "Creep", 2)
    assert first.url == GTP + "18/radiohead/creep.html"  # the first upload's page, never an artist page
    assert {(h.artist_key, h.title_key) for h in search_gtptabs(conn, "creep")} >= {
        ("radiohead", "creep"), ("stone-temple-pilots", "creep")}
    assert [h.title_key for h in search_gtptabs(conn, "radiohead")] == ["creep", "karma-police"]
    assert search_gtptabs(conn, "zzzz qqqq") == [] and search_gtptabs(conn, " — ") == []
    assert len(search_gtptabs(conn, "creep", limit=1)) == 1


def test_a_gtptabs_artist_filed_last_name_first_is_named_as_ultimate_guitar_names_them(conn):
    from caracole.search import search_gtptabs

    index(conn, [(1, "elton-john", "your-song", "chords")])
    gtptabs_pages(conn, GTP + "10/john-elton/your-song.html", GTP + "2/beatles-the/yesterday.html")
    [elton] = search_gtptabs(conn, "your song")
    assert (elton.artist, elton.title) == ("Elton John", "Your Song")  # not "John Elton", the site's filing
    [beatles] = search_gtptabs(conn, "yesterday")
    assert beatles.artist == "Beatles"  # no UG row: from its key


def test_gtptabs_songs_counts_the_titles_gtptabs_com_lists_by_an_artist_each_once(conn):
    # The "Guitar Pro 2" of an artist's header on the library page, while it searches.
    from caracole.search import gtptabs_songs

    gtptabs_pages(conn, GTP + "18/radiohead/creep.html", GTP + "18/radiohead/creep-2.html",
                  GTP + "18/radiohead/karma-police.html", GTP + "18/radiohead.html",
                  GTP + "20/stone-temple-pilots/creep.html", GTP + "10/john-elton/your-song.html",
                  GTP + "10/john-elton/rocket-man.html", GTP + "2/beatles-the/yesterday.html")
    assert gtptabs_songs(conn, "Radiohead") == 2  # Creep's two uploads are one song, the artist's page none
    assert gtptabs_songs(conn, "Elton John") == 2  # filed last name first
    assert gtptabs_songs(conn, "The Beatles") == 1 and gtptabs_songs(conn, "Stone Temple Pilots") == 1
    assert gtptabs_songs(conn, "Muse") == 0 and gtptabs_songs(conn, "") == 0 and gtptabs_songs(conn, " — ") == 0


def test_musescore_pages_are_found_by_their_whole_title_alone(conn):
    from caracole.search import search_musescore

    index(conn, [(1, "oasis", "wonderwall", "chords"), (2, "oasis", "live-forever", "chords")])
    musescore_pages(conn, "https://musescore.com/song/wonderwall-1524", "https://musescore.com/song/wonderwall-99",
                    "https://musescore.com/song/creep-7", "https://musescore.com/song/live_forever-8")
    hits = search_musescore(conn, "wonderwall")
    assert [(h.source, h.title, h.artist, h.url) for h in hits] == [
        ("musescore", "Wonderwall", "", "https://musescore.com/song/wonderwall-99"),
        ("musescore", "Wonderwall", "", "https://musescore.com/song/wonderwall-1524")]
    # The artist's words around the title are left for it, the sitemaps naming no artist: Oasis has a Wonderwall.
    assert [h.url for h in search_musescore(conn, "oasis wonderwall")][:1] == ["https://musescore.com/song/wonderwall-99"]
    assert [h.title for h in search_musescore(conn, "live forever oasis")] == ["Live Forever"]
    assert search_musescore(conn, "wonder") == []  # a part of a word is no title
    musescore_pages(conn, "https://musescore.com/song/ban_ma_ban_ma-5")
    assert [h.url for h in search_musescore(conn, "斑马，斑马")] == ["https://musescore.com/song/ban_ma_ban_ma-5"]
    assert len(search_musescore(conn, "wonderwall", limit=1)) == 1



def gametabs_index(conn) -> None:
    """gametabs.net's index: the captured sitemaps' rows, and Actraiser's and Hollow Knight's game pages read."""
    from datetime import UTC, datetime

    from helpers.gametabs_site import fixture

    from caracole.gametabs import parse_game_page, parse_page_url
    from caracole.gametabs_index import store_game_page
    from caracole.ug.sitemap import iter_locs

    for name in ("sitemap_1.xml", "sitemap_2.xml"):
        rows = [r for r in map(parse_page_url, iter_locs(fixture(name).encode())) if r is not None]
        conn.executemany("INSERT INTO gametabs_index (path, kind, game, slug, page, key, slug_key, sitemap) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", [(*r, name) for r in rows])
    now = datetime(2026, 10, 28, tzinfo=UTC)
    for game in ("actraiser", "hollow-knight"):
        store_game_page(conn, f"tabs/{game}", parse_game_page(fixture(f"game_{game}.html")), now)


def ireal_index(conn) -> None:
    """iReal Pro's forum's index: the captured sitemap's threads, and the Jazz 1460 Standards and Thad Jones's Groove
    Merchant thread read."""
    from datetime import UTC, datetime

    from helpers.ireal_site import fixture

    from caracole.ireal import parse_page_url, parse_thread_page
    from caracole.ireal_index import store_thread_page
    from caracole.ug.sitemap import iter_locs

    rows = [r for r in map(parse_page_url, iter_locs(fixture("sitemap-1.xml").encode())) if r is not None]
    conn.executemany("INSERT INTO ireal_index (path, thread, slug, key, sitemap) VALUES (?, ?, ?, ?, 'sitemap-1')", rows)
    now = datetime(2026, 11, 18, tzinfo=UTC)
    for name in ("thread_jazz-1460-standards.12753.html", "thread_groove-merchant-thad-jones.9518.html"):
        store_thread_page(conn, parse_thread_page(fixture(name)), now)


def test_ireal_finds_a_chart_by_its_title_its_composer_named_first_name_first(conn):
    from caracole.search import search_ireal

    ireal_index(conn)
    hit = search_ireal(conn, "misty")[0]
    assert (hit.source, hit.title, hit.artist, hit.url, hit.uploads, hit.via, hit.page, hit.score) == (
        "ireal", "Misty", "Erroll Garner", "https://forums.irealpro.com/threads/jazz-1460-standards.12753/#post-31492",
        1, "title", "threads/jazz-1460-standards.12753/", 100.0)
    # A title iReal Pro writes with its article last reads as people write it.
    assert search_ireal(conn, "the girl from ipanema")[0].title == "The Girl From Ipanema"
    # By its composer and its title together; the two charts of one thread are one hit, its latest post's address.
    groove = search_ireal(conn, "thad jones groove merchant")[0]
    assert (groove.title, groove.artist, groove.uploads, groove.via, groove.url) == (
        "Groove Merchant", "Thad Jones", 2, "both",
        "https://forums.irealpro.com/threads/groove-merchant-thad-jones.9518/#post-38106")
    assert search_ireal(conn, "garner")[0].title == "Misty"  # by the composer alone
    assert search_ireal(conn, "nothing like this") == []


def test_ireal_finds_a_composer_by_his_name_written_with_or_without_its_accents(conn):
    from datetime import UTC, datetime

    from helpers.ireal_site import link, thread_page

    from caracole.ireal import parse_thread_page
    from caracole.ireal_index import store_thread_page
    from caracole.search import search_ireal

    path = "threads/corcovado-antonio-carlos-jobim.501/"
    store_thread_page(conn, parse_thread_page(thread_page("Corcovado - Jobim", [(7, [link([
        ("Corcovado", "Jobim Antônio-Carlos", "Bossa Nova", "C", "[T44D9   |Ab7   Z ")])])], path=path)),
        datetime(2026, 11, 18, tzinfo=UTC))
    for query in ("antonio jobim", "antônio jobim", "ANTONIO"):
        assert [h.title for h in search_ireal(conn, query)] == ["Corcovado"], query


def test_ireal_reads_the_charts_of_the_pages_read_alone(conn):
    from caracole.search import search_ireal

    assert search_ireal(conn, "misty") == []  # an empty index answers nothing, and asks no site


def ireal_sitemaps(conn, *paths: str) -> None:
    """iReal Pro's forum's index as its sitemaps leave it, no thread read: the captured sitemap's threads, and
    ``paths`` besides."""
    from helpers.ireal_site import fixture

    from caracole.ireal import page_url, parse_page_url
    from caracole.ug.sitemap import iter_locs

    urls = [*iter_locs(fixture("sitemap-1.xml").encode()), *map(page_url, paths)]
    rows = [r for r in map(parse_page_url, urls) if r is not None]
    conn.executemany("INSERT INTO ireal_index (path, thread, slug, key, sitemap) VALUES (?, ?, ?, ?, 'sitemap-1')",
                     rows)


@pytest.fixture
def no_site(monkeypatch):
    """A client that fails on any request: a search sends none."""
    from caracole.http import PoliteClient

    def never(*args, **kwargs):
        raise AssertionError("a search asked a site")

    monkeypatch.setattr(PoliteClient, "get", never)


def ug_artists(conn, *keys: str) -> None:
    """Ultimate Guitar's index naming the artists of ``keys``, a song each: artists caracole knows by name."""
    from datetime import UTC, datetime

    from caracole.ug.index import upsert_rows

    upsert_rows(conn, [(990000 + n, key, "a-song", "chords", f"{key}/a-song-chords-{990000 + n}")
                       for n, key in enumerate(keys)], "1", datetime(2026, 11, 18, tzinfo=UTC))


def test_ireal_names_the_threads_its_sitemaps_list_by_a_known_artist_their_name_ends_with(conn, no_site):
    # "groove merchant": no thread read, so no chart known, but the sitemaps name two threads whose slugs begin with
    # it. A slug says nothing itself of where its title ends: the longest run of its last words that is an artist
    # caracole knows (Ultimate Guitar's, a composer of the charts read, one of your library's) is its by-line, the
    # words before it its title, as the slug spells them; none known, its words are a title alone. The oldest first.
    from caracole.search import search_ireal, search_ireal_threads

    ireal_sitemaps(conn)
    assert search_ireal(conn, "groove merchant") == []
    assert [(h.title, h.artist, h.artist_key) for h in search_ireal_threads(conn, "groove merchant")] == [
        ("Groove Merchant Thad Jones", "", ""), ("Groove Merchant Jerome Richardson", "", "")]
    ug_artists(conn, "thad-jones", "jerome-richardson")
    hits = search_ireal_threads(conn, "groove merchant")
    thread = "https://forums.irealpro.com/threads/"
    assert [(h.source, h.title, h.artist, h.url, h.page, h.via, h.score) for h in hits] == [
        ("ireal", "Groove Merchant", "Thad Jones", f"{thread}groove-merchant-thad-jones.9518/",
         "threads/groove-merchant-thad-jones.9518/", "title", 100.0),
        ("ireal", "Groove Merchant", "Jerome Richardson", f"{thread}groove-merchant-jerome-richardson.14294/",
         "threads/groove-merchant-jerome-richardson.14294/", "title", 100.0)]
    assert [(h.artist_key, h.title_key, h.slug) for h in hits] == [
        ("thad-jones", "groove-merchant", "groove-merchant-thad-jones"),
        ("jerome-richardson", "groove-merchant", "groove-merchant-jerome-richardson")]
    # A leading article as the slug spells it; the query whole is the slug: a title with nothing after it.
    assert [h.title for h in search_ireal_threads(conn, "The Girl from Ipanema")] == [
        "Girl From Ipanema Antiono Carlos Jobim", "The Girl From Ipanema Garota De Ipanema Jobim De Moraes Gimbel"]
    assert [(h.title, h.artist) for h in search_ireal_threads(conn, "jazz 1460 standards")] == [
        ("Jazz 1460 Standards", ""), ("Jazz 1460 Standards Individual Songs", "")]
    assert search_ireal_threads(conn, "nothing like this") == []
    assert search_ireal_threads(conn, "gro") == []  # whole words alone: no "groove" in "gro"


def test_ireal_takes_the_longest_known_name_a_slug_ends_with_after_the_querys_words(conn, no_site):
    # "misty-roses-tim-hardin" is Misty Roses by Tim Hardin, never Misty by "Roses Tim Hardin"; a name of one word
    # Ultimate Guitar knows (a band "Montgomery") is no by-line, a first name being left in the title; your library's
    # artists and the charts' composers count too, a composer of one word as iReal Pro writes him.
    from datetime import UTC, datetime

    from helpers.ireal_site import link, thread_page

    from caracole.ireal import parse_thread_page
    from caracole.ireal_index import store_thread_page
    from caracole.search import search_ireal_threads

    ireal_sitemaps(conn, "threads/misty-morning-traditional.30001/")
    ug_artists(conn, "tim-hardin", "hardin", "montgomery")
    add_song(conn, "Erroll Garner", "Concert by the Sea")
    store_thread_page(conn, parse_thread_page(thread_page("Amazing Grace", [(7, [link([
        ("Amazing Grace", "Traditional", "Ballad", "F", "[T34F   |Bb   Z ")])])],
        path="threads/amazing-grace-traditional.30002/")), datetime(2026, 11, 18, tzinfo=UTC))
    assert [(h.title, h.artist) for h in search_ireal_threads(conn, "misty")] == [
        ("Misty", "Erroll Garner"), ("Misty Roses", "Tim Hardin"), ("Misty Blue Bobby Montgomery", ""),
        ("Misty Morning", "Traditional")]


def test_ireal_names_a_thread_read_by_its_charts_never_by_its_name(conn, no_site):
    # Thad Jones's thread is read: its charts stand for it; Jerome Richardson's, never read, by its name.
    from caracole.search import search_ireal, search_ireal_threads

    ireal_index(conn)
    ug_artists(conn, "jerome-richardson")
    assert [(h.title, h.artist) for h in search_ireal(conn, "groove merchant")] == [("Groove Merchant", "Thad Jones")]
    assert [(h.title, h.artist) for h in search_ireal_threads(conn, "groove merchant")] == [
        ("Groove Merchant", "Jerome Richardson")]
    # The playlist read is no thread's name either: its tunes are its charts.
    assert [h.slug for h in search_ireal_threads(conn, "jazz 1460 standards")] == [
        "jazz-1460-standards-individual-songs"]


def test_ireal_names_no_thread_that_a_chart_found_stands_for(conn, no_site):
    # The Jazz 1460's Misty is Erroll Garner's: the thread named "misty-erroll-garner" is that song again, never a
    # line of its own nor one of the eight; one whose name spells the composer otherwise ("gillepsie") may stay. A
    # composer of the charts read is a by-line: "a-night-in-tunisia-dizzy-gillepsie" isn't his, so its words stand
    # alone.
    from caracole.search import search_ireal, search_ireal_threads

    ireal_index(conn)
    for query in ("misty", "autumn leaves", "all the things you are", "a night in tunisia"):
        charts = search_ireal(conn, query)
        named = [(h.title, h.artist) for h in search_ireal_threads(conn, query, charts=charts)]
        assert named == {"misty": [("Misty Roses Tim Hardin", ""), ("Misty Blue Bobby Montgomery", "")],
                         "autumn leaves": [], "all the things you are": [],
                         "a night in tunisia": [("A Night In Tunisia Dizzy Gillepsie", "")]}[query], query
    # With no chart said, Erroll Garner's thread is named, by the composer of the chart read.
    assert [(h.title, h.artist) for h in search_ireal_threads(conn, "misty")][0] == ("Misty", "Erroll Garner")


def test_ireal_names_a_composers_threads_by_the_query_their_name_ends_with(conn, no_site):
    # Two words or more that end a slug are its by-line, the words before them its title: a composer's threads,
    # after those whose name begins with the query, the oldest first; read as the artist.
    from caracole.search import search_ireal_threads

    ireal_sitemaps(conn, "threads/tip-toe-thad-jones.30003/", "threads/thad-jones-big-band-charts.30004/",
                   "threads/mean-what-you-say-by-thad-jones.30007/")
    hits = search_ireal_threads(conn, "Thad Jones")
    assert [(h.title, h.artist, h.via, h.score) for h in hits] == [
        ("Thad Jones Big Band Charts", "", "title", 100.0), ("Groove Merchant", "Thad Jones", "artist", 90.0),
        ("Tip Toe", "Thad Jones", "artist", 90.0), ("Mean What You Say", "Thad Jones", "artist", 90.0)]
    assert [(h.title, h.artist) for h in search_ireal_threads(conn, "jerome kern")] == [
        ("All The Things You Are", "Jerome Kern")]
    # "… by thad jones": the title's last word "by" is the by-line's.
    named = [(h.title, h.artist) for h in search_ireal_threads(conn, "thad jones")]
    assert ("Mean What You Say", "Thad Jones") in named
    assert [h.title for h in search_ireal_threads(conn, "jones")] == [  # one word: no name of a composer by it
        "Groove Merchant Thad Jones", "Tip Toe Thad Jones", "Thad Jones Big Band Charts",
        "Mean What You Say By Thad Jones"]


def test_ireal_names_a_thread_the_query_is_in_the_middle_of_by_its_words_alone(conn, no_site):
    # The query's words anywhere in the slug, whole, in any order, after those it begins and ends: a title alone.
    from caracole.search import search_ireal_threads

    ireal_sitemaps(conn, "threads/blue-in-green-miles-davis.30000/")
    assert [(h.title, h.artist, h.score) for h in search_ireal_threads(conn, "blue")] == [
        ("Blue Bossa Kenny Dorham", "", 100.0), ("Blue In Green Miles Davis", "", 100.0),
        ("Misty Blue Bobby Montgomery", "", 90.0)]
    assert [(h.title, h.artist, h.artist_key, h.title_key) for h in search_ireal_threads(conn, "merchant thad")] == [
        ("Groove Merchant Thad Jones", "", "", "groove-merchant-thad-jones")]


def test_ireal_names_no_thread_for_a_query_of_short_words_alone(conn, no_site):
    # A word of three letters or more, an article aside, or nothing: "1", "i", "so" and "the" begin or hold slugs
    # by the hundred. In the middle of a name, every word of the query is one of three letters or more.
    from caracole.search import search_ireal_threads

    ireal_sitemaps(conn, "threads/1-4-rest-added-to-all-exported-files.20227/",
                   "threads/i-got-rhythm-george-gershwin.30005/", "threads/take-the-a-train-billy-strayhorn.30006/")
    for query in ("1", "i", "a", "so", "the", "in tunisia"):
        assert search_ireal_threads(conn, query) == [], query
    assert [h.title for h in search_ireal_threads(conn, "so what")] == [
        "So What Miles Davis", "So What Hoo Hah Gerry Mulligan"]
    assert [h.title for h in search_ireal_threads(conn, "i got rhythm")] == ["I Got Rhythm George Gershwin"]


def test_ireal_names_one_thread_of_a_name_the_sitemaps_list_twice(conn, no_site):
    from caracole.search import search_ireal_threads

    ireal_sitemaps(conn, *(f"threads/three-and-one-thad-jones.{n}/" for n in (30010, 30011, 30012)),
                   "threads/three-one-thad-jones.30013/")
    assert [h.page for h in search_ireal_threads(conn, "three and one")] == ["threads/three-and-one-thad-jones.30010/"]


def test_ireal_names_eight_threads_at_most(conn, no_site):
    from caracole.search import THREAD_ROWS, search_ireal_threads

    ireal_sitemaps(conn, *(f"threads/autumn-leaves-take-{n}.{40000 + n}/" for n in range(10)))
    ug_artists(conn, "joseph-kosma")
    hits = search_ireal_threads(conn, "autumn leaves")
    assert THREAD_ROWS == 8 and len(hits) == 8
    assert (hits[0].title, hits[0].artist) == ("Autumn Leaves", "Joseph Kosma")  # the oldest first
    assert len(search_ireal_threads(conn, "autumn leaves", 3)) == 3


def test_gametabs_finds_a_track_by_its_game_and_title_its_tabs_one_hit(conn):
    from caracole.search import GameTabHit, search_gametabs

    gametabs_index(conn)
    hits = search_gametabs(conn, "hollow knight resting grounds")
    hit = hits[0]
    assert (hit.source, hit.artist, hit.title, hit.url, hit.uploads, hit.via, hit.page, hit.score) == (
        "gametabs", "Hollow Knight", "Resting Grounds", "https://gametabs.net/tabs/hollow-knight/resting-grounds", 2,
        "both", "hollow-knight", 100.0)
    assert hit.tabs == (
        GameTabHit("Resting Grounds", "https://gametabs.net/tabs/hollow-knight/resting-grounds", 692, 5.0, ("Guitar",),
                   ("Christopher Larkin",)),
        GameTabHit("Resting Grounds", "https://gametabs.net/tabs/hollow-knight/resting-grounds-2", 430, 5.0,
                   ("Guitar",), ("Christopher Larkin",)))
    assert (hit.artist_key, hit.title_key) == ("hollow-knight", "resting-grounds")
    assert {h.via for h in hits[1:]} <= {"artist"} and all(h.score < hit.score for h in hits[1:])


def test_gametabs_finds_a_track_by_its_title_or_its_composer(conn):
    from caracole.search import search_gametabs

    gametabs_index(conn)
    [hit] = search_gametabs(conn, "fillmore")
    assert (hit.artist, hit.title, hit.via, hit.tabs[0].composers) == ("Actraiser", "Fillmore", "title",
                                                                       ("Yuzo Koshiro",))
    by_composer = search_gametabs(conn, "yuzo koshiro fillmore")
    assert (by_composer[0].title, by_composer[0].via) == ("Fillmore", "both")
    every = search_gametabs(conn, "yuzo koshiro", limit=10)
    assert {h.artist for h in every} == {"Actraiser"} and len(every) == 5  # Birth of People and of the People: two
    assert all(h.via == "artist" for h in every)


def test_gametabs_names_a_game_whose_page_wasnt_read_from_its_slug(conn):
    from caracole.search import search_gametabs

    gametabs_index(conn)
    hit = search_gametabs(conn, "aeris theme")[0]  # then other themes, weaker
    assert (hit.artist, hit.title, hit.url, hit.tabs[0].views, hit.tabs[0].composers) == (
        "Final Fantasy Vii", "Aeris Theme", "https://gametabs.net/tabs/final-fantasy-vii/aeris-theme", 0, ())
    # A repeated title's number is no part of it: "main-theme-108" is Main Theme, of its own game.
    assert {(h.artist, h.title) for h in search_gametabs(conn, "main theme", limit=10) if h.score == 100} == {
        ("Game Of Thrones", "Main Theme"), ("Age Of Empires Ii", "Main Theme"),
        ("Army Men Sarge039s Heroes", "Main Theme")}
    assert search_gametabs(conn, "zz") == [] and search_gametabs(conn, "nothing like it") == []


def harptabs_index(conn) -> None:
    """harptabs.com's index: the captured sitemap's rows, Billy Joel's captured artist page (7 of his 98 tabs), and a
    page of the Beatles' listing two of their 40; Ritchie Valens's page not read."""
    from datetime import UTC, datetime

    from helpers.harptabs_site import fixture

    from caracole.harptabs import ArtistPage, ListedTab, parse_artist_page, parse_page_url
    from caracole.harptabs_index import store_artist_page
    from caracole.ug.sitemap import iter_locs

    rows = [r for r in map(parse_page_url, iter_locs(fixture("sitemap.xml").encode())) if r is not None]
    conn.executemany("INSERT INTO harptabs_index (path, kind, page_id, key, sitemap) VALUES (?, ?, ?, ?, 'sitemap')",
                     rows)
    now = datetime(2026, 10, 27, tzinfo=UTC)
    store_artist_page(conn, "artist/1178/billy-joel", parse_artist_page(fixture("artist_1178_billy-joel.html")), now)
    store_artist_page(conn, "artist/50/the-beatles", ArtistPage("the beatles", 40, (
        ListedTab(926, "tab/926/yesterday", "Yesterday (intro)", key="C", views=9_000),
        ListedTab(172, "tab/172/yesterday", "yesterday", key="G", views=20_000, rating=4.5))), now)


def test_harptabs_finds_an_artists_tabs_a_song_a_hit_once_their_page_is_read(conn):
    # As Ultimate Guitar's index: by title, by artist and title, in either order; the tabs of one song by one artist
    # are one hit, the most viewed first ("Piano Man (C Harmonica)" and "((((Piano Man (Harmonica Intro)" are Piano Man).
    from caracole.search import search_harptabs

    harptabs_index(conn)
    artists, songs = search_harptabs(conn, "billy joel piano man")
    assert artists == []
    hit = songs[0]
    assert [(h.title, h.score) for h in songs] == [("piano man", 100.0), ("Vienna!", 75.0)]  # another of theirs, weaker
    assert (hit.source, hit.artist, hit.title, hit.url, hit.uploads, hit.via, hit.page) == (
        "harptabs", "billy joel", "piano man", "https://www.harptabs.com/tab/25/piano-man", 4, "both",
        "artist/1178/billy-joel")
    assert [(t.title, t.views, t.key) for t in hit.tabs] == [
        ("piano man", 1_100_000, "C"), ("Piano Man (C Harmonica)", 574_000, "C"),
        ("((((Piano Man (Harmonica Intro)", 177_000, None), ("Piano Man (Harp Intro)", 75_000, "C")]
    assert (hit.artist_key, hit.title_key) == ("billy-joel", "piano-man")
    # By its title alone: the artist's song, then a tab of that title whose artist no page read names, a possible match.
    _, songs = search_harptabs(conn, "piano man")
    assert [(h.artist, h.url, h.via) for h in songs] == [
        ("billy joel", "https://www.harptabs.com/tab/25/piano-man", "title"),
        ("", "https://www.harptabs.com/tab/29525/piano-man", "title")]
    _, songs = search_harptabs(conn, "vienna billy joel")
    assert [(h.artist, h.title, h.via) for h in songs][0] == ("billy joel", "Vienna!", "both")
    assert {h.via for h in songs[1:]} == {"artist"} and all(h.score < 90 for h in songs[1:])  # theirs, weaker


def test_harptabs_names_an_artist_with_their_most_viewed_songs_and_the_tabs_their_page_says(conn):
    from caracole.search import search_harptabs

    harptabs_index(conn)
    [joel], songs = search_harptabs(conn, "billy joel")
    assert (joel.source, joel.artist, joel.slug, joel.url, joel.score, joel.songs, joel.known, joel.part) == (
        "harptabs", "billy joel", "artist/1178/billy-joel", "https://www.harptabs.com/artist/1178/billy-joel", 100.0,
        98, 7, False)
    assert [t.title for t in joel.top] == ["piano man", "Vienna!", "She's Always a Woman"]
    assert songs == []  # the songs only their name matched are in their row
    # Before their page is read, an artist is named from the sitemap's slug: no tab known yet.
    [valens], _ = search_harptabs(conn, "ritchie valens")
    assert (valens.artist, valens.songs, valens.known, valens.top) == ("Ritchie Valens", 0, 0, ())
    # A word of the name names them too, in part.
    [joel], _ = search_harptabs(conn, "joel")
    assert (joel.artist, joel.score, joel.part) == ("billy joel", 90.0, True)
    [beatles], _ = search_harptabs(conn, "the beatles")
    assert (beatles.artist, beatles.known, beatles.songs) == ("the beatles", 2, 40)
    assert [t.title for t in beatles.top] == ["yesterday"]


def test_harptabs_gives_an_artists_songs_and_one_artist_by_their_page(conn):
    from caracole.search import harptabs_artist, harptabs_songs

    harptabs_index(conn)
    assert [(h.title, h.uploads) for h in harptabs_songs(conn, "artist/1178/billy-joel")] == [
        ("piano man", 4), ("Vienna!", 1), ("She's Always a Woman", 1), ("New York State Of Mind", 1)]
    assert [h.title for h in harptabs_songs(conn, "artist/1178/billy-joel", title="vienna")] == ["Vienna!"]
    assert harptabs_songs(conn, "artist/7829/ritchie-valens") == []
    assert harptabs_artist(conn, "artist/1178/billy-joel").known == 7
    assert harptabs_artist(conn, "artist/7829/ritchie-valens").artist == "Ritchie Valens"
    assert harptabs_artist(conn, "artist/9/nobody") is None


def test_harptabs_tabs_are_found_by_their_title_alone_until_their_artist_is_known(conn):
    # The sitemap names a tab's title alone: a possible match, a harmonica tab of a song of that title.
    from caracole.harptabs import parse_page_url
    from caracole.search import search_harptabs

    index(conn, [(1, "billy-joel", "piano-man", "chords")])
    conn.executemany("INSERT INTO harptabs_index (path, kind, page_id, key, sitemap) VALUES (?, ?, ?, ?, 'sitemap')",
                     [tuple(parse_page_url(f"https://www.harptabs.com/{p}")) for p in
                      ("tab/29525/piano-man", "tab/25/piano-man", "tab/6/silent-night")])
    _, songs = search_harptabs(conn, "piano man")
    assert [(h.source, h.title, h.artist, h.url) for h in songs] == [
        ("harptabs", "Piano Man", "", "https://www.harptabs.com/tab/25/piano-man"),
        ("harptabs", "Piano Man", "", "https://www.harptabs.com/tab/29525/piano-man")]
    assert [h.title for h in search_harptabs(conn, "billy joel piano man")[1]] == ["Piano Man", "Piano Man"]
    assert search_harptabs(conn, "piano") == ([], [])


def test_harptabs_tab_titled_with_an_apostrophe_is_found_whichever_way_its_slug_or_the_query_writes_it(conn):
    # harptabs.com slugs an apostrophe as nothing or as a hyphen; a query drops it, typed or not.
    from caracole.harptabs import parse_page_url
    from caracole.harptabs_fetch import ensure_current_keys
    from caracole.search import search_harptabs

    can_t, knockin = (f"https://www.harptabs.com/{p}" for p in ("tab/30906/can-t-help-falling-in-love",
                                                                "tab/1247/knockin-on-heavens-door"))
    conn.executemany("INSERT INTO harptabs_index (path, kind, page_id, key, sitemap) VALUES (?, ?, ?, ?, 'sitemap')",
                     [tuple(parse_page_url(url)) for url in (can_t, knockin)])
    for query, url in (("can't help falling in love", can_t), ("cant help falling in love", can_t),
                       ("knockin' on heaven's door", knockin), ("knockin on heavens door", knockin)):
        assert [h.url for h in search_harptabs(conn, query)[1]] == [url], query
    # A table keyed before is keyed again from its paths, with no request, by the next harptabs.com pass.
    conn.execute("UPDATE harptabs_index SET key = 'can-t-help-falling-in-love' WHERE page_id = 30906")
    conn.execute("DELETE FROM kv WHERE key = 'harptabs:index:keys'")
    assert search_harptabs(conn, "cant help falling in love")[1] == []
    assert ensure_current_keys(conn) == 1 and ensure_current_keys(conn) == 0
    assert [h.url for h in search_harptabs(conn, "cant help falling in love")[1]] == [can_t]


def test_a_musescore_title_is_never_a_word_of_the_query_that_leaves_no_known_song(conn):
    from caracole.search import search_musescore

    index(conn, [(1, "oasis", "live-forever", "chords"), (2, "eagles", "hotel-california", "chords"),
                 (3, "hotel", "lobby", "chords"), (4, "forever", "young", "chords")])
    musescore_pages(conn, *(f"https://musescore.com/song/{title}-{n}" for n, title in enumerate(
        ["oasis", "hotel_california", "eagles", "the", "california", "live", "forever", "live_forever"], 1)))

    def titles(query):
        return [h.title for h in search_musescore(conn, query)]

    # A run of the query's words is a title only when the rest names the artist of a song by that title:
    # "Forever" leaves "oasis live", no one's name, and "Oasis" leaves "live forever", no one's song.
    assert titles("oasis live forever") == ["Live Forever"]
    assert titles("the eagles hotel california") == ["Hotel California"]
    assert titles("hotel california") == ["Hotel California"]  # Hotel, an artist, has no song "California"
    assert titles("eagles") == ["Eagles"]  # a whole query is a title whoever sings it
    assert titles("california eagles") == []  # Eagles have no "California"
    gtptabs_pages(conn, GTP + "10/john-elton/your-song.html")
    musescore_pages(conn, "https://musescore.com/song/your_song-9")
    assert titles("elton john your song") == ["Your Song"]  # gtptabs.com's, filed last name first
    assert titles("forever live") == []  # Forever's one song is "Young"
    add_song(conn, "Forever", "Live")  # a song of yours names its artist too
    assert titles("forever live") == ["Live"]


# --- LaCuerda's offline index -------------------------------------------------------------


def lacuerda(conn):
    """LaCuerda's index: Estopa, Enanitos Verdes and Joaquín Sabina from the listings, and Estopa's page read."""
    from helpers.lacuerda_site import artist_page

    from caracole import lacuerda_index as li
    from caracole.lacuerda import LCArtist

    li.store_artists(conn, "tabs/e/index0.html", [LCArtist("estopa", "Estopa", 159),
                                                  LCArtist("enanitos", "Enanitos Verdes", 151)])
    li.store_artists(conn, "tabs/j/index0.html", [LCArtist("joaquin_sabina", "Joaquín Sabina", 241)])
    li.store_artist_page(conn, "estopa", artist_page(
        "Estopa", "estopa", ("como_camaron", "Como Camarón", "RRT-213"), ("tu_calorro", "Tu Calorro", "R-1"),
        ("vino_tinto", "Vino Tinto", "T-1")))


LC = "https://acordes.lacuerda.net/"


def test_lacuerda_songs_are_site_hits_and_its_artists_rows_of_their_own(conn):
    from caracole.search import SiteArtist, SiteHit, search_lacuerda

    lacuerda(conn)
    artists, songs = search_lacuerda(conn, "estopa")
    assert songs == []  # its songs are its row's, never hits of their own
    [estopa] = artists
    assert estopa == SiteArtist("lacuerda", "Estopa", "estopa", LC + "estopa/", 100.0, songs=159, known=3,
                                via="artist", top=estopa.top)
    assert [(h.title, h.sheet) for h in estopa.top] == [("Como Camarón", LC + "estopa/como_camaron-2.shtml"),
                                                       ("Tu Calorro", LC + "estopa/tu_calorro.shtml")]
    artists, songs = search_lacuerda(conn, "como camaron")
    assert artists == []
    assert songs == [SiteHit("lacuerda", "Como Camarón", LC + "estopa/como_camaron", 100.0, "Estopa", "estopa",
                             "como-camaron", uploads=3, via="title", sheet=LC + "estopa/como_camaron-2.shtml")]
    # A song without chords there has no sheet to keep; an artist whose page caracole never read, no songs.
    [vino] = search_lacuerda(conn, "vino tinto")[1]
    assert (vino.uploads, vino.sheet) == (1, None)
    [sabina] = search_lacuerda(conn, "joaquin sabina")[0]
    assert (sabina.artist, sabina.songs, sabina.known, sabina.top) == ("Joaquín Sabina", 241, 0, ())
    assert search_lacuerda(conn, "zzzz qqqq") == ([], []) and search_lacuerda(conn, "ab") == ([], [])


def test_beside_a_lacuerda_artist_whose_name_is_the_query_one_only_near_it_is_left_out(conn):
    from caracole import lacuerda_index as li
    from caracole.lacuerda import LCArtist
    from caracole.search import search_lacuerda

    li.store_artists(conn, "tabs/a/index0.html", [LCArtist("andres_calamaro", "Andrés Calamaro", 325),
                                                  LCArtist("andres", "Andrés", 3),
                                                  LCArtist("andres_canalla", "Andrés Canalla", 9)])
    assert [a.artist for a in search_lacuerda(conn, "andres calamaro")[0]] == ["Andrés Calamaro"]
    # The names that hold "andres" as a word of their own are no names near it: they stay, the most songs first.
    assert [a.artist for a in search_lacuerda(conn, "andres")[0]] == ["Andrés", "Andrés Calamaro", "Andrés Canalla"]
    assert [a.artist for a in search_lacuerda(conn, "andres calamar")[0]][:1] == ["Andrés Calamaro"]  # a typo


def test_a_lacuerda_artists_songs_come_from_the_index_most_popular_first(conn):
    from caracole.search import lacuerda_artist, lacuerda_songs

    lacuerda(conn)
    estopa = lacuerda_artist(conn, "estopa")
    assert (estopa.artist, estopa.songs, estopa.known, estopa.score) == ("Estopa", 159, 3, 100.0)
    from caracole.lacuerda_index import artist_songs

    # LaCuerda's own order of popularity, as the artist page gives it.
    assert [h.title for h in lacuerda_songs(conn, "estopa")] == [h.title for h in artist_songs(conn, "estopa")]
    assert sorted(h.title for h in lacuerda_songs(conn, "estopa")) == ["Como Camarón", "Tu Calorro", "Vino Tinto"]
    assert {h.via for h in lacuerda_songs(conn, "estopa")} == {"artist"}
    assert lacuerda_songs(conn, "joaquin_sabina") == [] and lacuerda_artist(conn, "joaquin_sabina").known == 0
    [tinto] = lacuerda_songs(conn, "estopa", title="tinto")  # titles that match, best first
    assert (tinto.title, tinto.via) == ("Vino Tinto", "title")
    assert lacuerda_artist(conn, "nobody") is None


# --- caracole search -----------------------------------------------------------------


def config(tmp_path: Path) -> Path:
    p = tmp_path / "caracole.toml"
    p.write_text(
        f'library_dir = "{tmp_path / "lib"}"\nmusic_dir = "{tmp_path / "music"}"\n'
        f'state_dir = "{tmp_path / "state"}"\ncache_dir = "{tmp_path / "cache"}"\n',
        encoding="utf-8",
    )
    return p


def run(tmp_path, *args):
    return CliRunner().invoke(build_app(), ["--config", str(config(tmp_path)), *args])


def seed(tmp_path, rows=ROWS):
    conn = db.connect(tmp_path / "state" / "caracole.sqlite")
    index(conn, rows)
    s = add_song(conn, "Radiohead", "Creep")
    update_song(conn, s.id, status="found")
    (tmp_path / "lib" / "Radiohead" / "Creep").mkdir(parents=True)
    return conn


def test_cli_prints_library_hits_and_numbered_index_hits(tmp_path):
    seed(tmp_path)
    result = run(tmp_path, "search", "creep")
    assert result.exit_code == 0, result.output
    out = result.output
    library, _, ug = out.partition("On Ultimate Guitar (offline index)")
    assert "In your library" in library
    assert "Radiohead - Creep" in library and "found" in library
    assert str(tmp_path / "lib" / "Radiohead" / "Creep") in library
    assert "1. [UG] Radiohead - Creep" in ug
    assert "chords×3 tabs×2" in ug
    assert "https://tabs.ultimate-guitar.com/tab/radiohead/creep-chords-4169" in ug
    assert "2. [UG] Stone Temple Pilots - Creep" in ug
    assert 'caracole add "Stone Temple Pilots" "Creep"' in ug


def test_cli_add_appends_the_hit_to_wanted_and_syncs(tmp_path):
    conn = seed(tmp_path)
    result = run(tmp_path, "search", "creep", "--add", "2")
    assert result.exit_code == 0, result.output
    wanted = (tmp_path / "lib" / "wanted.txt").read_text(encoding="utf-8")
    assert "Stone Temple Pilots - Creep" in wanted
    song = find_song(conn, "stone-temple-pilots/creep")
    assert song is not None and "wanted" in song.source_ids
    assert "Stone Temple Pilots - Creep" in result.output and "wanted.txt" in result.output


def test_cli_add_says_in_one_line_what_it_did_as_caracole_add_does(tmp_path):
    seed(tmp_path)
    result = run(tmp_path, "search", "creep", "--add", "2")
    assert result.exit_code == 0, result.output
    assert result.output == (
        "Added Stone Temple Pilots - Creep to wanted.txt; the next `caracole run` looks for it.\n"
        "On Ultimate Guitar: stone-temple-pilots/creep (exact)\n")  # then what the offline index says, as add does
    again = run(tmp_path, "-v", "search", "creep", "--add", "2")
    assert again.exit_code == 0, again.output
    assert ("Stone Temple Pilots - Creep is in wanted.txt already; the library has it, with no sheet yet.\n"
            in again.output)
    path = tmp_path / "lib" / "wanted.txt"
    assert re.search(rf"wanted.txt line \d+ \({re.escape(str(path))}\): Stone Temple Pilots - Creep\n",
                     again.output)  # at -v, where it is
    assert "Song stone-temple-pilots/creep: already known, wanted" in again.output


def test_cli_add_twice_keeps_one_line(tmp_path):
    seed(tmp_path)
    run(tmp_path, "search", "creep", "--add", "2")
    result = run(tmp_path, "search", "creep", "--add", "2")
    assert result.exit_code == 0, result.output
    wanted = (tmp_path / "lib" / "wanted.txt").read_text(encoding="utf-8")
    assert wanted.count("Stone Temple Pilots - Creep") == 1
    assert "already" in result.output


def test_cli_add_skips_a_hit_your_library_has_under_another_name(tmp_path):
    conn = seed(tmp_path)
    other = add_song(conn, "Stone Temple Pilot", "Creep")
    update_song(conn, other.id, match_decision="accept", match_artist_key="stone-temple-pilots", match_song_key="creep")
    result = run(tmp_path, "search", "creep", "--add", "2")
    assert result.exit_code == 0, result.output
    assert "Stone Temple Pilot - Creep" in result.output
    assert not (tmp_path / "lib" / "wanted.txt").exists()
    assert find_song(conn, "stone-temple-pilots/creep") is None


PARALAMAS = (9201, "os-paralamas-do-sucesso", "de-musica-ligera", "chords")


def test_cli_a_review_candidate_is_not_a_song_in_your_library(tmp_path):
    # De Música Ligera is reviewed on its title alone: its only candidate is a Portuguese cover.
    conn = seed(tmp_path, rows=ROWS + [PARALAMAS])
    soda = add_song(conn, "Soda Stereo", "De Música Ligera")
    update_song(conn, soda.id, review=True, match_decision="review", match_step="title_only",
                match_artist_key="os-paralamas-do-sucesso", match_song_key="de-musica-ligera", match_candidates=[
                    {"artist_key": "os-paralamas-do-sucesso", "song_key": "de-musica-ligera", "score": 100.0,
                     "step": "title_only"}])
    listed = run(tmp_path, "search", "os paralamas de musica ligera").output
    assert 'caracole add "Os Paralamas Do Sucesso" "De Musica Ligera"' in listed, listed
    result = run(tmp_path, "search", "os", "paralamas", "de", "musica", "ligera", "--add", "1")
    assert result.exit_code == 0, result.output
    assert "Soda Stereo" not in result.output
    assert find_song(conn, "os-paralamas-do-sucesso/de-musica-ligera") is not None


def test_cli_add_names_the_hits_own_song_before_a_misspelled_review(tmp_path):
    conn = seed(tmp_path)  # Radiohead - Creep is in the library, accepted
    creep = find_song(conn, "radiohead/creep")
    update_song(conn, creep.id, match_decision="accept", match_step="exact", match_artist_key="radiohead",
                match_song_key="creep")
    (tmp_path / "lib" / "wanted.txt").write_text("Radiohead - Creep\n", encoding="utf-8")
    typo = add_song(conn, "Radio Head", "Crep")
    update_song(conn, typo.id, review=True, match_decision="review", match_step="fuzzy_title",
                match_artist_key="radiohead", match_song_key="creep", match_candidates=[
                    {"artist_key": "radiohead", "song_key": "creep", "score": 88.9, "step": "fuzzy_title"}])
    result = run(tmp_path, "search", "creep", "--add", "1")
    assert result.exit_code == 0, result.output
    assert "Radio Head - Crep" not in result.output
    assert "Radiohead - Creep is in wanted.txt already" in result.output


def test_cli_add_keeps_the_line_when_the_database_cannot_be_updated(tmp_path, monkeypatch):
    seed(tmp_path)

    def locked(*args, **kwargs):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr("caracole.wanted.sync_wanted", locked)
    result = run(tmp_path, "search", "creep", "--add", "2")
    assert result.exit_code == 0, result.output
    wanted = (tmp_path / "lib" / "wanted.txt").read_text(encoding="utf-8")
    assert wanted.endswith("\nStone Temple Pilots - Creep\n")  # the file is the source of truth
    assert "the database couldn't be updated (database is locked)" in result.output
    assert "`caracole sync`" in result.output


def test_cli_add_out_of_range_is_a_usage_error(tmp_path):
    seed(tmp_path)
    result = run(tmp_path, "search", "creep", "--add", "9")
    assert result.exit_code == 2
    assert "9" in result.output
    assert not (tmp_path / "lib" / "wanted.txt").exists()


def test_cli_add_a_hit_beyond_those_shown_is_refused(tmp_path):
    # `--limit 1` shows one hit: hit 2 was never seen (a typo such as --add 12 for --add 2 does the same).
    seed(tmp_path)
    result = run(tmp_path, "search", "creep", "--limit", "1", "--add", "2")
    assert not (tmp_path / "lib" / "wanted.txt").exists(), result.output
    assert result.exit_code == 2
    assert "only the first hit is shown" in result.output and "--limit 2" in result.output
    shown = run(tmp_path, "search", "creep", "--limit", "2", "--add", "2")
    assert shown.exit_code == 0, shown.output
    assert "Stone Temple Pilots - Creep" in (tmp_path / "lib" / "wanted.txt").read_text(encoding="utf-8")


def test_cli_add_12_for_add_2_with_the_default_limit_is_refused(tmp_path):
    covers = [(8100 + i, f"cover-band-{i:02d}", "creep", "chords") for i in range(12)]
    seed(tmp_path, rows=ROWS + covers)
    listed = run(tmp_path, "search", "creep").output
    assert "10. " in listed and "11. " not in listed  # ten hits shown
    result = run(tmp_path, "search", "creep", "--add", "12")
    assert not (tmp_path / "lib" / "wanted.txt").exists(), result.output
    assert result.exit_code == 2
    assert "only the first 10 hits are shown" in result.output and "--limit 12" in result.output


def test_cli_chinese_query_points_to_artist_url(tmp_path):
    seed(tmp_path)
    result = run(tmp_path, "search", "宋冬野")
    assert result.exit_code == 0, result.output
    assert "[artist_url]" in result.output and "bare" in result.output


def paste_hint(output: str, overrides: Path) -> None:
    """The hint's lines, pasted into overrides.toml as it says: a block with its header at the end,
    lines without one under the [artist_url] table the file has."""
    block = re.findall(r"^    (\S.*)$", output, re.M)
    lines = "".join(f"{line}\n" for line in block).replace("…", "joaquin_sabina_1234")
    text = overrides.read_text(encoding="utf-8")
    if block[0] == "[artist_url]":
        text += "\n" + lines
    else:
        text = text.replace("[artist_url]\n", "[artist_url]\n" + lines, 1)
    overrides.write_text(text, encoding="utf-8")


def test_cli_hint_pasted_as_shown_keeps_overrides_readable(tmp_path):
    from caracole.overrides import load_overrides

    seed(tmp_path)
    overrides = tmp_path / "lib" / "overrides.toml"
    for before, artists in (("", {"joaquin-sabina"}), (MANA, {"mana", "joaquin-sabina"})):
        overrides.write_text(before, encoding="utf-8")
        result = run(tmp_path, "search", "Joaquín", "Sabina")
        assert result.exit_code == 0, result.output
        paste_hint(result.output, overrides)
        assert set(load_overrides(overrides).artist_url) == artists, overrides.read_text(encoding="utf-8")


def test_cli_hint_for_an_artist_whose_page_overrides_has_gives_no_second_line(tmp_path):
    # The song is in your library, by an artist UG lists only by bare ids, whose page you pasted: a
    # second line for the artist under [artist_url] would make overrides.toml unreadable.
    from caracole.overrides import load_overrides

    conn = seed(tmp_path)
    add_song(conn, "Joaquín Sabina", "19 Días y 500 Noches")
    overrides = tmp_path / "lib" / "overrides.toml"
    page = "https://www.ultimate-guitar.com/artist/joaquin_sabina_1234"
    overrides.write_text(f'[artist_url]\n"Joaquín Sabina" = "{page}"\n', encoding="utf-8")
    result = run(tmp_path, "search", "19", "dias", "y", "500", "noches")
    assert result.exit_code == 0, result.output
    assert not re.findall(r"^    (\S.*)$", result.output, re.M), result.output
    hint = " ".join(result.output.split())
    assert f"overrides.toml has Joaquín Sabina's page already ({page})" in hint
    assert set(load_overrides(overrides).artist_url) == {"joaquin-sabina"}


def test_cli_search_still_hints_when_overrides_cant_be_read(tmp_path):
    seed(tmp_path)
    (tmp_path / "lib" / "overrides.toml").write_text(MANA + "\n" + MANA, encoding="utf-8")
    result = run(tmp_path, "search", "Joaquín", "Sabina")
    assert result.exit_code == 0, result.output
    assert "[artist_url]" in result.output and "bare" in result.output


def test_cli_empty_index_says_how_to_build_it(tmp_path):
    seed(tmp_path, rows=[])
    result = run(tmp_path, "search", "creep")
    assert result.exit_code == 0, result.output
    assert "caracole index build" in result.output


def test_cli_never_touches_the_network(tmp_path, monkeypatch):
    seed(tmp_path)

    def no_network(*args, **kwargs):
        raise AssertionError("caracole search made a network call")

    monkeypatch.setattr(socket, "create_connection", no_network)
    monkeypatch.setattr(socket, "getaddrinfo", no_network)
    monkeypatch.setattr(socket.socket, "connect", no_network)
    result = run(tmp_path, "search", "creep", "--add", "1")
    assert result.exit_code == 0, result.output


# --- caracole search --key ------------------------------------------------------------


def keep_sheet(conn, lib, song, content, *, raw=None, tab_id):
    v = upsert_version(conn, provider="ug", tab_id=str(tab_id), song_id=song.id, slot="sheet",
                       kind="chords", rating=4.5, votes=10, version=1, label=None,
                       url=f"https://tabs.ultimate-guitar.com/tab/{tab_id}", raw=raw or {}, now="x")
    keep_file(conn, lib, song=song, version_id=v, name="sheet.json",
              data=json.dumps({"content": content}).encode(), rank=1)
    keep_file(conn, lib, song=song, version_id=v, name="sheet.txt", data=content.encode(), rank=1)
    update_song(conn, song.id, status="found")


def seed_keys(tmp_path):
    """Creep in G (UG says so), De Música Ligera in A minor (its chords), Lucky in F# minor."""
    conn = seed(tmp_path)
    lib = tmp_path / "lib"
    keep_sheet(conn, lib, find_song(conn, "radiohead/creep"), "Words\n", raw={"tonality_name": "G"},
               tab_id=4169)
    soda = add_song(conn, "Soda Stereo", "De Música Ligera")
    keep_sheet(conn, lib, soda, "[ch]Am[/ch] [ch]F[/ch] [ch]C[/ch] [ch]G[/ch]\nWords\n" * 3, tab_id=1)
    lucky = add_song(conn, "Radiohead", "Lucky")
    keep_sheet(conn, lib, lucky, "Words\n", raw={"tonality_name": "F#m"}, tab_id=2)
    add_song(conn, "Queen", "Don't Stop Me Now")
    return conn


def test_cli_library_hits_show_their_key(tmp_path):
    seed_keys(tmp_path)
    result = run(tmp_path, "search", "creep")
    assert result.exit_code == 0, result.output
    assert "Radiohead - Creep · found · Key G major (from the tab) · " in result.output


def test_cli_hits_are_tagged_with_where_they_came_from(tmp_path):
    conn = seed_keys(tmp_path)
    lucky = find_song(conn, "radiohead/lucky")
    lc = upsert_version(conn, provider="lacuerda", tab_id="radiohead/lucky", song_id=lucky.id, slot="sheet",
                        kind="acordes", rating=0, votes=0, version=2, label=None,
                        url="https://acordes.lacuerda.net/radiohead/lucky.shtml", raw={}, now="x")
    keep_file(conn, tmp_path / "lib", song=lucky, version_id=lc, name="sheet.txt", data=b"LaCuerda's\n", rank=1)
    add_song(conn, "Radiohead", "Airbag")  # wanted: no sheet yet, so no tag
    result = run(tmp_path, "search", "radiohead")
    assert result.exit_code == 0, result.output
    library, _, ug = result.output.partition("On Ultimate Guitar (offline index)")
    assert "\n  [UG] Radiohead - Creep · found · Key G major (from the tab) · " in library
    assert "\n  [LaCuerda] Radiohead - Lucky · found" in library
    assert "\n  Radiohead - Airbag · wanted, no sheet yet · no folder yet" in library
    assert "\n  1. [UG] Radiohead - Creep · chords×3" in ug  # the offline index is Ultimate Guitar's


def test_cli_search_by_key_alone_lists_your_songs_in_that_key(tmp_path):
    seed_keys(tmp_path)
    result = run(tmp_path, "search", "--key", "Am")
    assert result.exit_code == 0, result.output
    assert "In your library, in A minor" in result.output
    assert "Soda Stereo - De Música Ligera · found · Key A minor (guessed from the chords)" in result.output
    assert "Creep" not in result.output and "Queen" not in result.output
    # The offline index knows no keys: it isn't searched.
    assert "On Ultimate Guitar" not in result.output and "without --key" in result.output


def test_cli_search_by_key_and_words(tmp_path):
    seed_keys(tmp_path)
    result = run(tmp_path, "search", "radiohead", "--key", "G major")
    assert result.exit_code == 0, result.output
    assert "Radiohead - Creep" in result.output and "Lucky" not in result.output
    result = run(tmp_path, "search", "soda", "--key", "G")
    assert result.exit_code == 0, result.output
    assert "nothing matches" in result.output


def test_cli_search_by_key_matches_any_spelling_of_the_key(tmp_path):
    seed_keys(tmp_path)
    result = run(tmp_path, "search", "--key", "Gbm")
    assert result.exit_code == 0, result.output
    assert "Radiohead - Lucky · found · Key F# minor (from the tab)" in result.output


@pytest.mark.parametrize(
    ("typed", "heading", "song"),
    [
        ("am", "A minor", "Soda Stereo - De Música Ligera"),
        ("a minor", "A minor", "Soda Stereo - De Música Ligera"),
        ("f#m", "F# minor", "Radiohead - Lucky"),
        ("g", "G major", "Radiohead - Creep"),
        ("bbm", "Bb minor", "Muse - Hysteria"),  # the b after the letter is a flat
        ("la menor", "A minor", "Soda Stereo - De Música Ligera"),
    ],
)
def test_cli_search_by_key_takes_the_key_in_lowercase(tmp_path, typed, heading, song):
    conn = seed_keys(tmp_path)
    keep_sheet(conn, tmp_path / "lib", add_song(conn, "Muse", "Hysteria"), "Words\n",
               raw={"tonality_name": "Bbm"}, tab_id=3)
    result = run(tmp_path, "search", "--key", typed)
    assert result.exit_code == 0, result.output
    assert f"In your library, in {heading}" in result.output
    assert f"  [UG] {song} · found · Key {heading}" in result.output


def test_cli_search_by_key_says_when_limit_cuts_the_list(tmp_path):
    conn = seed_keys(tmp_path)
    for tab_id, title in enumerate(("Airbag", "Bones", "Climbing Up the Walls"), start=10):
        keep_sheet(conn, tmp_path / "lib", add_song(conn, "Radiohead", title), "Words\n",
                   raw={"tonality_name": "G"}, tab_id=tab_id)
    result = run(tmp_path, "search", "--key", "G", "--limit", "2")
    assert result.exit_code == 0, result.output
    assert "Radiohead - Airbag" in result.output and "Radiohead - Bones" in result.output
    assert "Climbing" not in result.output and "Creep" not in result.output
    assert "  … and 2 more: see them with --limit 4" in result.output
    result = run(tmp_path, "search", "--key", "G", "--limit", "4")
    assert result.exit_code == 0, result.output
    assert "Radiohead - Creep" in result.output and "more" not in result.output


def test_cli_search_key_that_is_no_key_is_a_usage_error(tmp_path):
    seed_keys(tmp_path)
    result = run(tmp_path, "search", "--key", "Hm7")
    assert result.exit_code == 2
    assert "is not a key" in result.output


def test_cli_search_key_with_add_is_a_usage_error(tmp_path):
    seed_keys(tmp_path)
    result = run(tmp_path, "search", "creep", "--key", "G", "--add", "1")
    assert result.exit_code == 2
    assert "--add" in result.output and "--key" in result.output
    assert not (tmp_path / "lib" / "wanted.txt").exists()


def test_cli_search_needs_words_or_a_key(tmp_path):
    seed_keys(tmp_path)
    result = run(tmp_path, "search")
    assert result.exit_code == 2
    assert "nothing to search for" in result.output


# --- caracole search --progression ----------------------------------------------------


def seed_progressions(tmp_path):
    """Three songs whose last render read their progressions: the pop progression in C and in A minor, and a
    blues; and Creep, whose sheet was never read."""
    from caracole.db import kv_set_json
    from caracole.progressions import KV, sheet_progressions

    conn = seed(tmp_path)
    for artist, title, sheet, key in (
            ("Placeholder Band", "Synthetic Song", "{comment: Verse}\n[Am]a [F]b [C]c [G]d\n{comment: Chorus}\n"
             "[C]e [G]f [Am]g [F]h\n", "C"),
            ("Another Band", "Minor Song", "[Am]a [F]b [C]c [G]d\n", "Am"),
            ("Third Band", "Blues", "{comment: Verse}\n[C]a [F]b [G]c\n", "C")):
        song = add_song(conn, artist, title)
        kv_set_json(conn, f"{KV}{song.id}", sheet_progressions("{title: X}\n" + sheet, key, "tab"))  # keys.py's
    return conn


def test_cli_search_by_progression_lists_your_songs_that_play_it_in_any_key(tmp_path):
    seed_progressions(tmp_path)
    for typed in ("vi IV I V", "I–V–vi–IV", "pop progression"):
        result = run(tmp_path, "search", "--progression", typed)
        assert result.exit_code == 0, result.output
        lines = result.output.splitlines()
        assert lines[0] == ("Your songs with I–V–vi–IV, the pop progression" if typed != "pop progression"
                            else "Your songs with the pop progression"), typed
        assert lines[1].startswith("  Another Band - Minor Song · wanted, no sheet yet · untitled section · in A minor · ")
        assert lines[2].startswith("  Placeholder Band - Synthetic Song · wanted, no sheet yet · Verse, Chorus · "
                                   "in C major · ")
        assert len(lines) == 3 and "Ultimate Guitar" not in result.output  # the offline indexes know no chords
    result = run(tmp_path, "search", "--progression", "andalusian")
    assert result.exit_code == 0, result.output
    assert result.output == "Your songs with the Andalusian cadence\n  none\n"


def test_cli_search_by_progression_finds_a_song_that_plays_it_within_a_section(tmp_path):
    from caracole.db import kv_set_json
    from caracole.progressions import KV, sheet_progressions

    conn = seed_progressions(tmp_path)
    song = add_song(conn, "Fourth Band", "Within")
    # In C: ii, then the pop progression twice, the second after a ♭VII; and a bridge on the Andalusian cadence.
    sheet = ("{title: X}\n{comment: Verse}\n[Dm]a [C]b [G]c [Am]d [F]e [Bb]f [C]g [G]h [Am]i [F]j\n"
             "{comment: Bridge}\n[C]k [Am]l [G]m [F]n [E7]o\n")
    kv_set_json(conn, f"{KV}{song.id}", sheet_progressions(sheet, "C", "tab"))
    pop = run(tmp_path, "search", "--progression", "the pop progression")
    assert pop.exit_code == 0, pop.output
    assert "  Fourth Band - Within · wanted, no sheet yet · Verse · in C major · " in pop.output
    lines = run(tmp_path, "search", "--progression", "andalusian").output.splitlines()
    assert lines[0] == "Your songs with the Andalusian cadence" and len(lines) == 2
    assert lines[1].startswith("  Fourth Band - Within · wanted, no sheet yet · Bridge · in C major · ")


def test_cli_search_by_progression_says_when_limit_cuts_the_list(tmp_path):
    seed_progressions(tmp_path)
    result = run(tmp_path, "search", "--progression", "vi IV I V", "--limit", "1")
    assert result.exit_code == 0, result.output
    assert "Minor Song" in result.output and "Synthetic Song" not in result.output
    assert "  … and 1 more: see them with --limit 2" in result.output


def test_cli_search_by_progression_before_any_sheet_was_read_says_how_they_come(tmp_path):
    seed(tmp_path)
    result = run(tmp_path, "search", "--progression", "I IV V")
    assert result.exit_code == 0, result.output
    assert "Your songs with I–IV–V\n  none yet: caracole reads a sheet's progressions as it renders it" in result.output
    assert "caracole render" in result.output


@pytest.mark.parametrize("args", [["--progression", "hello there"], ["--progression", "I"],
                                  ["creep", "--progression", "I IV V"], ["--progression", "I IV V", "--key", "G"],
                                  ["--progression", "I IV V", "--artist", "Radiohead"],
                                  ["--progression", "I IV V", "--add", "1"]])
def test_cli_search_progression_that_is_none_or_with_other_searches_is_a_usage_error(tmp_path, args):
    seed_progressions(tmp_path)
    result = run(tmp_path, "search", *args)
    assert result.exit_code == 2, result.output
    assert "--progression" in result.output
    assert not (tmp_path / "lib" / "wanted.txt").exists()


# --- names that aren't quite UG's ------------------------------------------------------------

EPIC = (4742072, "misc-musicals", "epic-the-musical-not-sorry-for-loving-you", "chords")
NEAR_EPIC = (1066803, "bill-fox", "im-not-over-loving-you", "chords")


def epic_review(conn):
    """The matcher's review of "epic - I'm not sorry for loving you": a catch-all artist's song first."""
    s = add_song(conn, "epic", "I'm not sorry for loving you")
    update_song(conn, s.id, review=True, match_decision="review", match_step="catch_all", match_score=94.1,
                match_artist_key="misc-musicals", match_song_key=EPIC[2], match_candidates=[
                    {"artist_key": "misc-musicals", "song_key": EPIC[2], "score": 94.1, "step": "catch_all"},
                    {"artist_key": "bill-fox", "song_key": NEAR_EPIC[2], "score": 81.6, "step": "title_only"},
                    *({"artist_key": f"cover-{i}", "song_key": "for-loving-you", "score": 76.0, "step": "title_only"}
                      for i in range(3))])
    return s


def test_cli_shows_a_reviews_first_candidates_under_its_song(tmp_path):
    epic_review(seed(tmp_path, rows=ROWS + [EPIC, NEAR_EPIC]))
    result = run(tmp_path, "search", "epic")
    assert result.exit_code == 0, result.output
    library = result.output.partition("On Ultimate Guitar (offline index)")[0]
    assert ("  epic - I'm not sorry for loving you · wanted, needs review · no folder yet\n"
            "     Did you mean (`caracole review` settles it):\n"
            "       94  misc-musicals/epic-the-musical-not-sorry-for-loving-you (catch_all)\n"
            "       82  bill-fox/im-not-over-loving-you (title_only)\n"
            "       76  cover-0/for-loving-you (title_only)\n") in library
    assert "cover-1" not in library  # three at most: `caracole review` and the to-do page have them all


def test_cli_a_review_with_a_sheet_from_elsewhere_keeps_its_tag_and_its_candidates(tmp_path):
    conn = seed(tmp_path, rows=ROWS + [EPIC, NEAR_EPIC])
    s = epic_review(conn)
    lc = upsert_version(conn, provider="lacuerda", tab_id="epic/not_sorry", song_id=s.id, slot="sheet",
                        kind="acordes", rating=0, votes=0, version=1, label=None,
                        url="https://acordes.lacuerda.net/epic/not_sorry.shtml", raw={}, now="x")
    keep_file(conn, tmp_path / "lib", song=s, version_id=lc, name="sheet.txt", data=b"LaCuerda's\n", rank=1)
    update_song(conn, s.id, status="found")
    result = run(tmp_path, "search", "epic")
    assert result.exit_code == 0, result.output
    library = result.output.partition("On Ultimate Guitar (offline index)")[0]
    assert "\n  [LaCuerda] epic - I'm not sorry for loving you · found · " in library
    assert ("     Did you mean (`caracole review` settles it):\n"
            "       94  misc-musicals/epic-the-musical-not-sorry-for-loving-you (catch_all)\n") in library


def test_cli_says_a_hit_is_under_ugs_catch_all_artist(tmp_path):
    seed(tmp_path, rows=ROWS + [EPIC, NEAR_EPIC])
    result = run(tmp_path, "search", "epic", "not", "sorry", "for", "loving", "you")
    assert result.exit_code == 0, result.output
    ug = result.output.partition("On Ultimate Guitar (offline index)")[2]
    first, second = ug.split("\n  2. ", 1)
    assert "1. [UG] Misc Musicals - Epic The Musical Not Sorry For Loving You" in first
    # Added under UG's names, the song's artist would be "Misc Musicals": no line to paste does that.
    assert 'caracole add "Misc Musicals"' not in first
    assert ("misc-musicals is UG's catch-all artist, no one's name: add the song as you know it, then pick "
            "this hit in `caracole review`:") in " ".join(first.split())
    assert '\n       caracole add "<the show or singer>" "<the song>"\n' in first + "\n"
    assert "catch-all" not in second and 'caracole add "Bill Fox"' in second


def test_cli_add_refuses_a_catch_all_hit_and_says_how_to_add_the_song(tmp_path):
    conn = seed(tmp_path, rows=ROWS + [EPIC, NEAR_EPIC])
    result = run(tmp_path, "search", "epic", "not", "sorry", "for", "loving", "you", "--add", "1")
    assert result.exit_code == 2, result.output
    out = " ".join(result.output.split())
    assert "misc-musicals is UG's catch-all artist, no one's name" in out
    assert 'caracole add "<the show or singer>" "<the song>"' in out
    assert "misc-musicals/epic-the-musical-not-sorry-for-loving-you in `caracole review`" in out
    assert not (tmp_path / "lib" / "wanted.txt").exists()
    assert find_song(conn, "misc-musicals/epic-the-musical-not-sorry-for-loving-you") is None


def test_a_catch_all_hit_is_scored_on_its_title_alone(conn):
    # misc-musicals is no one's name: the query is the show's name and the song's, both in UG's title.
    index(conn, ROWS + [EPIC, NEAR_EPIC, (77, "misc-musicals", "hamilton-my-shot", "chords")])
    for query in ("epic not sorry for loving you", "EPIC the musical - Not Sorry for Loving You"):
        hits = search_index(conn, query)
        assert keys(hits)[0] == ("misc-musicals", EPIC[2]) and hits[0].score >= 95, (query, hits)
        assert bare_id_hint(query, hits) is None  # a strong hit: no word of artists UG can't see
    assert keys(search_index(conn, "hamilton my shot"))[0] == ("misc-musicals", "hamilton-my-shot")


# --- an artist alone, or a title alone ----------------------------------------------------------

# The band Wonderwall, Oasis and a song titled Oasis, a mashup filed under misc-mashups, and two keys
# that hold the letters of "ban ma" inside words: noise for 斑马.
EITHER = ROWS + PINYIN_ROWS + [
    (20001, "wonderwall", "in-april", "chords"), (20002, "wonderwall", "in-april", "tabs"),
    (20011, "oasis", "wonderwall", "chords"), (20012, "oasis", "wonderwall", "chords"),
    (20013, "oasis", "wonderwall", "tabs"), (20014, "oasis", "live-forever", "chords"),
    (20021, "ryan-adams", "wonderwall", "chords"),
    (20031, "misc-mashups", "oasis-wonderwall", "chords"),
    (20041, "frenzal-rhomb", "suburban-male", "chords"),
    (20051, "band-maid", "thrill", "chords"),
]


def test_each_hit_says_which_reading_of_the_query_it_answers(conn):
    index(conn, EITHER)
    creep = search_index(conn, "creep")
    assert [(h.song_key, h.via) for h in creep[:2]] == [("creep", "title"), ("creep", "title")]
    assert ("creeping-death", "title") in [(h.song_key, h.via) for h in creep]  # a part of the title
    assert [h.via for h in search_index(conn, "radiohead creep")][:1] == ["both"]
    assert {(h.song_key, h.via) for h in search_index(conn, "radiohead")} == {
        ("creep", "artist"), ("karma-police", "artist")}
    assert [h.score for h in creep[:3]] == [100, 100, 90]  # the scores are what they were


def test_an_artist_alone_gives_the_artist_with_its_songs_and_tabs_counted(conn):
    from caracole.search import find_index

    index(conn, EITHER)
    found = find_index(conn, "oasis")
    [oasis] = found.artists
    assert (oasis.artist_key, oasis.artist, oasis.score, oasis.songs, oasis.tabs) == ("oasis", "Oasis", 100, 2, 4)
    assert [h.song_key for h in oasis.top] == ["wonderwall", "live-forever"]  # the most tabbed first
    assert dict(oasis.top[0].counts) == {"chords": 2, "tabs": 1}
    # Its songs are in its row: what is left is songs with the word in their title.
    assert [(h.artist_key, h.song_key, h.via) for h in found.songs] == [
        ("misc-mashups", "oasis-wonderwall", "title")]
    assert found.lead == "artist"


def test_a_title_alone_lists_that_title_by_every_artist_before_an_artist_of_that_name(conn):
    from caracole.search import find_index

    index(conn, EITHER)
    found = find_index(conn, "wonderwall")
    assert [(h.artist_key, h.song_key) for h in found.songs] == [
        ("oasis", "wonderwall"), ("ryan-adams", "wonderwall"), ("misc-mashups", "oasis-wonderwall")]
    assert [h.via for h in found.songs] == ["title", "title", "title"]
    # The band Wonderwall is an artist row, its song in it, not a song between the others.
    [band] = found.artists
    assert (band.artist_key, band.songs, band.tabs, [h.song_key for h in band.top]) == (
        "wonderwall", 1, 2, ["in-april"])
    assert found.lead == "song" and found.best.song_key == "wonderwall" and found.best.artist_key == "oasis"


def test_an_artist_with_more_tabbed_songs_leads_songs_titled_like_it(conn):
    from caracole.search import find_index

    index(conn, EITHER + [(20061, "a-great-big-world", "oasis", "chords")])
    found = find_index(conn, "oasis")
    assert found.lead == "artist" and found.best is None  # Enter shows the artist, it looks nothing up
    assert [(h.artist_key, h.score, h.via) for h in found.songs][:1] == [("a-great-big-world", 100, "title")]
    index(conn, [(20062 + i, "a-great-big-world", "oasis", "tabs") for i in range(4)])
    found = find_index(conn, "oasis")  # now the song titled Oasis has more tabs than Oasis's best one
    assert found.lead == "song" and found.best.artist_key == "a-great-big-world"



def test_an_artist_only_near_the_querys_name_is_left_out_beside_the_one_it_is(conn):
    from caracole.search import find_index

    index(conn, [(1, "eagles", "hotel-california", "chords"), (2, "eagles", "desperado", "chords"),
                 (3, "beagles", "the-ballad", "chords")])
    found = find_index(conn, "eagles")
    assert [a.artist_key for a in found.artists] == ["eagles"]
    assert "beagles" not in {h.artist_key for h in found.songs}  # nor the songs only its name matched
    assert [a.artist_key for a in find_index(conn, "beagle").artists] == ["beagles"]  # none exact: the nearest


def test_artist_songs_lists_every_song_most_tabbed_first_variants_with_their_song(conn):
    from caracole.search import artist_songs

    index(conn, EITHER)
    hits, total = artist_songs(conn, "radiohead")
    assert total == 2 and [h.song_key for h in hits] == ["creep", "karma-police"]
    assert dict(hits[0].counts) == {"chords": 3, "tabs": 2} and hits[0].labels == ()
    assert (hits[0].artist, hits[0].title) == ("Radiohead", "Creep")
    assert [h.song_key for h in artist_songs(conn, "radiohead", limit=1)[0]] == ["creep"]
    assert [h.song_key for h in artist_songs(conn, "radiohead", limit=1, offset=1)[0]] == ["karma-police"]
    assert artist_songs(conn, "nobody-at-all") == ([], 0)


def test_artist_songs_can_be_narrowed_to_titles(conn):
    from caracole.search import artist_songs

    index(conn, EITHER)
    hits, total = artist_songs(conn, "oasis", title="live")
    assert (total, [h.song_key for h in hits]) == (1, ["live-forever"])


def test_a_catch_all_is_never_an_artist_row(conn):
    from caracole.search import find_index

    index(conn, EITHER + [EPIC, (77, "misc-musicals", "hamilton-my-shot", "chords")])
    for query in ("misc musicals", "misc mashups"):
        found = find_index(conn, query)
        assert found.artists == () and found.lead != "artist", query


def test_pinyin_never_matches_inside_a_word(conn):
    # "斑马" is ban ma: in suburban-male and band-maid only inside words, never as words of their own.
    index(conn, EITHER)
    assert keys(search_index(conn, "斑马")) == [("song-dongye", "ban-ma-ban-ma")]
    add_song(conn, "Frenzal Rhomb", "Suburban Male")
    add_song(conn, "宋冬野", "斑马，斑马")
    assert [h.song.artist for h in search_library(conn, "斑马")] == ["宋冬野"]


def test_a_pinyin_match_of_part_of_a_name_is_never_strong(conn):
    # Short syllables are no proof: a part of a title in pinyin is a hit, never the song Enter takes.
    from caracole.search import find_index

    index(conn, EITHER + [(20071, "anju-panta", "banma-phulyo", "chords")])
    found = find_index(conn, "斑马")
    assert {h.song_key for h in found.songs} == {"ban-ma-ban-ma", "banma-phulyo"}
    assert all(h.score < 90 for h in found.songs) and found.best is None
    assert find_index(conn, "斑马，斑马").best.song_key == "ban-ma-ban-ma"  # the whole title is


def test_a_chinese_artist_alone_is_an_artist_row_however_ug_hyphenates_it(conn):
    from caracole.search import find_index

    index(conn, EITHER)
    [artist] = find_index(conn, "宋冬野").artists
    assert (artist.artist_key, artist.songs, artist.artist) == ("song-dongye", 1, "Song Dongye")


def test_best_is_none_for_a_weak_hit_and_when_an_artist_leads(conn):
    from caracole.search import find_index

    index(conn, EITHER)
    assert find_index(conn, "creep").best.artist_key == "radiohead"
    assert find_index(conn, "radiohead").best is None
    weak = find_index(conn, "police karma")
    assert weak.songs and all(h.score < 90 for h in weak.songs) and weak.best is None
    nothing = find_index(conn, "zzzz qqqq")
    assert (nothing.artists, nothing.songs, nothing.lead, nothing.best) == ((), (), None, None)


def test_library_hits_say_their_reading_too(conn):
    add_song(conn, "Radiohead", "Creep")
    add_song(conn, "Oasis", "Wonderwall")
    assert [(h.song.title, h.via) for h in search_library(conn, "creep")] == [("Creep", "title")]
    assert [(h.song.title, h.via) for h in search_library(conn, "radiohead")] == [("Creep", "artist")]
    assert [(h.song.title, h.via) for h in search_library(conn, "radiohead creep")] == [("Creep", "both")]



def find(conn, query):
    """Your songs with the index's answer, as /api/search puts them together."""
    from caracole.search import find_index, found

    return found(search_library(conn, query, 5), find_index(conn, query))

def test_find_takes_your_song_before_an_artist_and_never_one_read_as_its_artist(conn):
    index(conn, EITHER)
    add_song(conn, "Oasis", "Wonderwall")
    found = find(conn, "wonderwall")
    assert [h.song.title for h in found.library] == ["Wonderwall"]
    assert found.best is found.library[0]  # yours, which costs no request
    by_artist = find(conn, "oasis")
    assert by_artist.library[0].via == "artist" and by_artist.best is None and by_artist.lead == "artist"


def test_a_hint_for_a_bare_query_reads_it_as_an_artist_or_a_title():
    hint = bare_id_hint("斑马斑马", [])
    assert "If 斑马斑马 is the artist's name" in hint and '"斑马斑马" = "https://www.ultimate-guitar.com/artist/' in hint
    assert 'If 斑马斑马 is a title, caracole needs its artist too: `caracole add ARTIST "斑马斑马"`' in hint
    as_artist = bare_id_hint("斑马斑马", [], artist="斑马斑马")  # caracole search --artist
    assert "Find the artist's page" in as_artist and "is a title" not in as_artist
    assert "is a title" not in bare_id_hint("宋冬野 斑马", [], artist="宋冬野")  # the artist is known


def _score_before_readings(q: str, artist: str, title: str) -> float:
    """``_Query.score`` as it was before it was split into readings."""
    from rapidfuzz import fuzz

    full = f"{artist} {title}"
    best = max(fuzz.ratio(q, title), fuzz.ratio(q, artist), fuzz.token_sort_ratio(q, full))
    if len(q) < len(full):
        best = max(best, 0.9 * fuzz.partial_ratio(q, full))
    qc, a, t = q.replace(" ", ""), artist.replace(" ", ""), title.replace(" ", "")
    best = max(best, fuzz.ratio(qc, t), fuzz.ratio(qc, a), fuzz.ratio(qc, a + t))
    if len(qc) < len(a) + len(t):
        best = max(best, 0.9 * fuzz.partial_ratio(qc, a + t))
    return best


def test_the_readings_split_the_score_a_query_always_had():
    from caracole.search import _Query

    names = [("radiohead", "creep"), ("metallica", "creeping death"), ("soda stereo", "de musica ligera"),
             ("oasis", "wonderwall"), ("wonderwall", "in april"), ("misc mashups", "oasis wonderwall"),
             ("", "epic the musical not sorry for loving you"), ("acdc", "highway to hell"), ("r e m", "losing")]
    for query in ("creep", "radiohead", "radiohead creep", "creep radiohed", "musica", "oasis wonderwall",
                  "wonderwall", "ac dc", "epic not sorry", "rem losing", "in april wonderwall", "x"):
        q = _Query(query)
        for artist, title in names:
            assert max(q.readings(artist, title)) == q.score(artist, title) == pytest.approx(
                _score_before_readings(query, artist, title)), (query, artist, title)


def test_a_catch_alls_song_is_never_what_enter_takes(conn):
    # Added under UG's names, its artist would be "Misc Musicals": the song is to be added as you know it.
    from caracole.search import find_index

    index(conn, ROWS + [EPIC, NEAR_EPIC])
    found = find_index(conn, "epic not sorry for loving you")
    assert found.songs[0].artist_key == "misc-musicals" and found.songs[0].score >= 90
    assert found.lead == "song" and found.best is None


# --- caracole search: an artist alone, a title alone, --artist and --title ----------------------


def ug_part(output: str) -> str:
    return output.partition("On Ultimate Guitar (offline index)")[2]


def test_cli_an_artist_alone_says_how_many_songs_it_has_and_lists_the_most_tabbed(tmp_path):
    seed(tmp_path, rows=EITHER)
    result = run(tmp_path, "search", "oasis")
    assert result.exit_code == 0, result.output
    ug = ug_part(result.output)
    assert "  Oasis, an artist: 2 songs (4 tabs). The most tabbed:\n  1. [UG] Oasis - Wonderwall · chords×2 tabs×1" in ug
    assert "  2. [UG] Oasis - Live Forever · chords×1" in ug
    assert "caracole search --artist" not in ug  # both of its songs are shown
    # Then the songs with the word in their title, numbered on.
    assert ug.index("Live Forever") < ug.index("Songs titled like oasis") < ug.index("3. [UG] Misc Mashups - Oasis Wonderwall")


def test_cli_an_artist_with_more_songs_than_shown_says_how_to_list_them_all(tmp_path):
    many = [(30000 + i, "oasis", f"song-{i:02d}", "chords") for i in range(5)]
    seed(tmp_path, rows=EITHER + many)
    ug = ug_part(run(tmp_path, "search", "oasis").output)
    assert "Oasis, an artist: 7 songs (9 tabs). The most tabbed:" in ug
    assert "  2. [UG] Oasis - Live Forever" in ug and "  3. [UG] Oasis - Song 00" in ug  # its three most tabbed
    assert "Song 01" not in ug
    assert '     All 7: caracole search --artist "Oasis"\n' in ug


def test_cli_a_title_alone_lists_the_songs_and_says_it_is_an_artist_too(tmp_path):
    seed(tmp_path, rows=EITHER)
    result = run(tmp_path, "search", "wonderwall")
    assert result.exit_code == 0, result.output
    ug = ug_part(result.output)
    assert "  1. [UG] Oasis - Wonderwall" in ug and "  2. [UG] Ryan Adams - Wonderwall" in ug
    assert "In April" not in ug  # the band Wonderwall's song is in its own line, not between the others
    assert ('  Also an artist: Wonderwall, 1 song (2 tabs)\n'
            '     caracole search --artist "Wonderwall"\n') in ug


def test_cli_add_numbers_what_the_search_printed(tmp_path):
    seed(tmp_path, rows=EITHER + [(20061, "a-great-big-world", "oasis", "chords")])
    ug = ug_part(run(tmp_path, "search", "oasis").output)
    assert "  3. [UG] A Great Big World - Oasis" in ug
    result = run(tmp_path, "search", "oasis", "--add", "3")
    assert result.exit_code == 0, result.output
    assert (tmp_path / "lib" / "wanted.txt").read_text(encoding="utf-8").endswith("\nA Great Big World - Oasis\n")


def test_cli_search_artist_lists_its_songs_with_limit_and_add(tmp_path):
    conn = seed(tmp_path, rows=EITHER)
    add_song(conn, "Oasis", "Wonderwall")
    result = run(tmp_path, "search", "--artist", "oasis")
    assert result.exit_code == 0, result.output
    library, ug = result.output.split("On Ultimate Guitar (offline index)")
    assert "Oasis - Wonderwall" in library and "Radiohead" not in library  # yours by them, first
    assert "  Oasis: 2 songs (4 tabs), the most tabbed first:\n  1. [UG] Oasis - Wonderwall" in ug
    assert "  2. [UG] Oasis - Live Forever" in ug and "Misc Mashups" not in ug and "Ryan Adams" not in ug
    cut = ug_part(run(tmp_path, "search", "--artist", "oasis", "--limit", "1").output)
    assert "  1. [UG] Oasis - Wonderwall" in cut and "2. " not in cut
    assert "  … and 1 more: see them with --limit 2" in cut
    narrowed = ug_part(run(tmp_path, "search", "--artist", "oasis", "live").output)  # words: its titles
    assert "  1. [UG] Oasis - Live Forever" in narrowed and "Wonderwall" not in narrowed
    added = run(tmp_path, "search", "--artist", "oasis", "--add", "2")
    assert added.exit_code == 0, added.output
    assert (tmp_path / "lib" / "wanted.txt").read_text(encoding="utf-8").endswith("\nOasis - Live Forever\n")


def test_cli_search_artist_the_index_lacks_lists_yours_and_hints_with_its_name(tmp_path):
    conn = seed(tmp_path, rows=ROWS)
    add_song(conn, "宋冬野", "斑马，斑马")
    result = run(tmp_path, "search", "--artist", "宋冬野")
    assert result.exit_code == 0, result.output
    library, ug = result.output.split("On Ultimate Guitar (offline index)")
    assert "宋冬野 - 斑马，斑马" in library
    assert "No artist named 宋冬野 in the offline index" in ug
    out = " ".join(ug.split())
    assert "Find the artist's page" in out and '"宋冬野" = "https://www.ultimate-guitar.com/artist/' in out
    assert "is a title" not in out


def test_cli_search_title_lists_that_title_by_any_artist(tmp_path):
    seed(tmp_path, rows=EITHER)
    result = run(tmp_path, "search", "--title", "wonderwall")
    assert result.exit_code == 0, result.output
    ug = ug_part(result.output)
    assert "  1. [UG] Oasis - Wonderwall" in ug and "  2. [UG] Ryan Adams - Wonderwall" in ug
    assert "Also an artist" not in ug and "In April" not in ug
    radiohead = ug_part(run(tmp_path, "search", "--title", "radiohead").output)
    assert "Creep" not in radiohead  # the artist's name is no title


@pytest.mark.parametrize("args", [
    ("--title", "creep", "radiohead"),  # --title is the title: no other words
    ("--key", "Am", "--artist", "radiohead"),
    ("--key", "Am", "--title", "creep"),
    ("--artist", " "),
])
def test_cli_title_with_a_query_and_key_with_a_name_are_usage_errors(tmp_path, args):
    seed(tmp_path, rows=EITHER)
    result = run(tmp_path, "search", *args)
    assert result.exit_code == 2, result.output


def test_cli_hint_never_keys_a_line_by_a_placeholder_artist(tmp_path):
    # The owner's wanted.txt has "misc - 斑马": the song's artist is no one's name, so the query is.
    conn = seed(tmp_path, rows=ROWS)
    add_song(conn, "misc", "斑马")
    out = " ".join(run(tmp_path, "search", "斑马").output.split())
    assert '"misc" = ' not in out
    assert '"斑马" = "https://www.ultimate-guitar.com/artist/' in out
    assert 'If 斑马 is a title, caracole needs its artist too: `caracole add ARTIST "斑马"`' in out


def test_a_song_of_yours_under_a_placeholder_artist_is_never_what_enter_takes(conn):
    # The owner's "misc - 斑马": looked up under "misc", it can't be found, so Enter would spend requests on it.
    index(conn, EITHER)
    add_song(conn, "misc", "斑马")
    answer = find(conn, "斑马")
    assert [h.song.artist for h in answer.library] == ["misc"] and answer.library[0].score >= 90
    assert answer.best is None  # and the index's partial pinyin match is no clear song either


# --- caracole search: LaCuerda's offline index -------------------------------------------------


def lc_part(output: str) -> str:
    return output.partition("On LaCuerda (offline index)")[2]


CAMARON_UG = (9301, "el-barrio", "como-camaron", "chords")


def lacuerda_seed(tmp_path, rows=ROWS):
    (tmp_path / "lib").mkdir(parents=True, exist_ok=True)
    (tmp_path / "state").mkdir(parents=True, exist_ok=True)
    conn = seed(tmp_path, rows)
    lacuerda(conn)
    return conn


def test_cli_lists_lacuerdas_artists_and_songs_after_ultimate_guitars(tmp_path):
    lacuerda_seed(tmp_path)
    result = run(tmp_path, "search", "estopa")
    assert result.exit_code == 0, result.output
    out = result.output
    assert out.index("On Ultimate Guitar (offline index)") < out.index("On LaCuerda (offline index)")
    lc = lc_part(out)
    assert "  Estopa · LaCuerda · 159 songs. The most popular with chords:\n" in lc
    assert (f"  1. [LaCuerda] Estopa - Como Camarón · 3 versions, with chords\n     {LC}estopa/como_camaron\n"
            f'     caracole add --lacuerda {LC}estopa/como_camaron "Estopa" "Como Camarón"\n') in lc
    assert "  2. [LaCuerda] Estopa - Tu Calorro · 1 version, with chords" in lc
    assert '     All 3 the index holds: caracole search --artist "Estopa"' in lc
    # A song by its title, numbered after Ultimate Guitar's hits, as --add takes it.
    lacuerda_seed(tmp_path / "2", rows=ROWS + [CAMARON_UG])
    titled = run(tmp_path / "2", "search", "como camaron").output
    assert "  1. [UG] El Barrio - Como Camaron" in titled and "  2. [LaCuerda] Estopa - Como Camarón" in titled


def test_cli_an_artist_whose_page_caracole_never_read_says_how_to_read_it(tmp_path):
    lacuerda_seed(tmp_path)
    lc = lc_part(run(tmp_path, "search", "joaquin sabina").output)
    assert ("  Joaquín Sabina · LaCuerda · 241 songs\n"
            "     caracole hasn't read their page: caracole lacuerda --artist joaquin_sabina reads it (one request)\n"
            ) in lc


def test_cli_add_takes_a_lacuerda_song_with_its_pick(tmp_path):
    from caracole.overrides import LaCuerdaPick, load_overrides

    conn = lacuerda_seed(tmp_path, rows=ROWS + [CAMARON_UG])
    result = run(tmp_path, "search", "como", "camaron", "--add", "2")
    assert result.exit_code == 0, result.output
    assert (tmp_path / "lib" / "wanted.txt").read_text(encoding="utf-8").endswith("\nEstopa - Como Camarón\n")
    assert load_overrides(tmp_path / "lib" / "overrides.toml").lacuerda == {
        "estopa/como-camaron": LaCuerdaPick("estopa", "como_camaron")}
    assert "LaCuerda: the nightly run keeps the sheet you picked there" in result.output
    # El Barrio's Como Camarón, a cover, is no Ultimate Guitar review to settle: the sheet is the one picked.
    assert "Not sure which Ultimate Guitar song" not in result.output and "looks wider" not in result.output
    assert "The part of Ultimate Guitar's offline index read so far has no song of theirs" in result.output
    song = find_song(conn, "estopa/como-camaron")
    assert song is not None and not song.review and song.match_decision is None  # a partial index records no miss


def test_cli_a_lacuerda_song_without_chords_is_added_by_its_names_alone(tmp_path):
    lacuerda_seed(tmp_path)
    lc = lc_part(run(tmp_path, "search", "vino tinto").output)
    assert "  1. [LaCuerda] Estopa - Vino Tinto · 1 version, no chords\n" in lc
    assert 'caracole add "Estopa" "Vino Tinto"' in lc and "--lacuerda" not in lc
    result = run(tmp_path, "search", "vino tinto", "--add", "1")
    assert result.exit_code == 0, result.output
    assert not (tmp_path / "lib" / "overrides.toml").exists()


def test_cli_search_artist_lists_lacuerdas_songs_of_theirs_too(tmp_path):
    lacuerda_seed(tmp_path)
    result = run(tmp_path, "search", "--artist", "estopa")
    assert result.exit_code == 0, result.output
    lc = lc_part(result.output)
    assert "  Estopa · LaCuerda · 3 of their 159 songs in the index, the most popular first:\n" in lc
    assert lc.count("[LaCuerda] Estopa - ") == 3
    narrowed = lc_part(run(tmp_path, "search", "--artist", "estopa", "tinto").output)
    assert narrowed.count("[LaCuerda]") == 1 and "Vino Tinto" in narrowed
    unread = lc_part(run(tmp_path, "search", "--artist", "joaquin sabina").output)
    assert "caracole lacuerda --artist joaquin_sabina" in unread and "[LaCuerda]" not in unread
    nobody = lc_part(run(tmp_path, "search", "--artist", "nobody at all").output)
    assert "No artist named nobody at all in LaCuerda's index" in nobody


def test_cli_offers_to_read_the_page_of_an_artist_under_a_letter_lacuerda_hasnt_listed_yet(tmp_path):
    # The owner's "estopa", with LaCuerda's listings read up to B: the index can't tell, Estopa's page can.
    from caracole import lacuerda_index as li
    from caracole.db import kv_set_json
    from caracole.lacuerda import LCArtist

    conn = seed(tmp_path, rows=ROWS + [CAMARON_UG])
    offer = 'LaCuerda hasn\'t listed E yet: caracole lacuerda --artist "estopa" reads the page of “estopa” now'
    empty = " ".join(lc_part(run(tmp_path, "search", "estopa").output).split())
    assert "Nothing yet: LaCuerda's catalogue is empty" in empty and offer in empty
    li.store_artists(conn, "tabs/a/index0.html", [LCArtist("andres_calamaro", "Andrés Calamaro", 325)])
    kv_set_json(conn, li.PAGES_KEY, {f"tabs/{x}/index0.html": {"pages": ["index0.html"]} for x in "ab"})
    conn.commit()
    partial = " ".join(lc_part(run(tmp_path, "search", "estopa").output).split())
    assert "being read: 1 artist so far, with A, B read whole;" in partial
    assert offer + " (a request for each spelling of the name tried, usually one)." in partial
    by_artist = " ".join(lc_part(run(tmp_path, "search", "--artist", "estopa").output).split())
    assert "No artist named estopa in LaCuerda's index" in by_artist and offer in by_artist
    # The artist the query names on Ultimate Guitar is the name read; a title there is no name at all.
    both = " ".join(lc_part(run(tmp_path, "search", "el barrio como camaron").output).split())
    assert 'caracole lacuerda --artist "El Barrio" reads the page of “El Barrio” now' in both
    assert "hasn't listed" not in lc_part(run(tmp_path, "search", "creep").output)
    # Nothing to offer for an artist the index lists, or a name under a letter read whole.
    assert "hasn't listed" not in lc_part(run(tmp_path, "search", "andres calamaro").output)
    assert "hasn't listed" not in lc_part(run(tmp_path, "search", "bunbury").output)


def test_the_name_whose_lacuerda_page_may_tell_is_the_one_the_query_names_on_ultimate_guitar(conn):
    from caracole.search import ArtistHit, IndexHit, lacuerda_unlisted

    creep = IndexHit("radiohead", "creep", {"chords": 3}, 100.0, "u", artist="Radiohead", title="Creep", via="title")
    the_creep = ArtistHit("the-creep", "The Creep", 100.0, 1, 1)
    camaron = IndexHit("el-barrio", "como-camaron", {"chords": 1}, 100.0, "u", artist="El Barrio",
                       title="Como Camaron", via="both")
    assert lacuerda_unlisted(conn, "estopa") == ("estopa", "E")  # an empty index has read no letter
    assert lacuerda_unlisted(conn, "creep", [the_creep], [creep], "song") is None  # a title leads: no name
    assert lacuerda_unlisted(conn, "the creep", [the_creep], [creep], "artist") == ("The Creep", "C")  # as creep
    assert lacuerda_unlisted(conn, "el barrio como camaron", [], [camaron], "song") == ("El Barrio", "B")
    assert lacuerda_unlisted(conn, "!!!") is None  # no page's address can be made of it


def test_lacuerdas_own_answer_and_a_name_at_an_end_of_the_query_say_whose_page_may_tell(conn):
    # "estopa como camaron" and "como camaron" while E isn't listed whole: no page that can't exist is offered.
    from dataclasses import replace

    from caracole import lacuerda_index as li
    from caracole.db import kv_set_json
    from caracole.lacuerda import LCArtist
    from caracole.search import IndexHit, SiteArtist, SiteHit, lacuerda_unlisted

    index(conn, [(9401, "estopa", "la-raja-de-tu-falda", "chords"), (9402, "el-barrio", "mi-amor", "chords")])
    li.store_artists(conn, "tabs/b/index0.html", [LCArtist("el_barrio", "El Barrio", 30)])
    kv_set_json(conn, li.PAGES_KEY, {f"tabs/{x}/index0.html": {"pages": ["index0.html"]} for x in "ab"})
    weak = IndexHit("estopa", "como-el-agua", {"chords": 1}, 73.7, "u", artist="Estopa", title="Como El Agua",
                    via="both")
    # Estopa's page not read: the artist at the query's start names the page, never the whole query.
    assert lacuerda_unlisted(conn, "estopa como camaron", [], [weak], "song") == ("Estopa", "E")
    # Estopa's page read: LaCuerda's own strong song says it, by both names or by its title alone.
    camaron = SiteHit("lacuerda", "Como Camarón", LC + "estopa/como_camaron", 100.0, "Estopa", "estopa",
                      "como-camaron", via="both")
    assert lacuerda_unlisted(conn, "estopa como camaron", [], [weak], "song", lacuerda=[camaron]) is None
    assert lacuerda_unlisted(conn, "como camaron", lacuerda=[replace(camaron, via="title")]) is None
    # LaCuerda's artist whose whole name is among the query's words: their row says it.
    el_barrio = SiteArtist("lacuerda", "El Barrio", "el_barrio", LC + "el_barrio/", 80.0, via="both")
    assert lacuerda_unlisted(conn, "el barrio como camaron", [], [], "song", lacuerda=[el_barrio]) is None
    # An artist at an end of the query that Ultimate Guitar's search didn't read as a song's is no answer: "Fito"
    # (an artist there too) for "fito paez", whose accented name Ultimate Guitar's sitemaps hide.
    index(conn, [(9403, "fito", "algo", "chords")])
    fitoor = IndexHit("misc-soundtrack", "fitoor-pashmina", {"chords": 1}, 70.0, "u", artist="Misc Soundtrack",
                      title="Fitoor Pashmina", via="title")
    assert lacuerda_unlisted(conn, "fito paez", [], [fitoor], "song") == ("fito paez", "F")
    # Ultimate Guitar's strong songs by part of their artist's name name them: Enrique Bunbury's E, not bunbury's B.
    bunbury = IndexHit("enrique-bunbury", "lady-blue", {"chords": 2}, 90.0, "u", artist="Enrique Bunbury",
                       title="Lady Blue", via="artist")
    assert lacuerda_unlisted(conn, "bunbury", [], [bunbury], "song") == ("Enrique Bunbury", "E")
    # An artist only near the name is no answer (Bomba Estereo for "soda stereo"); a name given as an artist's
    # (``--artist``) is the name, whatever its words.
    bomba = SiteArtist("lacuerda", "Bomba Estereo", "bomba_estereo", LC + "bomba_estereo/", 75.0)
    assert lacuerda_unlisted(conn, "soda stereo", lacuerda=[bomba]) == ("soda stereo", "S")
    assert lacuerda_unlisted(conn, "estopa como camaron", artist=True) == ("estopa como camaron", "E")


ESTOPA_UG = (9401, "estopa", "como-el-agua", "chords")  # a title near the query's, which UG reads by both names


def test_cli_offers_no_page_lacuerdas_own_answer_already_names(tmp_path):
    # LaCuerda's listings read up to B, and Estopa's E not yet: before their page is read, the artist the query
    # starts with is the page offered; after, LaCuerda's own songs say who it names, and nothing is offered.
    from helpers.lacuerda_site import artist_page

    from caracole import lacuerda_index as li
    from caracole.db import kv_set_json
    from caracole.lacuerda import LCArtist

    conn = seed(tmp_path, rows=ROWS + [ESTOPA_UG])
    li.store_artists(conn, "tabs/a/index0.html", [LCArtist("andres_calamaro", "Andrés Calamaro", 325)])
    kv_set_json(conn, li.PAGES_KEY, {f"tabs/{x}/index0.html": {"pages": ["index0.html"]} for x in "ab"})
    conn.commit()
    before = " ".join(lc_part(run(tmp_path, "search", "estopa como camaron").output).split())
    assert 'caracole lacuerda --artist "Estopa" reads the page of “Estopa” now' in before
    li.store_artist_page(conn, "estopa", artist_page("Estopa", "estopa", ("como_camaron", "Como Camarón", "RRT-213")))
    conn.commit()
    for query in ("estopa como camaron", "como camaron"):
        lc = lc_part(run(tmp_path, "search", query).output)
        assert "[LaCuerda] Estopa - Como Camarón" in lc and "hasn't listed" not in lc, (query, lc)


def test_cli_says_when_lacuerdas_index_is_empty_or_still_being_read(tmp_path):
    from caracole.db import kv_set_json

    conn = seed(tmp_path)
    empty = lc_part(run(tmp_path, "search", "creep").output)
    assert "Nothing yet: LaCuerda's catalogue is empty" in empty and "caracole lacuerda --index" in empty
    lacuerda(conn)
    kv_set_json(conn, "lacuerda:index:pages", {"tabs/a/index0.html": {"pages": ["index0.html"]},
                                               "tabs/b/index0.html": {"pages": ["index0.html"]}})
    conn.commit()
    partial = lc_part(run(tmp_path, "search", "estopa").output)
    assert "Estopa · LaCuerda" in partial
    assert "LaCuerda's catalogue is being read: 3 artists so far, with A, B read whole;" in " ".join(partial.split())


# --- removed songs ------------------------------------------------------------------------------


def remove_song(conn, artist, title, when="2026-10-20T09:00:00+00:00"):
    from caracole.songs import mark_removed

    song = add_song(conn, artist, title)
    mark_removed(conn, song, when)
    conn.execute("DELETE FROM songs WHERE id = ?", (song.id,))
    return song


def test_search_removed_scores_the_tombstones_names_chinese_as_pinyin(conn):
    from caracole.search import RemovedHit, search_removed

    remove_song(conn, "宋冬野", "斑马斑马")
    remove_song(conn, "Plain Jane", "Nothing")
    for q in ("斑马", "斑马斑马", "banma"):
        hits = search_removed(conn, q)
        assert [(h.artist, h.title) for h in hits] == [("宋冬野", "斑马斑马")], q
        assert isinstance(hits[0], RemovedHit) and hits[0].removed_at.startswith("2026-10-20")
        assert hits[0].key and hits[0].score >= 50 and hits[0].via in ("title", "artist", "both")
    assert [h.artist for h in search_removed(conn, "ban ma")] == ["宋冬野"]
    assert [h.title for h in search_removed(conn, "nothing")] == ["Nothing"]


def test_a_removed_song_is_found_by_a_typo_and_is_never_a_library_hit_or_best(conn):
    from caracole.search import find_index, found, search_removed

    remove_song(conn, "Radiohead", "Creep")
    assert [h.title for h in search_removed(conn, "radiohed crep")] == ["Creep"]
    assert search_library(conn, "creep") == []
    assert found([], find_index(conn, "creep")).best is None


def test_cli_lists_a_removed_song_after_the_library_with_the_line_that_brings_it_back(tmp_path):
    conn = seed(tmp_path)
    remove_song(conn, "宋冬野", "斑马斑马")
    for q in ("斑马", "斑马斑马", "banma"):
        out = run(tmp_path, "search", q).output
        assert "Removed from your library" in out, out
        assert out.index("In your library") < out.index("Removed from your library") < out.index("On Ultimate Guitar")
        assert "宋冬野 - 斑马斑马" in out and "removed 2026-10-20" in out
        assert 'caracole add "宋冬野" "斑马斑马"' in out
    assert "Removed from your library" not in run(tmp_path, "search", "creep").output


def test_after_caracole_add_the_song_is_in_the_library_group_and_not_the_removed_one(tmp_path):
    conn = seed(tmp_path)
    remove_song(conn, "宋冬野", "斑马斑马")
    assert run(tmp_path, "add", "宋冬野", "斑马斑马").exit_code == 0
    out = run(tmp_path, "search", "banma").output
    assert "Removed from your library" not in out
    assert "宋冬野 - 斑马斑马" in out.split("On Ultimate Guitar")[0]


# --- an artist by a word of their name, and by a close spelling --------------------------------------------------

# Lynyrd Skynyrd, Sam Grow's song "Skynyrd", the artists with "horse" among their words and America's most tabbed
# song with it in its title; and Wu Bai & China Blue, whose name 伍佰 is in pinyin.
BY_WORD = [
    *[(30000 + i, "lynyrd-skynyrd", "free-bird", "chords") for i in range(4)],
    *[(30010 + i, "lynyrd-skynyrd", "sweet-home-alabama", "chords") for i in range(3)],
    (30020, "lynyrd-skynyrd", "simple-man", "chords"), (30021, "lynyrd-skynyrd", "simple-man", "tabs"),
    (30022, "lynyrd-skynyrd", "tuesdays-gone", "chords"), (30023, "lynyrd-skynyrd", "gimme-three-steps", "chords"),
    (30030, "sam-grow", "skynyrd", "chords"), (30031, "sam-grow", "song-for-mama", "chords"),
    (30040, "horse-the-band", "cutsman", "tabs"), (30041, "horse-the-band", "birdo", "tabs"),
    (30042, "horse-the-band", "lord-gold", "tabs"),
    (30050, "an-horse", "camp-out", "chords"), (30060, "horse-feathers", "belly-of-june", "chords"),
    (30061, "seahorses", "love-is-the-law", "chords"),
    *[(30070 + i, "america", "a-horse-with-no-name", "chords") for i in range(6)],
    (30080, "wu-bai-china-blue", "last-dance", "chords"), (30081, "wu-bai-china-blue", "nothing-to-say", "chords"),
    (30090, "joaquin-sabina", "y-nos-dieron-las-diez", "chords"),
    (30100, "metallica", "one", "tabs"), (30101, "metallica", "fade-to-black", "tabs"),
    (30110, "beatles", "yesterday", "chords"), (30111, "beatles", "let-it-be", "chords"),
    (30120, "beatle-bob", "a-song", "chords"),
]


@pytest.mark.parametrize("query", ["lynyrd", "skynyrd", "Lynyrd", "skynyrd lynyrd"])
def test_a_word_of_an_artists_name_gives_the_artist_first(conn, query):
    from caracole.search import find_index

    index(conn, BY_WORD)
    found = find_index(conn, query)
    first = found.artists[0]
    assert (first.artist_key, first.artist, first.songs, first.tabs) == ("lynyrd-skynyrd", "Lynyrd Skynyrd", 5, 11)
    assert [h.song_key for h in first.top] == ["free-bird", "sweet-home-alabama", "simple-man"]
    assert found.lead == "artist" and found.best is None  # Enter opens their songs, and looks nothing up
    # Their songs are in their row, never hits of their own.
    assert "lynyrd-skynyrd" not in {h.artist_key for h in found.songs}


def test_a_song_titled_like_the_word_still_shows_without_pushing_the_artist_out(conn):
    from caracole.search import find_index

    index(conn, BY_WORD)
    found = find_index(conn, "skynyrd")
    [skynyrd] = found.artists
    assert (skynyrd.artist_key, skynyrd.part, skynyrd.score) == ("lynyrd-skynyrd", True, 90)
    assert [(h.artist_key, h.song_key, h.score, h.via) for h in found.songs] == [
        ("sam-grow", "skynyrd", 100, "title")]
    assert found.lead == "artist"


def test_an_artists_whole_name_is_no_part_of_it(conn):
    from caracole.search import find_index

    index(conn, BY_WORD)
    [named] = find_index(conn, "lynyrd skynyrd").artists
    assert (named.artist_key, named.part, named.score) == ("lynyrd-skynyrd", False, 100)


def test_the_artists_a_word_names_come_by_their_songs_and_how_much_of_the_name_it_is(conn):
    from caracole.search import find_index

    index(conn, BY_WORD)
    found = find_index(conn, "horse")
    assert [a.artist_key for a in found.artists] == ["horse-the-band", "an-horse", "horse-feathers"]
    assert all(a.part and a.score == 90 for a in found.artists)
    # America's song is tabbed more than any of theirs, and none of them has most of the songs: the song leads.
    assert found.lead == "song" and found.songs[0].song_key == "a-horse-with-no-name"
    assert len(find_index(conn, "horse", artists=1).artists) == 1


def test_a_word_names_no_artist_inside_another_word(conn):
    from caracole.search import find_index

    index(conn, BY_WORD)
    # "horse" is inside a word of the Seahorses' name, a word of its own in Beatle Bob's: no row, a row.
    assert "seahorses" not in {a.artist_key for a in find_index(conn, "horse", artists=10).artists}
    assert [(a.artist_key, a.part) for a in find_index(conn, "beatle").artists] == [
        ("beatles", False), ("beatle-bob", True)]  # the Beatles: a name near the query, as before
    assert find_index(conn, "lynyr").artists == ()  # a word half typed is no word yet


def test_a_common_word_or_a_short_one_never_makes_every_artist_with_it_a_row(conn):
    from caracole import search
    from caracole.search import find_index

    many = [(40000 + i, f"number-{i}-the-band", "a-song", "chords") for i in range(search.WORD_ARTISTS + 1)]
    index(conn, BY_WORD + many + [(41000, "band", "the-weight", "chords"), (41001, "the-the", "uncertain-smile",
                                                                            "chords")])
    # "band" is in more artists' names than WORD_ARTISTS: only the artist it is the whole name of.
    assert [(a.artist_key, a.part) for a in find_index(conn, "band").artists] == [("band", False)]
    assert all(not a.part for a in find_index(conn, "the").artists)
    # A word of two letters names no one by itself.
    index(conn, [(41010, "ub-forty", "red-wine", "chords")])
    assert find_index(conn, "ub").artists == ()


def test_a_word_in_few_names_still_names_them_beside_a_common_one(conn):
    from caracole import search
    from caracole.search import find_index

    many = [(40000 + i, f"number-{i}-the-band", "a-song", "chords") for i in range(search.WORD_ARTISTS + 1)]
    index(conn, BY_WORD + many)
    # Every word of the query is in the name: the common one narrows the rare one.
    assert [a.artist_key for a in find_index(conn, "horse band").artists][:1] == ["horse-the-band"]


def test_a_chinese_artist_is_found_by_one_word_of_their_name_in_pinyin(conn):
    from caracole.search import find_index

    index(conn, BY_WORD)
    found = find_index(conn, "伍佰")
    [wubai] = found.artists
    assert (wubai.artist_key, wubai.part, wubai.songs) == ("wu-bai-china-blue", True, 2)
    # Two songs are too few for a word of the name to take Enter (MOST_SONGS): a row, and no lead.
    assert (found.lead, found.best) == ("song", None)
    # In pinyin, as whole words alone: 斑马 (ban ma) is no word of anyone here.
    assert find_index(conn, "斑马").artists == ()


def test_an_accent_typed_or_not_finds_the_artist_by_a_word_of_their_name(conn):
    from caracole.search import find_index

    index(conn, BY_WORD)
    for query in ("sabina", "Joaquín", "SABINA"):
        assert [a.artist_key for a in find_index(conn, query).artists] == ["joaquin-sabina"], query


@pytest.mark.parametrize("query,expected", [
    ("lynrd", ["Lynyrd Skynyrd"]),
    ("lynrd skynrd", ["Lynyrd Skynyrd"]),
    ("metalica", ["Metallica"]),
    ("beatels", ["Beatles"]),
])
def test_a_close_spelling_of_an_artists_name_suggests_them(conn, query, expected):
    from caracole.search import find_index, suggest_artists

    index(conn, BY_WORD)
    before = find_index(conn, query)
    suggested = suggest_artists(conn, query)
    assert [s.artist for s in suggested] == expected
    assert suggested[0].source == "ug" and suggested[0].key == {
        "Lynyrd Skynyrd": "lynyrd-skynyrd", "Metallica": "metallica", "Beatles": "beatles"}[expected[0]]
    assert find_index(conn, query) == before  # a suggestion changes nothing else


def test_no_suggestion_for_a_spelling_close_to_no_name_and_none_in_chinese(conn):
    from caracole.search import suggest_artists

    index(conn, BY_WORD)
    assert suggest_artists(conn, "zzzzqqq") == []
    assert suggest_artists(conn, "ly") == []  # too short to be near anything
    assert suggest_artists(conn, "宋冬") == []


def test_a_close_spelling_suggests_lacuerdas_artists_too(conn):
    from caracole.search import suggest_artists

    lacuerda(conn)
    [sabina] = suggest_artists(conn, "sabinna")
    assert (sabina.source, sabina.artist, sabina.key, sabina.songs) == ("lacuerda", "Joaquín Sabina",
                                                                        "joaquin_sabina", 241)
    assert suggest_artists(conn, "sabinna", lacuerda=False) == []


def test_lacuerdas_artists_by_a_word_of_their_name_stay_beside_the_one_it_is_the_whole_name_of(conn):
    from caracole import lacuerda_index as li
    from caracole.lacuerda import LCArtist
    from caracole.search import search_lacuerda

    lacuerda(conn)
    assert [a.artist for a in search_lacuerda(conn, "sabina")[0]] == ["Joaquín Sabina"]
    li.store_artists(conn, "tabs/a/index0.html", [LCArtist("andres_calamaro", "Andrés Calamaro", 325),
                                                  LCArtist("andres", "Andrés", 3),
                                                  LCArtist("andresito", "Andresito", 40)])
    # Andrés first, the whole name; Calamaro holds it as a word, Andresito only inside one.
    assert [a.artist for a in search_lacuerda(conn, "andres")[0]] == ["Andrés", "Andrés Calamaro"]


def test_suggestions_come_for_a_query_nothing_matches_well_and_beat_every_artist_shown(conn):
    from caracole.search import find_index, suggestions

    index(conn, BY_WORD + [(30130, "la-naranja-metalica", "fuego", "chords")])
    for query in ("lynrd", "lynrd skynrd"):
        assert [s.artist for s in suggestions(conn, query, find_index(conn, query))] == ["Lynyrd Skynyrd"]
    # "metalica" is a word of La Naranja Metalica's name: shown, and Metallica, with more songs, suggested.
    metalica = find_index(conn, "metalica")
    assert [(a.artist_key, a.part) for a in metalica.artists] == [("la-naranja-metalica", True)]
    assert (metalica.lead, metalica.best) == ("song", None)  # one song: Enter opens no one
    assert [s.artist for s in suggestions(conn, "metalica", metalica)] == ["Metallica"]
    # The artist shown is the biggest one, or a song by the query's title is: no suggestion.
    assert suggestions(conn, "lynyrd", find_index(conn, "lynyrd")) == []
    assert suggestions(conn, "skynyrd", find_index(conn, "skynyrd")) == []
    assert suggestions(conn, "metallica", find_index(conn, "metallica")) == []


def test_cli_an_artist_by_a_word_of_their_name_leads_and_a_close_spelling_says_did_you_mean(tmp_path):
    seed(tmp_path, rows=BY_WORD)
    out = run(tmp_path, "search", "skynyrd").output
    assert "Lynyrd Skynyrd, an artist: 5 songs (11 tabs). The most tabbed:" in out
    assert "Sam Grow - Skynyrd" in out and "Did you mean" not in out
    close = run(tmp_path, "search", "lynrd")
    assert close.exit_code == 0, close.output
    assert ('Did you mean Lynyrd Skynyrd?\n  Lynyrd Skynyrd · Ultimate Guitar · 5 songs: '
            'caracole search --artist "Lynyrd Skynyrd"') in close.output
    # --artist takes a whole name: a word of one names no one there.
    assert "No artist named lynyrd in the offline index" in run(tmp_path, "search", "--artist", "lynyrd").output


def songs_of(artist_key, n, first_id, top_tabs=1):
    """``n`` songs of an artist, a chords tab each, the first with ``top_tabs`` tabs in all."""
    rows = [(first_id + i, artist_key, f"song-{i}", "chords") for i in range(n)]
    return rows + [(first_id + n + i, artist_key, "song-0", "tabs") for i in range(top_tabs - 1)]


def test_a_well_known_artist_a_word_names_goes_before_a_small_one_whose_whole_name_it_is(conn):
    from caracole import search
    from caracole.search import find_index

    # "dylan": Bob Dylan, well known, beside Dylan (three songs), Dylan Scott and Deyaz's song "Dylan".
    index(conn, songs_of("bob-dylan", search.WELL_KNOWN, 50000, top_tabs=5) + songs_of("dylan", 3, 51000)
          + songs_of("dylan-scott", 4, 52000) + [(53000, "deyaz", "dylan", "chords"), (53001, "deyaz", "dylan", "tabs")])
    found = find_index(conn, "dylan")
    assert [(a.artist_key, a.part) for a in found.artists] == [
        ("bob-dylan", True), ("dylan", False), ("dylan-scott", True)]
    assert (found.lead, found.best) == ("artist", None)  # Enter opens Bob Dylan's songs
    assert ("deyaz", "dylan") in keys(found.songs)  # the song titled so still shows
    # With room for one artist, the well-known one has it.
    assert [a.artist_key for a in find_index(conn, "dylan", artists=1).artists] == ["bob-dylan"]


def test_a_well_known_artist_a_word_names_goes_before_a_small_one_whose_name_is_near_it(conn):
    from caracole import search
    from caracole.search import find_index

    index(conn, songs_of("eric-clapton", search.WELL_KNOWN, 50000, top_tabs=3) + songs_of("claptone", 2, 51000))
    found = find_index(conn, "clapton")
    assert [(a.artist_key, a.part) for a in found.artists] == [("eric-clapton", True), ("claptone", False)]
    assert found.lead == "artist"


def test_an_artist_whose_whole_name_it_is_stays_first_beside_one_not_much_better_known(conn):
    from caracole import search
    from caracole.search import find_index

    # Prince Royce has more songs than Prince, but not OUTWEIGHS times as many: the whole name stays first.
    index(conn, songs_of("prince", search.WELL_KNOWN // 2, 50000, top_tabs=4)
          + songs_of("prince-royce", search.WELL_KNOWN, 51000))
    assert [(a.artist_key, a.part) for a in find_index(conn, "prince").artists] == [
        ("prince", False), ("prince-royce", True)]


def test_an_artist_a_word_names_with_too_few_songs_never_leads(conn):
    from caracole import search
    from caracole.search import find_index

    index(conn, songs_of("daniel-paez", search.MOST_SONGS - 1, 50000))
    found = find_index(conn, "paez")
    assert [a.artist_key for a in found.artists] == ["daniel-paez"]
    assert (found.lead, found.best) == ("song", None)  # their songs are every song matched, but too few
    index(conn, [(51000, "daniel-paez", "one-more", "chords")])
    assert find_index(conn, "paez").lead == "artist"


def lc_artists(conn, *artists):
    from caracole import lacuerda_index as li
    from caracole.lacuerda import LCArtist

    li.store_artists(conn, "tabs/a/index0.html", [LCArtist(slug, name, n) for slug, name, n in artists])


def test_lacuerda_leads_with_its_artist_whose_whole_name_it_is_beside_a_small_ultimate_guitar_one_in_part(conn):
    from caracole.search import find_index, lacuerda_leads, search_lacuerda

    index(conn, [(50000, "jose-antonio-mendez", "un-bolero", "chords")])
    lc_artists(conn, ("antonio_jose", "Antonio José", 44))
    ug = find_index(conn, "antonio josé")
    assert [(a.artist_key, a.part) for a in ug.artists] == [("jose-antonio-mendez", True)]
    assert lacuerda_leads(ug, search_lacuerda(conn, "antonio josé")[0]) is True


def test_lacuerda_leads_with_a_well_known_artist_a_word_names_beside_ultimate_guitars_smaller_one(conn):
    from caracole import search
    from caracole.search import find_index, lacuerda_leads, search_lacuerda

    # "calamaro": Javier Calamaro on Ultimate Guitar, Andrés Calamaro, with many more songs, on LaCuerda.
    index(conn, songs_of("javier-calamaro", search.MOST_SONGS, 50000))
    lc_artists(conn, ("andres_calamaro", "Andrés Calamaro", 325))
    ug = find_index(conn, "calamaro")
    lc = search_lacuerda(conn, "calamaro")[0]
    assert [(a.artist, a.part) for a in lc] == [("Andrés Calamaro", True)]
    assert ug.lead == "artist" and lacuerda_leads(ug, lc) is True
    # A LaCuerda artist a word names, with few songs, leads nothing.
    lc_artists(conn, ("andres_calamaro", "Andrés Calamaro", search.WELL_KNOWN - 1))
    assert lacuerda_leads(ug, search_lacuerda(conn, "calamaro")[0]) is False


def test_a_well_known_ultimate_guitar_artist_a_word_names_leads_before_a_small_lacuerda_one_named_so(conn):
    from caracole import search
    from caracole.search import find_index, lacuerda_leads, search_lacuerda

    index(conn, songs_of("bob-dylan", search.WELL_KNOWN, 50000, top_tabs=3))
    lc_artists(conn, ("dylan", "Dylan", 3))
    ug = find_index(conn, "dylan")
    assert ug.lead == "artist" and lacuerda_leads(ug, search_lacuerda(conn, "dylan")[0]) is False


def test_a_word_in_many_of_lacuerdas_artists_names_orders_them_by_their_songs_alone(conn):
    from caracole import lacuerda_index as li
    from caracole.search import search_lacuerda

    many = [(f"grupo_{i}_band", f"Grupo {i} Band", 5 + i) for i in range(li.WORD_ARTISTS + 1)]
    lc_artists(conn, *many, ("banda_el_limon", "Banda el Limón", 184), ("banda_ms", "Banda MS", 107))
    found = search_lacuerda(conn, "band")[0]
    assert [a.artist for a in found][:2] == ["Banda el Limón", "Banda MS"]
    assert not any(a.part for a in found)
    # A word in few names keeps them first among names it is only inside a word of.
    lc_artists(conn, ("andres_calamaro", "Andrés Calamaro", 25), ("andresito", "Andresito", 40))
    assert [a.artist for a in search_lacuerda(conn, "andres")[0]][:1] == ["Andrés Calamaro"]


def test_suggestions_from_both_indexes_are_ranked_together(conn):
    from caracole.search import suggest_artists

    # "beyonse": LaCuerda's Beyonce, a whole name close to it, before two longer names on Ultimate Guitar.
    index(conn, songs_of("burst-of-bonse", 4, 50000) + songs_of("julien-bense", 2, 51000))
    lc_artists(conn, ("beyonce", "Beyonce", 3))
    assert [s.artist for s in suggest_artists(conn, "beyonse")][:1] == ["Beyonce"]


def test_a_suggestion_far_less_known_than_the_first_is_left_out(conn):
    from caracole.search import suggest_artists

    index(conn, songs_of("metallica", 40, 50000) + songs_of("malika-ayane", 2, 51000))
    assert [s.artist for s in suggest_artists(conn, "metalika")] == ["Metallica"]


def test_a_title_that_only_begins_with_the_query_leaves_room_for_a_suggestion(conn):
    from caracole.search import find_index, suggestions

    # "eminen": The Who's "Eminence Front" begins with it; Eminem is spelled close to it.
    index(conn, songs_of("eminem", 20, 50000) + [(51000, "the-who", "eminence-front", "chords"),
                                                 (51001, "the-who", "eminence-front", "tabs")])
    found = find_index(conn, "eminen")
    assert [s.artist for s in suggestions(conn, "eminen", found)] == ["Eminem"]
    # A title the query is whole still says nothing more is meant.
    index(conn, [(52000, "red-vox", "eminen", "chords")])
    assert suggestions(conn, "eminen", find_index(conn, "eminen")) == []


def test_well_known_artists_a_word_names_leave_room_for_the_one_whose_whole_name_it_is(conn):
    from caracole import search
    from caracole.search import find_index

    # "nelson": three well-known Nelsons, and Nelson, whose whole name it is, with few songs.
    index(conn, songs_of("willie-nelson", search.WELL_KNOWN + 30, 50000, top_tabs=5)
          + songs_of("ricky-nelson", search.WELL_KNOWN + 20, 51000) + songs_of("hawk-nelson", search.WELL_KNOWN, 52000)
          + songs_of("nelson", 3, 53000))
    assert [a.artist_key for a in find_index(conn, "nelson").artists] == ["willie-nelson", "ricky-nelson", "nelson"]


def test_a_well_known_artist_a_word_names_is_weighed_against_the_first_song_titled_so(conn):
    from caracole import search
    from caracole.search import find_index

    # "jones": George Jones, among other Joneses (none has most of the songs), and a song titled Jones with one
    # tab; a more tabbed song only holds the word among others in its title.
    index(conn, songs_of("george-jones", search.WELL_KNOWN + 10, 50000, top_tabs=3)
          + songs_of("tom-jones", 40, 51000) + songs_of("norah-jones", search.WELL_KNOWN - 1, 52000)
          + [(53000, "brian-mcfadden", "jones", "chords")]
          + [(53010 + i, "duke-ellington", "pirates-of-the-caribbean-davy-jones", "tabs") for i in range(5)])
    found = find_index(conn, "jones")
    assert [h.song_key for h in found.songs[:2]] == ["jones", "pirates-of-the-caribbean-davy-jones"]
    assert found.artists[0].artist_key == "george-jones" and found.lead == "artist"


def test_a_lacuerda_name_the_query_is_only_inside_of_leaves_room_for_a_suggestion(conn):
    from caracole.search import find_index, search_lacuerda, suggestions

    # "adelle": LaCuerda's La Banda del Lechuga holds its letters, across words of its own, which score below a
    # strong hit (lacuerda_index.INSIDE_SCALE); Adele is spelled close.
    index(conn, songs_of("adele", 20, 50000))
    lc_artists(conn, ("la_banda_del_lechuga", "La Banda del Lechuga", 5))
    lc = search_lacuerda(conn, "adelle")[0]
    assert [(a.artist, a.score, a.part) for a in lc] == [("La Banda del Lechuga", 85, False)]
    assert [s.artist for s in suggestions(conn, "adelle", find_index(conn, "adelle"), lc)] == ["Adele"]
    # LaCuerda's whole name is the query: nothing to suggest.
    lc_artists(conn, ("adelle", "Adelle", 3))
    assert suggestions(conn, "adelle", find_index(conn, "adelle"), search_lacuerda(conn, "adelle")[0]) == []


# --- caracole search: gametabs.net's offline index ---------------------------------------------


def test_cli_lists_gametabs_nets_tracks_last_each_with_the_line_that_keeps_its_tab(tmp_path):
    (tmp_path / "lib").mkdir(parents=True, exist_ok=True)
    (tmp_path / "state").mkdir(parents=True, exist_ok=True)
    conn = seed(tmp_path)
    gametabs_index(conn)
    conn.commit()
    out = run(tmp_path, "search", "hollow knight resting grounds").output
    assert out.index("On harptabs.com (offline index)") < out.index("On gametabs.net (offline index)")
    gt = out.partition("On gametabs.net (offline index)")[2]
    page = "https://gametabs.net/tabs/hollow-knight/resting-grounds"
    assert (f"  [gametabs] Hollow Knight - Resting Grounds · 2 tabs, Guitar, by Christopher Larkin\n     {page}\n"
            f'     caracole get --gametabs {page} "Hollow Knight" "Resting Grounds"\n') in gt
    assert ("gametabs.net's game pages are still being read: 2 of 7 game pages so far; caracole gametabs --index "
            "reads the rest.") in " ".join(gt.split())
    nothing = run(tmp_path, "search", "piano man").output.partition("On gametabs.net (offline index)")[2]
    assert "  nothing matches" in nothing


def test_cli_says_why_gametabs_net_is_left_out(tmp_path):
    (tmp_path / "lib").mkdir(parents=True, exist_ok=True)
    (tmp_path / "state").mkdir(parents=True, exist_ok=True)
    seed(tmp_path).commit()
    gt = run(tmp_path, "search", "fillmore").output.partition("On gametabs.net (offline index)")[2]
    assert "Nothing yet: gametabs.net's index is empty" in gt


def test_cli_lists_irealpros_charts_last_each_with_the_line_that_keeps_it_as_the_sheet(tmp_path):
    (tmp_path / "lib").mkdir(parents=True, exist_ok=True)
    (tmp_path / "state").mkdir(parents=True, exist_ok=True)
    conn = seed(tmp_path)
    ireal_index(conn)
    ug_artists(conn, "jerome-richardson")
    conn.commit()
    out = run(tmp_path, "search", "groove merchant").output
    assert out.index("On gametabs.net (offline index)") < out.index("On iReal Pro's forum (offline index)")
    ir = out.partition("On iReal Pro's forum (offline index)")[2]
    page = "https://forums.irealpro.com/threads/groove-merchant-thad-jones.9518/#post-38106"
    assert (f"  [iReal] Thad Jones - Groove Merchant · 2 charts\n     {page}\n"
            f'     caracole get --ireal {page} "Thad Jones" "Groove Merchant"\n') in ir
    # Then the threads known by their names alone, the line that reads one and keeps its chart.
    thread = "https://forums.irealpro.com/threads/groove-merchant-jerome-richardson.14294/"
    assert (f"  [iReal] Jerome Richardson - Groove Merchant · a thread not read yet, named from its name\n"
            f"     {thread}\n"
            f'     caracole get --ireal {thread} "Jerome Richardson" "Groove Merchant"\n') in ir
    assert ir.index("2 charts") < ir.index("a thread not read yet")
    assert "iReal Pro's forum's playlists are still being read: 1 of 1 so far" in " ".join(ir.split())


def test_cli_lists_irealpros_threads_known_by_their_name_a_title_alone_with_the_line_to_write_its_names(tmp_path):
    # The sitemaps read and no thread: "merchant" is in the middle of two threads' names, which say nothing of which
    # words are their titles: each its address, and the line to fetch it under names of yours. "thad jones" ends one:
    # its by-line, the line that fetches it; and with --artist, as the composer's.
    (tmp_path / "lib").mkdir(parents=True, exist_ok=True)
    (tmp_path / "state").mkdir(parents=True, exist_ok=True)
    conn = seed(tmp_path)
    ireal_sitemaps(conn)
    conn.commit()
    ir = run(tmp_path, "search", "merchant").output.partition("On iReal Pro's forum (offline index)")[2]
    thread = "https://forums.irealpro.com/threads/groove-merchant-thad-jones.9518/"
    assert (f"  [iReal] Groove Merchant Thad Jones · a thread not read yet, its name alone\n     {thread}\n"
            f"     fetch it under its names: caracole get --ireal {thread} ARTIST TITLE\n") in ir
    assert "Nothing yet" not in ir
    for args in (("thad jones",), ("--artist", "thad jones")):
        ir = run(tmp_path, "search", *args).output.partition("On iReal Pro's forum (offline index)")[2]
        assert (f"  [iReal] Thad Jones - Groove Merchant · a thread not read yet, named from its name\n     {thread}\n"
                f'     caracole get --ireal {thread} "Thad Jones" "Groove Merchant"\n') in ir, args


def test_cli_says_why_irealpros_forum_is_left_out(tmp_path):
    (tmp_path / "lib").mkdir(parents=True, exist_ok=True)
    (tmp_path / "state").mkdir(parents=True, exist_ok=True)
    seed(tmp_path).commit()
    ir = run(tmp_path, "search", "misty").output.partition("On iReal Pro's forum (offline index)")[2]
    assert "Nothing yet: iReal Pro's forum's index is empty" in ir


# --- caracole search: harptabs.com's offline index ---------------------------------------------


def harp_part(output: str) -> str:
    return output.partition("On harptabs.com (offline index)")[2]


def harptabs_seed(tmp_path):
    (tmp_path / "lib").mkdir(parents=True, exist_ok=True)
    (tmp_path / "state").mkdir(parents=True, exist_ok=True)
    conn = seed(tmp_path)
    harptabs_index(conn)
    conn.commit()
    return conn


HARP = "https://www.harptabs.com/"


def test_cli_lists_harptabs_coms_artists_and_songs_after_lacuerdas(tmp_path):
    harptabs_seed(tmp_path)
    out = run(tmp_path, "search", "billy joel").output
    assert out.index("On LaCuerda (offline index)") < out.index("On harptabs.com (offline index)")
    hp = harp_part(out)
    assert "  billy joel · harptabs.com · 98 tabs, 7 in the index. The most viewed:\n" in hp
    assert (f"  [harptabs] billy joel - piano man · 4 tabs, key C\n     {HARP}tab/25/piano-man\n"
            f'     caracole get --harptabs {HARP}tab/25/piano-man "billy joel" "piano man"\n') in hp
    assert f'  [harptabs] billy joel - Vienna! · 1 tab, key Bb\n     {HARP}tab/8767/vienna\n' in hp
    assert '     All 4 songs the index holds: caracole search --artist "billy joel"\n' in hp
    # 2 of the sitemap's 3 artists read: the index says so (wrapped, as LaCuerda's notes are).
    assert ("harptabs.com's artist pages are still being read: 2 of 3 artists so far; caracole harptabs --index "
            "reads the rest.") in " ".join(hp.split())


def test_cli_a_harptabs_artist_whose_page_caracole_never_read_says_how_to_read_it(tmp_path):
    harptabs_seed(tmp_path)
    hp = harp_part(run(tmp_path, "search", "ritchie valens").output)
    assert ("  Ritchie Valens · harptabs.com\n     caracole hasn't read their page: caracole harptabs --artist "
            "artist/7829/ritchie-valens reads it (one request)\n") in hp


def test_cli_a_harptabs_artist_whose_page_lists_no_tab_was_read_all_the_same(tmp_path):
    # Their page read, and listing none: no tab in the index, yet nothing to read again.
    from datetime import UTC, datetime

    from caracole.harptabs import ArtistPage
    from caracole.harptabs_index import store_artist_page

    conn = harptabs_seed(tmp_path)
    store_artist_page(conn, "artist/7829/ritchie-valens", ArtistPage("Ritchie Valens", 0), datetime(2026, 10, 27, tzinfo=UTC))
    conn.commit()
    for args in (("search", "ritchie valens"), ("search", "--artist", "ritchie valens")):
        hp = harp_part(run(tmp_path, *args).output)
        assert "hasn't read their page" not in hp and "Ritchie Valens · harptabs.com" in hp, args


def test_cli_a_harptabs_tab_whose_artist_no_page_names_is_a_title_alone(tmp_path):
    harptabs_seed(tmp_path)
    hp = harp_part(run(tmp_path, "search", "piano man").output)
    assert f"  [harptabs] billy joel - piano man · 4 tabs, key C\n     {HARP}tab/25/piano-man\n" in hp
    assert f"  [harptabs] Piano Man · same title, maybe another song\n     {HARP}tab/29525/piano-man\n" in hp


def test_cli_an_artists_songs_on_harptabs_com_and_by_title(tmp_path):
    harptabs_seed(tmp_path)
    hp = harp_part(run(tmp_path, "search", "--artist", "billy joel").output)
    assert "  billy joel · harptabs.com · 4 of their songs in the index (7 of their 98 tabs), the most viewed first:" in hp
    assert hp.count("[harptabs] billy joel - ") == 4
    titled = harp_part(run(tmp_path, "search", "--artist", "billy joel", "vienna").output)
    assert titled.count("[harptabs] ") == 1 and "Vienna!" in titled
    nobody = harp_part(run(tmp_path, "search", "--artist", "nobody known").output)
    assert "  No artist named nobody known in harptabs.com's index" in nobody
    by_title = harp_part(run(tmp_path, "search", "--title", "yesterday").output)
    assert "[harptabs] the beatles - yesterday · 2 tabs, key G" in by_title


def test_cli_with_harptabs_com_off_or_empty_says_so(tmp_path):
    seed(tmp_path).close()
    assert ("  Nothing yet: harptabs.com's index is empty: the nightly run reads its sitemap (caracole harptabs "
            "--index reads it now, then its artist pages).") in harp_part(run(tmp_path, "search", "piano man").output)
    path = config(tmp_path)
    path.write_text(path.read_text(encoding="utf-8") + "[providers.harptabs]\nenabled = false\n", encoding="utf-8")
    result = CliRunner().invoke(build_app(), ["--config", str(path), "search", "piano man"])
    assert "  harptabs.com is turned off in caracole.toml.\n" in harp_part(result.output)


# --- close spellings of a title ------------------------------------------------------------------------------------

TITLES = [
    *[(60000 + i, "eagles", "hotel-california", "chords") for i in range(8)],
    (60008, "eagles", "hotel-california-live", "tabs"),
    *[(60010 + i, "eagles", "take-it-easy", "chords") for i in range(3)],
    (60020, "gipsy-kings", "hotel-california", "chords"), (60021, "gipsy-kings", "hotel-california", "tabs"),
    (60030, "heavy-nopal", "hotel-califonia", "chords"),  # a title UG has with a typo of its own
    *[(60040 + i, "led-zeppelin", "stairway-to-heaven", "chords") for i in range(6)],
    (60050, "led-zeppelin", "kashmir", "tabs"),
    *[(60060 + i, "oasis", "wonderwall", "chords") for i in range(5)],
    (60070, "ryan-adams", "wonderwall", "chords"),
    (60071, "wonderwall", "who-am-i", "chords"),  # an artist named Wonderwall
    *[(60080 + i, "beatles", "yesterday", "chords") for i in range(4)],
    (60090, "trading-yesterday", "shattered", "chords"),
    *[(60100 + i, "metallica", "nothing-else-matters", "tabs") for i in range(5)],
    *songs_of("metallica", 60, 60200),
    (60110, "metallica-tribute", "malika", "chords"),  # a title close to "metalika": noise beside Metallica
    (60120, "misc-mashups", "hotel-california-stairway-to-heaven", "chords"),  # a catch-all's: no one's song
]


def suggested(found):
    """Each suggestion as the pages name it: (artist, title) of a song's, the artist of an artist's."""
    return [(s.artist, s.title) if s.title else s.artist for s in found]


@pytest.mark.parametrize("query,expected", [
    ("hotl califronia", ("Eagles", "Hotel California")),
    ("stairwy to heavn", ("Led Zeppelin", "Stairway To Heaven")),
    ("wonderwal oasys", ("Oasis", "Wonderwall")),  # a word of its artist's beside the title's, both typed wrong
    ("oasys wonderwal", ("Oasis", "Wonderwall")),
    ("yesterdy", ("Beatles", "Yesterday")),
])
def test_a_close_spelling_of_a_title_suggests_its_most_tabbed_song(conn, query, expected):
    from caracole.search import IndexHit, find_index, suggest_titles

    index(conn, TITLES)
    before = find_index(conn, query)
    [first, *_] = found = suggest_titles(conn, query)
    assert suggested(found)[0] == expected
    assert first.source == "ug" and first.key == {"Eagles": "eagles", "Led Zeppelin": "led-zeppelin", "Oasis": "oasis",
                                                  "Beatles": "beatles"}[expected[0]]
    # The song as the index's hits have it, under its artist's band: their songs counted, as an artist's suggestion.
    [hit] = [h for h in first.hits if isinstance(h, IndexHit)]
    assert (hit.artist, hit.title) == expected and hit.tabs >= 4
    from caracole.normalize import split_variant

    assert first.songs == len({split_variant(k)[0] for _, a, k, _ in TITLES if a == first.key})  # live: Hotel California's
    assert find_index(conn, query) == before  # a suggestion changes nothing else


def test_a_title_is_suggested_once_by_its_most_tabbed_artist_never_its_covers_or_its_typos(conn):
    from caracole.search import suggest_titles

    # Gipsy Kings' cover and Heavy Nopal's "Hotel Califonia", closer to the typo, give way to the Eagles' song;
    # the catch-all's mashup is no one's.
    index(conn, TITLES)
    assert suggested(suggest_titles(conn, "hotl califronia")) == [("Eagles", "Hotel California")]
    assert suggested(suggest_titles(conn, "wonderwal")) == [("Oasis", "Wonderwall")]


def test_every_word_of_the_query_is_close_to_a_word_of_the_title_or_its_artist(conn):
    from caracole.search import suggest_titles

    index(conn, TITLES)
    assert suggest_titles(conn, "hotl califronia zebra") == []  # no word of the song's is close to "zebra"
    assert suggest_titles(conn, "wonderwal blurr") == []  # nor of its artist's
    assert suggest_titles(conn, "oasys") == []  # its artist's alone: an artist's suggestion, never a song's


def test_no_title_suggestion_for_noise_a_short_word_or_chinese(conn):
    from caracole.search import find_index, suggest_titles, suggestions

    index(conn, TITLES + PINYIN_ROWS)
    # "metalika": a song titled Malika is spelled close to it, and weighs nothing beside Metallica.
    assert suggested(suggestions(conn, "metalika", find_index(conn, "metalika"))) == ["Metallica"]
    assert suggest_titles(conn, "zzzzqqq") == []
    assert suggest_titles(conn, "hte") == []  # too short to be near anything
    assert suggest_titles(conn, "斑马") == []


def test_title_suggestions_come_with_the_artists_for_a_query_nothing_matches_well(conn):
    from caracole.search import find_index, suggestions

    index(conn, TITLES)
    # One query may be close to a title and to an artist's name: a song's tabs weigh against an artist's songs, each
    # weighed by how much of its name the query is. Trading Yesterday, one song, weighs nothing beside the Beatles'
    # Yesterday; We Are Scientists, a longer name, come after Coldplay's The Scientist, a title the query is whole.
    assert suggested(suggestions(conn, "yesterdy", find_index(conn, "yesterdy"))) == [("Beatles", "Yesterday")]
    index(conn, songs_of("we-are-scientists", 40, 64000)
          + [(64100 + i, "coldplay", "scientist", "chords") for i in range(8)])
    assert suggested(suggestions(conn, "the scientst", find_index(conn, "the scientst"))) == [
        ("Coldplay", "Scientist"), "We Are Scientists"]
    # A song the query finds well already, by its title or its title and artist: nothing to suggest.
    for query in ("hotel california", "hotel califronia", "wonderwall oasis", "stairway to heaven"):
        assert suggestions(conn, query, find_index(conn, query)) == [], query


def test_a_title_the_index_gains_is_suggested_by_the_next_search(conn):
    from caracole.search import suggest_titles

    index(conn, TITLES)
    assert suggest_titles(conn, "bohemian rapsody") == []
    index(conn, [(61000 + i, "queen", "bohemian-rhapsody", "chords") for i in range(3)])
    assert suggested(suggest_titles(conn, "bohemian rapsody")) == [("Queen", "Bohemian Rhapsody")]


def test_a_title_is_suggested_from_lacuerdas_and_harptabs_coms_songs_too(conn):
    from caracole.search import IndexHit, SiteHit, suggest_titles

    lacuerda(conn)
    harptabs_index(conn)
    index(conn, [(62000, "estopa", "como-camaron", "chords"), (62001, "estopa", "como-camaron", "chords")])
    # On Ultimate Guitar and LaCuerda both: one suggestion, the song on each, its band Ultimate Guitar's artist.
    [camaron] = suggest_titles(conn, "como camaon")
    assert (camaron.source, camaron.artist, camaron.title, camaron.key) == ("ug", "Estopa", "Como Camaron", "estopa")
    assert [(type(h), h.title) for h in camaron.hits] == [(IndexHit, "Como Camaron"), (SiteHit, "Como Camarón")]
    # LaCuerda's alone: its band LaCuerda's artist, by the slug of their page.
    [vino] = suggest_titles(conn, "vino tintoo")
    assert (vino.source, vino.artist, vino.title, vino.key, vino.songs) == ("lacuerda", "Estopa", "Vino Tinto",
                                                                            "estopa", 159)
    # harptabs.com's alone: by the artist whose page caracole read, their page's path the band's.
    [piano] = suggest_titles(conn, "piano mann")
    assert (piano.source, piano.artist, piano.title, piano.key) == ("harptabs", "billy joel", "piano man",
                                                                    "artist/1178/billy-joel")
    assert [h.source for h in piano.hits] == ["harptabs"] and piano.hits[0].uploads == 4
    assert suggest_titles(conn, "piano mann", harptabs=False) == []
    assert suggest_titles(conn, "vino tintoo", lacuerda=False) == []


def test_a_song_another_site_found_well_is_suggested_with_the_ultimate_guitar_song_the_search_missed(conn):
    from caracole.search import IndexFound, search_harptabs, suggestions

    harptabs_index(conn)
    harp = search_harptabs(conn, "piano mann")[1]
    assert (harp[0].artist, harp[0].title, harp[0].score >= 90) == ("billy joel", "piano man", True)
    # harptabs.com alone has it: the results show it, nothing to suggest.
    assert [s for s in suggestions(conn, "piano mann", IndexFound(), harp) if s.title] == []
    # Ultimate Guitar has it too, which the search missed: suggested, both its places with it.
    index(conn, [(65000 + i, "billy-joel", "piano-man", "chords") for i in range(3)])
    [song] = [s for s in suggestions(conn, "piano mann", IndexFound(), harp) if s.title]
    assert (song.source, song.artist, song.title) == ("ug", "Billy Joel", "Piano Man")
    assert [getattr(h, "source", "ug") for h in song.hits] == ["ug", "harptabs"] and song.hits[1].url == harp[0].url


def test_harptabs_coms_artists_are_suggested_too(conn):
    from caracole.search import suggest_artists

    harptabs_index(conn)
    [joel] = suggest_artists(conn, "bily joel")
    assert (joel.source, joel.artist, joel.key, joel.songs) == ("harptabs", "billy joel", "artist/1178/billy-joel", 98)
    assert suggest_artists(conn, "bily joel", harptabs=False) == []
    # An artist Ultimate Guitar has too is suggested once, as Ultimate Guitar's.
    index(conn, songs_of("billy-joel", 3, 63000))
    assert [(s.source, s.artist) for s in suggest_artists(conn, "bily joel")] == [("ug", "Billy Joel")]


def test_cli_a_close_spelling_of_a_title_says_did_you_mean_the_song(tmp_path):
    seed(tmp_path, rows=TITLES).close()
    out = run(tmp_path, "search", "hotl califronia")
    assert out.exit_code == 0, out.output
    assert ('Did you mean Hotel California by Eagles?\n  Eagles - Hotel California · Ultimate Guitar · 9 tabs: '
            'caracole add "Eagles" "Hotel California"') in out.output
    conn = db.connect(tmp_path / "state" / "caracole.sqlite")
    index(conn, songs_of("we-are-scientists", 40, 64000)
          + [(64100 + i, "coldplay", "scientist", "chords") for i in range(8)])
    conn.close()
    both = run(tmp_path, "search", "scientst").output
    assert "Did you mean Scientist by Coldplay or We Are Scientists?\n" in both
    assert '  We Are Scientists · Ultimate Guitar · 40 songs: caracole search --artist "We Are Scientists"' in both
