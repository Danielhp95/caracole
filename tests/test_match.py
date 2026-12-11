from datetime import UTC, datetime

import pytest

from caracole.config import MatchPolicy
from caracole.match import IndexTitle, IndexView, MatchCandidate, MatchResult, match_all, match_song
from caracole.overrides import LaCuerdaPick, Overrides
from caracole.songs import get_song, update_song
from caracole.normalize import compact
from caracole.ug.index import mark_built, upsert_rows
from caracole.ug.sitemap import IndexRow, classify_tab_url
from caracole.versions import picks, set_picks, song_versions, upsert_version

from conftest import add_song

POLICY = MatchPolicy()


def index(conn, *rows, built=True):
    """Index rows (tab_id, artist_key, song_key, type), inserted directly, in an index a build
    finished; ``built=False`` leaves it partial, as a build stopped part-way does."""
    conn.executemany(
        "INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) "
        "VALUES (?, ?, ?, ?, '1', 'x', ?)",
        [(t, a, s, k, f"{a}/{s}-{k}-{t}") for t, a, s, k in rows],
    )
    if built:
        mark_built(conn, datetime(2026, 10, 18, 3, 30, tzinfo=UTC))


def match(conn, artist, title, overrides=None, artists=None):
    song = add_song(conn, artist, title, artists=artists)
    return match_song(song, IndexView(conn), overrides or Overrides(), POLICY)


def summary(r: MatchResult):
    return r.decision, r.step, r.score, r.artist_key, r.song_key


# --- the index view ---------------------------------------------------------------------


def test_index_view_groups_tabs_by_title_with_their_variant_keys(conn):
    index(conn, (3, "oasis", "wonderwall", "tabs"), (1, "oasis", "wonderwall", "chords"),
          (2, "oasis", "wonderwall-acoustic", "chords"), (5, "oasis", "wonderwall-ii", "chords"),
          (6, "oasis", "champagne-supernova", "chords"), (4, "radiohead", "creep", "chords"),
          (7, "liam-gallagher", "wonderwall-live", "chords"))
    view = IndexView(conn)
    assert view.titles_for_artist("oasis") == [
        IndexTitle("champagne-supernova", ("champagne-supernova",), 1),
        IndexTitle("wonderwall", ("wonderwall", "wonderwall-acoustic"), 3),
        IndexTitle("wonderwall-ii", ("wonderwall-ii",), 1),
    ]
    assert view.titles_for_artist("nobody") == []
    assert view.artist_keys() == ["liam-gallagher", "oasis", "radiohead"]
    assert view.title_keys() == ["champagne-supernova", "creep", "wonderwall", "wonderwall-ii"]
    assert view.artists_for_title("wonderwall") == {"liam-gallagher": 1, "oasis": 3}
    assert view.artists_for_title("nothing") == {}


ARTIST_KEYS = ("x", "xy", "acdc", "abba", "nobody", "")


def test_index_view_reads_artists_from_the_index_until_a_step_needs_them_all(conn):
    # A one-letter key is one range of keys; a longer one is up to four, a hyphen or none between its
    # first three letters. Each answer is what the list of every artist key gives once it is loaded.
    index(conn, (1, "x", "a", "chords"), (2, "x", "b", "chords"), (3, "x-y", "c", "chords"),
          (4, "xy", "d", "chords"), (5, "ac-dc", "e", "chords"), (6, "acdc", "f", "chords"),
          (7, "a-c-d-c", "g", "chords"), (8, "acdcx", "h", "chords"), (9, "abba", "i", "chords"))
    view = IndexView(conn)
    seen = []
    conn.set_trace_callback(seen.append)
    compacts = [view.compact_artists(k) for k in ARTIST_KEYS]
    known = [view.has_artist(k) for k in ("x", "x-y", "acd", "nobody")]
    conn.set_trace_callback(None)
    assert compacts == [("x",), ("x-y", "xy"), ("a-c-d-c", "ac-dc", "acdc"), ("abba",), (), ()]
    assert known == [True, True, False, False]
    assert not any("ORDER BY artist_key" in s for s in seen)
    assert view.artist_keys()[:2] == ["a-c-d-c", "abba"]
    assert [view.compact_artists(k) for k in ARTIST_KEYS] == compacts
    assert [view.has_artist(k) for k in ("x", "x-y", "acd", "nobody")] == known


# Slugs as UG may write them: hyphens leading, trailing or doubled, fullwidth (U+FF0D) or small
# (U+FE63), which NFKD makes hyphens, and Chinese letters on both sides of one.
AWKWARD_SLUGS = ("--x--y-z-", "x\uff0dyz", "xy\ufe63\ufe63z", "x\ufe63y\uff0dz-", "-xyz-", "\u5b8b-\u51ac\u91ce-",
                 "-\u5b8b\uff0d\u51ac\u91ce", "song--\u51ac-\u91ce-x-")


def test_the_index_keeps_no_stray_hyphen_so_compact_artists_ranges_find_every_key(conn):
    # compact_artists asks the index for the keys that start acd, ac-d, a-cd or a-c-d, which finds
    # every key reading "acdc" only while none starts or ends with a hyphen or holds two in a row.
    # The index's one writer stores the keys of the sitemaps' tab URLs (ug_slug_key), whatever
    # hyphens UG's slugs hold.
    rows = [classify_tab_url(f"https://tabs.ultimate-guitar.com/tab/{slug}/{slug}-chords-{i}")
            for i, slug in enumerate(AWKWARD_SLUGS, 1)]
    assert all(isinstance(r, IndexRow) for r in rows)
    upsert_rows(conn, rows, "1", datetime(2026, 10, 18, 3, 30, tzinfo=UTC))
    keys = {r[0] for r in conn.execute("SELECT artist_key FROM ug_index UNION SELECT song_key FROM ug_index")}
    assert keys == {"x-y-z", "x-yz", "xy-z", "xyz", "\u5b8b\u51ac\u91ce", "song-\u51ac\u91ce-x"}
    assert all(k == k.strip("-") and "--" not in k for k in keys)
    view = IndexView(conn)
    ranged = {k: view.compact_artists(compact(k)) for k in sorted(keys)}
    view.artist_keys()
    assert {k: view.compact_artists(compact(k)) for k in sorted(keys)} == ranged
    assert ranged["xyz"] == ("x-y-z", "x-yz", "xy-z", "xyz")
    assert ranged["song-\u51ac\u91ce-x"] == ("song-\u51ac\u91ce-x",)


def test_an_exact_match_never_loads_every_artist_key(conn):
    # `caracole add`, the web page's add and a lookup match one song: one whose artist UG has needs
    # its artist's titles alone, not the 150,000 artist keys the steps after it compare names with.
    index(conn, (1, "acdc", "highway-to-hell", "chords"), (2, "abba", "sos", "chords"))
    song = add_song(conn, "AC/DC", "Highway to Hell")
    seen = []
    conn.set_trace_callback(seen.append)
    r = match_song(song, IndexView(conn), Overrides(), POLICY)
    conn.set_trace_callback(None)
    assert summary(r)[:2] == ("accept", "exact")
    assert not any("SELECT DISTINCT artist_key FROM ug_index ORDER BY" in s for s in seen)


# --- the ladder ---------------------------------------------------------------------------


def test_exact_accept_collects_all_types(conn):
    index(conn, (1, "oasis", "wonderwall", "chords"), (2, "oasis", "wonderwall", "tabs"),
          (3, "oasis", "wonderwall", "tabs"), (4, "oasis", "champagne-supernova", "chords"))
    r = match(conn, "Oasis", "Wonderwall")
    assert summary(r) == ("accept", "exact", 100.0, "oasis", "wonderwall")
    assert r.candidates[0] == MatchCandidate("oasis", "wonderwall", 100.0, "exact")


def test_variant_slugs_join_the_same_song(conn):
    index(conn, (1, "oasis", "wonderwall-acoustic", "chords"), (2, "oasis", "wonderwall-intro", "tabs"),
          (3, "oasis", "wonderwall-ii", "chords"))
    r = match(conn, "Oasis", "Wonderwall")
    assert summary(r) == ("accept", "exact", 100.0, "oasis", "wonderwall")
    assert [(c.song_key, c.score) for c in r.candidates] == [("wonderwall", 100.0), ("wonderwall-ii", 87.0)]


def test_leading_the_and_remaster_suffix(conn):
    index(conn, (1, "beatles", "let-it-be", "chords"))
    assert summary(match(conn, "The Beatles", "Let It Be - Remastered 2009")) == (
        "accept", "exact", 100.0, "beatles", "let-it-be")


def test_exact_title_is_accepted_next_to_a_close_title(conn):
    index(conn, (1, "beatles", "yesterday", "chords"), (2, "beatles", "yesterdays", "chords"))
    assert summary(match(conn, "The Beatles", "Yesterday"))[:2] == ("accept", "exact")


