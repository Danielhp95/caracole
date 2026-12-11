"""peer_sync.py: a library cut into units, each unit's digest, two libraries compared, three ways once they synced,
and each unit taken from the other (FORMAT 3: the peer's names as written, its folders, whole or not at all)."""

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import PurePosixPath

import httpx
import pytest
from conftest import add_song
from helpers.peer_libraries import WHEN, Library, dense, rich

from caracole import index_transfer
from caracole import peer_sync as sync
from caracole.db import kv_get, kv_set, kv_set_json
from caracole.library import keep_file, song_dir
from caracole.overrides import Overrides, add_block, add_version, load_overrides
from caracole.songbook import Songbook, SongbookSong, songbooks_file
from caracole.songs import find_song, mark_removed, removed_song
from caracole.todo import write_pages
from caracole.versions import upsert_version
from caracole.viewer.version import Setting
from caracole.wanted import append_wanted, sync_wanted

NOW = "2026-10-31T00:00:00Z"


def units(conn, overrides=None, books=()):
    from caracole.overrides import Overrides

    return sync.library_state(conn, overrides or Overrides(), books)


def a_kept_song(conn, lib, artist="Radiohead", title="Creep", sheet=b"[Am]Creep"):
    song = add_song(conn, artist, title)
    vid = upsert_version(conn, provider="ug", tab_id="101", song_id=song.id, slot="sheet", kind="chords",
                         rating=4.5, votes=10, version=1, label=None, url="https://u/101", raw={}, now=NOW)
    keep_file(conn, lib, song=song, version_id=vid, name="sheet.txt", data=sheet, rank=1)
    return song


def test_a_library_is_its_songs_removals_songbooks_and_the_entries_about_artists_and_tabs(tmp_path, conn):
    song = add_song(conn, "Radiohead", "Creep")
    gone = add_song(conn, "Oasis", "Wonderwall")
    mark_removed(conn, gone, NOW)
    conn.execute("DELETE FROM songs WHERE id = ?", (gone.id,))
    path = tmp_path / "overrides.toml"
    add_block(path, 4242)
    books = [Songbook("Campfire", ("Radiohead - Creep",))]
    found = units(conn, load_overrides(path), books)
    assert sorted(found) == sorted([f"song/{song.key}", f"removed/{gone.key}", "songbook/campfire", "block/4242"])
    assert found[f"song/{song.key}"].label == "Radiohead - Creep"
    assert found["songbook/campfire"].label == "songbook Campfire"
    assert found[f"removed/{gone.key}"].label == "Oasis - Wonderwall (removed)"


def test_a_songs_digest_moves_with_its_chords_its_kept_files_and_its_own_version_and_nothing_else(tmp_path, conn):
    lib = tmp_path / "lib"
    song = a_kept_song(conn, lib)
    unit = f"song/{song.key}"
    before = units(conn)[unit].digest
    assert units(conn)[unit].digest == before  # the same library, the same digest

    # What caracole makes of it, and what a lookup would find again, are no part of it.
    kv_set(conn, f"render:files:{song.id}", '{"sheet.html": {"sha256": "x", "size": 1}}')
    conn.execute("UPDATE songs SET ug_checked_at = ?, lacuerda_checked_at = ? WHERE id = ?", (NOW, NOW, song.id))
    assert units(conn)[unit].digest == before

    # Make this my version: an overrides.toml entry about the song.
    path = tmp_path / "overrides.toml"
    add_version(path, "Radiohead - Creep", "key=Gm&capo=0")
    mine = units(conn, load_overrides(path))[unit].digest
    assert mine != before

    # Another sheet kept: its file's hash.
    keep_file(conn, lib, song=song, version_id=conn.execute("SELECT id FROM versions").fetchone()[0],
              name="sheet.txt", data=b"[G]Creep", rank=1)
    assert units(conn, load_overrides(path))[unit].digest != mine


def test_a_songbooks_digest_is_its_songs_in_order_with_their_settings():
    one = sync.songbook_value(Songbook("Campfire", ("A - B", "C - D")))
    assert sync.digest_of(one) != sync.digest_of(sync.songbook_value(Songbook("Campfire", ("C - D", "A - B"))))
    set_ = Songbook("Campfire", (SongbookSong("A - B", Setting(key="G", capo=2)), "C - D"))
    assert sync.songbook_value(set_)["songs"][0] == ["A - B", {"key": "G", "capo": 2}]


def u(unit_id, digest):
    return sync.Unit(unit_id, unit_id.partition("/")[2], digest)


def by_id(found):
    return {d.id: d.proposal for d in found}


def test_never_synced_a_unit_on_one_side_alone_is_that_sides_and_one_on_both_that_differs_a_conflict():
    mine = {"song/a": u("song/a", "1"), "song/b": u("song/b", "2"), "song/same": u("song/same", "3")}
    theirs = {"song/c": u("song/c", "4"), "song/b": u("song/b", "5"), "song/same": u("song/same", "3")}
    assert by_id(sync.compare(mine, theirs, None)) == {"song/a": sync.MINE, "song/b": sync.CONFLICT,
                                                       "song/c": sync.THEIRS}


def test_once_synced_a_unit_one_side_changed_is_that_sides_and_one_both_changed_differently_a_conflict():
    base = {"song/kept": "0", "song/here": "0", "song/there": "0", "song/both": "0", "song/same": "0",
            "song/gone-here": "0"}
    mine = {"song/kept": u("song/kept", "0"), "song/here": u("song/here", "1"), "song/there": u("song/there", "0"),
            "song/both": u("song/both", "1"), "song/same": u("song/same", "9"), "song/new-here": u("song/new-here", "1")}
    theirs = {"song/kept": u("song/kept", "0"), "song/here": u("song/here", "0"),
              "song/there": u("song/there", "2"), "song/both": u("song/both", "2"), "song/same": u("song/same", "9"),
              "song/gone-here": u("song/gone-here", "0"), "song/new-there": u("song/new-there", "2")}
    found = sync.compare(mine, theirs, base)
    assert by_id(found) == {"song/here": sync.MINE, "song/there": sync.THEIRS, "song/both": sync.CONFLICT,
                            "song/new-here": sync.MINE, "song/new-there": sync.THEIRS, "song/gone-here": sync.MINE}
    why = {d.id: d.why for d in found}
    assert why["song/gone-here"] == "gone here since the last sync"
    assert why["song/new-there"] == "new there since the last sync"
    assert why["song/there"] == "changed there since the last sync"


def test_the_differences_come_songs_first_by_their_label():
    mine = {"songbook/x": sync.Unit("songbook/x", "the songbook X", "1"),
            "song/b": sync.Unit("song/b", "Beta - Song", "1"), "song/a": sync.Unit("song/a", "alpha - Song", "1")}
    assert [d.id for d in sync.compare(mine, {}, None)] == ["song/a", "song/b", "songbook/x"]


