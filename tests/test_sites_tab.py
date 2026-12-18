"""The library page's Sites tab (sites.js, sites.css), drawn from sites.py's data: in the file and served."""

from __future__ import annotations

import html as html_module
import json
import re
from pathlib import Path
from datetime import UTC, datetime

import pytest
from helpers import browser
from helpers.browser import in_chromium
from helpers.songbooks import keep_sheet

from caracole.db import kv_set, kv_set_json
from caracole.library_page import build_library_page, write_library_page
from caracole.overrides import Overrides
from conftest import add_song
from test_library_page_songbooks import sha

NOW = datetime(2026, 10, 29, 3, 41, tzinfo=UTC)
ORDER = ["ug", "lacuerda", "lrclib", "megalobiz", "azlyrics", "gtptabs", "harptabs", "gametabs", "ireal",
         "youtube"]
# The table's groups, by what each site gives (the owner's pick of 2026-12-01), each site under one heading.
GROUPED = [["Chord sheets", ["ug", "lacuerda", "ireal"]], ["Tabs", ["gtptabs", "harptabs", "gametabs"]],
           ["Lyrics", ["lrclib", "megalobiz", "azlyrics"]], ["Audio", ["youtube"]]]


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
    assert "10 sites" in out["head"] and "58 requests" in out["head"]


def test_every_site_caracole_reads_is_in_one_of_the_tables_groups():
    # A new site lands under its kind, never under "Other": sites.js's GROUPS names every sites.SITES key once.
    from caracole import sites

    script = (Path(sites.__file__).parent / "library_assets" / "sites.js").read_text(encoding="utf-8")
    groups = re.search(r"const GROUPS = (\[.*?\]\]\]);", script, re.S).group(1)
    named = re.findall(r'"([a-z]+)"', re.sub(r'\["[A-Z][^"]*", ', "[", groups))
    assert sorted(named) == sorted(site.key for site in sites.SITES)
    assert [name for name, _ in GROUPED] == re.findall(r'\["([A-Z][^"]*)", \[', groups)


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


@in_chromium
def test_a_phones_tab_says_the_requests_it_sent_never_a_run(conn, cfg, on_the_phone):
    figures(conn, cfg)
    out = run_in_page(build_library_page(conn, cfg, Overrides(), NOW), cfg, """
      const ug = q('.site-line[data-site="ug"]');
      const cell = ug.querySelector('.site-cell.night');
      ug.click();
      const more = document.getElementById(ug.getAttribute('aria-controls'));
      const yt = q('.site-line[data-site="youtube"] .site-cell.night');
      out = {head: q('.sites-head').textContent, columns: qa('.site-row.head span').map((s) => s.textContent),
             cell: cell.textContent, meter: !!cell.querySelector('.meter'), youtube: yt.textContent,
             figures: Array.from(more.querySelectorAll('.more-figures > div')).map((d) => d.textContent),
             facts: more.querySelector('.more-facts').textContent,
             indexed: ug.querySelector('.site-cell.indexed').textContent};
    """)
    assert "4 requests today" in out["head"], out
    assert "run" not in out["head"].lower(), out  # a phone has no run: never "No run yet" nor "Last run"
    assert out["columns"][3] == "Asked" and "Last run" not in out["columns"], out
    assert out["cell"] == "3 today2 of 60 in the last hour" and out["meter"] is True, out
    assert out["youtube"] == "1 todayyt-dlp run", out
    assert any(f.startswith("Asked") and "3 today" in f for f in out["figures"]), out
    assert not any(f.startswith("Last run") for f in out["figures"]), out
    assert "Newest listing from 1 Dec, 03:00" in out["facts"] and "as of 1 Dec, 03:00" in out["indexed"], out


@in_chromium
def test_the_computers_tab_draws_no_phones_member(conn, cfg):
    figures(conn, cfg)
    out = run_in_page(build_library_page(conn, cfg, Overrides(), NOW), cfg, """
      out = {head: q('.sites-head').textContent, columns: qa('.site-row.head span').map((s) => s.textContent),
             text: q('#sites').textContent};
    """)
    assert out["columns"][3] == "Last run" and "Last run" in out["head"], out
    assert "today" not in out["text"] and "as of" not in out["text"] and "Newest listing" not in out["text"], out