def test_hyphenation_differences_are_exact(conn):
    # "E.T." keys as e-t; UG wrote the slug as "et"
    index(conn, (1, "katy-perry", "et", "chords"), (2, "katy-perry", "roar", "chords"))
    assert summary(match(conn, "Katy Perry", "E.T.")) == ("accept", "exact", 100.0, "katy-perry", "et")


def test_fuzzy_title_accept(conn):
    index(conn, (1, "oasis", "wonderwall", "chords"), (2, "oasis", "champagne-supernova", "chords"))
    assert summary(match(conn, "Oasis", "Wonderwal")) == ("accept", "fuzzy_title", 94.7, "oasis", "wonderwall")


def test_close_second_title_forces_review(conn):
    index(conn, (1, "oasis", "wonderwall", "chords"), (2, "oasis", "wonderwalls", "chords"))
    r = match(conn, "Oasis", "Wonderwal")
    assert summary(r) == ("review", "fuzzy_title", 94.7, "oasis", "wonderwall")
    assert [(c.song_key, c.score) for c in r.candidates] == [("wonderwall", 94.7), ("wonderwalls", 90.0)]


def test_the_same_title_under_another_of_the_songs_artists_is_no_rival(conn):
    index(conn, (1, "oasis", "wonderwall", "chords"), (2, "liam-gallagher", "wonderwall", "chords"))
    r = match(conn, "Oasis", "Wonderwal", artists=["Oasis", "Liam Gallagher"])
    assert summary(r) == ("accept", "fuzzy_title", 94.7, "oasis", "wonderwall")


def test_low_scores_are_not_found_but_kept_as_candidates(conn):
    index(conn, (1, "oasis", "wonderwall", "chords"))
    r = match(conn, "Oasis", "Supersonic")
    assert summary(r) == ("not_found", None, 20.0, None, None)
    assert r.candidates == (MatchCandidate("oasis", "wonderwall", 20.0, "fuzzy_title"),)


def test_review_band(conn):
    index(conn, (1, "oasis", "champagne-supernova", "chords"))
    assert summary(match(conn, "Oasis", "Champagne Super")) == (
        "review", "fuzzy_title", 88.2, "oasis", "champagne-supernova")


def test_not_found(conn):
    index(conn, (1, "oasis", "wonderwall", "chords"))
    r = match(conn, "Nobody", "Nothing Like It")
    assert (r.decision, r.artist_key, r.song_key, r.candidates) == ("not_found", None, None, ())


def test_fuzzy_artist(conn):
    index(conn, (1, "enanitos-verdes", "lamento-boliviano", "chords"),
          (2, "enanitos-verdes", "la-muralla-verde", "chords"))
    assert summary(match(conn, "Enanitos Verde", "Lamento Boliviano")) == (
        "accept", "fuzzy_artist", 96.6, "enanitos-verdes", "lamento-boliviano")


def test_fuzzy_artist_looks_past_the_artist_already_tried(conn):
    # UG files some tabs under a misspelt duplicate of an artist that also exists correctly spelt.
    index(conn, (1, "red-hot-chili-peppers", "californication", "chords"),
          (2, "red-hot-chilli-peppers", "under-the-bridge", "chords"))
    assert summary(match(conn, "Red Hot Chili Peppers", "Under the Bridge")) == (
        "accept", "fuzzy_artist", 97.7, "red-hot-chilli-peppers", "under-the-bridge")


def test_artist_below_the_gate_falls_through_to_title_only(conn):
    # "Los Enanitos" vs los-enanitos-verdes scores 77, below the gate of 90, and no article
    # form helps. (The real "Enanitos Verdes" case is accepted by the article rule.)
    index(conn, (1, "los-enanitos-verdes", "lamento-boliviano", "chords"),
          (2, "los-enanitos-verdes", "lamento-boliviano", "tabs"),
          (3, "toque-de-queda", "lamento-boliviano", "tabs"))
    r = match(conn, "Los Enanitos", "Lamento Boliviano")
    assert summary(r) == ("review", "title_only", 100.0, "los-enanitos-verdes", "lamento-boliviano")


def test_alias_wins(conn):
    index(conn, (1, "soda", "persiana-americana", "chords"), (2, "soda-stereo", "persiana-americana", "chords"))
    aliased = Overrides(alias={"soda": ("soda-stereo",)})
    assert summary(match(conn, "Soda", "Persiana Americana", aliased)) == (
        "accept", "alias", 100.0, "soda-stereo", "persiana-americana")
    assert summary(match(conn, "Soda", "Persiana Americana - Remasterizado 2007"))[:4] == (
        "accept", "exact", 100.0, "soda")


def test_compact_artist_key(conn):
    index(conn, (1, "acdc", "highway-to-hell", "chords"))
    assert summary(match(conn, "AC/DC", "Highway to Hell")) == ("accept", "exact", 100.0, "acdc", "highway-to-hell")


def test_second_artist_used(conn):
    index(conn, (1, "rob-thomas", "smooth", "chords"))
    assert summary(match(conn, "Santana", "Smooth", artists=["Santana", "Rob Thomas"])) == (
        "accept", "exact", 100.0, "rob-thomas", "smooth")


def test_title_only_is_review(conn):
    index(conn, (1, "jeff-buckley", "hallelujah", "chords"), (2, "leonard-cohen", "hallelujah", "chords"),
          (3, "leonard-cohen", "hallelujah-live", "tabs"), (4, "leonard-cohen", "suzanne", "chords"))
    r = match(conn, "Someone Else", "Hallelujah")
    assert summary(r) == ("review", "title_only", 100.0, "leonard-cohen", "hallelujah")
    # the most-tabbed artist of the title comes first; its variant slugs count as the same song
    assert r.candidates == (MatchCandidate("leonard-cohen", "hallelujah", 100.0, "title_only"),
                            MatchCandidate("jeff-buckley", "hallelujah", 100.0, "title_only"))


def test_a_song_picked_on_lacuerda_is_no_review_of_other_artists_songs_of_its_title(conn):
    # The LaCuerda sheet you picked is the song's: other artists' songs of its title, covers mostly, are no
    # question to ask you then. The song is not found, as any song UG has nothing of its artist's by that
    # name, so its artist's UG page is still read. Without a pick it is a review; a pick changes nothing of
    # a review of the artist's own songs, nor of an accept.
    index(conn, (1, "miguel-inzunza", "flaca", "chords"), (2, "dedo-verde", "flaca", "chords"),
          (3, "oasis", "wonderwall", "chords"), (4, "oasis", "wonderwalls", "chords"),
          (5, "radiohead", "creep", "chords"))
    picked = Overrides(lacuerda={"andres-calamaro/flaca": LaCuerdaPick("andres_calamaro", "flaca"),
                                 "oasis/wonderwal": LaCuerdaPick("oasis", "wonderwall"),
                                 "radiohead/creep": LaCuerdaPick("radiohead", "creep")})
    song = add_song(conn, "Andrés Calamaro", "Flaca")
    view = IndexView(conn)
    assert summary(match_song(song, view, Overrides(), POLICY))[:2] == ("review", "title_only")
    assert summary(match_song(song, view, picked, POLICY)) == ("not_found", None, None, None, None)
    assert summary(match(conn, "Oasis", "Wonderwal", picked))[:2] == ("review", "fuzzy_title")
    assert summary(match(conn, "Radiohead", "Creep", picked))[:2] == ("accept", "exact")
    changes = match_all(conn, picked, POLICY, song_ids={song.id})
    assert [c.new.decision for c in changes] == ["not_found"] and not get_song(conn, song.id).review


def test_ignore_pin_and_match_overrides(conn):
    index(conn, (1, "oasis", "wonderwall", "chords"), (2, "oasis", "wonderwall-acoustic", "chords"))
    ignore = frozenset({"oasis/wonderwall"})
    pin = {"oasis/wonderwall": (2, 999)}
    over = {"oasis/wonderwall": ("oasis", "wonderwall-ii")}
    song = add_song(conn, "Oasis", "Wonderwall")
    view = IndexView(conn)

    def m(**kw):
        return match_song(song, view, Overrides(**kw), POLICY)

    assert summary(m(ignore=ignore, pin=pin, match=over)) == ("ignored", "override", None, None, None)
    pinned = m(pin=pin)
    assert summary(pinned) == ("pinned", "pin", None, "oasis", "wonderwall") and pinned.pinned == (2, 999)
    assert summary(m(pin=pin, match=over)) == ("pinned", "pin", None, "oasis", "wonderwall-ii")
    assert summary(m(match=over)) == ("accept", "override", 100.0, "oasis", "wonderwall-ii")
    bare = m(pin={"oasis/wonderwall": (85053,)})  # a page nothing names: no song, never the ladder's guess
    assert summary(bare) == ("pinned", "pin", None, None, None) and bare.pinned == (85053,)