def test_every_database_has_an_id_and_a_copy_can_be_given_another(conn):
    made = sync.own_id(conn)
    assert made and sync.make_id(conn) == made == kv_get(conn, sync.ID_KEY)  # schema 15 made it
    kv_set_json(conn, sync.BASE_KEY + "peer", {"format": sync.FORMAT, "units": {"song/a": ["1", NOW]}})
    assert sync.base_of(conn, "peer") == {"song/a": ("1", NOW)}
    other = sync.new_id(conn)
    assert other != made and sync.own_id(conn) == other and sync.base_of(conn, "peer") is None


def test_the_later_agreement_of_the_two_sides_is_the_base():
    mine = {"song/a": ("1", "2026-10-30T00:00:00Z"), "song/b": ("1", "2026-10-31T00:00:00Z")}
    theirs = {"song/a": ("2", "2026-10-31T00:00:00Z"), "song/b": ("3", "2026-10-29T00:00:00Z"),
              "song/c": (None, "2026-10-29T00:00:00Z")}
    assert sync.merged_base(mine, theirs) == {"song/a": "2", "song/b": "1", "song/c": None}
    assert sync.merged_base(None, None) is None and sync.merged_base(None, {}) == {}


def test_a_unit_one_side_pushed_to_the_other_is_synced_whichever_side_pulled():
    # Here changed a song and there took it: there's agreement is the later. Then there changes it again.
    base = sync.merged_base({"song/a": ("old", "2026-10-01T00:00:00Z")}, {"song/a": ("new", "2026-10-02T00:00:00Z")})
    found = sync.compare({"song/a": u("song/a", "new")}, {"song/a": u("song/a", "newer")}, base)
    assert by_id(found) == {"song/a": sync.THEIRS}


def test_an_agreement_keeps_what_the_two_hold_the_same_and_what_both_lack(conn):
    kv_set_json(conn, sync.BASE_KEY + "p", {"format": sync.FORMAT,
                                            "units": {"song/gone": ["x", "2026-10-01T00:00:00Z"],
                                                      "song/differs": ["y", "2026-10-01T00:00:00Z"]}})
    mine = {"song/same": u("song/same", "1"), "song/differs": u("song/differs", "2")}
    theirs = {"song/same": u("song/same", "1"), "song/differs": u("song/differs", "3")}
    assert sync.record_agreement(conn, "p", mine, theirs, NOW) == 1
    assert sync.base_of(conn, "p") == {"song/same": ("1", NOW), "song/gone": (None, NOW),
                                       "song/differs": ("y", "2026-10-01T00:00:00Z")}


def test_a_conflict_is_settled_as_chosen_else_as_preferred_else_left():
    found = [sync.Difference("song/a", "A", None, None, sync.MINE, ""),
             sync.Difference("song/b", "B", None, None, sync.THEIRS, ""),
             sync.Difference("song/c", "C", None, None, sync.CONFLICT, ""),
             sync.Difference("song/d", "D", None, None, sync.CONFLICT, "")]
    here, there = sync.decide(found)
    assert [d.id for d in here] == ["song/b"] and [d.id for d in there] == ["song/a"]
    here, there = sync.decide(found, sync.THEIRS, lambda d: sync.MINE if d.id == "song/c" else None)
    assert [d.id for d in here] == ["song/b", "song/d"] and [d.id for d in there] == ["song/a", "song/c"]


def test_the_state_document_reads_back_as_it_was_written():
    found = {"song/a": sync.Unit("song/a", "A - B", "d1")}
    doc = sync.state_document(None, "0.1.0", "Tabs", found, {"song/a": ("d1", NOW)}, now=NOW,
                              indexes={"ug": "2026-10-30T03:30:00Z"})
    assert doc["format"] == 3 and doc["now"] == NOW and doc["indexes"] == {"ug": "2026-10-30T03:30:00Z"}
    state = sync.read_state_document(json.loads(json.dumps(doc)))
    assert (state.server, state.version, state.name, state.units, state.base, state.now, state.indexes) == (
        None, "0.1.0", "Tabs", found, {"song/a": ("d1", NOW)}, NOW, {"ug": "2026-10-30T03:30:00Z"})
    # What a reader doesn't know it ignores: a later caracole's cooldowns, an index it never heard of.
    later = {**doc, "cooldowns": {"ug": NOW}, "indexes": {"ug": "2026-10-30T03:30:00Z", "x": 5}}
    assert sync.read_state_document(later).indexes == {"ug": "2026-10-30T03:30:00Z"}  # a stamp, or not read
    assert sync.read_state_document(later).units == found
    for broken in ({}, {"format": 1, "units": {}}, {"format": 2, "units": {}},
                   {"format": 3, "server": "", "units": {}},
                   {"format": 3, "units": {"no-slash": {"label": "x", "digest": "y"}}},
                   {"format": 3, "units": {"song/a": {"label": "x"}}}):
        with pytest.raises(sync.StateError):
            sync.read_state_document(broken)


def test_the_state_says_when_it_was_made_by_this_sides_clock():
    doc = sync.state_document("abc", "0.1.0", "Tabs", {})
    assert sync.read_state_document(doc).now == doc["now"]
    assert len(doc["now"]) == 20 and doc["now"].endswith("Z") and doc["indexes"] == {}


def test_the_state_says_its_databases_schema_and_a_reader_takes_an_integer_alone():
    from caracole import db

    doc = sync.state_document("abc", "0.1.0", "Tabs", {})
    assert list(doc)[:5] == ["format", "server", "caracole", "schema", "name"]  # who this side is
    assert doc["schema"] == db.SCHEMA_VERSION
    assert sync.read_state_document(json.loads(json.dumps(doc))).schema == db.SCHEMA_VERSION
    # A caracole older than the member says none; any other value is none too, never a schema guessed.
    older = {k: v for k, v in doc.items() if k != "schema"}
    assert sync.read_state_document(older).schema is None
    for said in (None, "17", 17.0, True, [17]):
        assert sync.read_state_document({**doc, "schema": said}).schema is None, said


@pytest.mark.parametrize(("typed", "address"), [
    ("192.168.1.20:8737", "http://192.168.1.20:8737"),
    ("http://phone.lan:8737/", "http://phone.lan:8737"),
    ("https://[fd7a:115c::1]:8737", "https://[fd7a:115c::1]:8737"),
])
def test_an_address_typed_is_asked_as_http_with_no_trailing_slash(typed, address):
    assert sync.peer_address(typed) == address


@pytest.mark.parametrize("typed", ["ftp://phone", "http://", "phone:port", "http://phone/?q=1"])
def test_an_address_that_isnt_a_caracole_serves_is_refused(typed):
    with pytest.raises(sync.PeerError):
        sync.peer_address(typed)


def read(address, transport):
    with sync.Peer(address, transport=transport) as peer:
        return peer.state("me")


