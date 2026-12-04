"""One date form on the pages (library_assets/rows.js ``caracoleDay``, ``caracoleSaid``): "3 Dec, 14:05" in this
device's own time, the year only when it is not this one, a day alone with no time. rows.js runs alone on a page of its
own, in a browser whose time zone is Madrid's, so that "this device's time" is pinned; and the library page's foot says
when caracole made it in the same form."""

from __future__ import annotations

import re

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser
from test_library_page import NOW, dump_dom

from caracole import __version__
from caracole.library_assets import read
from caracole.library_page import WebControls, build_library_page, write_library_page
from caracole.overrides import Overrides

pytestmark = CHROMIUM_MARKS  # every test here opens a page in Chromium


def test_one_date_form_in_this_devices_time(tmp_path):
    page = tmp_path / "dates.html"
    page.write_text(f"<!doctype html><meta charset=utf-8><body><script>{read('rows.js')}</script></body>",
                    encoding="utf-8")
    with Browser(tmp_path / "chrome", width=800, height=600) as b:
        b.send("Emulation.setTimezoneOverride", timezoneId="Europe/Madrid")
        b.open(page.as_uri())
        said = b.js("""({
          now: caracoleSaid(new Date(2026, 11, 3, 14, 5).toISOString(), new Date(2026, 11, 10)),
          lastYear: caracoleSaid(new Date(2025, 11, 3, 14, 5).toISOString(), new Date(2026, 11, 10)),
          day: caracoleDay("2026-10-22", new Date(2026, 11, 1)),
          dayLastYear: caracoleDay("2025-10-22", new Date(2026, 11, 1)),
          dayAlone: caracoleSaid("2026-10-22", new Date(2026, 11, 1)),
          stored: [caracoleSaid("2026-11-03T18:42:00Z", new Date(2026, 10, 10)),
                   caracoleDay("2026-11-03T23:30:00Z", new Date(2026, 10, 10))],
          none: [caracoleSaid(null), caracoleDay(null), caracoleSaid("")],
          nonsense: caracoleSaid("nonsense"),
        })""")
    assert said["now"] == "3 Dec, 14:05"
    assert said["lastYear"] == "3 Dec 2025, 14:05"
    assert said["day"] == "22 Oct" and said["dayLastYear"] == "22 Oct 2025"
    assert said["dayAlone"] == "22 Oct"  # a day alone: no zone, no time
    # A stored time in Madrid's: 18:42Z is 19:42 there, and 23:30Z the next day.
    assert said["stored"] == ["3 Nov, 19:42", "4 Nov"]
    assert said["none"] == ["", "", ""]
    assert said["nonsense"] == "nonsense"


def _foot(html, cfg, tmp_path):
    dom = dump_dom(write_library_page(cfg.library_dir, html), tmp_path)
    found = re.search(r'id="updated"[^>]*>([^<]*)<', dom)
    assert found, dom[-2000:]
    return found.group(1)


@pytest.mark.parametrize("served", [True, False], ids=["served", "offline"])
def test_the_foot_says_which_caracole_made_the_page_and_when_in_that_form(conn, cfg, tmp_path, served):
    controls = WebControls(csrf="tok") if served else None
    said = _foot(build_library_page(conn, cfg, Overrides(), NOW, controls=controls), cfg, tmp_path)
    version = re.escape(__version__)
    assert re.fullmatch(rf"Updated by caracole {version} · \d{{1,2}} [A-Z][a-z]{{2}}(?: \d{{4}})?, \d{{2}}:\d{{2}}\. ",
                        said), said


def test_a_page_that_names_no_caracole_says_when_alone(conn, cfg, tmp_path):
    # A page an older caracole wrote, as the phone's mirror may hold one: its data names no version.
    html = build_library_page(conn, cfg, Overrides(), NOW)
    older = re.sub(r'"caracole": ?"[^"]*", ?', "", html, count=1)
    assert older != html
    said = _foot(older, cfg, tmp_path)
    assert re.fullmatch(r"Updated by caracole \d{1,2} [A-Z][a-z]{2}(?: \d{4})?, \d{2}:\d{2}\. ", said), said
