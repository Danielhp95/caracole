"""``caracole search --colour``: your songs with a harmonic colour, read from progressions.py's records.

Its own file, beside test_search.py, whose literals tests/test_conformance_keys.py reads into the keys corpus."""

from __future__ import annotations

import pytest

from conftest import add_song
from test_search import run, seed


def seed_colours(tmp_path):
    """Three songs whose last render recorded colours: the axis loop (a chip) in two, one of them in doubt, and the
    Mixolydian ♭VII (struck) in one; and a fourth whose record has none."""
    from caracole.db import kv_set_json
    from caracole.progressions import KV

    conn = seed(tmp_path)
    for artist, title, record in (
            ("Placeholder Band", "Synthetic Song", {"key": "C major", "sections": [
                {"section": "Verse", "key": "I V vi IV", "numerals": ["vi", "IV", "I", "V"], "colours": ["axis"]},
                {"section": "Chorus", "key": "I V vi IV", "numerals": ["I", "V", "vi", "IV"], "colours": ["axis"]}]}),
            ("Another Band", "In Doubt", {"key": "A minor", "uncertain": True, "sections": [
                {"key": "i ♭VI ♭III ♭VII", "numerals": ["i", "♭VI", "♭III", "♭VII"], "colours": ["axis"]}]}),
            ("Third Band", "Mixolydian", {"key": "D major", "sections": [
                {"section": "Verse", "key": "I ♭VII", "numerals": ["I", "♭VII"],
                 "colours": ["flat-seven/mixolydian"]}]}),
            ("Fourth Band", "Old Record", {"key": "C major", "sections": [{"key": "I V", "numerals": ["I", "V"]}]})):
        song = add_song(conn, artist, title)
        kv_set_json(conn, f"{KV}{song.id}", record)
    return conn


def test_cli_search_by_colour_lists_your_songs_that_play_it_saying_a_key_in_doubt(tmp_path):
    seed_colours(tmp_path)
    result = run(tmp_path, "search", "--colour", "axis")
    assert result.exit_code == 0, result.output
    lines = result.output.splitlines()
    assert lines[0] == "Your songs with Axis"
    assert lines[1].startswith("  Another Band - In Doubt · wanted, no sheet yet · untitled section · in A minor · "
                               "key uncertain · ")
    assert lines[2].startswith("  Placeholder Band - Synthetic Song · wanted, no sheet yet · Verse, Chorus · "
                               "in C major · ")
    assert "key uncertain" not in lines[2] and len(lines) == 3


def test_cli_search_by_a_colour_no_chip_says_first_why_and_a_base_id_finds_its_sub_labels(tmp_path):
    from caracole.viewer.colours import CHIPS, SHARES

    seed_colours(tmp_path)
    struck = run(tmp_path, "search", "--colour", "flat-seven")
    assert struck.exit_code == 0, struck.output
    lines = struck.output.splitlines()
    assert lines[0] == f"Not a chip on the library page: {SHARES['struck']['flat-seven']}"
    assert lines[1] == "Your songs with Mixolydian ♭VII"
    assert lines[2].startswith("  Third Band - Mixolydian · wanted, no sheet yet · Verse · in D major · ")
    exact = run(tmp_path, "search", "--colour", "flat-seven/mixolydian").output.splitlines()
    assert exact[1] == "Your songs with ♭VII, Mixolydian" and len(exact) == 3  # a sub-label's heading names it
    borrowed = run(tmp_path, "search", "--colour", "flat-seven/borrowed").output.splitlines()
    assert borrowed[1:] == ["Your songs with ♭VII, borrowed", "  none"]
    assert "lament" not in CHIPS and "lament" not in SHARES["struck"]
    unchecked = run(tmp_path, "search", "--colour", "lament").output.splitlines()
    assert unchecked[0] == "Not a chip on the library page: not checked on your songs"
    assert unchecked[1:] == ["Your songs with Lament", "  none"]
    rare = run(tmp_path, "search", "--colour", "aeolian-cadence").output.splitlines()  # counted, outside the band
    assert rare[0] == f"Not a chip on the library page: too rare on your songs (found in " \
                      f"{SHARES['counts']['aeolian-cadence']} of {SHARES['songs']})"


def test_cli_search_by_colour_before_any_sheet_was_read_says_how_they_come(tmp_path):
    seed(tmp_path)
    result = run(tmp_path, "search", "--colour", "axis")
    assert result.exit_code == 0, result.output
    assert "Your songs with Axis\n  none yet: caracole reads a sheet's colours as it renders it" in result.output


def test_cli_search_by_colour_says_when_limit_cuts_the_list(tmp_path):
    seed_colours(tmp_path)
    result = run(tmp_path, "search", "--colour", "axis", "--limit", "1")
    assert result.exit_code == 0, result.output
    assert "In Doubt" in result.output and "Synthetic Song" not in result.output
    assert "  … and 1 more: see them with --limit 2" in result.output


def test_cli_search_an_unknown_colour_is_refused_listing_the_ids(tmp_path):
    from caracole.viewer.colours import COLOURS

    seed_colours(tmp_path)
    result = run(tmp_path, "search", "--colour", "sparkly")
    assert result.exit_code == 2, result.output
    assert "--colour: 'sparkly' is no colour" in result.output
    for rule in COLOURS:
        assert rule.id in result.output
    assert "flat-seven/mixolydian" in result.output and "flat-seven/borrowed" in result.output


@pytest.mark.parametrize("args", [["creep", "--colour", "axis"], ["--colour", "axis", "--key", "G"],
                                  ["--colour", "axis", "--artist", "Radiohead"], ["--colour", "axis", "--add", "1"],
                                  ["--colour", "axis", "--title", "X"], ["--colour", "axis", "--progression", "I V"]])
def test_cli_search_colour_with_other_searches_is_a_usage_error(tmp_path, args):
    seed_colours(tmp_path)
    result = run(tmp_path, "search", *args)
    assert result.exit_code == 2, result.output
    assert "--colour" in result.output
    assert not (tmp_path / "lib" / "wanted.txt").exists()