def test_the_peer_is_asked_once_and_what_it_answers_otherwise_is_said():
    asked = []

    def answer(status, body):
        def handler(request):
            asked.append(str(request.url))
            return httpx.Response(status, **body)
        return httpx.MockTransport(handler)

    doc = sync.state_document("abc", "0.1.0", "Phone", {"song/a": sync.Unit("song/a", "A - B", "d")})
    assert read("http://phone:8737", answer(200, {"json": doc})).server == "abc"
    assert asked == ["http://phone:8737/api/peer/state?peer=me"]
    with pytest.raises(sync.PeerError, match="not as a caracole that syncs"):
        read("http://phone:8737", answer(404, {"text": "nope"}))
    with pytest.raises(sync.PeerError, match="answered 503: Can't read overrides.toml"):
        read("http://phone:8737", answer(503, {"json": {"error": "Can't read overrides.toml"}}))
    with pytest.raises(sync.PeerError, match="not a caracole sync state"):
        read("http://phone:8737", answer(200, {"json": {"format": 99}}))

    def refused(request):
        raise httpx.ConnectError("refused")
    with pytest.raises(sync.PeerError, match="No answer at http://phone:8737"):
        read("http://phone:8737", httpx.MockTransport(refused))


@pytest.mark.parametrize("typed", ["192.168.1.20\t:8737", "\U0001f4f1.local:8737", "x" * 64 + ".local:8737"])
def test_an_address_httpx_cant_ask_is_refused_in_words_never_a_bug(typed):
    # A tab pasted inside it, a name IDNA refuses (httpx.InvalidURL, no httpx.HTTPError), a label over 63 characters
    # (the UnicodeError socket.getaddrinfo raises encoding it): peer_address lets each through, the request refuses.
    def lookup(request):  # the name looked up, as httpx's real transport does through socket.getaddrinfo
        request.url.host.encode("idna")
        return httpx.Response(500)

    address = sync.peer_address(typed)
    with pytest.raises(sync.NotAnAddress, match="isn't an address we can ask"):
        read(address, httpx.MockTransport(lookup))
    with sync.Peer(address, transport=httpx.MockTransport(lookup)) as peer, \
            pytest.raises(sync.NotAnAddress, match="isn't an address we can ask"):
        peer.ask_to_pull("http://desk:8737", [("song/a", None, None)], "tok")


def test_a_unit_id_httpx_cant_send_is_said_as_the_units_never_the_addresss():
    # A unit id holding a lone surrogate (what the other side's state named) can't go into the URL: a PeerError of
    # its own naming what couldn't be asked, never a traceback and never "isn't an address we can ask".
    asked = []

    def answer(request):
        asked.append(request.url)
        return httpx.Response(404)

    with sync.Peer("http://phone:8737", transport=httpx.MockTransport(answer)) as peer:
        with pytest.raises(sync.PeerError, match="Couldn't ask http://phone:8737 for /api/peer/unit") as e:
            peer.unit("song/\ud800x")
        assert not isinstance(e.value, sync.NotAnAddress) and "address" not in str(e.value)
        assert peer.unit("song/a") is None  # the address itself asks well
    assert len(asked) == 1


def test_a_peer_whose_songs_are_keyed_by_other_rules_is_refused_as_its_state_is_read_and_one_saying_none_is_not():
    from caracole import normalize

    doc = sync.state_document("abc", "0.1.0", "Phone", {"song/a": sync.Unit("song/a", "A - B", "d")})
    assert doc["key_version"] == normalize.KEY_VERSION

    def answering(state):
        return httpx.MockTransport(lambda request: httpx.Response(200, json=state))

    older = {k: v for k, v in doc.items() if k != "key_version"}  # a caracole before the member says none
    for state in (doc, older, doc | {"key_version": None}):
        assert read("http://phone:8737", answering(state)).units == {"song/a": sync.Unit("song/a", "A - B", "d")}
    assert sync.read_state_document(older).key_version is None
    for other in (normalize.KEY_VERSION + 1, normalize.KEY_VERSION - 1, str(normalize.KEY_VERSION), [2], {}):
        assert sync.read_state_document(doc | {"key_version": other}).key_version == other  # read as it says it
        with pytest.raises(sync.OtherKeys) as refused:
            read("http://phone:8737", answering(doc | {"key_version": other}))
        assert str(refused.value) == sync.OTHER_KEYS and isinstance(refused.value, sync.PeerError)


# --- FORMAT 3 --------------------------------------------------------------------------------------------------


def test_a_stored_base_is_tagged_with_its_format_and_an_untagged_one_reads_as_none(conn):
    mine, theirs = {"song/a": u("song/a", "1")}, {"song/a": u("song/a", "1")}
    assert sync.record_agreement(conn, "p", mine, theirs, NOW) == 1
    assert kv_get(conn, sync.BASE_KEY + "p") == '{"format": 3, "units": {"song/a": ["1", "%s"]}}' % NOW
    assert sync.base_of(conn, "p") == {"song/a": ("1", NOW)}
    # A base of an earlier format (FORMAT 1's, untagged; FORMAT 2's, whose digests hashed UG's ratings) is no base:
    # the next sync compares as a first one (no translation).
    for stored in ({"song/a": ["1", NOW]}, {"format": 1, "units": {"song/a": ["1", NOW]}},
                   {"format": 2, "units": {"song/a": ["1", NOW]}}, ["song/a"], "x"):
        kv_set_json(conn, sync.BASE_KEY + "old", stored)
        assert sync.base_of(conn, "old") is None
    assert sync.record_agreement(conn, "old", {}, {"song/b": u("song/b", "2")}, NOW) == 0
    assert sync.base_of(conn, "old") == {}


def test_a_versions_raw_and_the_lyrics_are_hashed_as_canonical_json(tmp_path):
    from caracole import canonical

    one, two = Library(tmp_path / "one"), Library(tmp_path / "two")
    for lib, raw, lyrics in ((one, '{"rating": 4.50, "b": [1, 2]}', '{"plain": "la", "synced": null}'),
                             (two, '{"b":[1,2],"rating":4.5}', '{\n "synced": null,\n "plain": "la"\n}')):
        song = lib.song("Radiohead", "Creep", lyrics=None)
        lib.conn.execute("UPDATE versions SET raw = ?", (raw,))
        lib.conn.execute("UPDATE songs SET lyrics_json = ? WHERE id = ?", (lyrics, song.id))
    assert one.digests() == two.digests()
    value = sync.unit_value(one.conn, one.overrides(), one.books(), "song/radiohead/creep")
    assert value["versions"][0]["raw"] == canonical.stored_hash('{"b": [1, 2]}')  # UG's: its rating left out
    assert value["lyrics"][1] == canonical.stored_hash('{"plain": "la", "synced": null}')


