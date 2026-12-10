"""How well textab.js reads a text tab's rhythm from its spacing, measured by helpers/textab_measure.py on the
made-up scores of tests/fixtures/textab (``measure-*.alphatex``), each written as ASCII tab in every spacing style
the tool has: a floor under each of its numbers, so that a change to the reading that loses ground fails here.

The floors sit a little under what the reading measured on 2026-12-10 (exact 100 % of notes and bars; Ultimate
Guitar's padded and jittered spacing 96 % and 100 %; compact, where the spacing says nothing, 36 % and 73 %; no
inner bar lines 81 % and 85 %), well over what the even eighths before it read (48 % of notes and 23 % of bars
whatever the spacing). Hand-typed padding at a bar's end (``padded``, added on 2026-12-10 for a regression: 43 %
of notes, its evenly spaced bars read with 32nd ties) 58 % and 100 %: a bar's last note's length is unwritten there."""

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.textab import FIXTURES
from helpers.textab_measure import STYLES, measure, write_tab

pytestmark = CHROMIUM_MARKS

# style: (share of notes of the right length, share of bars of the right length, mean onset error in sixteenths)
FLOORS = {"exact": (0.95, 0.95, 0.1), "ug": (0.9, 0.95, 0.1), "compact": (0.3, 0.65, 1.6), "nobars": (0.75, 0.8, 1.0),
          "padded": (0.55, 0.95, 0.9)}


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
    assert len(sources) == 4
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
