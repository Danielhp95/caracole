"""The process's shared Chromium (helpers/browser.py) says times in the zone the process is in now: a module that runs
in UTC (conftest.py's ``_in_utc``) and starts it must not leave the next module's pages saying days in UTC, which made
test_library_card.py's day added flake under xdist, as whichever module a worker ran first started its browser."""

from __future__ import annotations

import os
import time

from helpers import browser
from helpers.browser import in_chromium

ZONE = "document.body.textContent = String(new Date(Date.UTC(2026, 9, 19)).getDate());"


def _day(tmp_path) -> str:
    page = tmp_path / "zone.html"
    page.write_text(f"<!doctype html><body><script>{ZONE}</script></body>", encoding="utf-8")
    return browser.dump_dom(page.as_uri(), (400, 300)).split("<body>")[1].split("<")[0].strip()


def _in(zone: str) -> None:
    os.environ["TZ"] = zone
    time.tzset()


@in_chromium
def test_the_shared_browser_says_a_day_in_the_zone_the_process_is_in_now(tmp_path, monkeypatch):
    monkeypatch.setenv("TZ", "UTC")  # put back as it was at the end, and tzset below
    try:
        _in("UTC")
        assert _day(tmp_path) == "19"  # 2026-10-19T00:00Z, in UTC
        _in("America/New_York")
        assert _day(tmp_path) == "18"  # the same moment, the evening before
    finally:
        monkeypatch.undo()
        time.tzset()


@in_chromium
def test_a_driven_page_says_a_day_in_the_zone_the_process_is_in_now(tmp_path, monkeypatch):
    page = tmp_path / "zone.html"
    page.write_text(f"<!doctype html><body><script>{ZONE}</script></body>", encoding="utf-8")
    monkeypatch.setenv("TZ", "UTC")
    try:
        days = []
        for zone in ("UTC", "America/New_York"):
            _in(zone)
            with browser.Browser(tmp_path) as b:
                b.open(page.as_uri())
                days.append(b.js("document.body.textContent"))
        assert days == ["19", "18"]
    finally:
        monkeypatch.undo()
        time.tzset()