def test_a_ug_versions_ratings_and_votes_are_no_part_of_its_unit_and_another_sites_are(tmp_path):
    """UG's tab page gives a tab's rating and votes as they are the day it is read, so two caracoles that read one
    tab on two days hold one version: its raw record is hashed without them (FORMAT 3), and with everything else."""
    from caracole import canonical

    libs = [Library(tmp_path / name) for name in ("one", "two", "three", "four")]
    raws = ['{"id": 101, "rating": 4.5, "votes": 10, "content": "x"}',
            '{"votes": 12, "content": "x", "id": 101, "rating": 4.71}',
            '{"id": 101, "rating": 4.5, "votes": 10, "content": "y"}',
            '{"id": 101, "content": "x"}']
    for lib, raw in zip(libs, raws):
        lib.song("Radiohead", "Creep", lyrics=None)
        lib.conn.execute("UPDATE versions SET raw = ?", (raw,))
    one, two, three, four = (lib.digests() for lib in libs)
    assert one == two == four  # its ratings and votes, there or not, are no part of it
    assert one != three  # anything else is
    value = sync.unit_value(libs[0].conn, libs[0].overrides(), libs[0].books(), "song/radiohead/creep")
    assert value["versions"][0]["raw"] == canonical.stored_hash('{"id": 101, "content": "x"}')
    # Of another site's, every member counts; and of UG's, a rating within one, or a raw that holds no object.
    for provider, raw, kept in (("lacuerda", '{"rating": 4.5, "votes": 10}', '{"rating": 4.5, "votes": 10}'),
                                ("ug", '{"meta": {"rating": 4.5}, "votes": 1}', '{"meta": {"rating": 4.5}}'),
                                ("ug", '[{"rating": 4.5}]', '[{"rating": 4.5}]'), ("ug", "not json", "not json")):
        libs[0].conn.execute("UPDATE versions SET provider = ?, raw = ?", (provider, raw))
        value = sync.unit_value(libs[0].conn, libs[0].overrides(), libs[0].books(), "song/radiohead/creep")
        assert value["versions"][0]["raw"] == canonical.stored_hash(kept), (provider, raw)
        doc = libs[0].document("song/radiohead/creep")
        assert sync.value_of_document("song/radiohead/creep", doc["unit"]) == value
    for lib in libs:
        lib.close()


def test_what_a_ugs_raw_record_hashes_without_is_what_its_kept_json_leaves_out():
    # A unit hashes each kept file's bytes: the version's JSON kept beside a UG sheet leaves out what the raw record's
    # hash does, or a tab read on two days would differ still (test_fetch.py's two days).
    from caracole.ug.fetch import KEPT_WITHOUT

    assert tuple(sync.VOLATILE_RAW["ug"]) == KEPT_WITHOUT


# --- a unit's value, from the library and from its document alone ------------------------------------------------


@pytest.fixture
def libraries(tmp_path):
    made = []

    def make(name):
        lib = Library(tmp_path / name)
        made.append(lib)
        return lib

    yield make
    for lib in made:
        lib.close()


def test_a_units_value_read_from_its_document_alone_is_the_value_its_digest_is_of(libraries):
    full, filled, plain = libraries("full"), libraries("filled"), libraries("plain")
    rich(full)
    dense(filled)
    plain.song("Soda Stereo", "De Música Ligera", sheet=None, lyrics=None)
    plain.removed("Oasis", "Wonderwall")
    kinds = set()
    for lib in (full, filled, plain):
        units = lib.units()
        for unit_id, unit in units.items():
            kinds.add(unit.kind)
            value = sync.unit_value(lib.conn, lib.overrides(), lib.books(), unit_id)
            doc = lib.document(unit_id)
            assert doc["digest"] == unit.digest == sync.digest_of(value), unit_id
            assert sync.value_of_document(unit_id, doc["unit"]) == value, unit_id
    assert kinds == {"song", "removed", "songbook", "alias", "artist_url", "block"}
    assert sync.value_of_document("song/x/y", None) is None
    with pytest.raises(sync.UnitError):
        sync.value_of_document("song/x/y", {"names": {}})
    with pytest.raises(sync.UnitError):
        sync.value_of_document("nonsense/x", {})


# --- taking units ------------------------------------------------------------------------------------------------


def test_a_take_writes_the_peers_names_as_written_and_both_sides_then_agree(libraries):
    here, there = libraries("here"), libraries("there")
    mine = here.song("radiohead", "creep", sheet=b"[Am]Creep")
    theirs = there.song("Radiohead", "Creep", sheet=b"[Am]Creep")
    assert mine.key == theirs.key and here.digests() != there.digests()
    done = here.take(there, [f"song/{mine.key}"])
    assert done.taken == [f"song/{mine.key}"] and done.left == []
    song = find_song(here.conn, mine.key)
    assert (song.artist, song.title, song.artists) == ("Radiohead", "Creep", ["Radiohead"])
    assert here.digests() == there.digests()
    assert (here.cfg.library_dir / "Radiohead" / "Creep" / "sheet.txt").read_bytes() == b"[Am]Creep"
    assert {p.name for p in here.cfg.library_dir.iterdir() if p.is_dir()} == {"Radiohead"}
    assert "Radiohead - Creep" in here.cfg.wanted_file.read_text(encoding="utf-8")


def test_a_take_whose_artist_differs_in_case_alone_respells_every_song_of_theirs_in_one_folder(libraries):
    here, there = libraries("here"), libraries("there")
    karma = here.song("radiohead", "Karma Police", sheet=b"[Em]Karma")
    surprises = here.song("radiohead", "No Surprises", sheet=b"[F]No alarms")
    kv_set(here.conn, f"render:{karma.id}", '{"pdf": "sheet.pdf"}')
    creep = there.song("Radiohead", "Creep")
    done = here.take(there, [f"song/{creep.key}"])
    assert done.left == [] and done.respelled == [f"song/{karma.key}", f"song/{surprises.key}"]
    for key in (karma.key, surprises.key, creep.key):
        song = find_song(here.conn, key)
        assert song.artist == "Radiohead" and song.artists == ["Radiohead"]
        for (path,) in here.conn.execute("SELECT path FROM files WHERE song_id = ?", (song.id,)):
            assert PurePosixPath(path).parts[0] == "Radiohead" and (here.cfg.library_dir / path).is_file()
    folders = [p.name for p in here.cfg.library_dir.iterdir() if p.is_dir()]
    assert [f.casefold() for f in folders] == ["radiohead"] and folders == ["Radiohead"]
    assert kv_get(here.conn, f"render:{karma.id}") is None  # rendered again, under its name as now written
    assert {karma.id, surprises.id} <= done.songs
    assert not list(here.cfg.library_dir.glob(".*"))  # no temporary name left


def test_a_song_whose_folder_changes_moves_its_files_and_their_paths_with_it(libraries):
    here, there = libraries("here"), libraries("there")
    mine = here.song("Soda Stereo", "De Musica Ligera", files={"tab.txt": b"e|--3--|"})
    kv_set(here.conn, f"render:files:{mine.id}", '{"sheet.html": {"sha256": "x", "size": 1}}')
    old = song_dir(here.cfg.library_dir, mine)
    (old / "notes.txt").write_text("mine, not caracole's")
    theirs = there.song("Soda Stereo", "De Música Ligera", files={"tab.txt": b"e|--3--|"})
    assert mine.key == theirs.key
    done = here.take(there, [f"song/{mine.key}"])
    assert done.left == []
    new = here.cfg.library_dir / "Soda Stereo" / "De Música Ligera"
    assert sorted(p.name for p in new.iterdir()) == ["lyrics.txt", "sheet.txt", "tab.txt"]
    assert sorted(p.name for p in old.iterdir()) == ["notes.txt"]  # what caracole didn't write stays
    paths = [p for (p,) in here.conn.execute("SELECT path FROM files ORDER BY path")]
    assert paths == ["Soda Stereo/De Música Ligera/sheet.txt", "Soda Stereo/De Música Ligera/tab.txt"]
    assert kv_get(here.conn, f"render:files:{mine.id}") is None
    assert here.digests() == there.digests()


