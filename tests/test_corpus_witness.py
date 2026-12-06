"""A check needs a witness: nothing asked is no miss (the root AGENTS.md, Errors are never misses;
docs/superpowers/specs/2026-12-05-nothing-asked-is-no-miss.md, Check 2).

Over every scenario record of the corpus's lookup area (tests/conformance/vectors/lookup/), for each mark its pass
wrote that says a site was checked or missed, the record shows that site's answer:

- a request to it (``requests``; a yt-dlp run, ``runs``, for YouTube);
- or an answer of it the pass read from caracole's HTTP cache (``read_cached``, helpers/scenario.py), never the cache's
  seed alone;
- or one of the two other answers, named by the record's case in ``EXCEPTIONS`` with its reason: the site's own listing
  held in a local index (``INDEX``), or its robots.txt closing the address (``ROBOTS``).

A song's lyrics gone ``missing`` are laid at the door of the lyrics site that answered last. The marks are one table,
``MARKS``: a new site adds a line, and a mark the table doesn't know (a kv key with ``:checked:``, a ``*_checked_at``
column, a YouTube record's ``missing_at``) fails the test. Python alone: the phone replays the same records to the
byte, so it is held to the same.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

LOOKUP = Path(__file__).parent / "conformance" / "vectors" / "lookup"

# Each site's hosts, by which a request or a cached answer is the site's.
HOSTS = {
    "ug": ("ultimate-guitar.com",), "lacuerda": ("lacuerda.net",), "gtptabs": ("gtptabs.com",),
    "harptabs": ("harptabs.com",), "gametabs": ("gametabs.net",), "ireal": ("irealpro.com",),
    "lrclib": ("lrclib.net",), "megalobiz": ("megalobiz.com",), "azlyrics": ("azlyrics.com",),
}
LYRICS = ("lrclib", "megalobiz", "azlyrics")  # a song's lyrics missing: the site among them that answered last

# The marks: what a pass writes when a site answered a check or a miss, and the site it stands for.
KV_MARKS = {
    "ug:artist_page_checked:": "ug", "gtptabs:checked:": "gtptabs", "harptabs:checked:": "harptabs",
    "gametabs:checked:": "gametabs", "ireal:checked:": "ireal", "megalobiz:checked:": "megalobiz",
    "azlyrics:checked:": "azlyrics",
}
SONG_MARKS = {"ug_checked_at": "ug", "lacuerda_checked_at": "lacuerda"}
YOUTUBE = "youtube:"  # + song id: its record, whose missing_at is a search that found no video that fits
MARKS = {**{f"kv {k}": v for k, v in KV_MARKS.items()}, **{f"songs.{c}": v for c, v in SONG_MARKS.items()},
         "songs.lyrics_status missing": "lyrics", f"kv {YOUTUBE} missing_at": "youtube"}

# What looks like a mark, so that one the table doesn't know fails.
_KV_LIKE = re.compile(r":checked:")
_COLUMN_LIKE = re.compile(r"_checked_at$")

# The other two answers: (the record's file, the start of its case) → (which, why).
INDEX, ROBOTS = "the site's own listing in a local index", "its robots.txt closes the address"
EXCEPTIONS: dict[tuple[str, str], tuple[str, str]] = {
    ("harptabs.jsonl", "the stage: every candidate closed by robots.txt"): (
        ROBOTS, "harptabs.com's robots.txt closes /tab/*/edit, the one candidate's address: the miss its file's"),
}


def _records() -> list[tuple[str, dict[str, Any]]]:
    out = []
    for path in sorted(LOOKUP.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines()[1:]:
            record = json.loads(line)
            done = record.get("out") or record.get("after")
            if isinstance(done, dict) and "requests" in done:
                out.append((path.name, record))
    return out


def _marks(record: dict[str, Any]) -> list[tuple[str, str]]:
    """Each mark the record's pass wrote, ``(mark, site)``; a mark the table doesn't know is ``(mark, "")``."""
    done = record.get("out") or record["after"]
    found: list[tuple[str, str]] = []
    for key, value in (done.get("kv") or {}).items():
        if value is None:
            continue
        prefix = next((p for p in KV_MARKS if key.startswith(p)), None)
        if prefix is not None:
            found.append((f"kv {prefix}", KV_MARKS[prefix]))
        elif _KV_LIKE.search(key):
            found.append((f"kv {key}", ""))
        elif key.startswith(YOUTUBE) and key[len(YOUTUBE):].isdigit():
            if json.loads(value).get("missing_at") and not _youtube_missing_before(record, key):
                found.append((f"kv {YOUTUBE} missing_at", "youtube"))
    before = {row["row"]["id"]: row["row"] for row in record.get("fixture", []) if row.get("table") == "songs"}
    for row in (done.get("rows") or {}).get("songs", []):
        was = before.get(row["id"], {})
        for column, value in row.items():
            if not value or value == was.get(column):
                continue
            if column in SONG_MARKS:
                found.append((f"songs.{column}", SONG_MARKS[column]))
            elif _COLUMN_LIKE.search(column):
                found.append((f"songs.{column}", ""))
        if row.get("lyrics_status") == "missing" and was.get("lyrics_status") != "missing":
            found.append(("songs.lyrics_status missing", "lyrics"))
    return found


def _youtube_missing_before(record: dict[str, Any], key: str) -> bool:
    """Whether the record's fixture held that same missing_at already: no mark of this pass."""
    now = (record.get("out") or record["after"])["kv"][key]
    for row in record.get("fixture", []):
        if row.get("kv") == key:
            return json.loads(row.get("value") or "{}").get("missing_at") == json.loads(now).get("missing_at")
    return False


