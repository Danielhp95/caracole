"""The Journal's debugging files (web/debug_export.py) and their routes (web/journal_export_routes.py): the whole
Journal, and one request with what it asked, its song's records and what the indexes hold for it, on the fixed world
of tests/helpers/debug_world.py (the fetch that asked UG nothing, 2026-12-05)."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing

import pytest
from helpers import debug_world as world

from caracole.web.app import Request, WebApp
from caracole.web.debug_export import FORMAT, HOLDS, KNOWN_ROWS, PROVIDERS, SECRET_SAID, dumps

from test_web_app import ALLOWED, HOST, header


@pytest.fixture
def song_id(conn):
    made = world.build(conn)
    conn.commit()
    return made


@pytest.fixture
def served(cfg, conn, song_id):
    cfg.overrides_file.parent.mkdir(parents=True, exist_ok=True)
    cfg.overrides_file.write_text('[match]\n"Daði Freyr - Im Not Bitter" = "dadi-freyr/im-not-bitter"\n'
                                  '[artist_url]\n"Radiohead" = "https://www.ultimate-guitar.com/artist/radiohead_1234"\n',
                                  encoding="utf-8")
    return WebApp(cfg, world.queue_of(world.jobs(song_id)), allowed=ALLOWED, csrf=world.TOKEN)


def make(app, doc, *, token=world.TOKEN, **headers):
    sent = {"host": HOST, "content-type": "application/json", "sec-fetch-site": "same-origin",
            "origin": f"http://{HOST}", "x-caracole-form-token": token} | headers
    return app.handle(Request("POST", "/journal/export", sent, json.dumps(doc).encode("utf-8")))


def fetched(app, made):
    return app.handle(Request("GET", f"/api/journal/export?export={made['export']}",
                              {"host": HOST, "sec-fetch-site": "same-origin"}))


def file_of(app, doc):
    made = make(app, doc)
    assert made.status == 200, made.body
    answer = json.loads(made.body)
    got = fetched(app, answer)
    assert got.status == 200, got.body
    body = got.body if got.stream is None else got.stream.read()
    return answer, got, body


def test_one_requests_file_holds_what_it_asked_its_song_and_what_the_indexes_hold_for_it(served, song_id):
    answer, got, body = file_of(served, {"job": 2})
    assert answer["name"] == "caracole-request-2-2026-12-05.json" or answer["name"].startswith("caracole-request-2-")
    assert header(got, "content-type") == "application/json; charset=utf-8"
    assert "attachment" in header(got, "content-disposition") and answer["name"] in header(got, "content-disposition")
    doc = json.loads(body)
    assert list(doc) == ["format", "made", "side", "caracole", "app", "schema", "keys", "design", "sites", "library",
                         "request", "asks", "song", "known"]
    assert (doc["format"], doc["side"], doc["app"]) == (FORMAT, "computer", None)
    assert [s["site"] for s in doc["sites"]] == list(PROVIDERS)
    ug = doc["sites"][0]
    assert ug["health"]["strikes"] == 1 and ug["index"]["rows"] == 2
    assert doc["library"] == {"songs": 2, "status": {"found": 1, "wanted": 1}}
    request = doc["request"]
    assert request["asked"] == [{"command": "get", "options": {"progress": True, "ug": "dadi-freyr/im-not-bitter"},
                                 "words": ["Daði Freyr", "Im Not Bitter"]}]
    assert request["journal"]["says"]["text"] and request["journal"]["output"]["steps"][0]["lines"][-1] == \
        "Done in 0.5 s: 1 ask (LRCLIB 1)."
    # "asks: LRCLIB 1, Ultimate Guitar 0": the one look that settles "it didn't fetch"
    assert doc["asks"]["said"] is True and doc["asks"]["count"] == {"lrclib": {"sent": 1, "cached": 0},
                                                                     "megalobiz": {"sent": 0, "cached": 1}}
    song = doc["song"]
    assert song["row"]["match_step"] == "override" and song["row"]["ug_checked_at"] == world.STAMP
    assert song["kv"] == {f"megalobiz:checked:{song_id}": world.STAMP,
                          f"ug:artist_page_checked:{song_id}": world.STAMP}  # never another song's
    assert song["overrides"] == {"match": "dadi-freyr/im-not-bitter"}
    known = doc["known"]
    assert known["keys"]["artists"] == ["dadi-freyr"] and known["keys"]["songs"] == ["im-not-bitter"]
    tables = known["tables"]
    assert tables["ug_index"]["rows"] == [] and tables["ug_index"]["read_by"] == "fetch"
    assert [r["tab_id"] for r in tables["ug_artist_tabs"]["rows"]] == [3756575, 5160763]
    assert {r["page"] for r in tables["ug_artist_tabs"]["rows"]} == {world.PAGE}
    assert [r["artist_id"] for r in tables["ug_directory"]["rows"]] == [530789]
    assert [r["title"] for r in tables["ireal_charts"]["rows"]] == ["Im Not Bitter"]
    assert known["artist_url"] == {"learned": {}, "overrides": {}}


def test_the_whole_journals_file_holds_every_request_newest_first_with_what_each_asked(served):
    answer, _, body = file_of(served, {})
    assert answer["name"].startswith("caracole-journal-") and answer["size"] == len(body)
    doc = json.loads(body)
    assert list(doc) == ["format", "made", "side", "caracole", "app", "schema", "keys", "design", "sites", "library",
                         "requests"]
    assert [(r["request"]["id"], r["request"]["kind"]) for r in doc["requests"]] == [(2, "get"), (1, "add")]
    lookup, add = doc["requests"]
    assert [a["site"] for a in lookup["asks"]["each"]] == ["lrclib", "megalobiz"]
    assert add["asks"] == {"said": False, "count": {}, "each": [], "dropped": 0}  # made before they were kept
    assert set(lookup) == {"request", "asks"}  # its song and the indexes in a request's own file alone


def test_a_file_holds_no_secret_neither_the_form_token_nor_a_header(served):
    for doc in ({}, {"job": 2}):
        _, _, body = file_of(served, doc)
        text = body.decode("utf-8")
        assert world.TOKEN not in text and "Authorization" not in text and "Cookie" not in text
        assert f"form token {SECRET_SAID}" in text


def test_the_phones_file_leaves_the_computers_address_out_too():
    assert dumps({"said": [f"Synced at {world.COMPUTER}", {world.COMPUTER: 1}]}, [world.COMPUTER, ""]) == (
        '{\n "said": [\n  "Synced at [left out]",\n  {\n   "[left out]": 1\n  }\n ]\n}\n').encode("utf-8")


def test_making_a_file_writes_nothing_and_asks_no_site(served, cfg, monkeypatch):
    from caracole.commands import _common

    monkeypatch.setattr(_common, "transport_for", lambda provider: pytest.fail(f"{provider} was asked"))
    with closing(sqlite3.connect(cfg.db_path)) as conn:
        before = conn.iterdump()
        before = list(before)
    file_of(served, {"job": 2})
    file_of(served, {})
    with closing(sqlite3.connect(cfg.db_path)) as conn:
        assert list(conn.iterdump()) == before


def test_a_file_is_sent_once_and_one_never_made_is_404(served):
    made = json.loads(make(served, {"job": 2}).body)
    assert fetched(served, made).status == 200
    assert fetched(served, made).status == 404
    assert fetched(served, {"export": "0" * 16}).status == 404


def test_a_head_is_refused_and_leaves_the_file_for_its_one_get(served):
    # Something that asks HEAD before GET (a download manager, a link checker) would spend the file's one download,
    # as the sync's export and the index copy refuse it.
    made = json.loads(make(served, {"job": 2}).body)
    head = served.handle(Request("HEAD", f"/api/journal/export?export={made['export']}",
                                 {"host": HOST, "sec-fetch-site": "same-origin"}))
    assert head.status == 405 and header(head, "Allow") == "GET"
    assert fetched(served, made).status == 200


def test_a_request_the_journal_doesnt_hold_is_404_and_a_job_that_isnt_a_number_400(served):
    assert make(served, {"job": 99}).status == 404
    assert make(served, {"job": "2"}).status == 400


def test_the_routes_are_the_page_scripts_alone(served):
    assert make(served, {}, token="another").status == 403
    assert make(served, {}, **{"sec-fetch-site": "cross-site", "origin": "https://evil.example"}).status == 403
    made = json.loads(make(served, {}).body)
    got = served.handle(Request("GET", f"/api/journal/export?export={made['export']}",
                                {"host": HOST, "sec-fetch-site": "cross-site"}))
    assert got.status == 403


def test_a_table_past_its_rows_says_it_was_cut(served, conn):
    conn.executemany("INSERT INTO ug_index (tab_id, artist_key, song_key, type, sitemap, first_seen, path) "
                     "VALUES (?, 'dadi-freyr', ?, 'Chords', 's.xml', '2026-10-01T00:00:00Z', ?)",
                     [(9_000_000 + n, f"song-{n}", f"dadi-freyr/song-{n}-chords-{n}") for n in range(KNOWN_ROWS + 1)])
    conn.commit()
    _, _, body = file_of(served, {"job": 2})
    artist = json.loads(body)["known"]["tables"]["ug_index of the artist"]
    assert len(artist["rows"]) == KNOWN_ROWS and artist["more"] is True


def test_the_words_beside_the_actions_say_what_a_file_holds():
    assert HOLDS == ("Your songs' names, the sites' addresses asked and this device's records of them. "
                     "No password or token.")


def test_a_request_whose_key_has_a_prefix_names_its_song_though_it_ended_before_saying_its_id(conn, song_id):
    from caracole.web.debug_export import song_row
    from caracole.web.history import _job

    row = song_row(conn, _job(world.sheet_job()))
    assert row is not None and row["id"] == song_id
