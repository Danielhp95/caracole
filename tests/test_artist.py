from pathlib import Path

import pytest
from helpers.ug_pages import make_artist_page_html, store_page_html, version_dict

from caracole.ug.artist import artist_page_url, parse_artist_page
from caracole.ug.page import PageParseError

FIXTURES = Path(__file__).parent / "fixtures" / "ug"
SODA = "https://www.ultimate-guitar.com/artist/soda_stereo_2946"


def soda_page():
    return parse_artist_page((FIXTURES / "artist.html").read_text(encoding="utf-8"), url=SODA)


def test_artist_identity():
    page = soda_page()
    assert (page.artist_id, page.name) == (2946, "Soda Stereo")


def test_typed_tabs_in_order_and_pro_links_skipped():
    assert [t.tab_id for t in soda_page().tabs] == [
        2213253,
        1271959,
        3505940,
        4909726,
        824731,
        578349,
        311923,
        2528571,
        85042,
        85053,
        1601635,
        1601636,
        35952,
        210848,
        4905640,
        37649,
        420174,
        453174,
        527120,
        557599,
        615463,
        743772,
        1601637,
        1601638,
        1601640,
        2730615,
        555890,
    ]


def test_bare_id_tabs_are_listed_with_names_and_ratings():
    chords = [t for t in soda_page().tabs if t.kind == "chords"]
    assert [(t.tab_id, t.version, t.rating, t.votes) for t in chords] == [
        (85042, 1, 4.83354, 277),
        (85053, 2, 4.54038, 7),
        (1601635, 3, 4.85005, 81),
        (1601636, 4, 4.64041, 7),
    ]
    assert {t.song_name for t in chords} == {"De Música Ligera"}


def test_kinds_and_labels():
    tabs = {t.tab_id: t for t in soda_page().tabs}
    assert [tabs[i].kind for i in (2213253, 1271959, 3505940, 578349, 311923)] == [
        None,
        "ukulele",  # Ukulele Chords: the sheet of a song with no chords (ug/fetch.py)
        None,
        None,  # a Guitar Pro file: a type caracole doesn't use on Ultimate Guitar
        None,  # a Power Tab file: neither
    ]
    assert [tabs[i].label for i in (4909726, 824731, 555890, 85042)] == [
        "intro",
        "acoustic",
        "solo",
        None,
    ]


def test_pagination():
    page = soda_page()
    assert (page.page, page.pages) == (1, 6)


def test_filters_name_the_kinds_ug_offers_a_list_of():
    # The fixture's bar also offers Guitar Pro, Power Tab, official, bass, drums and video lists, none a kind
    # caracole reads; its ukulele chords list is read for a song whose listed tabs count those alone.
    assert soda_page().filters == {"chords", "tabs", "ukulele"}


def test_absolute_filter_links_name_kinds_as_relative_ones_do():
    types = [
        {"name": "Chords", "url": SODA + "?filter=chords"},
        {"name": "Tabs", "url": "/artist/soda_stereo_2946?filter=tabs&page=2"},
        {"name": "Bass", "url": SODA + "?filter=bass"},
        {"name": "All", "url": SODA},
    ]
    data = {"artist": {"id": 2946, "name": "Soda Stereo"}, "other_tabs": []}
    data["filters"] = {"types": types}
    assert parse_artist_page(store_page_html(data)).filters == {"chords", "tabs"}


def test_a_page_with_bare_number_links_and_no_stripped_name_still_parses():
    # 宋冬野's page, as read live on 2026-10-19: an empty name_stripped, and every link on it a
    # bare /artist/634073 one. The kinds its filter bar offers come from those links' queries.
    tabs = [version_dict(4180894, song="斑马 斑马 Banma Banma Zebra Zebra", artist="Song Dongye (宋冬野)")]
    html = make_artist_page_html(634073, "Song Dongye (宋冬野)", tabs, path="/artist/634073", stripped="")
    page = parse_artist_page(html, url="https://www.ultimate-guitar.com/artist/634073?filter=chords")
    assert (page.artist_id, page.name, page.pages) == (634073, "Song Dongye (宋冬野)", 1)
    assert page.filters == {"chords"}


def test_single_page_without_pagination():
    data = {"artist": {"id": 3, "name": "X", "name_stripped": "x"}, "other_tabs": [version_dict(1)]}
    page = parse_artist_page(store_page_html(data))
    assert (page.page, page.pages, [t.tab_id for t in page.tabs]) == (1, 1, [1])
    assert page.filters == frozenset()


def test_helper_artist_page_round_trip():
    tabs = [
        version_dict(1, song="斑马斑马", artist="宋冬野"),
        {"id": 9, "song_name": "斑马斑马", "marketing_type": "TabPro", "rating": 4.8, "votes": 21},
        version_dict(2, type="Pro", part="intro", song="安和桥", artist="宋冬野"),
    ]
    page = parse_artist_page(make_artist_page_html(5, "宋冬野", tabs, page=2, pages=3))
    assert (page.artist_id, page.name, page.page, page.pages) == (5, "宋冬野", 2, 3)
    assert [(t.tab_id, t.song_name, t.kind, t.label) for t in page.tabs] == [
        (1, "斑马斑马", "chords", None),
        (2, "安和桥", None, "intro"),  # a Guitar Pro file: no kind caracole uses
    ]
    assert page.filters == {"chords"}


def test_missing_store_is_parse_error():
    with pytest.raises(PageParseError) as info:
        parse_artist_page("<html><title>Oops! We couldn't find that page.</title></html>", url=SODA)
    assert (info.value.provider, info.value.url) == ("ug", SODA)


@pytest.mark.parametrize("artist", [None, {"name": "No id"}])
def test_missing_artist_is_parse_error(artist):
    data = {"other_tabs": []} if artist is None else {"artist": artist, "other_tabs": []}
    with pytest.raises(PageParseError):
        parse_artist_page(store_page_html(data))


def test_missing_other_tabs_is_parse_error():
    with pytest.raises(PageParseError):
        parse_artist_page(store_page_html({"artist": {"id": 3, "name": "X", "name_stripped": "x"}}))


@pytest.mark.parametrize(
    "kind,page,expected",
    [
        (None, 1, SODA),
        ("chords", 1, SODA + "?filter=chords"),
        ("chords", 2, SODA + "?filter=chords&page=2"),
        ("tabs", 1, SODA + "?filter=tabs"),
        (None, 4, SODA + "?page=4"),
    ],
)
def test_artist_page_url(kind, page, expected):
    assert artist_page_url(SODA, kind=kind, page=page) == expected


def test_artist_page_url_replaces_query_and_trailing_slash():
    assert artist_page_url(SODA + "/?filter=tabs&page=4", kind="chords") == SODA + "?filter=chords"


@pytest.mark.parametrize("kind,page", [("bass", 1), ("guitar-pro", 1), ("power", 1), ("chords", 0)])
def test_artist_page_url_rejects_unknown_kind_and_page(kind, page):
    with pytest.raises(ValueError):
        artist_page_url(SODA, kind=kind, page=page)