def list_on_an_artist_page(conn, page, *tabs):
    """Rows of ``ug_artist_tabs`` (tab_id, artist_key, song_key, type), as an artist page caracole read files them."""
    conn.executemany(
        "INSERT INTO ug_artist_tabs (page, tab_id, type, artist, title, label, rating, votes, url, artist_key, "
        "song_key, artist_forms, title_forms, forms, read_at) VALUES (?, ?, ?, ?, ?, NULL, 4.5, 10, ?, ?, ?, ?, ?, ?, "
        "'2026-10-18T03:30:00Z')",
        [(page, t, k, a, s, f"https://tabs.ultimate-guitar.com/tab/{t}", a, s, a, s, f"{a} {s}")
         for t, a, s, k in tabs])


def page_version(conn, song, tab_id, artist_name, song_name, kind="chords", ug_song=None):
    """A version of the song as the fetch records a UG page or a version list: its raw record names its UG song (and
    gives its id, ``ug_song``, when not None)."""
    raw = {"id": tab_id, "song_name": song_name, "artist_name": artist_name, "type": "Chords"}
    if ug_song is not None:
        raw["song_id"] = ug_song
    return upsert_version(conn, provider="ug", tab_id=str(tab_id), song_id=song.id,
                          slot="sheet" if kind == "chords" else "guitar", kind=kind, rating=4.5, votes=10, version=1,
                          label=None, url=f"https://tabs.ultimate-guitar.com/tab/{tab_id}", raw=raw,
                          now="2026-10-18T03:30:00Z")


def test_a_pin_the_index_lacks_keeps_the_match_when_its_page_names_the_songs_own(conn):
    # Choosing a bare-id version ("Make this the sheet", versions --choose, get --tab) of the song's own UG song,
    # which its last fetch recorded: the song stays matched to it, so the fetch still fills its text tab.
    song = add_song(conn, "宋冬野", "斑马斑马")
    update_song(conn, song.id, match_decision="accept", match_step="artist_page", match_score=100.0,
                match_artist_key="song-dongye", match_song_key="banma-banma",
                match_candidates=[{"artist_key": "song-dongye", "song_key": "banma-banma", "score": 100.0,
                                   "step": "artist_page"}])
    for tab_id in (2001235, 2001236):
        page_version(conn, song, tab_id, "Song Dongye (宋冬野)", "斑马斑马")
    [change] = match_all(conn, Overrides(pin={song.key: (2001235,)}), POLICY)
    assert summary(change.new) == ("pinned", "pin", None, "song-dongye", "banma-banma")
    match_all(conn, Overrides(pin={song.key: (2001236,)}), POLICY)  # another version chosen: its match stays
    song = get_song(conn, song.id)
    assert (song.match_decision, song.match_artist_key, song.match_song_key) == ("pinned", "song-dongye", "banma-banma")
    rejected = Overrides(pin={song.key: (2001236,)}, reject={song.key: frozenset({("song-dongye", "banma-banma")})})
    assert summary(match_song(song, IndexView(conn), rejected, POLICY)) == ("pinned", "pin", None, None, None)
    unread = Overrides(pin={song.key: (2001299,)})  # a page caracole never read: the song keeps its match till it is
    assert summary(match_song(song, IndexView(conn), unread, POLICY)) == (
        "pinned", "pin", None, "song-dongye", "banma-banma")
    version(conn, song, 2001298)  # a row the fetch left with no record of the page (a 404's): no names, untold
    nameless = Overrides(pin={song.key: (2001298,)})
    assert summary(match_song(song, IndexView(conn), nameless, POLICY))[3:] == ("song-dongye", "banma-banma")
    unread_rejected = Overrides(pin={song.key: (2001299,)},
                                reject={song.key: frozenset({("song-dongye", "banma-banma")})})
    assert summary(match_song(song, IndexView(conn), unread_rejected, POLICY)) == ("pinned", "pin", None, None, None)


def test_a_pin_that_corrects_a_wrong_accept_never_keeps_the_song_it_corrects(conn):
    # The ladder accepts Oasis's Wonderwall for a song that is Ryan Adams's cover, and still does; the owner pins
    # the cover's page, which neither the index nor an artist page caracole read names. That night caracole hasn't
    # read the page, so the song keeps its match for the run; the fetch reads the pinned page, and from then on the
    # song is matched to the song that page names, on every night after.
    index(conn, (1, "oasis", "wonderwall", "chords"), (2, "oasis", "wonderwall", "tabs"))
    song = add_song(conn, "Oasis", "Wonderwall")
    match_all(conn, Overrides(), POLICY)
    song = get_song(conn, song.id)
    assert (song.match_decision, song.match_artist_key) == ("accept", "oasis")
    pinned = Overrides(pin={song.key: (85053,)})

    [change] = match_all(conn, pinned, POLICY)
    assert summary(change.new) == ("pinned", "pin", None, "oasis", "wonderwall")
    page_version(conn, song, 1, "Oasis", "Wonderwall", ug_song=500)  # Oasis's own, as its fetch recorded it
    page_version(conn, song, 85053, "Ryan Adams", "Wonderwall", ug_song=900)  # the pinned page, as its fetch did
    for night in range(2):
        match_all(conn, pinned, POLICY)
        song = get_song(conn, song.id)
        assert (song.match_decision, song.match_artist_key, song.match_song_key) == (
            "pinned", "ryan-adams", "wonderwall"), night
    ladder = match_song(song, IndexView(conn), Overrides(), POLICY)  # the wrong accept the ladder still makes
    assert (ladder.decision, ladder.artist_key) == ("accept", "oasis")


def test_a_pinned_page_that_names_another_song_moves_the_match_to_it(conn):
    # The pinned page was read while the song still had the wrong match (a fetch run before any match saw the pin):
    # the page names its own song, which wins over the match the pin corrects.
    index(conn, (1, "oasis", "wonderwall", "chords"))
    song = add_song(conn, "Oasis", "Wonderwall")
    match_all(conn, Overrides(), POLICY)
    page_version(conn, song, 85053, "Ryan Adams", "Wonderwall")
    [change] = match_all(conn, Overrides(pin={song.key: (85053,)}), POLICY)
    assert summary(change.new) == ("pinned", "pin", None, "ryan-adams", "wonderwall")


@pytest.mark.parametrize("artist, title, keys", [
    ("P!nk", "So What", ("pink", "so-what")),  # UG's slug isn't its name's: p-nk
    ("Simon & Garfunkel", "The Boxer", ("simon-and-garfunkel", "the-boxer")),  # a path writing "&" as "and"
])
def test_a_pinned_page_of_the_songs_own_ug_song_keeps_its_index_keys_by_ugs_song_id(conn, artist, title, keys):
    # The names' slugs aren't the index's keys, but UG's song id says the pinned page is a version of the song the
    # index files under them: the song keeps its keys, and so its text tab. A page of another UG song moves it.
    index(conn, (1, *keys, "chords"), (2, *keys, "tabs"))
    song = add_song(conn, artist, title)
    update_song(conn, song.id, match_decision="accept", match_step="exact", match_score=100.0,
                match_artist_key=keys[0], match_song_key=keys[1],
                match_candidates=[{"artist_key": keys[0], "song_key": keys[1], "score": 100.0, "step": "exact"}])
    page_version(conn, song, 1, artist, title, ug_song=700)
    page_version(conn, song, 2, artist, title, kind="tabs", ug_song=700)
    page_version(conn, song, 3, artist, title, ug_song=700)  # a version the index doesn't list yet
    page_version(conn, song, 4, artist, f"{title} (Live)", ug_song=701)  # another UG song of theirs
    song = get_song(conn, song.id)
    assert summary(match_song(song, IndexView(conn), Overrides(pin={song.key: (3,)}), POLICY))[3:] == keys
    moved = match_song(song, IndexView(conn), Overrides(pin={song.key: (4,)}), POLICY)
    assert (moved.artist_key, moved.song_key) != keys


def test_a_song_id_of_0_names_no_ug_song(conn):
    # UG's ids start at 1: a record whose song_id is 0 tells nothing, so names decide (and P!nk's aren't pink's).
    index(conn, (1, "pink", "so-what", "chords"))
    song = add_song(conn, "P!nk", "So What")
    update_song(conn, song.id, match_decision="accept", match_step="exact", match_score=100.0,
                match_artist_key="pink", match_song_key="so-what",
                match_candidates=[{"artist_key": "pink", "song_key": "so-what", "score": 100.0, "step": "exact"}])
    page_version(conn, song, 1, "P!nk", "So What", ug_song=0)
    page_version(conn, song, 3, "P!nk", "So What", ug_song=0)
    pinned = match_song(get_song(conn, song.id), IndexView(conn), Overrides(pin={song.key: (3,)}), POLICY)
    assert (pinned.artist_key, pinned.song_key) == ("p-nk", "so-what")