def test_a_move_that_fails_halfway_leaves_the_song_whole_in_its_folder(libraries, monkeypatch):
    here, there = libraries("here"), libraries("there")
    mine = here.song("Soda Stereo", "De Musica Ligera", files={"tab.txt": b"e|--3--|"})
    before = here.digests()
    old = song_dir(here.cfg.library_dir, mine)
    there.song("Soda Stereo", "De Música Ligera", sheet=b"[G]other", files={"tab.txt": b"e|--5--|"})
    real, calls = os.rename, []

    def rename(src, dst, *args, **kwargs):
        calls.append(src)
        if len(calls) == 2:
            raise OSError(28, "No space left on device")
        return real(src, dst, *args, **kwargs)

    monkeypatch.setattr("caracole.peer_sync.os.rename", rename)
    done = here.take(there, [f"song/{mine.key}"])
    monkeypatch.undo()
    assert done.taken == [] and [unit for unit, _ in done.left] == [f"song/{mine.key}"]
    assert "No space left" in done.left[0][1]
    assert here.digests() == before
    assert (old / "sheet.txt").read_bytes() == b"[Am]Creep" and (old / "tab.txt").read_bytes() == b"e|--3--|"
    assert not (here.cfg.library_dir / "Soda Stereo" / "De Música Ligera").exists()
    assert not [p for p in old.iterdir() if p.name.startswith(".")]


def test_overrides_that_cant_be_written_leave_the_song_and_its_artists_folder_as_they_were(libraries):
    here, there = libraries("here"), libraries("there")
    karma = here.song("radiohead", "Karma Police")
    before, wanted = here.digests(), here.cfg.wanted_file.read_bytes()
    creep = there.song("Radiohead", "Creep", entries={"version": "key=Gm&capo=0"})
    here.cfg.overrides_file.write_text("[version\n", encoding="utf-8")  # a device's edit that broke it
    done = here.take(there, [f"song/{creep.key}"])
    assert done.taken == [] and done.respelled == []
    here.cfg.overrides_file.unlink()
    assert here.digests() == before and find_song(here.conn, creep.key) is None
    assert find_song(here.conn, karma.key).artist == "radiohead"
    assert [p.name for p in here.cfg.library_dir.iterdir() if p.is_dir()] == ["radiohead"]
    assert here.cfg.wanted_file.read_bytes() == wanted


def test_a_unit_changed_on_either_side_since_the_comparison_is_left(libraries):
    here, there = libraries("here"), libraries("there")
    mine = here.song("Radiohead", "Creep", sheet=b"[Am]mine")
    theirs = there.song("Radiohead", "Creep", sheet=b"[G]theirs")
    unit = f"song/{mine.key}"
    compared_here, compared_there = here.digests()[unit], there.digests()[unit]
    here.conn.execute("UPDATE songs SET review = 1 WHERE id = ?", (mine.id,))  # changed here since
    done = sync.apply_units(here.conn, here.cfg, there.source(), [(unit, compared_there)], NOW,
                            expected_here={unit: compared_here})
    assert done.left == [(unit, sync.CHANGED_HERE)] and find_song(here.conn, mine.key).review
    there.conn.execute("UPDATE songs SET review = 1 WHERE id = ?", (theirs.id,))  # and there
    done = sync.apply_units(here.conn, here.cfg, there.source(), [(unit, compared_there)], NOW,
                            expected_here={unit: here.digests()[unit]})
    assert done.left == [(unit, sync.CHANGED_THERE)]
    done = sync.apply_units(here.conn, here.cfg, there.source(), [(unit, there.digests()[unit])], NOW,
                            expected_here={unit: here.digests()[unit]})
    assert done.taken == [unit] and here.digests() == there.digests()


def test_a_unit_the_database_refuses_is_left_and_the_others_taken(libraries):
    here, there = libraries("here"), libraries("there")
    creep, karma = there.song("Radiohead", "Creep"), there.song("Radiohead", "Karma Police")

    class Broken:
        def __init__(self, source):
            self.source = source

        def unit(self, unit_id):
            doc = self.source.unit(unit_id)
            if unit_id == f"song/{creep.key}":
                doc["versions"][0]["slot"] = "nonsense"  # the schema's CHECK refuses it
            return doc

        def file(self, *args):
            return self.source.file(*args)

    wanted = [(f"song/{creep.key}", None), (f"song/{karma.key}", there.digests()[f"song/{karma.key}"])]
    doc = Broken(there.source()).unit(f"song/{creep.key}")
    wanted[0] = (wanted[0][0], sync.digest_of(sync.value_of_document(wanted[0][0], doc)))
    done = sync.apply_units(here.conn, here.cfg, Broken(there.source()), wanted, NOW)
    assert done.taken == [f"song/{karma.key}"]
    assert [u for u, _ in done.left] == [f"song/{creep.key}"] and "CHECK" in done.left[0][1]
    assert find_song(here.conn, creep.key) is None
    assert isinstance(sqlite3.IntegrityError("x"), sqlite3.DatabaseError)


def test_a_song_taken_forgets_the_tombstone_this_side_had_of_it(libraries):
    here, there = libraries("here"), libraries("there")
    gone = here.removed("Radiohead", "Creep")
    assert removed_song(here.conn, gone.key) is not None
    there.song("Radiohead", "Creep")
    done = here.take(there, [f"song/{gone.key}", f"removed/{gone.key}"])
    assert done.left == [] and removed_song(here.conn, gone.key) is None
    assert find_song(here.conn, gone.key) is not None and here.digests() == there.digests()


def test_a_removal_whose_song_stays_here_is_left_saying_so_never_taken(libraries):
    here, there = libraries("here"), libraries("there")
    creep = here.song("Radiohead", "Creep")
    there.removed("Radiohead", "Creep")
    unit = f"removed/{creep.key}"
    done = here.take(there, [unit])  # its song's difference kept here, or left
    assert done.taken == [] and done.left == [(unit, sync.SONG_HERE)]
    assert sync.SONG_HERE == "its song is here: its removal there is not taken"
    assert find_song(here.conn, creep.key) is not None and removed_song(here.conn, creep.key) is None
    # Nothing agreed of it, so the next comparison shows it again, never hidden.
    sync.record_agreement(here.conn, "0123456789abcdef", here.units(), there.units(), "2026-11-15T00:00:00Z")
    base = {u: d for u, (d, _) in (sync.base_of(here.conn, "0123456789abcdef") or {}).items()}
    assert unit in {d.id for d in sync.compare(here.units(), there.units(), base)}


