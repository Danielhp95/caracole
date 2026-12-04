"""How the computer says a time, for the phone: ``stamps.said`` ("3 Dec, 14:05") and ``stamps.said_day`` ("3 Dec"),
in the serving machine's zone, the year only when it isn't now's; what android/core's ``Dates`` checks itself against
(``DatesTest.everyRecordIsAnsweredAsStampsSaysIt``).

- ``vectors/web/dates.jsonl``, a record a call: ``{"fn": "caracole.stamps.said" | "caracole.stamps.said_day", "tz",
  "args": [time, now], "out"}``, under ``TZ=<tz>`` (``helpers.zones.local_zone``) for UTC, Madrid, New York and
  Kathmandu (a quarter's offset): each time either side of both of 2026's clock changes (29 March and 25 October,
  00:30Z and 01:30Z), New Year's Eve and Day, and a year before, against two nows, one either side of New Year.
  ``time`` is a stored time (ISO 8601, UTC), a day alone ("2025-10-16": ``said_day`` of a ``date``), or null.

Regenerate with ``CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_dates.py`` after a change
to stamps.py's ``said`` or ``said_day``, or to tzdata (flake.lock's nixpkgs).
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from helpers.corpus import VECTORS, check, jsonl
from helpers.zones import local_zone

from caracole import stamps

MADE_BY = "tests/test_conformance_dates.py"
DATES = VECTORS / "web" / "dates.jsonl"
ZONES = ("UTC", "Europe/Madrid", "America/New_York", "Asia/Kathmandu")
TIMES = ("2026-03-29T00:30:00Z", "2026-03-29T01:30:00Z", "2026-10-25T00:30:00Z", "2026-10-25T01:30:00Z",
         "2026-12-31T23:30:00Z", "2027-01-01T00:10:00Z", "2025-06-01T12:00:00Z")
DAYS = ("2026-10-16", "2025-10-16", "2027-01-01")
NOWS = ("2026-12-03T12:00:00Z", "2027-01-01T00:00:00Z")


def records() -> list[dict[str, Any]]:
    found = []
    for zone in ZONES:
        with local_zone(zone):
            for now_text in NOWS:
                now = datetime.fromisoformat(now_text)
                for text in (*TIMES, None):
                    at = stamps.parse(text)
                    found.append({"fn": "caracole.stamps.said", "tz": zone, "args": [text, now_text],
                                  "out": stamps.said(at, now)})
                    found.append({"fn": "caracole.stamps.said_day", "tz": zone, "args": [text, now_text],
                                  "out": stamps.said_day(at, now)})
                for text in DAYS:
                    found.append({"fn": "caracole.stamps.said_day", "tz": zone, "args": [text, now_text],
                                  "out": stamps.said_day(date.fromisoformat(text), now)})
    return found


def test_dates_jsonl_is_how_stamps_says_a_time():
    check(DATES, jsonl(records(), corpus="web/dates", made_by=MADE_BY))


def test_the_records_cross_a_clock_change_and_new_year():
    said = {(r["tz"], r["fn"], r["args"][0], r["args"][1]): r["out"] for r in records()}
    december = NOWS[0]
    assert said[("Europe/Madrid", "caracole.stamps.said", "2026-03-29T00:30:00Z", december)] == "29 Mar, 01:30"
    assert said[("Europe/Madrid", "caracole.stamps.said", "2026-03-29T01:30:00Z", december)] == "29 Mar, 03:30"
    assert said[("Europe/Madrid", "caracole.stamps.said", "2026-12-31T23:30:00Z", december)] == "1 Jan 2027, 00:30"
    # New Year in UTC is still 2026 in New York: no year said there.
    assert said[("America/New_York", "caracole.stamps.said", "2027-01-01T00:10:00Z", NOWS[1])] == "31 Dec, 19:10"
    assert said[("UTC", "caracole.stamps.said", "2026-12-31T23:30:00Z", NOWS[1])] == "31 Dec 2026, 23:30"
    assert said[("Asia/Kathmandu", "caracole.stamps.said", "2025-06-01T12:00:00Z", december)] == "1 Jun 2025, 17:45"
    assert said[("UTC", "caracole.stamps.said_day", "2027-01-01", NOWS[1])] == "1 Jan"
