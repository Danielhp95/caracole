"""overrides.py's writers of a whole unit, which a sync between two caracoles takes from the other side
(peer_sync.py): a song's entries in every table about it, an artist's alias or UG page, a blocked tab. Each writes
what it is given, as the reader reads it back, and leaves the rest of the file, comments included, as it was."""

import pytest
import tomlkit

from caracole.overrides import (
    OverridesError,
    add_harmonica,
    add_ignore,
    add_match,
    add_no_review,
    add_pin,
    add_version,
    add_youtube,
    load_overrides,
    override_key,
    put_alias,
    put_artist_url,
    put_block,
    put_song_entries,
    song_entries,
)

SONG = "Radiohead - Creep"
KEY = override_key(SONG)
PIN = "https://tabs.ultimate-guitar.com/tab/radiohead/creep-chords-4169"


def entries_of(path, key=KEY):
    return song_entries(load_overrides(path), key)


def a_full_song(path):
    add_version(path, SONG, "key=Gm&capo=0")
    add_pin(path, SONG, [PIN])
    add_match(path, SONG, "radiohead/creep")
    add_youtube(path, SONG, "https://www.youtube.com/watch?v=XFkzRNyygfk")
    add_harmonica(path, SONG, "harmonica-1.txt", {"as": "signs", "*": "bend"})
    add_ignore(path, SONG)


def test_a_songs_entries_written_elsewhere_read_back_the_same_here(tmp_path):
    there, here = tmp_path / "there.toml", tmp_path / "here.toml"
    a_full_song(there)
    wanted = entries_of(there)
    assert set(wanted) == {"version", "pin", "match", "youtube", "harmonica", "ignore"}
    here.write_text("# mine\n[transpose]\n\"Radiohead - Creep\" = 2  # a note\n\"Oasis - Wonderwall\" = 1\n",
                    encoding="utf-8")
    put_song_entries(here, SONG, wanted)
    assert entries_of(here) == wanted  # the transpose here is gone: the other side has none
    text = here.read_text(encoding="utf-8")
    assert text.startswith("# mine\n") and '"Oasis - Wonderwall" = 1' in text
    assert load_overrides(here).transpose == {override_key("Oasis - Wonderwall"): 1}


def test_no_entries_takes_every_entry_about_the_song_out_and_none_about_another(tmp_path):
    path = tmp_path / "overrides.toml"
    a_full_song(path)
    add_version(path, "Oasis - Wonderwall", "key=Em&capo=2")
    add_ignore(path, "Oasis - Wonderwall")
    put_song_entries(path, SONG, {})
    assert entries_of(path) == {}
    assert set(entries_of(path, override_key("Oasis - Wonderwall"))) == {"version", "ignore"}


def test_the_same_entries_again_write_nothing(tmp_path):
    path = tmp_path / "overrides.toml"
    a_full_song(path)
    before = path.read_bytes()
    put_song_entries(path, SONG, entries_of(path))
    assert path.read_bytes() == before


def test_entries_the_reader_would_refuse_are_refused_and_nothing_is_written(tmp_path):
    path = tmp_path / "overrides.toml"
    add_version(path, SONG, "key=Gm&capo=0")
    before = path.read_bytes()
    with pytest.raises(OverridesError):
        put_song_entries(path, SONG, {"transpose": 40})
    with pytest.raises(OverridesError):
        put_song_entries(path, SONG, {"nonsense": 1})
    assert path.read_bytes() == before


def test_an_alias_an_artists_page_and_a_blocked_tab_are_put_and_taken_out(tmp_path):
    path = tmp_path / "overrides.toml"
    put_alias(path, "soda stereo", ["soda-stereo", "soda-stereo-2"])
    put_artist_url(path, "Banma", "Banma", "https://www.ultimate-guitar.com/artist/banma_123")
    put_block(path, 4242, True)
    o = load_overrides(path)
    assert [len(slugs) for slugs in o.alias.values()] == [2]
    assert list(o.artist_url.values()) == ["https://www.ultimate-guitar.com/artist/banma_123"]
    assert o.block == {4242}
    artist = next(iter(o.alias))
    put_alias(path, artist, None)
    put_artist_url(path, next(iter(o.artist_url)), "Banma", None)
    put_block(path, 4242, False)
    o = load_overrides(path)
    assert not o.alias and not o.artist_url and not o.block


def test_song_entries_carry_lyrics_and_put_song_entries_writes_them_back(tmp_path):
    from caracole.overrides import LyricsPick, LyricsRecord, set_lyrics_name, set_lyrics_record

    there, here = tmp_path / "there.toml", tmp_path / "here.toml"
    add_match(there, SONG, "radiohead/creep")
    set_lyrics_name(there, SONG, "Radiohead - Creep (Acoustic)")
    set_lyrics_record(there, SONG, "lrclib:28399373")
    wanted = entries_of(there)
    assert wanted == {"match": "radiohead/creep",
                      "lyrics": {"as": "Radiohead - Creep (Acoustic)", "record": "lrclib:28399373"}}
    here.write_text("# mine\n", encoding="utf-8")
    put_song_entries(here, SONG, wanted)
    assert entries_of(here) == wanted
    assert '[lyrics]\n"Radiohead - Creep" = {as = "Radiohead - Creep (Acoustic)", record = "lrclib:28399373"}' in (
        here.read_text(encoding="utf-8"))
    assert load_overrides(here).lyrics[KEY] == LyricsPick(("Radiohead", "Creep (Acoustic)"),
                                                          LyricsRecord("lrclib", "28399373"))
    put_song_entries(here, SONG, {"lyrics": {"record": "azlyrics:radiohead/creep"}})  # only the members set
    assert entries_of(here) == {"lyrics": {"record": "azlyrics:radiohead/creep"}}
    before = here.read_bytes()
    for bad in ({"as": "Creep"}, {"record": "genius:1"}, {}, "lrclib:1"):
        with pytest.raises(OverridesError, match=r"\[lyrics\] 'Radiohead - Creep': expected"):
            put_song_entries(here, SONG, {"lyrics": bad})
    assert here.read_bytes() == before


def test_a_songs_dropped_review_crosses_with_its_entries_and_comes_out_with_them(tmp_path):
    here, there = tmp_path / "a.toml", tmp_path / "b.toml"
    add_no_review(here, "Radiohead - Creep")
    entries = song_entries(load_overrides(here), "radiohead/creep")
    assert entries == {"no_review": True}
    put_song_entries(there, "Radiohead - Creep", entries)
    assert load_overrides(there).no_review == frozenset({"radiohead/creep"})
    put_song_entries(there, "Radiohead - Creep", {})
    assert load_overrides(there).no_review == frozenset()


def test_a_hand_written_string_no_review_loses_the_song_and_its_songs_key(tmp_path):
    here = tmp_path / "overrides.toml"
    here.write_text('[no_review]\nsongs = "Radiohead - Creep"\n')
    assert load_overrides(here).no_review == frozenset({"radiohead/creep"})
    put_song_entries(here, "Radiohead - Creep", {})
    assert load_overrides(here).no_review == frozenset()
    assert "songs" not in tomlkit.parse(here.read_text()).get("no_review", {})