def test_a_song_the_take_respells_says_its_digest_as_the_take_ended(libraries):
    here, there = libraries("here"), libraries("there")
    desperado = here.song("eagles", "Desperado")
    hotel = there.song("Eagles", "Hotel California")
    before = here.digests()[f"song/{desperado.key}"]
    done = here.take(there, [f"song/{hotel.key}"])
    assert done.respelled == [f"song/{desperado.key}"]
    assert done.respelled_digests == {f"song/{desperado.key}": here.digests()[f"song/{desperado.key}"]}
    assert done.respelled_digests[f"song/{desperado.key}"] != before


def test_a_song_the_take_respells_leaves_the_songbook_that_lists_it_as_it_was(libraries):
    here, there = libraries("here"), libraries("there")
    here.song("eagles", "Desperado")
    here.songbook("Campfire", ["eagles - Desperado"])
    hotel = there.song("Eagles", "Hotel California")
    before = here.digests()["songbook/campfire"]
    done = here.take(there, [f"song/{hotel.key}"])
    assert done.respelled == ["song/eagles/desperado"] and not done.songbooks
    assert here.digests()["songbook/campfire"] == before


def test_a_kept_file_whose_name_no_folder_holds_is_refused(libraries):
    here, there = libraries("here"), libraries("there")
    creep = there.song("Radiohead", "Creep")
    for name in ("../x", "a/b", "a\\b", ".hidden", "", "..", "x\0y"):
        doc = there.source().unit(f"song/{creep.key}")
        doc["versions"][0]["files"][0]["name"] = name

        class One:
            def unit(self, unit_id, doc=doc):
                return doc

            def file(self, *args):
                raise AssertionError("nothing is asked for")

        digest = sync.digest_of(sync.value_of_document(f"song/{creep.key}", doc))
        done = sync.apply_units(here.conn, here.cfg, One(), [(f"song/{creep.key}", digest)], NOW)
        assert done.taken == [] and "no song's folder holds" in done.left[0][1], name
        with pytest.raises(sync.UnitError):
            sync.checked_name(name)
    assert sync.checked_name("sheet (auto).txt") == "sheet (auto).txt"


class Altered:
    """A source whose documents ``change`` alters on their way (``{unit id: fn(doc) -> doc}``)."""

    def __init__(self, source, change):
        self.source, self.change = source, change

    def unit(self, unit_id):
        doc = self.source.unit(unit_id)
        return self.change[unit_id](doc) if unit_id in self.change and doc is not None else doc

    def file(self, *args):
        return self.source.file(*args)


def test_a_document_missing_what_the_take_reads_is_left_and_the_rest_taken(libraries):
    here, there = libraries("here"), libraries("there")
    creep, karma = there.song("Radiohead", "Creep"), there.song("Radiohead", "Karma Police")
    there.removed("Oasis", "Wonderwall")
    there.songbook("Campfire", ["Radiohead - Creep"], {"Radiohead - Creep": Setting(key="G", capo=2)})

    def no_rank(doc):
        del doc["versions"][0]["files"][0]["kept_rank"]
        return doc

    def no_when(doc):
        del doc["removed_at"]
        return doc

    def odd_part(doc):
        doc["songs"][0][1] = {"tempo": 120}
        return doc

    def no_kv(doc):
        doc["kv"] = ["not", "an", "object"]
        return doc

    change = {f"song/{creep.key}": no_rank, "removed/oasis/wonderwall": no_when, "songbook/campfire": odd_part,
              f"song/{karma.key}": no_kv}
    source = Altered(there.source(), change)
    ids = [*change, "block/1"]
    wanted = [(u, None if (doc := source.unit(u)) is None else sync.digest_of(sync.value_of_document(u, doc)))
              for u in ids]
    add_block(there.cfg.overrides_file, 1)
    wanted[-1] = ("block/1", there.digests()["block/1"])
    before, wanted_txt = here.digests(), here.cfg.wanted_file.read_bytes() if here.cfg.wanted_file.exists() else None
    done = sync.apply_units(here.conn, here.cfg, source, wanted, NOW)
    assert done.taken == ["block/1"]
    assert sorted(u for u, _ in done.left) == sorted(change)
    assert all(why.startswith("its entry can't be read") for _, why in done.left), done.left
    assert {u: d for u, d in here.digests().items() if u != "block/1"} == before
    assert find_song(here.conn, creep.key) is None and find_song(here.conn, karma.key) is None
    assert (here.cfg.wanted_file.read_bytes() if here.cfg.wanted_file.exists() else None) == wanted_txt
    assert not here.cfg.library_dir.exists() or not [p for p in here.cfg.library_dir.rglob("*") if p.is_dir()]


def test_a_take_respells_a_song_whose_line_was_waiting_to_be_synced_too(libraries):
    here, there = libraries("here"), libraries("there")
    karma = here.song("radiohead", "Karma Police", sheet=b"[Em]Karma")
    append_wanted(here.cfg.wanted_file, "radiohead", "Airbag")  # written since the last sync, by serve or add
    creep = there.song("Radiohead", "Creep")
    done = here.take(there, [f"song/{creep.key}"])
    assert done.left == []
    airbag = find_song(here.conn, "radiohead/airbag")
    assert airbag is not None and airbag.artist == "Radiohead"
    assert done.respelled == [f"song/{karma.key}", f"song/{airbag.key}"]
    assert {s.artist for s in (find_song(here.conn, k) for k in (karma.key, airbag.key, creep.key))} == {"Radiohead"}
    assert [p.name for p in here.cfg.library_dir.iterdir() if p.is_dir()] == ["Radiohead"]


def test_a_take_that_fails_puts_wanted_txt_back_byte_for_byte(libraries):
    here, there = libraries("here"), libraries("there")
    text = ("# mine\r\nradiohead - creep | Pablo Honey\r\nOasis - Wonderwall\r\nRadiohead - Creep | 3:58\r\n"
            "Blur - Song 2\r\n").encode()
    here.cfg.wanted_file.parent.mkdir(parents=True, exist_ok=True)
    here.cfg.wanted_file.write_bytes(text)
    sync_wanted(here.conn, here.cfg.wanted_file, WHEN)
    before = here.digests()
    creep = there.song("Radiohead", "Creep", entries={"version": "key=Gm&capo=0"})
    here.cfg.overrides_file.write_text("[version\n", encoding="utf-8")  # a device's edit that broke it
    done = here.take(there, [f"song/{creep.key}"])
    assert done.taken == [] and [u for u, _ in done.left] == [f"song/{creep.key}"]
    assert here.cfg.wanted_file.read_bytes() == text
    here.cfg.overrides_file.unlink()
    assert here.digests() == before


@pytest.mark.parametrize("tab", ["٣", "007", "+7", " 7", "7 ", "-7", "0x7", ""])
def test_a_blocked_tab_is_named_by_its_ascii_digits_alone(libraries, tab):
    here, there = libraries("here"), libraries("there")
    add_block(there.cfg.overrides_file, 7)
    add_block(there.cfg.overrides_file, 3)
    assert there.document(f"block/{tab}") is None
    assert sync.unit_value(there.conn, there.overrides(), there.books(), f"block/{tab}") is None
    done = sync.apply_units(here.conn, here.cfg, Altered(there.source(), {}), [(f"block/{tab}", None)], NOW)
    assert done.taken == [] and [u for u, _ in done.left] == [f"block/{tab}"]
    assert not here.cfg.overrides_file.exists() or not load_overrides(here.cfg.overrides_file).block
    assert there.document("block/7")["unit"] == {"tab": 7}