def test_a_pin_an_artist_page_lists_is_matched_to_the_song_it_files_it_under(conn):
    # A song a pin left with no match (a library harmed before pins kept it): the artist page caracole read
    # lists the pinned tab, so the song is matched to it again, with no request.
    index(conn, (1, "oasis", "wonderwall", "chords"))
    list_on_an_artist_page(conn, "https://www.ultimate-guitar.com/artist/song_dongye_1234567",
                           (2001234, "song-dongye", "banma-banma", "chords"),
                           (2003000, "song-dongye", "banma-banma-live", "tabs"))
    song = add_song(conn, "宋冬野", "斑马斑马")
    update_song(conn, song.id, match_decision="pinned", match_step="pin",
                match_candidates=[{"artist_key": None, "song_key": None, "score": None, "step": "pin",
                                   "tab_ids": [2001234]}])
    [change] = match_all(conn, Overrides(pin={song.key: (99, 2001234)}), POLICY)
    assert summary(change.new) == ("pinned", "pin", None, "song-dongye", "banma-banma")
    assert get_song(conn, song.id).ug_dirty is True  # fetched again: its tab comes back
    pinned = match(conn, "Oasis", "Wonderwall", Overrides(pin={"oasis/wonderwall": (2003000, 1)}))
    assert summary(pinned)[3:] == ("oasis", "wonderwall")  # the index's tab first, then an artist page's


def test_rejected_covers_never_come_back_and_other_covers_still_can(conn):
    # "None of these" in caracole review, for a review on the title alone: UG lists Maná only by bare ids.
    index(conn, (1, "ana-gabriel", "rayando-el-sol", "chords"), (2, "pablo-alboran", "rayando-el-sol", "chords"),
          (3, "pablo-alboran", "rayando-el-sol", "tabs"))
    song = add_song(conn, "Maná", "Rayando el Sol")
    view = IndexView(conn)
    assert [c.artist_key for c in match_song(song, view, Overrides(), POLICY).candidates] == [
        "pablo-alboran", "ana-gabriel"]
    one = Overrides(reject={song.key: frozenset({("pablo-alboran", "rayando-el-sol")})})
    r = match_song(song, view, one, POLICY)
    assert summary(r) == ("review", "title_only", 100.0, "ana-gabriel", "rayando-el-sol")
    assert [c.artist_key for c in r.candidates] == ["ana-gabriel"]
    both = Overrides(reject={song.key: frozenset({("pablo-alboran", "rayando-el-sol"),
                                                  ("ana-gabriel", "rayando-el-sol")})})
    r = match_song(song, view, both, POLICY)
    assert (r.decision, r.candidates) == ("not_found", ())


def test_rejected_titles_of_the_songs_own_artist_never_come_back(conn):
    index(conn, (1, "oasis", "wonderwall", "chords"), (2, "oasis", "wonderwalls", "chords"))
    song = add_song(conn, "Oasis", "Wonderwal")
    view = IndexView(conn)
    assert match_song(song, view, Overrides(), POLICY).decision == "review"
    # Without its rival, the other title leads clearly: it is accepted.
    r = match_song(song, view, Overrides(reject={song.key: frozenset({("oasis", "wonderwalls")})}), POLICY)
    assert summary(r) == ("accept", "fuzzy_title", 94.7, "oasis", "wonderwall")
    # Nor does a rejected title come back on the title alone.
    both = Overrides(reject={song.key: frozenset({("oasis", "wonderwall"), ("oasis", "wonderwalls")})})
    r = match_song(song, view, both, POLICY)
    assert (r.decision, r.candidates) == ("not_found", ())


def test_a_rejected_exact_title_is_accepted_through_no_step_but_your_match(conn):
    index(conn, (1, "soda-stereo", "persiana-americana", "chords"), (2, "soda", "persiana-americana", "chords"))
    song = add_song(conn, "Soda", "Persiana Americana")
    view = IndexView(conn)
    rejected = {song.key: frozenset({("soda-stereo", "persiana-americana")})}
    aliased = Overrides(alias={"soda": ("soda-stereo",)}, reject=rejected)
    assert summary(match_song(song, view, aliased, POLICY)) == ("accept", "exact", 100.0, "soda", "persiana-americana")
    matched = Overrides(match={song.key: ("soda-stereo", "persiana-americana")}, reject=rejected)
    assert summary(match_song(song, view, matched, POLICY)) == (
        "accept", "override", 100.0, "soda-stereo", "persiana-americana")


def test_pinyin_keys_meet_ug_slugs(conn):
    # A3: 宋冬野 → "song dong ye" → compact "songdongye" meets UG's song-dongye.
    index(conn, (1, "song-dongye", "ban-ma-ban-ma", "chords"), (2, "song-dongye", "an-he-qiao", "chords"))
    assert summary(match(conn, "宋冬野", "斑马，斑马")) == ("accept", "exact", 100.0, "song-dongye", "ban-ma-ban-ma")


def test_pinyin_title_compact_form(conn):
    index(conn, (1, "song-dongye", "banma-banma", "chords"))
    assert summary(match(conn, "宋冬野", "斑马斑马"))[:2] == ("accept", "exact")


def test_pinyin_title_is_also_compared_fuzzily_without_hyphens(conn):
    # 安和桥北 → an-he-qiao-bei; "anheqiaobei" against "anheqiao" scores 84.2 (78.3 with hyphens)
    index(conn, (1, "song-dongye", "anhe-qiao", "chords"))
    assert summary(match(conn, "宋冬野", "安和桥北")) == ("review", "fuzzy_title", 84.2, "song-dongye", "anhe-qiao")


def test_chinese_names_without_slugged_rows_are_not_found(conn):
    index(conn, (1, "oasis", "wonderwall", "chords"), (2, "song-joong-ki", "my-love", "chords"))
    assert match(conn, "宋冬野", "斑马，斑马").decision == "not_found"


def test_pinyin_titles_must_match_exactly_across_all_artists(conn):
    # Real index: "banmabanma" scored 80 against papon's "banao-banao", an unrelated song, so a
    # fuzzy pinyin title-only review hid 宋冬野 from the to-do page's "Artists to find".
    index(conn, (1, "papon", "banao-banao", "chords"), (2, "anitta", "banana", "chords"))
    r = match(conn, "宋冬野", "斑马，斑马")
    assert (r.decision, r.candidates) == ("not_found", ())


def test_pinyin_title_only_finds_covers_with_or_without_hyphens(conn):
    index(conn, (1, "li-zhi", "ban-ma-ban-ma", "chords"), (2, "li-zhi", "ban-ma-ban-ma", "tabs"),
          (3, "zhao-lei", "banma-banma", "chords"))
    r = match(conn, "宋冬野", "斑马，斑马")
    assert summary(r) == ("review", "title_only", 100.0, "li-zhi", "ban-ma-ban-ma")
    assert r.candidates == (MatchCandidate("li-zhi", "ban-ma-ban-ma", 100.0, "title_only"),
                            MatchCandidate("zhao-lei", "banma-banma", 100.0, "title_only"))


def test_fuzzy_artist_compares_pinyin_without_hyphens(conn):
    # "song-dong-ye" scores 87.0 against "sung-dongye", under the gate; "songdongye" scores 90.0.
    index(conn, (1, "sung-dongye", "ban-ma-ban-ma", "chords"))
    assert summary(match(conn, "宋冬野", "斑马，斑马")) == (
        "accept", "fuzzy_artist", 90.0, "sung-dongye", "ban-ma-ban-ma")


@pytest.mark.parametrize("artist,title,row", [
    # UG's sitemaps write names in Latin letters only; a name you write in two scripts meets them
    # on its Latin part, as on UG's artist pages (normalize.name_forms).
    ("DAOKO", "打上花火 (Uchiage Hanabi)", ("daoko", "uchiage-hanabi")),
    ("BTS", "봄날 (Spring Day)", ("bts", "spring-day")),
    ("Song Dongye (宋冬野)", "斑马斑马", ("song-dongye", "ban-ma-ban-ma")),
    ("Kino (Кино)", "Gruppa Krovi / Группа крови", ("kino", "gruppa-krovi")),
])
def test_names_written_in_two_scripts_meet_ugs_latin_slugs(conn, artist, title, row):
    index(conn, (1, *row, "chords"), (2, row[0], "another-song", "chords"))
    assert summary(match(conn, artist, title)) == ("accept", "exact", 100.0, *row)


def test_a_title_in_two_scripts_is_found_across_artists_only_exactly(conn):
    # As for pinyin: across every artist a romanized part fuzz-matches unrelated titles.
    index(conn, (1, "papon", "banao-banao", "chords"), (2, "zhao-lei", "banma-banma", "chords"))
    r = match(conn, "宋冬野", "斑马 斑马 Banma Banma Zebra Zebra")
    assert summary(r) == ("review", "title_only", 100.0, "zhao-lei", "banma-banma")
    assert [c.artist_key for c in r.candidates] == ["zhao-lei"]


def test_a_generic_part_of_a_title_matches_nothing_on_its_own(conn):
    index(conn, (1, "song-dongye", "remix", "chords"), (2, "other", "remix", "chords"))
    r = match(conn, "Song Dongye (宋冬野)", "斑马斑马 Remix")
    assert r.decision == "not_found" and all(c.score < POLICY.review for c in r.candidates)


def test_title_without_a_key_is_not_found(conn):
    index(conn, (1, "oasis", "wonderwall", "chords"))
    assert match(conn, "Oasis", "!!!").decision == "not_found"