def _answered(record: dict[str, Any], site: str) -> list[str]:
    """What of ``site`` the record's pass read: its requests, and its answers read from the cache."""
    done = record.get("out") or record["after"]
    if site == "youtube":
        return [run["target"] for run in done.get("runs") or []]
    asked = [*done.get("requests", []), *done.get("read_cached", [])]
    return [said for said in asked if any(host in said.split("?", 1)[0] for host in HOSTS[site])]


def _last_lyrics_site(record: dict[str, Any]) -> str | None:
    """The lyrics site that answered last: a missing is laid at its door."""
    done = record.get("out") or record["after"]
    last = None
    for said in [*done.get("requests", []), *done.get("read_cached", [])]:
        for site in LYRICS:
            if any(host in said.split("?", 1)[0] for host in HOSTS[site]):
                last = site
    return last


def _excepted(name: str, record: dict[str, Any]) -> tuple[str, str] | None:
    return next((why for (file, case), why in EXCEPTIONS.items()
                 if file == name and record.get("case", "").startswith(case)), None)


def _unwitnessed() -> list[str]:
    found = []
    for name, record in _records():
        for mark, site in _marks(record):
            if not site:
                found.append(f"{name}: {record.get('case', '')}: {mark}, a mark the table doesn't know")
                continue
            if site == "lyrics":
                site = _last_lyrics_site(record) or "lyrics"
                witnessed = site != "lyrics"
            else:
                witnessed = bool(_answered(record, site))
            if not witnessed and _excepted(name, record) is None:
                found.append(f"{name}: {record.get('case', '')}: {mark} with no answer of {site}")
    return found


def test_every_check_or_miss_a_record_marks_has_its_sites_answer():
    assert _unwitnessed() == []


def test_the_marks_are_found_where_the_corpus_writes_them():
    # the test reads the corpus as it is: each mark of the table is met, so that a renamed one can't pass unseen
    seen = {mark for _, record in _records() for mark, _ in _marks(record)}
    assert set(MARKS) - {"kv ireal:checked:"} <= seen, sorted(set(MARKS) - seen)  # iReal Pro: the computer's alone


@pytest.mark.parametrize("key", list(EXCEPTIONS), ids=lambda k: f"{k[0]}: {k[1][:40]}")
def test_each_exception_names_a_record_that_marks_without_a_request(key):
    which, why = EXCEPTIONS[key]
    assert which in (INDEX, ROBOTS) and why
    records = [r for name, r in _records() if (name, r.get("case", "")) and name == key[0]
               and r.get("case", "").startswith(key[1])]
    assert records, f"no record {key}"
    for record in records:
        unasked = [mark for mark, site in _marks(record) if site and site != "lyrics" and not _answered(record, site)]
        assert unasked, f"{key}: every mark has its answer now: the exception goes"


def test_a_mark_with_no_answer_is_found():
    # the test's own sight: a record of a check marked with nothing asked, and one with its answer read from the cache
    unasked = {"case": "made up", "fixture": [], "out": {"requests": [], "kv": {"azlyrics:checked:1": "2026"},
                                                         "rows": {}}}
    assert [m for m, s in _marks(unasked) if not _answered(unasked, s)] == ["kv azlyrics:checked:"]
    cached = {**unasked, "out": {**unasked["out"], "read_cached": ["GET https://www.azlyrics.com/p/pomme.html"]}}
    assert all(_answered(cached, s) for _, s in _marks(cached))
    unknown = {**unasked, "out": {**unasked["out"], "kv": {"newsite:checked:1": "2026"}}}
    assert _marks(unknown) == [("kv newsite:checked:1", "")]
