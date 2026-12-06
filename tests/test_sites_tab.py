"""The library page's Sites tab (sites.js, sites.css), drawn from sites.py's data: in the file and served."""

from __future__ import annotations

import dataclasses
import html as html_module
import json
import re
from pathlib import Path
from datetime import UTC, datetime

import pytest
from helpers import browser
from helpers.browser import Browser, in_chromium
from helpers.songbooks import keep_sheet

from caracole.config import ProviderPolicy
from caracole.db import kv_set, kv_set_json
from caracole.library_page import WebControls, build_library_page, write_library_page
from caracole.overrides import Overrides
from conftest import add_song
from test_library_page_songbooks import sha

NOW = datetime(2026, 10, 29, 3, 41, tzinfo=UTC)
ORDER = ["ug", "lacuerda", "lrclib", "megalobiz", "azlyrics", "gtptabs", "musescore", "harptabs", "gametabs", "ireal",
         "youtube"]
# The table's groups, by what each site gives (the owner's pick of 2026-12-01), each site under one heading.
GROUPED = [["Chord sheets", ["ug", "lacuerda", "ireal"]], ["Tabs", ["gtptabs", "harptabs", "gametabs"]],
           ["Lyrics", ["lrclib", "megalobiz", "azlyrics"]], ["Scores", ["musescore"]], ["Audio", ["youtube"]]]


def figures(conn, cfg):
    """Two songs, one with UG's sheet, UG's index of two songs, and last night's run."""
    keep_sheet(conn, cfg, add_song(conn, "Eagles", "Hotel California"), tab_id=1)
    add_song(conn, "Eagles", "Desperado")
    conn.executemany("INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) "
                     "VALUES (?, 'eagles', ?, 'Chords', 'tabs1.xml', '2026-10-01T00:00:00Z', '')",
                     [(1, "hotel california"), (2, "hotel california"), (3, "desperado")])
    kv_set(conn, "ug:index:built_at", "2026-10-28T03:00:00Z")
    kv_set_json(conn, "run:last", {"run_id": "2026-10-29T07:00:00Z", "started": "2026-10-29T07:00:00Z",
                                   "finished": "2026-10-29T07:41:00Z", "requests": {"ug": 58}, "budgets": {"ug": 60}})


def tab_ids(html: str) -> list[str]:
    return re.findall(r'role="tab" id="tab-([a-z]+)"', html)


def test_the_sites_tab_sits_before_requests(conn, cfg):
    served = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok"))
    assert tab_ids(served) == ["library", "songbooks", "sites", "requests"]
    assert tab_ids(build_library_page(conn, cfg, Overrides(), NOW)) == ["library", "songbooks", "sites"]


def run_in_page(html: str, cfg, body: str, *, size=(1280, 900), fragment="#tab=sites", scheme="light"):
    """What ``body`` (JavaScript, run once the page's scripts ran) sets as ``out``, in Chromium."""
    script = ("window.addEventListener(\"load\", () => { setTimeout(() => {\n"
              "const q = (s) => document.querySelector(s);\nconst qa = (s) => Array.from(document.querySelectorAll(s));\n"
              "let out;\ntry {\n" + body + "\n} catch (err) { out = {error: String(err && err.stack || err)}; }\n"
              "document.body.dataset.result = JSON.stringify(out === undefined ? null : out);\n"
              "}, 30); });")
    csp = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', html).group(1)
    html = html.replace(csp, csp.replace("script-src ", f"script-src {sha(script)} "))
    html = html.replace("</body>", f"<script>{script}</script>\n</body>")
    path = write_library_page(cfg.library_dir, html)
    dom = browser.dump_dom(path.as_uri() + fragment, size, hide_scrollbars=True, mobile=size[0] < 500,
                           media={"prefers-color-scheme": scheme})
    found = re.search(r'data-result="([^"]*)"', dom)
    assert found, dom[-3000:]
    out = json.loads(html_module.unescape(found.group(1)))
    assert not (isinstance(out, dict) and "error" in out), out["error"]
    return out


