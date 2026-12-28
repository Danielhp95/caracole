"""A sheet's page keeps an empty place for its song's recording, which caracole serve fills as it sends the page
(web/recording.py, tests/test_web_recording.py), and may load sound from the server that sent it: the one thing a
viewer page may load, and the sheets' alone."""

from __future__ import annotations

import json
import re

from caracole.viewer import build_viewer, page, viewer_csp
from caracole.viewer.book import BookSong, build_songbook
from caracole.viewer.harptab_page import build_harmonica_viewer

CHO = "{title: Synthetic}\n{artist: Nobody}\n{comment: Verse}\n[G]Paper boats are [D]drifting\n"


def policy(html: str) -> dict[str, list[str]]:
    """The directives of a page's own policy, as its header says them too."""
    header = viewer_csp(html.encode("utf-8"))
    return {name: values for name, *values in (part.split() for part in header.split(";") if part.strip())}


def test_a_sheets_page_has_one_empty_place_for_its_recording():
    html = build_viewer(CHO)
    assert html.count(page.RECORDING_PLACE) == 1
    found = re.findall(r'<script type="application/json" id="recording">(.*?)</script>', html, re.S)
    assert [json.loads(block) for block in found] == [None]


def test_a_sheet_may_load_sound_from_its_own_server_and_nothing_else():
    allowed = policy(build_viewer(CHO))
    assert allowed["media-src"] == ["'self'"]
    assert allowed["default-src"] == ["'none'"] and allowed["img-src"] == ["data:"]
    assert not {"connect-src", "font-src", "frame-src", "object-src"} & set(allowed)
    assert "allow-same-origin" not in allowed["sandbox"]


def test_a_songbook_and_a_harmonica_tabs_page_have_no_place_and_load_nothing():
    book = build_songbook("Campfire", [BookSong("Synthetic", "Nobody", cho=CHO, id="aaaa")])
    tab = build_harmonica_viewer("4 -4 5", title="Synthetic", tab_file="harmonica-1.txt")
    for html in (book, tab):
        assert 'id="recording"' not in html and "media-src" not in policy(html)