# --- names that aren't quite UG's ------------------------------------------------------------

# The real index: UG files EPIC: The Musical under its catch-all artist misc-musicals, the show's
# name inside each title, and the nearest titles across every artist are other songs.
EPIC = (4742072, "misc-musicals", "epic-the-musical-not-sorry-for-loving-you", "chords")
NEAR_EPIC = [(1, "bill-fox", "im-not-over-loving-you", "chords"),
             (2, "last-river-bottomed-fig-plucker", "no-reason-for-loving-you", "chords"),
             (3, "misc-musicals", "epic-the-musical-monster", "chords"),
             (4, "misc-musicals", "epic-the-musical-get-in-the-water", "tabs"),
             (5, "misc-musicals", "hamilton-my-shot", "chords"),
             (6, "epica", "unleashed", "chords"),
             (7, "epics", "fireworks", "chords")]


def test_the_epic_example_leads_its_review_from_a_catch_all_artist(conn):
    index(conn, EPIC, *NEAR_EPIC)
    r = match(conn, "epic", "I'm not sorry for loving you")
    assert summary(r)[:2] == ("review", "catch_all")
    assert r.candidates[0] == MatchCandidate("misc-musicals", "epic-the-musical-not-sorry-for-loving-you", 94.1,
                                             "catch_all")
    # The title-only cover it used to trail, at 81.6, is still offered, behind it.
    assert ("bill-fox", "im-not-over-loving-you") in [(c.artist_key, c.song_key) for c in r.candidates[1:]]


def test_a_catch_all_match_is_a_review_even_when_the_rest_of_the_title_is_yours_exactly(conn):
    index(conn, EPIC, *NEAR_EPIC)
    for artist in ("Epic", "EPIC: The Musical"):
        r = match(conn, artist, "Get in the Water")
        assert summary(r) == ("review", "catch_all", 100.0, "misc-musicals", "epic-the-musical-get-in-the-water")


def test_a_catch_all_title_must_hold_the_artists_name(conn):
    index(conn, EPIC, *NEAR_EPIC)
    r = match(conn, "Lin-Manuel Miranda", "Monster")
    assert ("misc-musicals", "epic-the-musical-monster") not in [(c.artist_key, c.song_key) for c in r.candidates]
    r = match(conn, "Hamilton", "My Shot")
    assert summary(r) == ("review", "catch_all", 100.0, "misc-musicals", "hamilton-my-shot")


def test_a_show_song_under_its_composers_name_is_found_at_the_end_of_a_catch_all_title(conn):
    # Streaming services credit EPIC's songs to Jorge Rivera-Herrans, whose name UG's title doesn't hold.
    index(conn, EPIC, *NEAR_EPIC)
    r = match(conn, "Jorge Rivera-Herrans", "Not Sorry for Loving You")
    assert summary(r) == ("review", "catch_all", 90.0, "misc-musicals", "epic-the-musical-not-sorry-for-loving-you")
    # It leads near titles across every artist: no-reason-for-loving-you scores 83.3 on its title alone.
    assert r.candidates[1] == MatchCandidate("last-river-bottomed-fig-plucker", "no-reason-for-loving-you", 83.3,
                                             "title_only")
    # A one-word title is too common for that: "Monster" ends many a catch-all title.
    r = match(conn, "Jorge Rivera-Herrans", "Monster")
    assert r.decision == "not_found"


def candidate_keys(r: MatchResult):
    return [(c.artist_key, c.song_key) for c in r.candidates]


def test_a_show_song_credited_to_its_singer_keeps_its_catch_all_tab_among_the_covers(conn):
    # The real index: Frozen's song is misc-cartoons/frozen-let-it-go (38 tabs), and its title alone is
    # other artists' covers, each scoring 100 to the catch-all title's 90.
    covers = ["james-bay", "def-leppard", "demi-lovato", "blue-october", "sungha-jung", "zac-brown-band"]
    index(conn, *((10 + i, a, "let-it-go", "chords") for i, a in enumerate(covers)),
          *((100 + i, "misc-cartoons", "frozen-let-it-go", "chords") for i in range(38)),
          (200, "idina-menzel", "defying-gravity", "chords"))
    r = match(conn, "Idina Menzel", "Let It Go")
    assert r.decision == "review" and len(r.candidates) == 5
    assert ("misc-cartoons", "frozen-let-it-go") in candidate_keys(r)
    assert r.candidates[0].step == "title_only"  # the covers keep their order, ahead of it


def test_epic_credited_to_its_composer_keeps_its_catch_all_tab_among_the_covers(conn):
    covers = ["journey", "bonnie-raitt", "boyce-avenue", "celine-dion", "mariah-carey", "nsync"]
    index(conn, *((10 + i, a, "open-arms", "chords") for i, a in enumerate(covers)),
          *((100 + i, "journey", "open-arms", "tabs") for i in range(20)),
          *((200 + i, "misc-musicals", "epic-the-musical-open-arms", "chords") for i in range(5)),
          (300, "misc-musicals", "hamilton-open-arms-reprise", "chords"))
    r = match(conn, "Jorge Rivera-Herrans", "Open Arms")
    assert r.decision == "review" and len(r.candidates) == 5
    assert ("misc-musicals", "epic-the-musical-open-arms") in candidate_keys(r)


def test_a_misspelt_artists_song_is_kept_among_the_candidates_too(conn):
    # UG has five covers titled as misspelt as yours, and the misspelt artist's own song scores less.
    covers = ["a-band", "b-band", "c-band", "d-band", "e-band", "f-band"]
    index(conn, *((10 + i, a, "yelow", "chords") for i, a in enumerate(covers)), (1, "coldplay", "yellow", "chords"))
    r = match(conn, "Coldplya", "Yelow")
    assert r.decision == "review" and len(r.candidates) == 5
    assert ("coldplay", "yellow") in candidate_keys(r)


def test_only_artists_named_misc_are_catch_alls(conn):
    index(conn, (1, "misc-soundtrack", "frozen-let-it-go", "chords"),
          (2, "misc-cartoons", "steven-universe-here-comes-a-thought", "chords"),
          (3, "frozen-pop-band", "frozen-let-it-go", "chords"))
    assert summary(match(conn, "Frozen", "Let It Go")) == (
        "review", "catch_all", 100.0, "misc-soundtrack", "frozen-let-it-go")
    r = match(conn, "Steven Universe", "Here Comes a Thought")
    assert summary(r) == ("review", "catch_all", 100.0, "misc-cartoons", "steven-universe-here-comes-a-thought")
    assert [c.artist_key for c in match(conn, "Frozen", "Let It Go").candidates] == ["misc-soundtrack"]


def test_performers_catch_alls_hold_the_performers_name_at_the_start_of_the_title(conn):
    # misc-originals and misc-unsigned-bands file "performer-title": a name elsewhere in the title is
    # a word of the song's, and leaves a word such as "you" to score 80 and more against yours.
    index(conn, (1, "kiss", "i-was-made-for-lovin-you", "chords"),
          (2, "misc-originals", "robert-muecke-kiss-you", "chords"),
          (3, "misc-unsigned-bands", "suzie-clark-aint-gonna-kiss-you", "chords"),
          (4, "misc-originals", "ray-porter-red-sarah", "chords"))
    r = match(conn, "Kiss", "I Was Made For Loving You Baby")
    assert r.decision == "review"
    assert [k for k in candidate_keys(r) if k[0].startswith("misc-")] == []
    r = match(conn, "Ray Porter", "Red Sarah")
    assert summary(r) == ("review", "catch_all", 100.0, "misc-originals", "ray-porter-red-sarah")
    # Nor does a performer's title end in a show's song: no ending rule there.
    assert match(conn, "Jorge Rivera-Herrans", "Red Sarah").decision == "not_found"


def test_the_catch_all_titles_holding_a_name_or_an_ending_come_in_their_order(conn):
    index(conn, (1, "misc-musicals", "hamilton-my-shot", "chords"), (2, "misc-musicals", "hamilton-my-shot", "tabs"),
          (3, "misc-originals", "my-shot-at-love", "chords"), (4, "misc-cartoons", "frozen-let-it-go", "chords"),
          (5, "misc-cartoons", "my-shot", "chords"), (6, "misc-soundtrack", "shot-in-the-dark", "chords"),
          (7, "misc-praise-songs", "my-shot", "chords"))
    view = IndexView(conn)
    assert view.catch_all_holding(["-my-shot-\n", "-frozen-"]) == [
        ("misc-cartoons", "frozen-let-it-go", 1), ("misc-cartoons", "my-shot", 1),
        ("misc-musicals", "hamilton-my-shot", 2)]
    assert view.catch_all_holding(["-shot-"]) == [
        ("misc-cartoons", "my-shot", 1), ("misc-musicals", "hamilton-my-shot", 2),
        ("misc-originals", "my-shot-at-love", 1), ("misc-soundtrack", "shot-in-the-dark", 1)]
    assert view.catch_all_holding(["-sho-"]) == view.catch_all_holding([]) == []


