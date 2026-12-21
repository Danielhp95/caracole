"""The Journal's debugging files (web/debug_export.py), for the phone: what android/server's ``DebugExport`` builds to
the byte (``DebugExportReplay``, ``DebugExportTest``).

``vectors/web/debug_export.jsonl``, a record a file, each for the fixed world of tests/helpers/debug_world.py:

- ``{"fn": "journal_file" | "request_file", "case", "fixture", "made", "side", "caracole", "app", "on", "jobs",
  "entries", "job", "overrides", "artist_urls", "secrets", "out"}``:
  - ``fixture``: the database (helpers.corpus ``dump_fixture``), which Kotlin's ``Fixtures.load`` replays;
  - ``made``: when the file is made (``stamps.stamp``), the sites' hour and day counted to it;
  - ``side``, ``caracole`` and ``app``: the head's, as the route gives them (the phone's app its versionName);
  - ``on``: each provider's switch (config's ``enabled``);
  - ``jobs``: the Journal's requests, newest first, each its line as history.py writes it (JSON text, read by
    ``JobHistory.jobOf``);
  - ``entries``: each request as the Journal draws it, by id (feed.py's, its Output whole), JSON text, kept in its
    own key order;
  - ``job``: the request of a ``request_file`` (null for the whole Journal's);
  - ``overrides`` (JSON text, in its own order) and ``artist_urls``: overrides.toml's entries about the song
    (``overrides.song_entries``) and its ``[artist_url]`` entries by key, as the route reads them;
  - ``secrets``: what the file must not hold (the form token; the phone's the computer's address too);
  - ``out``: the file's text, ``debug_export.dumps``'.

Regenerate with ``CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_debug_export.py`` after a
change to debug_export.py, feed.py's entries, history.py's lines or the world.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from helpers import debug_world as world
from helpers.corpus import VECTORS, check, dump_fixture, jsonl
from helpers.zones import local_zone

from caracole.web import debug_export as export
from caracole.web.feed import feed
from caracole.web.history import _job
from caracole.web.outcome import outcome
from caracole.web.status import job_line

# The caracole the files name: a fixed one, so that a release rewrites no vector.
VERSION = "1.1.0"
MADE_BY = "tests/test_conformance_debug_export.py"
DEBUG_EXPORT = VECTORS / "web" / "debug_export.jsonl"
APP = "1.0.1 (12)"  # the phone app's whole versionName, as its head says it


def entries_of(lines: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    """Each request as the Journal draws it, its Output whole, at ``world.NOW`` in UTC."""
    jobs = [_job(line) for line in lines]
    said = {job.id: job_line(job, None) for job in jobs}
    with local_zone("UTC"):
        drawn = feed(jobs, said, outcomes={job.id: outcome(job, said[job.id]) for job in jobs if not job.active},
                     opened={job.id for job in jobs}, now=world.NOW)
    return export.entries(drawn)


def built(conn, fn: str, *, side: str, job: int | None, secrets: list[str], sheet: bool = False) -> dict[str, Any]:
    """A record: the world's database, the inputs the route gives, and the file it makes; ``sheet``: the Journal holds
    a sheet from YouTube too, newest, whose key names its song after a prefix and which said no song id."""
    lines = ([world.sheet_job()] if sheet else []) + world.jobs(world.build(conn))
    conn.commit()
    drawn = entries_of(lines)
    jobs = [_job(line) for line in lines]
    on = {name: name not in ("gametabs", "tidal") for name in export.PROVIDERS}
    top = export.head(conn, made=world.NOW, side=side, caracole=VERSION, app=APP if side == "phone" else None)
    sites = export.sites(conn, on.__getitem__, world.NOW)
    books = export.library(conn)
    if job is None:
        doc = export.journal_file(top, sites, books, [(j, export.kind_of(j), drawn.get(j.id)) for j in jobs])
    else:
        one = next(j for j in jobs if j.id == job)
        row = export.song_row(conn, one)
        doc = export.request_file(top, sites, books, one, export.kind_of(one), drawn.get(one.id),
                                  export.song(conn, row, world.OVERRIDES),
                                  export.known(conn, row, world.ARTIST_URLS))
    return {"fn": fn, "case": f"{fn} on the {side}" + (", a sheet's" if sheet else ""), "fixture": dump_fixture(conn), "made": "2026-12-05T17:40:00Z",
            "side": side, "caracole": VERSION, "app": APP if side == "phone" else None, "on": on,
            "jobs": [json.dumps(line, ensure_ascii=False, separators=(",", ":")) for line in lines],
            "entries": {str(k): json.dumps(v, ensure_ascii=False) for k, v in drawn.items()}, "job": job,
            "overrides": json.dumps(world.OVERRIDES, ensure_ascii=False), "artist_urls": world.ARTIST_URLS,
            "secrets": secrets, "out": export.dumps(doc, secrets).decode("utf-8")}


CASES = (("journal_file", "computer", None, [world.TOKEN]), ("request_file", "computer", 2, [world.TOKEN]),
         ("request_file", "phone", 2, [world.TOKEN, world.COMPUTER]), ("request_file", "computer", 3, [world.TOKEN]))


@pytest.fixture
def records(tmp_path):
    from caracole import db

    made = []
    for n, (fn, side, job, secrets) in enumerate(CASES):
        conn = db.connect(tmp_path / f"world-{n}.sqlite")
        try:
            made.append(built(conn, fn, side=side, job=job, secrets=secrets, sheet=job == 3))
        finally:
            conn.close()
    return made


def test_the_debug_export_corpus(records):
    check(DEBUG_EXPORT, jsonl(records, corpus="web/debug_export", made_by=MADE_BY))


def test_each_file_holds_no_secret_and_the_phones_says_its_side_and_app(records):
    for record in records:
        for secret in record["secrets"]:
            assert secret not in record["out"], record["case"]
        assert export.SECRET_SAID in record["out"]
    phone = json.loads(records[2]["out"])
    assert (phone["side"], phone["app"]) == ("phone", APP)
    assert json.loads(records[1]["out"])["known"]["tables"]["ug_directory"]["rows"][0]["artist_id"] == 530789


def test_a_sheets_request_names_its_song_by_the_key_after_its_prefix(records):
    sheet = json.loads(records[3]["out"])
    assert sheet["request"]["id"] == 3 and sheet["song"] is not None
    assert sheet["song"]["row"]["key"] == "dadi-freyr/im-not-bitter"