@in_chromium
def test_the_written_file_draws_the_ledger(conn, cfg):
    figures(conn, cfg)
    out = run_in_page(build_library_page(conn, cfg, Overrides(), NOW), cfg, """
      const ug = q('.site-line[data-site="ug"]');
      out = {shown: !q('#sites').hidden, sites: qa('.site-line').map((b) => b.dataset.site),
             ug: ug.textContent, head: q('.sites-head').textContent, icon: !!ug.querySelector('img, .letters')};
    """)
    assert out["shown"] is True
    assert out["sites"] == [key for _, keys in GROUPED for key in keys]
    assert sorted(out["sites"]) == sorted(ORDER)  # every site the data lists, once
    assert "2 songs" in out["ug"] and "1 sheet" in out["ug"] and "58 / 60" in out["ug"] and "OK" in out["ug"]
    assert out["icon"] is True
    assert "11 sites" in out["head"] and "58 requests" in out["head"]


def test_every_site_caracole_reads_is_in_one_of_the_tables_groups():
    # A new site lands under its kind, never under "Other": sites.js's GROUPS names every sites.SITES key once.
    from caracole import sites

    script = (Path(sites.__file__).parent / "library_assets" / "sites.js").read_text(encoding="utf-8")
    groups = re.search(r"const GROUPS = (\[.*?\]\]\]);", script, re.S).group(1)
    named = re.findall(r'"([a-z]+)"', re.sub(r'\["[A-Z][^"]*", ', "[", groups))
    assert sorted(named) == sorted(site.key for site in sites.SITES)
    assert [name for name, _ in GROUPED] == re.findall(r'\["([A-Z][^"]*)", \[', groups)


@pytest.mark.parametrize("size", [(1280, 900), (390, 844)])
@in_chromium
def test_the_table_is_grouped_by_what_each_site_gives_under_one_header(conn, cfg, size):
    figures(conn, cfg)
    out = run_in_page(build_library_page(conn, cfg, Overrides(), NOW), cfg, """
      const r = (e) => e.getBoundingClientRect();
      const ledger = q('.ledger');
      out = {groups: qa('.ledger > .site-group').map((g) => [g.querySelector('.site-group-head').textContent,
               Array.from(g.querySelectorAll('.site-line')).map((b) => b.dataset.site),
               g.getAttribute('role'), document.getElementById(g.getAttribute('aria-labelledby')) ===
                 g.querySelector('.site-group-head')]),
             headers: qa('.site-row.head').length, first: ledger.firstElementChild.classList.contains('head'),
             heads: qa('.site-group-head').map((h) => [h.tagName, Math.round(r(h).width),
               getComputedStyle(h).textTransform, getComputedStyle(h).fontSize,
               getComputedStyle(h).textTransform === getComputedStyle(q('.site-row.head span')).textTransform ||
                 q('.site-row.head').getClientRects().length === 0]),
             wide: Math.round(r(ledger).width), scroll: document.documentElement.scrollWidth, page: innerWidth};
    """, size=size)
    assert [[name, keys] for name, keys, _, _ in out["groups"]] == GROUPED
    assert all(role == "group" and named for _, _, role, named in out["groups"])
    assert out["headers"] == 1 and out["first"] is True  # the columns' header once, at the top
    for tag, width, _, _, alike in out["heads"]:
        assert tag == "H3" and width >= out["wide"] - 2 and alike, out  # spanning the table, the header's look
    assert out["scroll"] <= out["page"]


@in_chromium
def test_a_site_with_no_budget_says_what_it_was_sent_of_nothing(conn, cfg):
    figures(conn, cfg)
    kv_set_json(conn, "run:last", {"run_id": "2026-10-29T07:00:00Z", "started": "2026-10-29T07:00:00Z",
                                   "finished": "2026-10-29T07:41:00Z", "requests": {"azlyrics": 4}, "budgets": {}})
    out = run_in_page(build_library_page(conn, cfg, Overrides(), NOW), cfg, """
      const night = q('.site-line[data-site="azlyrics"] .night');
      out = {night: night.textContent, meter: !!night.querySelector('meter, [role="meter"], .meter')};
    """)
    assert out == {"night": "4requests", "meter": False}