def test_a_performers_title_that_holds_the_name_past_its_start_is_no_match_where_a_shows_is(conn):
    index(conn, (1, "misc-originals", "robert-muecke-kiss-you", "chords"),
          (2, "misc-musicals", "robert-muecke-kiss-you", "chords"))
    r = match(conn, "Kiss", "You")
    assert r.candidates == (MatchCandidate("misc-musicals", "robert-muecke-kiss-you", 100.0, "catch_all"),)


def test_a_shows_title_that_is_your_title_alone_does_not_end_in_it(conn):
    # What comes before the ending is the show's name: a title with nothing before it is no show's song.
    index(conn, (1, "misc-musicals", "not-sorry-for-loving-you", "chords"), EPIC,
          (2, "jorge-rivera-herrans", "not-sorry-for-loving-me", "chords"))
    r = match(conn, "Jorge Rivera-Herrans", "Not Sorry for Loving You")
    assert [(c.song_key, c.step) for c in r.candidates] == [
        ("epic-the-musical-not-sorry-for-loving-you", "catch_all"), ("not-sorry-for-loving-me", "fuzzy_title")]


def test_catch_alls_that_file_the_bare_title_are_left_to_the_title_alone(conn):
    # misc-praise-songs, misc-traditional, misc-christmas and misc-children hold no one's name.
    index(conn, (1, "misc-praise-songs", "how-great-is-our-god", "chords"),
          (2, "misc-christmas", "silent-night", "chords"))
    r = match(conn, "Chris Tomlin", "Great Is Our God")
    assert summary(r)[:2] == ("review", "title_only")
    assert summary(match(conn, "Traditional", "Silent Night"))[:2] == ("review", "title_only")


def test_mashups_are_no_catch_all_two_songs_in_one_are_neither(conn):
    index(conn, (1, "misc-mashups", "radiohead-creep-mitski-my-love-mine-all-mine", "chords"),
          (2, "misc-mashups", "taylor-swift-love-story-mitski-my-love-mine-all-mine", "chords"))
    assert match(conn, "Mitski", "My Love Mine All Mine").decision == "not_found"
    assert match(conn, "Someone", "My Love Mine All Mine").decision == "not_found"


def test_an_artist_ug_does_not_know_matches_a_name_a_letter_off_as_a_review(conn):
    index(conn, (1, "coldplay", "yellow", "chords"), (2, "coldplay", "fix-you", "chords"),
          (3, "oasis", "wonderwall", "chords"), (4, "metallica", "one", "tabs"))
    r = match(conn, "Coldplya", "Yellow")  # two letters swapped: one edit
    assert summary(r)[:2] == ("review", "typo_artist")
    assert (r.artist_key, r.song_key, r.score) == ("coldplay", "yellow", 100.0)
    assert summary(match(conn, "Oaiss", "Wonderwall")) == ("review", "typo_artist", 100.0, "oasis", "wonderwall")
    assert summary(match(conn, "Metalicca", "One"))[:2] == ("review", "typo_artist")  # two edits, 8+ letters


def test_a_misspelt_artist_is_found_past_its_alphabetically_earlier_neighbours(conn):
    # The real index: "Tolo" is an edit from colo, lolo, molo, polo and solo, and from tool, which has
    # the most tabs by far. One of them has a "Schism" of its own.
    index(conn, *((10 + i, a, "song", "chords") for i, a in enumerate(("lolo", "molo", "polo", "solo"))),
          (20, "colo", "schism", "chords"),
          *((100 + i, "tool", "schism", "tabs") for i in range(30)), (200, "tool", "lateralus", "tabs"))
    r = match(conn, "Tolo", "Schism")
    assert summary(r) == ("review", "typo_artist", 100.0, "tool", "schism")
    assert candidate_keys(r)[:2] == [("tool", "schism"), ("colo", "schism")]


def test_no_typo_route_for_an_artist_ug_knows_or_a_name_too_short(conn):
    index(conn, (1, "muse", "uprising", "chords"), (2, "fuse", "hysteria", "chords"),
          (3, "u2", "one", "chords"))
    for artist, title in (("Muse", "Hysteria"), ("U3", "One")):  # each found on its title alone
        r = match(conn, artist, title)
        assert [c.step for c in r.candidates] == ["title_only"], (artist, r.candidates)


def test_a_title_that_holds_yours_word_for_word_is_a_review(conn):
    index(conn, (1, "los-lobos", "cancion-del-mariachi-morena-de-mi-corazon", "chords"),
          (2, "los-lobos", "la-bamba", "chords"))
    r = match(conn, "Los Lobos", "Canción del Mariachi")
    assert summary(r)[:5] == ("review", "word_title", r.score, "los-lobos",
                              "cancion-del-mariachi-morena-de-mi-corazon")
    assert POLICY.review <= r.score < POLICY.accept
    # Yours may hold UG's too, when you wrote more than UG did.
    index(conn, (3, "los-lobos", "will-the-wolf-survive", "chords"))
    r = match(conn, "Los Lobos", "Will the Wolf Survive (from the film La Bamba)")
    assert summary(r)[:2] == ("review", "word_title") and r.song_key == "will-the-wolf-survive"


def test_words_count_whole_and_never_a_word_that_names_nothing(conn):
    index(conn, (1, "metallica", "creeping-death", "chords"), (2, "metallica", "live", "chords"))
    assert match(conn, "Metallica", "Creep").decision == "not_found"
    assert match(conn, "Metallica", "Live Forever").decision == "not_found"


def test_names_that_are_not_quite_ugs_never_turn_an_accept_into_a_review(conn):
    index(conn, (1, "radiohead", "creep", "chords"), (2, "misc-mashups", "radiohead-creep", "chords"),
          (3, "misc-mashups", "radiohead-creep-mitski-my-love-mine-all-mine", "chords"))
    r = match(conn, "Radiohead", "Creep")
    assert summary(r) == ("accept", "exact", 100.0, "radiohead", "creep")


def test_a_review_also_offers_the_near_names(conn):
    index(conn, (1, "oasis", "wonderwall", "chords"), (2, "oasis", "wonderwalls", "chords"),
          (3, "misc-television", "oasis-wonderwal", "chords"))
    r = match(conn, "Oasis", "Wonderwal")
    assert r.decision == "review" and r.candidates[0].song_key == "oasis-wonderwal"
    assert [c.step for c in r.candidates] == ["catch_all", "fuzzy_title", "fuzzy_title"]


def test_rejected_near_names_never_come_back(conn):
    index(conn, EPIC, *NEAR_EPIC)
    song = add_song(conn, "epic", "I'm not sorry for loving you")
    rejected = Overrides(reject={song.key: frozenset({("misc-musicals", "epic-the-musical-not-sorry-for-loving-you")})})
    r = match_song(song, IndexView(conn), rejected, POLICY)
    assert "epic-the-musical-not-sorry-for-loving-you" not in [c.song_key for c in r.candidates]


# --- match_all ------------------------------------------------------------------------------


def columns(conn, song_id):
    s = get_song(conn, song_id)
    return (s.match_decision, s.match_step, s.match_score, s.match_artist_key, s.match_song_key,
            s.match_candidates, s.review)


def test_match_all_writes_decisions_candidates_and_the_review_flag(conn):
    index(conn, (1, "oasis", "wonderwall", "chords"), (2, "oasis", "wonderwalls", "chords"),
          (3, "radiohead", "creep", "chords"))
    creep = add_song(conn, "Radiohead", "Creep", added_at="2026-10-02T00:00:00Z")
    typo = add_song(conn, "Oasis", "Wonderwal")
    changes = match_all(conn, Overrides(), POLICY)
    assert [(c.song.id, c.old, c.new.decision) for c in changes] == [(creep.id, None, "accept"),
                                                                     (typo.id, None, "review")]
    assert columns(conn, creep.id) == ("accept", "exact", 100.0, "radiohead", "creep",
                                       [{"artist_key": "radiohead", "song_key": "creep", "score": 100.0,
                                         "step": "exact"}], False)
    assert columns(conn, typo.id) == ("review", "fuzzy_title", 94.7, "oasis", "wonderwall", [
        {"artist_key": "oasis", "song_key": "wonderwall", "score": 94.7, "step": "fuzzy_title"},
        {"artist_key": "oasis", "song_key": "wonderwalls", "score": 90.0, "step": "fuzzy_title"},
    ], True)
    assert get_song(conn, creep.id).matched_at is not None


def test_match_all_can_match_one_song_alone(conn):
    # `caracole get`: the song asked for now; the others keep what they had.
    index(conn, (1, "oasis", "wonderwall", "chords"), (3, "radiohead", "creep", "chords"))
    creep = add_song(conn, "Radiohead", "Creep")
    wall = add_song(conn, "Oasis", "Wonderwall")
    changes = match_all(conn, Overrides(), POLICY, songs=[wall])
    assert [(c.song.id, c.new.decision) for c in changes] == [(wall.id, "accept")]
    assert get_song(conn, creep.id).match_decision is None


