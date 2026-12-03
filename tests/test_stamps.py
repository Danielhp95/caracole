from datetime import UTC, date, datetime, timedelta, timezone

from helpers.zones import local_zone

from caracole import stamps

NAIVE = datetime(2026, 10, 18, 3, 30)  # noqa: DTZ001 (deliberately naive)
PLUS_TWO = timezone(timedelta(hours=2))


def test_utc_reads_a_naive_time_as_utc_and_converts_an_aware_one():
    assert stamps.utc(NAIVE) == datetime(2026, 10, 18, 3, 30, tzinfo=UTC)
    assert stamps.utc(datetime(2026, 10, 18, 5, 30, tzinfo=PLUS_TWO)) == datetime(2026, 10, 18, 3, 30, tzinfo=UTC)


def test_stamp_is_iso_utc_with_z():
    assert stamps.stamp(datetime(2026, 10, 18, 3, 30, 5, 999999, tzinfo=UTC)) == "2026-10-18T03:30:05Z"
    assert stamps.stamp(datetime(2026, 10, 18, 5, 30, tzinfo=PLUS_TWO)) == "2026-10-18T03:30:00Z"


def test_stamp_reads_naive_time_as_utc():
    assert stamps.stamp(NAIVE) == "2026-10-18T03:30:00Z"


def test_parse_gives_utc_and_none_for_a_missing_or_unreadable_value():
    assert stamps.parse("2026-10-18T03:30:00Z") == datetime(2026, 10, 18, 3, 30, tzinfo=UTC)
    assert stamps.parse("2026-10-18T05:30:00+02:00") == datetime(2026, 10, 18, 3, 30, tzinfo=UTC)
    assert stamps.parse("2026-10-18T03:30:00") == datetime(2026, 10, 18, 3, 30, tzinfo=UTC)
    assert stamps.parse(None) is None
    assert stamps.parse("") is None
    assert stamps.parse("garbage") is None


def test_before_counts_a_missing_or_unreadable_stamp_as_older():
    cutoff = datetime(2026, 10, 18, tzinfo=UTC)
    assert stamps.before(None, cutoff)
    assert stamps.before("garbage", cutoff)
    assert stamps.before("2026-10-17T23:59:59Z", cutoff)
    assert not stamps.before("2026-10-18T00:00:00Z", cutoff)
    assert not stamps.before("2026-10-19T00:00:00Z", cutoff)


def test_stamps_round_trip():
    assert stamps.parse(stamps.stamp(NAIVE)) == stamps.utc(NAIVE)


def test_shown_is_the_to_do_pages_time_in_utc():
    assert stamps.shown(NAIVE) == "2026-10-18 03:30 UTC"
    assert stamps.shown(datetime(2026, 10, 18, 5, 30, tzinfo=PLUS_TWO)) == "2026-10-18 03:30 UTC"
    assert stamps.shown(None) == "?"
    assert stamps.shown(None, "never") == "never"


def test_a_time_is_said_as_a_person_reads_it_in_this_machines_zone():
    # The pages' one form (rows.js caracoleSaid): "3 Dec, 14:05" in the serving machine's zone, the year only when it
    # isn't now's; a day alone with no time.
    now = datetime(2026, 12, 10, tzinfo=UTC)
    with local_zone("Europe/Madrid"):
        assert stamps.said(datetime(2026, 12, 3, 13, 5, tzinfo=UTC), now) == "3 Dec, 14:05"
        assert stamps.said(datetime(2025, 12, 3, 13, 5, tzinfo=UTC), now) == "3 Dec 2025, 14:05"
        assert stamps.said(datetime(2026, 12, 31, 23, 30, tzinfo=UTC), datetime(2026, 12, 31, 12, tzinfo=UTC)) == (
            "1 Jan 2027, 00:30")
        assert stamps.said(None, now) == "" and stamps.said(None, now, "never") == "never"
        assert stamps.said(NAIVE, now) == "18 Oct, 05:30"  # a naive time is UTC
        assert stamps.said_day(datetime(2026, 10, 16, 3, 30, tzinfo=UTC), now) == "16 Oct"
        assert stamps.said_day(datetime(2026, 10, 16, 22, 30, tzinfo=UTC), now) == "17 Oct"
        assert stamps.said_day(date(2025, 10, 16), now) == "16 Oct 2025"
        assert stamps.said_day(None, now) == ""


def test_sources_stamp_is_this_one():
    from caracole import sources

    assert sources.utc_stamp is stamps.stamp