@in_chromium
def test_a_line_opens_by_click_and_by_keyboard(conn, cfg, tmp_path):
    figures(conn, cfg)
    path = write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), NOW))
    line = "document.querySelector('.site-line[data-site=\"ug\"]')"
    more = f"document.getElementById({line}.getAttribute('aria-controls'))"
    with Browser(tmp_path / "chrome", width=1280, height=900) as page:
        page.open(path.as_uri() + "#tab=sites")
        assert page.wait(f"{line} !== null")
        assert page.js(f"{line}.getAttribute('aria-expanded')") == "false" and page.js(f"{more}.hidden") is True
        page.click('.site-line[data-site="ug"]')
        assert page.wait(f"{line}.getAttribute('aria-expanded') === 'true'")
        assert page.js(f"{more}.hidden") is False
        assert "Closes its search" in page.js(f"{more}.textContent")
        assert page.js(f"{more}.querySelectorAll('code').length") == 4
        page.js(f"{line}.focus()")
        page.press("Enter")
        assert page.wait(f"{line}.getAttribute('aria-expanded') === 'false'")
        assert page.js(f"{more}.hidden") is True


FIT = """
  const r = (e) => e.getBoundingClientRect();
  out = {tabs: qa('.masthead [role=tab]').map((t) => [t.id, Math.round(r(t).top), Math.round(r(t).right)]),
         wide: document.documentElement.scrollWidth, page: window.innerWidth};
"""


@pytest.mark.parametrize("scheme", ["light", "dark"])
@in_chromium
def test_four_tabs_fit_one_line_at_390_px_in_light_and_dark(conn, cfg, scheme):
    figures(conn, cfg)
    html = build_library_page(conn, cfg, Overrides(), NOW, controls=WebControls(csrf="tok"))
    out = run_in_page(html, cfg, FIT, size=(390, 844), scheme=scheme)
    assert [t[0] for t in out["tabs"]] == ["tab-library", "tab-songbooks", "tab-sites", "tab-requests"]
    assert len({top for _, top, _ in out["tabs"]}) == 1, out["tabs"]
    assert out["tabs"][-1][2] <= out["page"], out
    assert out["wide"] <= out["page"], out


@in_chromium
def test_on_a_phone_a_line_keeps_site_status_and_chevron(conn, cfg):
    figures(conn, cfg)
    out = run_in_page(build_library_page(conn, cfg, Overrides(), NOW), cfg, """
      const line = q('.site-line[data-site="ug"]');
      const seen = (e) => !!e && getComputedStyle(e).display !== 'none' && e.getClientRects().length > 0;
      line.click();
      const more = document.getElementById(line.getAttribute('aria-controls'));
      out = {cells: qa('.site-line[data-site="ug"] .site-cell').map(seen),
             site: seen(line.querySelector('.site-name')), status: seen(line.querySelector('.badge')),
             chevron: seen(line.querySelector('.chev')), moreFigures: seen(more.querySelector('.more-figures')),
             wide: document.documentElement.scrollWidth, page: window.innerWidth};
    """, size=(390, 844))
    assert out["cells"] and not any(out["cells"]), out
    assert out["site"] and out["status"] and out["chevron"], out
    assert out["moreFigures"] is True
    assert out["wide"] <= out["page"]


@in_chromium
def test_an_off_site_is_dimmed_and_says_off(conn, cfg):
    off = dataclasses.replace(cfg, providers={**cfg.providers, "gtptabs": ProviderPolicy(20, (2.5, 5.0), False)})
    out = run_in_page(build_library_page(conn, off, Overrides(), NOW), off, """
      const g = q('.site-line[data-site="gtptabs"]');
      out = {off: g.closest('.site').classList.contains('is-off'), badge: g.querySelector('.badge').textContent,
             state: g.querySelector('.badge').className};
    """)
    assert out == {"off": True, "badge": "Off", "state": "badge off"}


@in_chromium
def test_on_a_phone_an_opened_lines_figures_keep_their_lines_apart(conn, cfg):
    figures(conn, cfg)
    out = run_in_page(build_library_page(conn, cfg, Overrides(), NOW), cfg, """
      const line = q('.site-line[data-site="ug"]');
      line.click();
      const more = document.getElementById(line.getAttribute('aria-controls'));
      const kept = more.querySelectorAll('.more-figures dd')[1];
      out = {text: kept.innerText, small: getComputedStyle(kept.querySelector('small')).display};
    """, size=(390, 844))
    assert out["small"] == "block", out
    assert "\n" in out["text"], out  # "1 sheet" over "50% of your songs", never "1 sheet50% of your songs"