def test_match_all_keeps_at_most_five_candidates(conn):
    index(conn, *[(i, "oasis", f"song-{i}", "chords") for i in range(1, 10)])
    s = add_song(conn, "Oasis", "Song")
    match_all(conn, Overrides(), POLICY)
    assert len(get_song(conn, s.id).match_candidates) == 5


def test_match_all_can_match_only_the_songs_it_is_given(conn):
    # `caracole add` matches the one song it adds, as the nightly match step would.
    index(conn, (1, "radiohead", "creep", "chords"), (2, "oasis", "wonderwall", "chords"))
    creep = add_song(conn, "Radiohead", "Creep")
    wall = add_song(conn, "Oasis", "Wonderwall", added_at="2026-10-02T00:00:00Z")
    changes = match_all(conn, Overrides(), POLICY, song_ids={wall.id})
    assert [(c.song.id, c.new.decision) for c in changes] == [(wall.id, "accept")]
    assert get_song(conn, wall.id).match_decision == "accept"
    assert get_song(conn, creep.id).match_decision is None


def test_match_all_dry_run_writes_nothing(conn):
    index(conn, (1, "radiohead", "creep", "chords"))
    s = add_song(conn, "Radiohead", "Creep")
    before = conn.execute("SELECT * FROM songs").fetchall()
    changes = match_all(conn, Overrides(ignore=frozenset({"radiohead/creep"})), POLICY, dry_run=True)
    assert [tuple(r) for r in conn.execute("SELECT * FROM songs")] == [tuple(r) for r in before]
    assert [(c.song.id, c.old, c.new.decision) for c in changes] == [(s.id, None, "ignored")]


def test_match_all_marks_dirty_on_new_accept(conn):
    index(conn, (1, "radiohead", "creep", "chords"))
    creep = add_song(conn, "Radiohead", "Creep")
    match_all(conn, Overrides(), POLICY)
    update_song(conn, creep.id, ug_dirty=False)  # the fetch step finished it
    late = add_song(conn, "Oasis", "Wonderwall")
    match_all(conn, Overrides(), POLICY)
    update_song(conn, late.id, ug_dirty=False)
    assert get_song(conn, late.id).match_decision == "not_found"
    index(conn, (2, "oasis", "wonderwall", "chords"))  # the nightly refresh found it
    changes = match_all(conn, Overrides(), POLICY)
    assert {c.song.id: (c.old, c.new.decision) for c in changes} == {
        creep.id: ("accept", "accept"), late.id: ("not_found", "accept")}
    assert get_song(conn, late.id).ug_dirty is True
    assert get_song(conn, creep.id).ug_dirty is False  # unchanged match: nothing to refetch


def test_match_all_marks_dirty_when_a_review_becomes_an_accept_on_the_same_keys(conn):
    index(conn, (1, "oasis", "wonderwall", "chords"), (2, "oasis", "wonderwalls", "chords"))
    s = add_song(conn, "Oasis", "Wonderwal")
    match_all(conn, Overrides(), POLICY)
    update_song(conn, s.id, ug_dirty=False)
    assert get_song(conn, s.id).match_decision == "review"
    match_all(conn, Overrides(), MatchPolicy(margin=4))  # you loosened the margin in caracole.toml
    assert (get_song(conn, s.id).match_decision, get_song(conn, s.id).ug_dirty) == ("accept", True)


def test_match_all_new_candidates_alone_need_no_refetch(conn):
    index(conn, (1, "radiohead", "creep", "chords"))
    s = add_song(conn, "Radiohead", "Creep")
    match_all(conn, Overrides(), POLICY)
    update_song(conn, s.id, ug_dirty=False)
    index(conn, (2, "radiohead", "creepy-crawl", "chords"))
    match_all(conn, Overrides(), POLICY)
    assert len(get_song(conn, s.id).match_candidates) == 2
    assert get_song(conn, s.id).ug_dirty is False


def test_match_all_marks_dirty_when_the_keys_or_pins_change(conn):
    index(conn, (1, "oasis", "wonderwall", "chords"), (2, "oasis", "wonderwall-ii", "chords"))
    s = add_song(conn, "Oasis", "Wonderwall")
    match_all(conn, Overrides(), POLICY)
    update_song(conn, s.id, ug_dirty=False)
    match_all(conn, Overrides(match={"oasis/wonderwall": ("oasis", "wonderwall-ii")}), POLICY)
    assert get_song(conn, s.id).ug_dirty is True and get_song(conn, s.id).match_song_key == "wonderwall-ii"

    match_all(conn, Overrides(pin={"oasis/wonderwall": (1,)}), POLICY)
    update_song(conn, s.id, ug_dirty=False)
    match_all(conn, Overrides(pin={"oasis/wonderwall": (1,)}), POLICY)
    assert get_song(conn, s.id).ug_dirty is False
    match_all(conn, Overrides(pin={"oasis/wonderwall": (1, 7)}), POLICY)  # same song, another pinned page
    assert get_song(conn, s.id).ug_dirty is True


def version(conn, song, tab_id, kind="chords", provider="ug"):
    return upsert_version(conn, provider=provider, tab_id=str(tab_id), song_id=song.id,
                          slot="sheet" if kind in ("chords", "acordes") else "guitar", kind=kind, rating=4.5,
                          votes=10, version=1, label=None, url=f"https://tabs.ultimate-guitar.com/tab/{tab_id}",
                          raw={}, now="2026-10-18T03:30:00Z")


def test_a_corrected_match_takes_the_old_matchs_ug_versions_out_of_the_running(conn):
    index(conn, (1, "oasis", "wonderwall", "chords"), (2, "oasis", "wonderwall-ii", "chords"))
    s = add_song(conn, "Oasis", "Wonderwall")
    match_all(conn, Overrides(), POLICY)
    sheet, tab = version(conn, s, 1), version(conn, s, 3, "tabs")
    lacuerda = version(conn, s, "oasis/wonderwall-1", "acordes", provider="lacuerda")
    set_picks(conn, s.id, ("chords",), [sheet])
    set_picks(conn, s.id, ("tabs",), [tab])
    set_picks(conn, s.id, ("acordes",), [lacuerda])
    match_all(conn, Overrides(), POLICY)  # the same match: nothing changes
    assert len(song_versions(conn, s.id)) == 3

    match_all(conn, Overrides(match={s.key: ("oasis", "wonderwall-ii")}), POLICY)

    # UG's versions were the old match's; LaCuerda's are the song's whatever UG's index says.
    assert [v.tab_id for v in song_versions(conn, s.id)] == ["oasis/wonderwall-1"]
    assert [v.tab_id for v in song_versions(conn, s.id, include_gone=True) if v.stale] == ["1", "3"]
    assert [v.kind for v in picks(conn, s.id, ("chords", "acordes", "tabs"))] == ["acordes"]
    assert get_song(conn, s.id).ug_dirty is True


def test_a_pin_is_stored_as_one_candidate_listing_its_tabs(conn):
    index(conn, (1, "oasis", "wonderwall", "chords"))
    s = add_song(conn, "Oasis", "Wonderwall")
    pins = (1, 11, 12, 13, 14, 15, 16)
    match_all(conn, Overrides(pin={s.key: pins}), POLICY)
    assert get_song(conn, s.id).match_candidates == [
        {"artist_key": "oasis", "song_key": "wonderwall", "score": None, "step": "pin", "tab_ids": list(pins)}]


def test_an_empty_index_keeps_what_the_ladder_found(conn):
    # An index never built, or emptied, can't tell a miss: earlier ladder results stay, overrides still apply.
    index(conn, (1, "radiohead", "creep", "chords"), (2, "oasis", "wonderwall", "chords"))
    creep = add_song(conn, "Radiohead", "Creep")
    wonderwall = add_song(conn, "Oasis", "Wonderwall")
    match_all(conn, Overrides(ignore=frozenset({wonderwall.key})), POLICY)
    update_song(conn, creep.id, ug_dirty=False)
    before = columns(conn, creep.id)
    conn.execute("DELETE FROM ug_index")
    hotel = add_song(conn, "Eagles", "Hotel California")
    newcomer = add_song(conn, "Soda Stereo", "Signos")
    changes = match_all(conn, Overrides(match={hotel.key: ("eagles", "hotel-california")}), POLICY)
    assert columns(conn, creep.id) == before and get_song(conn, creep.id).ug_dirty is False
    # The ignore you took out comes off; a song matched never isn't saved as a miss, and shows as one.
    assert {c.song.id: (c.old, c.new.decision) for c in changes} == {
        creep.id: ("accept", "accept"), wonderwall.id: ("ignored", "not_found"), hotel.id: (None, "accept"),
        newcomer.id: (None, "not_found")}
    assert get_song(conn, wonderwall.id).status == "wanted"
    assert get_song(conn, hotel.id).match_step == "override"
    assert get_song(conn, newcomer.id).match_decision is None