@pytest.mark.parametrize("fill", [rich, dense])
def test_every_unit_of_a_full_library_taken_into_an_empty_one_gives_the_same_units(libraries, fill):
    here, there = libraries("here"), libraries("there")
    fill(there)
    done = here.take(there, list(there.units()))
    assert done.left == []
    assert here.units() == there.units()
    assert load_overrides(here.cfg.overrides_file).version == load_overrides(there.cfg.overrides_file).version


def test_the_comparisons_hash_is_of_each_differences_id_proposal_and_two_digests_in_order():
    found = sync.compare({"song/b": u("song/b", "1"), "song/a": u("song/a", "2")}, {"song/a": u("song/a", "3")}, None)
    text = json.dumps([["song/a", "conflict", "2", "3"], ["song/b", "mine", "1", None]], separators=(",", ":"))
    import hashlib

    assert sync.compared_hash(found) == hashlib.sha256(text.encode()).hexdigest()
    assert sync.compared_hash(list(reversed(found))) == sync.compared_hash(found)
    assert sync.compared_hash([]) == hashlib.sha256(b"[]").hexdigest()


def test_the_state_document_names_the_newest_read_of_each_sites_index(conn):
    assert index_transfer.newest(conn) == {}
    kv_set(conn, "ug:index:refreshed_at", "2026-10-30T03:30:00Z")
    doc = sync.state_document("abc", "0.1.0", "Tabs", {}, indexes=index_transfer.newest(conn))
    assert doc["indexes"] == {"ug": "2026-10-30T03:30:00Z"}


def test_a_tombstone_both_sides_hold_under_other_spellings_is_taken_as_theirs_and_agreed(tmp_path):
    here, there = Library(tmp_path / "here"), Library(tmp_path / "there")
    here.tombstone("Oasis", "Wonderwall")
    there.tombstone("OASIS", "Wonderwall")
    unit = "removed/oasis/wonderwall"
    assert [(d.id, d.proposal) for d in sync.compare(here.units(), there.units(), None)] == [(unit, sync.CONFLICT)]
    done = here.take(there, [unit])  # the owner chose theirs
    assert done.taken == [unit] and done.left == []
    assert here.digests()[unit] == there.digests()[unit]
    sync.record_agreement(here.conn, "0123456789abcdef", here.units(), there.units(), "2026-11-15T00:00:00Z")
    base = {u: d for u, (d, _) in (sync.base_of(here.conn, "0123456789abcdef") or {}).items()}
    assert sync.compare(here.units(), there.units(), base) == []


def test_an_artists_ug_page_both_sides_hold_under_other_spellings_is_taken_as_theirs(tmp_path):
    from caracole.overrides import add_artist_url

    here, there = Library(tmp_path / "here"), Library(tmp_path / "there")
    page = "https://www.ultimate-guitar.com/artist/soda_stereo_12345"
    add_artist_url(here.cfg.overrides_file, "soda stereo", page)
    add_artist_url(there.cfg.overrides_file, "Soda Stereo", page)
    (unit,) = [u for u in here.units() if u.startswith("artist_url/")]
    assert here.digests()[unit] != there.digests()[unit]
    done = here.take(there, [unit])
    assert done.taken == [unit] and done.left == []
    assert load_overrides(here.cfg.overrides_file).artist_url_names == {unit.partition("/")[2]: "Soda Stereo"}
    assert here.digests()[unit] == there.digests()[unit]


class _Altered:
    """Another library's units, one of them changed by ``alter`` as a damaged or hostile document may hold it."""

    def __init__(self, library: Library, unit_id: str, alter):
        self.inner, self.unit_id, self.alter = library.source(), unit_id, alter

    def unit(self, unit_id):
        doc = self.inner.unit(unit_id)
        if doc is not None and unit_id == self.unit_id:
            doc = json.loads(json.dumps(doc))
            self.alter(doc)
        return doc

    def file(self, key, name, sha256):
        return self.inner.file(key, name, sha256)

    def wanted(self, *unit_ids):
        return [(u, sync.digest_of(sync.value_of_document(u, self.unit(u)))) for u in unit_ids]


def _set_version(column, value):
    def alter(doc):
        doc["versions"][0][column] = value
    return alter


def _set_song(column, value):
    def alter(doc):
        doc["song"][column] = value
    return alter


def _set_kv(value):
    def alter(doc):
        doc["kv"] = {"sheet_versions:yours:": value}
    return alter


@pytest.mark.parametrize("alter, why", [
    (_set_version("slot", {"a": 1}), "a version's slot that can't be stored"),
    (_set_version("votes", 2 ** 70), "a version's votes that can't be stored"),
    (_set_version("raw", "{not json"), "a version's raw record that isn't JSON"),
    (_set_song("match_candidates", "[{not json"), "its match candidates that aren't JSON"),
    (_set_kv("[1, 2"), "a record of its kept versions that isn't JSON"),
    (_set_kv(["1"]), "a record of its kept versions that isn't JSON"),
    (_set_version("raw", "5"), "a version's raw record that isn't a JSON object"),
    (_set_version("raw", "null"), "a version's raw record that isn't a JSON object"),
    (_set_version("raw", "[]"), "a version's raw record that isn't a JSON object"),
    (_set_version("rating", "high"), "a version's rating that isn't a number"),
    (_set_version("votes", "many"), "a version's votes that isn't a number"),
    (_set_version("coverage", "x"), "a version's coverage that isn't a number"),
    (_set_version("tab_id", 1.5), "a version's tab_id that isn't text"),
    (_set_song("match_candidates", '{"a": 1}'), "its match candidates that aren't a list of objects"),
    (_set_song("match_candidates", "[1, 2]"), "its match candidates that aren't a list of objects"),
])
def test_a_song_document_holding_what_this_library_cant_store_is_left_and_the_others_taken(tmp_path, alter, why):
    here, there = Library(tmp_path / "here"), Library(tmp_path / "there")
    creep = there.song("Radiohead", "Creep")
    wall = there.song("Oasis", "Wonderwall", sheet=b"[Em]Today", tab="303")
    odd = f"song/{creep.key}"
    source = _Altered(there, odd, alter)
    before = here.cfg.wanted_file.read_bytes() if here.cfg.wanted_file.exists() else None
    done = sync.apply_units(here.conn, here.cfg, source, source.wanted(f"song/{wall.key}", odd),
                            "2026-11-15T00:00:00Z")
    assert done.taken == [f"song/{wall.key}"]
    assert done.left == [(odd, f"its entry can't be read (TypeError: {why})")]
    assert find_song(here.conn, creep.key) is None
    assert "Creep" not in (here.cfg.wanted_file.read_text(encoding="utf-8") if before is None else "")
    write_pages(here.conn, here.cfg, Overrides(), datetime(2026, 12, 1, tzinfo=timezone.utc))  # the pages still build


