"""How well textab.js reads a text tab's rhythm from its spacing, measured by helpers/textab_measure.py on the
made-up scores of tests/fixtures/textab (``measure-*.alphatex``), each written as ASCII tab in every spacing style
the tool has: a floor under each of its numbers, so that a change to the reading that loses ground fails here.

The floors sit a little under what the reading measured on 2026-12-10, once the measure counted each onset from its
bar's start and a bar right only with its first onset in place (so a rest a bar enters after, dropped, counts), with
measure-entries' riffs entering after rests: exact 100 % of notes and bars; Ultimate Guitar's padded and jittered
spacing 95 % and 94 %; compact, where the spacing says nothing, 41 % and 65 %; no inner bar lines 68 % and 65 %;
hand-typed padding at a bar's end (``padded``, its last note's length unwritten) 61 % and 88 %. The even reading of
padded bars as first written, which dropped such rests, measured 88 % and 88 % ug, 57 % padded: under these floors.
The base before it read padded bars at 42 %.
"""

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.textab import FIXTURES
from helpers.textab_measure import STYLES, measure, write_tab

pytestmark = CHROMIUM_MARKS

# style: (share of notes of the right length, share of bars of the right length, mean onset error in sixteenths)
FLOORS = {"exact": (0.95, 0.95, 0.1), "ug": (0.92, 0.92, 0.1), "compact": (0.35, 0.6, 1.7), "nobars": (0.6, 0.6, 1.5),
          "padded": (0.58, 0.85, 0.9)}


@pytest.fixture
def page(tmp_path):
    try:
        browser = Browser(tmp_path / "chrome")
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    yield browser
    browser.close()


def test_the_rhythm_read_from_spacing_keeps_its_floor(page):
    sources = sorted(FIXTURES.glob("measure-*.alphatex"))
    assert len(sources) == 5
    report = measure(page, sources)
    assert set(report["total"]) == set(STYLES) == set(FLOORS)
    for style, (notes, bars, onset) in FLOORS.items():
        total = report["total"][style]
        assert total["notes"] >= notes and total["bars_share"] >= bars and total["onset"] <= onset, (style, total)
    for source in report["sources"]:
        for track in source["tracks"]:
            for style, got in track["styles"].items():
                assert got["matched"] == got["onsets"], (source["source"], style, got)  # every note read


def test_the_tabs_it_writes_are_the_same_every_run():
    track = {"index": 0, "tuning": [64, 59, 55, 50, 45, 40], "bars": [
        {"num": 4, "den": 4, "length": 3840, "beats": [
            {"start": 0, "dur": 960, "notes": [[5, 3]]}, {"start": 960, "dur": 480, "notes": [[4, 12]]},
            {"start": 1440, "dur": 480, "notes": []}, {"start": 1920, "dur": 1920, "notes": [[0, 0], [1, None]]}]}]}
    assert write_tab(track, "exact") == "\n".join([
        "e|-----------------0---------------|", "B|-----------------x---------------|",
        "G|---------------------------------|", "D|---------------------------------|",
        "A|---------12----------------------|", "E|-3-------------------------------|"]) + "\n"
    for style in STYLES:
        assert write_tab(track, style) == write_tab(track, style)