def test_a_partial_index_keeps_what_the_ladder_found_and_saves_no_new_miss(conn):
    # A build stopped part-way: a song whose tabs are in the sitemaps it didn't read isn't missing from
    # UG. match_all holds this for every caller, `caracole review`'s rematch among them.
    index(conn, (1, "radiohead", "creep", "chords"), (2, "oasis", "wonderwall", "chords"), built=False)
    earlier = add_song(conn, "Eagles", "Hotel California")  # matched before, in a sitemap not read yet
    update_song(conn, earlier.id, match_decision="accept", match_step="exact", match_score=100.0,
                match_artist_key="eagles", match_song_key="hotel-california", ug_dirty=False,
                match_candidates=[{"artist_key": "eagles", "song_key": "hotel-california", "score": 100.0,
                                   "step": "exact"}])
    before = columns(conn, earlier.id)
    creep = add_song(conn, "Radiohead", "Creep")
    missing = add_song(conn, "Soda Stereo", "Signos")
    pinned = add_song(conn, "Joaquín Sabina", "Contigo")
    changes = match_all(conn, Overrides(pin={pinned.key: (85053,)}), POLICY)
    assert columns(conn, earlier.id) == before and get_song(conn, earlier.id).ug_dirty is False
    assert get_song(conn, creep.id).match_decision == "accept"  # what the index has is still found
    assert get_song(conn, missing.id).match_decision is None  # not looked up yet, rather than a miss
    assert get_song(conn, pinned.id).match_decision == "pinned"  # and your overrides apply
    assert {c.song.id: c.new.decision for c in changes}[missing.id] == "not_found"  # as `match --dry-run` shows


def test_a_dropped_review_is_not_found_with_no_candidates_and_never_in_review(conn):
    from caracole.ug.fetch import needs_artist_page

    index(conn, (1, "ana-gabriel", "rayando-el-sol", "chords"), (2, "pablo-alboran", "rayando-el-sol", "chords"))
    s = add_song(conn, "Maná", "Rayando el Sol")
    match_all(conn, Overrides(), POLICY)
    assert get_song(conn, s.id).review is True
    [change] = match_all(conn, Overrides(no_review=frozenset({s.key})), POLICY)
    song = get_song(conn, s.id)
    assert (song.match_decision, song.review, song.status, song.match_candidates) == ("not_found", False, "wanted", [])
    assert change.new.decision == "not_found" and needs_artist_page(song)
    index(conn, (3, "jesse-joy", "rayando-el-sol", "chords"))  # a new cover later: still no review
    match_all(conn, Overrides(no_review=frozenset({s.key})), POLICY)
    assert get_song(conn, s.id).review is False


def test_a_dropped_review_still_takes_an_exact_match_a_match_a_pin_and_yields_to_ignore(conn):
    index(conn, (1, "radiohead", "creep", "chords"))
    s = add_song(conn, "Radiohead", "Creep")
    drop = frozenset({s.key})
    match_all(conn, Overrides(no_review=drop), POLICY)
    assert get_song(conn, s.id).match_decision == "accept"           # call 1
    match_all(conn, Overrides(no_review=drop, match={s.key: ("radiohead", "creep")}), POLICY)
    assert get_song(conn, s.id).match_step == "override"              # call 2
    match_all(conn, Overrides(no_review=drop, pin={s.key: (1,)}), POLICY)
    assert get_song(conn, s.id).match_decision == "pinned"
    match_all(conn, Overrides(no_review=drop, ignore=drop), POLICY)
    assert get_song(conn, s.id).status == "ignored"


def test_a_stored_review_a_partial_index_keeps_is_dropped_and_the_line_taken_out_reviews_it_again(conn):
    from caracole.db import kv_delete
    from caracole.ug.index import BUILT_KEY

    index(conn, (1, "ana-gabriel", "rayando-el-sol", "chords"), (2, "pablo-alboran", "rayando-el-sol", "chords"))
    s = add_song(conn, "Maná", "Rayando el Sol")
    match_all(conn, Overrides(), POLICY)
    assert get_song(conn, s.id).review is True
    kv_delete(conn, BUILT_KEY)  # a build stopped part-way: the index is partial, and keeps the stored review
    match_all(conn, Overrides(), POLICY)
    assert get_song(conn, s.id).review is True
    match_all(conn, Overrides(no_review=frozenset({s.key})), POLICY)
    assert (get_song(conn, s.id).match_decision, get_song(conn, s.id).review) == ("not_found", False)
    assert get_song(conn, s.id).match_candidates == []
    # complete again, the line deleted: reviewed again
    mark_built(conn, datetime(2026, 10, 19, 3, 30, tzinfo=UTC))
    match_all(conn, Overrides(), POLICY)
    assert get_song(conn, s.id).review is True


def test_ignored_songs_get_status_ignored_and_come_back(conn):
    index(conn, (1, "radiohead", "creep", "chords"))
    s = add_song(conn, "Radiohead", "Creep")
    match_all(conn, Overrides(ignore=frozenset({"radiohead/creep"})), POLICY)
    assert get_song(conn, s.id).status == "ignored"
    match_all(conn, Overrides(), POLICY)
    assert (get_song(conn, s.id).status, get_song(conn, s.id).match_decision) == ("wanted", "accept")


def test_an_artist_page_match_is_not_undone_by_the_ladder(conn):
    # A6: the fetch step matched a bare-id song on its UG artist page; the local index can't see it.
    s = add_song(conn, "Joaquín Sabina", "19 Días y 500 Noches")
    update_song(conn, s.id, match_decision="accept", match_step="artist_page", match_score=100.0,
                match_artist_key="joaquin-sabina", match_song_key="19-dias-y-500-noches", ug_dirty=False)
    index(conn, (1, "sabina-ddumba", "19-dias-y-500-noches", "chords"))  # a title-only lookalike
    before = columns(conn, s.id)
    changes = match_all(conn, Overrides(), POLICY)
    assert columns(conn, s.id) == before
    assert (changes[0].old, changes[0].new.decision, changes[0].new.step) == ("accept", "accept", "artist_page")
    match_all(conn, Overrides(match={"joaquin-sabina/19-dias-y-500-noches": ("sabina-ddumba",
                                                                            "19-dias-y-500-noches")}), POLICY)
    assert get_song(conn, s.id).match_step == "override"


def test_none_of_these_leaves_the_song_not_found_for_the_fetch_to_look_further(conn):
    from caracole.ug.fetch import needs_artist_page

    index(conn, (1, "ana-gabriel", "rayando-el-sol", "chords"), (2, "pablo-alboran", "rayando-el-sol", "chords"))
    s = add_song(conn, "Maná", "Rayando el Sol")
    match_all(conn, Overrides(), POLICY)
    assert get_song(conn, s.id).review is True
    shown = frozenset((c["artist_key"], c["song_key"]) for c in get_song(conn, s.id).match_candidates)
    match_all(conn, Overrides(reject={s.key: shown}), POLICY)
    song = get_song(conn, s.id)
    assert (song.match_decision, song.review, song.status) == ("not_found", False, "wanted")
    assert needs_artist_page(song)  # its artist's UG page is read for it, as for any song not found


def test_an_artist_page_match_you_rejected_is_undone(conn):
    s = add_song(conn, "Joaquín Sabina", "19 Días y 500 Noches")
    update_song(conn, s.id, match_decision="accept", match_step="artist_page", match_score=100.0,
                match_artist_key="joaquin-sabina", match_song_key="19-dias-y-500-noches")
    index(conn, (1, "oasis", "wonderwall", "chords"))
    other = Overrides(reject={s.key: frozenset({("joaquin-sabina", "19-y-500")})})
    match_all(conn, other, POLICY)
    assert get_song(conn, s.id).match_step == "artist_page"  # another UG song's rejection: kept (A6)
    match_all(conn, Overrides(reject={s.key: frozenset({("joaquin-sabina", "19-dias-y-500-noches")})}), POLICY)
    assert (get_song(conn, s.id).match_decision, get_song(conn, s.id).match_step) == ("not_found", None)


def test_an_artist_page_match_yields_to_ignore(conn):
    s = add_song(conn, "Joaquín Sabina", "Pongamos Que Hablo de Madrid")
    update_song(conn, s.id, match_decision="accept", match_step="artist_page")
    match_all(conn, Overrides(ignore=frozenset({s.key})), POLICY)
    assert (get_song(conn, s.id).match_decision, get_song(conn, s.id).status) == ("ignored", "ignored")


def test_leading_spanish_article_on_either_side(conn):
    # UG files Enanitos Verdes as los-enanitos-verdes (262 rows, none under enanitos-verdes).
    index(conn, (1, "los-enanitos-verdes", "lamento-boliviano", "chords"), (2, "prisioneros", "tren-al-sur", "chords"))
    assert summary(match(conn, "Enanitos Verdes", "Lamento Boliviano"))[:2] == ("accept", "exact")
    assert match(conn, "Enanitos Verdes", "Lamento Boliviano").artist_key == "los-enanitos-verdes"
    assert summary(match(conn, "Los Prisioneros", "Tren al Sur"))[:2] == ("accept", "exact")