@pytest.mark.parametrize("alter, why", [
    (lambda doc: doc["names"].update(zzz={"deep": 1}), "its names can't be read"),
    (lambda doc: doc["names"].update(duration_ms=2 ** 70), "its album, duration or variant can't be read"),
    (lambda doc: doc["names"].update(duration_ms=-(2 ** 63) - 1), "its album, duration or variant can't be read"),
])
def test_a_song_whose_names_this_library_cant_hold_is_left_and_the_next_taken(tmp_path, alter, why):
    here, there = Library(tmp_path / "here"), Library(tmp_path / "there")
    creep = there.song("Radiohead", "Creep")
    wall = there.song("Oasis", "Wonderwall", sheet=b"[Em]Today", tab="303")
    odd = f"song/{creep.key}"
    source = _Altered(there, odd, alter)
    done = sync.apply_units(here.conn, here.cfg, source, source.wanted(odd, f"song/{wall.key}"),
                            "2026-11-15T00:00:00Z")
    assert done.taken == [f"song/{wall.key}"] and done.left == [(odd, why)]
    assert find_song(here.conn, creep.key) is None


@pytest.mark.parametrize("name, taken", [("sheet_versions:yours:|7", False), ("sheet_versions:yours:|", True),
                                         ("sheet_versions:same:|:101", True), ("sheet_versions:same:|x:1", False)])
def test_a_carried_record_is_taken_only_under_its_own_songs_id(tmp_path, name, taken):
    here, there = Library(tmp_path / "here"), Library(tmp_path / "there")
    creep = there.song("Radiohead", "Creep")
    odd = f"song/{creep.key}"
    source = _Altered(there, odd, lambda doc: doc.update(kv={name: "[1]"}))
    done = sync.apply_units(here.conn, here.cfg, source, source.wanted(odd), "2026-11-15T00:00:00Z")
    if taken:
        assert done.taken == [odd]
    else:
        assert done.left == [(odd, f"its entry can't be read (TypeError: a record of its kept versions, {name!r}, "
                                   "that isn't its own)")]
        assert here.conn.execute("SELECT count(*) FROM kv WHERE key LIKE 'sheet_versions:%'").fetchone()[0] == 0


def test_a_take_that_cant_write_the_songs_line_leaves_wanted_txt_as_it_was(tmp_path):
    here, there = Library(tmp_path / "here"), Library(tmp_path / "there")
    here.song("Radiohead", "Creep", album="Pablo Honey")
    creep = there.song("Radiohead", "Creep", sheet=b"[G]Creep, theirs", album="Pablo Honey (Deluxe)")
    unit = f"song/{creep.key}"

    def alter(doc):
        doc["names"]["duration_ms"] = 0  # a duration wanted.txt can't hold

    source = _Altered(there, unit, alter)
    before = here.cfg.wanted_file.read_bytes()
    done = sync.apply_units(here.conn, here.cfg, source, source.wanted(unit), "2026-11-15T00:00:00Z")
    assert done.taken == [] and [u for u, _ in done.left] == [unit]
    assert find_song(here.conn, creep.key) is not None
    assert here.cfg.wanted_file.read_bytes() == before


def test_a_songbook_unit_whose_name_keys_to_another_songbook_is_left(tmp_path):
    here = Library(tmp_path / "here")
    here.songbook("Campfire", ["Oasis - Wonderwall"])
    unit, doc = "songbook/other book", {"name": "Campfire", "songs": []}

    class Source:
        def unit(self, unit_id):
            return json.loads(json.dumps(doc)) if unit_id == unit else None

        def file(self, key, name, sha256):
            raise AssertionError("no file")

    done = sync.apply_units(here.conn, here.cfg, Source(), [(unit, sync.digest_of(sync.value_of_document(unit, doc)))],
                            "2026-11-15T00:00:00Z")
    assert done.taken == [] and done.left == [(unit, "its name, 'Campfire', is another songbook's")]
    assert [(b.name, [s.text for s in b.songs]) for b in here.books()] == [("Campfire", ["Oasis - Wonderwall"])]



def test_a_songbooks_variant_is_part_of_its_unit_and_one_with_none_keeps_its_value(libraries):
    plain = Songbook("Campfire", (SongbookSong("A - B", Setting(instrument="ukulele")),))
    whistled = Songbook("Campfire", (SongbookSong("A - B", Setting(instrument="whistle", variant="c")),))
    assert sync.songbook_value(plain) == {"name": "Campfire", "songs": [["A - B", {"instrument": "ukulele"}]]}
    assert sync.songbook_value(whistled)["songs"][0][1] == {"instrument": "whistle", "variant": "c"}
    here, there = libraries("here"), libraries("there")
    there.song("Eagles", "Desperado")
    there.songbook("Campfire", ["Eagles - Desperado"], {"Eagles - Desperado": Setting(instrument="whistle", variant="c")})
    done = here.take(there, ["songbook/campfire"])
    assert done.songbooks and 'variant = "c"' in songbooks_file(here.cfg.library_dir).read_text(encoding="utf-8")
    assert here.digests()["songbook/campfire"] == there.digests()["songbook/campfire"]



@pytest.mark.parametrize(("parts", "why"), [
    ({"instrument": "ukulele", "tuning": "dgbe"}, "its entry can't be read (TypeError"),
    ({"instrument": "theremin"}, "a setting: instrument must be one of guitar, ukulele"),
    ({"instrument": "whistle", "variant": "zz"}, "a setting: variant must be one of c, d, eb")])
def test_a_songbook_from_a_newer_caracole_is_left_in_words_and_nothing_of_it_is_kept(libraries, parts, why):
    """R9: a songbook unit naming a part, an instrument or a variant this caracole doesn't know is left as it was,
    in words, never kept with the unknown part dropped (its digest would no longer be the other side's)."""
    from caracole.songbook import load_songbooks

    here, there = libraries("here"), libraries("there")
    here.songbook("Campfire", ["A - B"])
    there.songbook("Campfire", ["A - B", "C - D"])
    there.songbook("Other", ["A - B"])

    def newer(doc):
        doc["songs"][0][1] = dict(parts)
        return doc

    source = Altered(there.source(), {"songbook/campfire": newer})
    ids = ["songbook/campfire", "songbook/other"]
    wanted = [(u, sync.digest_of(sync.value_of_document(u, source.unit(u)))) for u in ids]
    before = here.digests()["songbook/campfire"]
    done = sync.apply_units(here.conn, here.cfg, source, wanted, NOW)
    assert [u for u, _ in done.left] == ["songbook/campfire"] and done.left[0][1].startswith(why), done.left
    assert done.taken == ["songbook/other"]
    books = {b.name: b for b in load_songbooks(songbooks_file(here.cfg.library_dir))}
    assert books["Campfire"].texts == ("A - B",) and books["Campfire"].songs[0].setting is None
    assert books["Other"].texts == ("A - B",)
    assert here.digests()["songbook/campfire"] == before
