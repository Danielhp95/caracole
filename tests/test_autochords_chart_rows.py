"""merge.py ``chart_rows``: the chart's lines of an auto sheet laid out again, each with the bars it stands for, for the
sheet's page to time them (viewer/sung.py ``chart_lines``). Apart from test_autochords_merge.py, whose every string and
call the corpus records: these need none of it (test_conformance_autochords.py records ``chart_rows`` itself)."""

from caracole.autochords.merge import ChartRow, ChordSegment, build_sheet, chart_rows, parse_lrc

BEATS = [i * 0.5 for i in range(121)]


def seg(start: float, end: float, label: str) -> ChordSegment:
    return ChordSegment(start, end, label)



# --- chart_rows: the chart's lines again, each with the bars it stands for, for the sheet's page -------------------


def _chart_lines(sheet: str) -> list[str]:
    return [line for line in sheet.splitlines() if line.startswith("| ")]


def test_a_whole_charts_rows_are_its_lines_each_bar_from_its_start_to_the_next():
    progression = ["G", "D", "Em", "C", "Am", "F"]
    segs = [seg(2.0 * k, 2.0 * (k + 1), name) for k, name in enumerate(progression)]
    rows = chart_rows(segs, BEATS[:13], BEATS[:13:4])
    sheet = build_sheet(segs, title="T", artist="A", beats=BEATS[:13], downbeats=BEATS[:13:4])
    assert [row.text for row in rows] == _chart_lines(sheet) == [
        "| [ch]G[/ch] | [ch]D[/ch] | [ch]Em[/ch] | [ch]C[/ch] |", "| [ch]Am[/ch] | [ch]F[/ch] |"]
    assert rows[0] == ChartRow(rows[0].text, ((0.0, 2.0), (2.0, 4.0), (4.0, 6.0), (6.0, 8.0)))
    assert rows[1].bars == ((8.0, 10.0), (10.0, 12.0))  # the last bar to the song's end


def test_a_line_played_three_times_is_one_row_with_every_bar_of_each_time():
    segs = [seg(2.0 * k, 2.0 * (k + 1), ["G", "D", "Em", "C"][k % 4]) for k in range(12)] + [seg(24.0, 26.0, "A")]
    rows = chart_rows(segs, BEATS, BEATS[::4])
    assert [row.text for row in rows] == [
        "| [ch]G[/ch] | [ch]D[/ch] | [ch]Em[/ch] | [ch]C[/ch] | x3", "| [ch]A[/ch] |"]
    assert rows[0].bars == tuple((2.0 * k, 2.0 * (k + 1)) for k in range(12))
    assert rows[1].bars == ((24.0, 26.0),)


def test_a_sheet_over_timed_lyrics_gives_its_intro_its_gaps_and_its_outro_in_order():
    synced = (
        "[00:04.00]Line one of the verse\n[00:08.00]Line two of the verse\n[00:11.00]\n"
        "[00:12.00]Line three of the verse\n[00:16.00]Line four of the verse\n"
        "[00:28.00]Back to singing again\n[00:32.00]And the very last line\n"
    )
    progression = ["Am", "F", "G", "D", "Em", "C", "G", "D", "Em", "C", "G", "D", "G", "D", "Am", "F"]
    segs = [seg(0.5 + 2.5 * k, 0.5 + 2.5 * (k + 1), name) for k, name in enumerate(progression)]
    sheet = build_sheet(segs, title="T", artist="A", synced=synced, beats=BEATS, downbeats=BEATS[::4])
    rows = chart_rows(segs, BEATS, BEATS[::4], parse_lrc(synced))
    assert [row.text for row in rows] == _chart_lines(sheet)
    assert len(rows) >= 3  # the intro, the instrumental, the outro
    times = [bar for row in rows for bar in row.bars]
    assert times == sorted(times) and all(a < b for a, b in times)
    assert rows[0].bars[-1][1] <= 4.0  # the intro ends before the first line is sung
    assert chart_rows(segs, BEATS, BEATS[::4]) != rows  # with no lyrics, the whole song's chart


def test_no_chord_bars_at_the_end_are_left_out_and_inside_kept():
    segs = [seg(0.0, 2.0, "G"), seg(4.0, 6.0, "D"), seg(6.0, 7.0, "N")]
    rows = chart_rows(segs, BEATS[:17], BEATS[:17:4])
    assert [row.text for row in rows] == ["| [ch]G[/ch] | [ch]N.C.[/ch] | [ch]D[/ch] |"]
    assert rows[0].bars == ((0.0, 2.0), (2.0, 4.0), (4.0, 6.0))


def test_finding_the_rows_leaves_the_sheet_as_it_was():
    segs = [seg(2.0 * k, 2.0 * (k + 1), ["G", "D", "Em", "C"][k % 4]) for k in range(12)]
    assert build_sheet(segs, title="T", artist="A", beats=BEATS, downbeats=BEATS[::4]).splitlines()[3:] == [
        "[Chords]", "| [ch]G[/ch] | [ch]D[/ch] | [ch]Em[/ch] | [ch]C[/ch] | x3"]
    assert chart_rows([], BEATS) == []


def test_a_gaps_bars_where_nothing_sounds_at_its_end_are_no_bars_of_its_row():
    synced = "[00:00.00]First line sung here\n[00:04.00]Second line sung here\n[00:08.00]Third line sung here\n" \
             "[00:40.00]Last line sung here\n"
    segs = [seg(2.0 * k, 2.0 * (k + 1), ["G", "D", "Em", "C"][k % 4]) for k in range(10)] + [seg(40.0, 42.0, "D")]
    rows = chart_rows(segs, BEATS, BEATS[::4], parse_lrc(synced))
    sheet = build_sheet(segs, title="T", artist="A", synced=synced, beats=BEATS, downbeats=BEATS[::4])
    assert [row.text for row in rows] == _chart_lines(sheet)
    assert rows[0].bars == ((12.0, 14.0), (14.0, 16.0), (16.0, 18.0), (18.0, 20.0))
    # nothing sounds from 20 s to the last line: those bars are no cells, and no bars of the row
    assert [row.text for row in rows] == ["| [ch]Em[/ch] | [ch]C[/ch] | [ch]G[/ch] | [ch]D[/ch] |"]