# --- the phone's data: its own records, no run (android/server's SitesTab) ---------------------------------------


def phone_shaped(data):
    """sites_data's document as the phone's SitesTab makes it of its own records: no run and no night, each site's
    requests sent today and in the last hour (``lookups``, YouTube's its yt-dlp runs of the day), each catalogue's
    newest listing (``fresh``), and the head's requests."""
    sent = {"ug": (3, 2), "lrclib": (1, 0), "youtube": (1, None)}
    for s in data["list"]:
        today, hour = sent.get(s["key"], (0, 0))
        s["night"] = None
        s["lookups"] = {"today": today, "hour": hour, "perHour": None if hour is None else 60,
                        "unit": "yt-dlp run" if s["key"] == "youtube" else "requests"}
        s["fresh"] = "1 Dec, 03:00" if s["indexed"] else None
    return {**data, "run": None, "lookups": {"today": 4, "hour": 2}}


@pytest.fixture
def on_the_phone(monkeypatch):
    from caracole import library_page
    from caracole.sites import sites_data

    monkeypatch.setattr(library_page, "sites_data", lambda *args: phone_shaped(sites_data(*args)))


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", [(1280, 900), (390, 844)])
@in_chromium
def test_a_phones_tab_says_the_requests_it_sent_never_a_run(conn, cfg, on_the_phone, size, scheme):
    figures(conn, cfg)
    out = run_in_page(build_library_page(conn, cfg, Overrides(), NOW), cfg, """
      const ug = q('.site-line[data-site="ug"]');
      const cell = ug.querySelector('.site-cell.night');
      ug.click();
      const more = document.getElementById(ug.getAttribute('aria-controls'));
      const yt = q('.site-line[data-site="youtube"] .site-cell.night');
      const seen = (e) => !!e && getComputedStyle(e).display !== 'none' && e.getClientRects().length > 0;
      out = {head: q('.sites-head').textContent, columns: qa('.site-row.head span').map((s) => s.textContent),
             cell: cell.textContent, meter: !!cell.querySelector('.meter'), youtube: yt.textContent,
             figures: Array.from(more.querySelectorAll('.more-figures > div')).map((d) => d.textContent),
             facts: more.querySelector('.more-facts').textContent,
             indexed: ug.querySelector('.site-cell.indexed').textContent,
             line: [seen(ug.querySelector('.site-name')), seen(ug.querySelector('.badge'))],
             scroll: document.documentElement.scrollWidth, page: innerWidth};
    """, size=size, scheme=scheme)
    assert "4 requests today" in out["head"], out
    assert "run" not in out["head"].lower(), out  # a phone has no run: never "No run yet" nor "Last run"
    assert out["columns"][3] == "Requests" and "Last run" not in out["columns"], out
    assert out["cell"] == "3 today2 of 60 in the last hour" and out["meter"] is True, out
    assert out["youtube"] == "1 todayyt-dlp run", out
    assert any(f.startswith("Requests") and "3 today" in f for f in out["figures"]), out
    assert not any(f.startswith("Last run") for f in out["figures"]), out
    assert "Newest listing from 1 Dec, 03:00" in out["facts"] and "as of 1 Dec, 03:00" in out["indexed"], out
    assert out["line"] == [True, True] and out["scroll"] <= out["page"], out


@in_chromium
def test_the_computers_tab_draws_no_phones_member(conn, cfg):
    figures(conn, cfg)
    out = run_in_page(build_library_page(conn, cfg, Overrides(), NOW), cfg, """
      out = {head: q('.sites-head').textContent, columns: qa('.site-row.head span').map((s) => s.textContent),
             text: q('#sites').textContent};
    """)
    assert out["columns"][3] == "Last run" and "Last run" in out["head"], out
    assert "today" not in out["text"] and "as of" not in out["text"] and "Newest listing" not in out["text"], out
