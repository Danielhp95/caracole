"""keys.py: a song's musical key, read from its tab or estimated from its chords."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from caracole.keys import (
    SongKey,
    _chord,
    chords_in_sheet,
    estimate_key,
    key_in_text,
    key_name,
    parse_key,
    refresh_info_keys,
    same_key,
    song_key,
)
from caracole.library import keep_file, song_dir
from caracole.versions import upsert_version

from conftest import add_song


@pytest.mark.parametrize(
    ("text", "key"),
    [
        ("Am", "A minor"),
        ("A minor", "A minor"),
        ("A min", "A minor"),
        ("Amin", "A minor"),
        ("A Minor", "A minor"),
        ("F#m", "F# minor"),
        ("Bbm", "Bb minor"),
        ("Eb", "Eb"),
        ("E♭", "Eb"),
        ("C♯m", "C# minor"),
        ("C", "C"),
        ("C major", "C"),
        ("Cmaj", "C"),
        ("  G ", "G"),
        ("Do", "C"),
        ("do mayor", "C"),
        ("La menor", "A minor"),
        ("Lam", "A minor"),
        ("Sib", "Bb"),
        ("Fa#m", "F# minor"),
        ("Sol", "G"),
        ("Re menor", "D minor"),
    ],
)
def test_parse_key_reads_the_ways_tabs_write_a_key(text, key):
    assert parse_key(text) == key


@pytest.mark.parametrize("text", ["", "   ", "H", "Am7", "C/G", "Hello", "am", "A minor blues", "x2"])
def test_parse_key_refuses_what_is_not_a_key(text):
    assert parse_key(text) is None


def test_key_name_spells_out_the_mode():
    assert key_name("C") == "C major"
    assert key_name("F#") == "F# major"
    assert key_name("A minor") == "A minor"


def test_same_key_compares_enharmonic_spellings():
    assert same_key("F# minor", "Gb minor")
    assert same_key("C", "C")
    assert not same_key("A minor", "C")
    assert not same_key("A minor", "A")


# --- the tab's own word ------------------------------------------------------------------


def test_a_chordpro_key_directive_is_the_tabs_key():
    assert key_in_text("{title: Song}\n{key: Am}\n[Verse]\n[ch]Am[/ch] [ch]F[/ch]\nWords") == "A minor"


def test_a_key_line_before_the_first_chords_is_the_tabs_key():
    sheet = "Capo 2\nKey: G\n\n[Intro]\n[ch]G[/ch] [ch]C[/ch]\nWords here\n"
    assert key_in_text(sheet) == "G"


@pytest.mark.parametrize(
    ("line", "key"),
    [
        ("Tono: La menor", "A minor"),
        ("TONO: Re", "D"),
        ("Tonalidad: Mi menor", "E minor"),
        ("Tono original: Do", "C"),
        ("Key: [ch]F#m[/ch]", "F# minor"),
        ("Key of Bb", "Bb"),
        ("Key - Em (capo 3)", "E minor"),
        ("Tuning: E A D G B E, Key: Em", "E minor"),
        ("Key: Am  Capo: 2", "A minor"),
        ("Tono: la menor", "A minor"),  # Spanish solfège, in any case
        ("tonalidad: sol", "G"),
        ("Key: La menor", "A minor"),
        ("Key: Sol", "G"),
    ],
)
def test_key_lines_in_english_and_spanish(line, key):
    assert key_in_text(f"{line}\n\n[ch]Am[/ch] [ch]G[/ch]\nWords\n") == key


def test_a_key_line_after_the_chords_start_is_not_read():
    sheet = "[Verse]\n[ch]G[/ch]        [ch]C[/ch]\nKey: D is where it goes after\n"
    assert key_in_text(sheet) is None


def test_a_labelled_chord_line_starts_the_chords_too():
    # Often a key change, after the intro.
    assert key_in_text("Intro: [ch]Am[/ch] [ch]G[/ch]\nKey: D\n[ch]D[/ch]\nWords\n") is None
    assert key_in_text("Capo 2\nIntro: [ch]Am[/ch] [ch]G[/ch]\n") is None


@pytest.mark.parametrize(
    "line",
    ["The key: I lost it", "Key change: up a tone", "Monkey: G", "Keys: Am", "no key here",
     "Key: do not use a capo", "Key: la la la", "key of mine", "Tonality: si señor"],
)
def test_lines_that_only_look_like_a_key_line(line):
    assert key_in_text(f"{line}\n[ch]G[/ch]\nWords\n") is None


# --- the chords --------------------------------------------------------------------------


def test_chords_in_sheet_counts_a_chord_nobody_tagged_on_a_line_of_tagged_ones():
    # As the sheet's own reading of it does (chordpro.py): "Dm/F" is a chord, only not tagged.
    assert chords_in_sheet("[ch]Am[/ch]    Dm/F    [ch]E[/ch]\nlyrics here") == ["Am", "Dm/F", "E"]
    assert chords_in_sheet("Amazing [ch]G[/ch] grace") == ["G"]  # a word is no chord


def test_chords_in_sheet_reads_the_chord_tags_in_order_with_letter_names():
    sheet = "[Intro]\n[ch]Am[/ch]-[ch]F[/ch]\n[ch]Do[/ch]  [ch]Sol7[/ch]\nWords\n[ch]N.C.[/ch]"
    assert chords_in_sheet(sheet) == ["Am", "F", "C", "G7", "N.C."]


@pytest.mark.parametrize(
    ("progression", "key"),
    [
        ("G D Em C G D Em C", "G"),
        ("Am F C G Am F C G", "A minor"),
        ("C G Am F C G Am F", "C"),
        ("Em C G D Em C G D", "E minor"),
        ("D A Bm G D A Bm G", "D"),
        ("Am Dm E7 Am Am Dm E7 Am", "A minor"),
        ("A7 A7 A7 A7 D7 D7 A7 A7 E7 D7 A7 E7", "A"),
        ("F C Dm Bb F C Dm Bb", "F"),
        ("D A Bm F#m G D G A", "D"),
        ("Am G F E Am G F E", "A minor"),
        ("Dm Bb F C Dm Bb F C", "D minor"),
        ("Bm G D A Bm G D A", "B minor"),
        ("Am C D F Am C E Am", "A minor"),
        ("Cm Ab Eb Bb Cm Ab Eb Bb", "C minor"),
        ("F#m D A E F#m D A E", "F# minor"),
        ("Em D C B7 Em D C B7 Em", "E minor"),
        ("Gm F Eb D7 Gm", "G minor"),
        ("E A E B7 E A B7 E", "E"),
        ("Bm F# A E G D Em F#", "B minor"),
        ("G D Am G D C G D Am", "G"),
        ("Am G#+ C/G D/F# Fmaj7 G Am", "A minor"),
        ("F G C Am F G C", "C"),
        ("G G7 C Cm G D7 G", "G"),
        ("Am Am7 D7 Am Em Am", "A minor"),
        ("F5 Bb5 Ab5 Db5 F5 Bb5 Ab5 Db5", "F minor"),
        ("Lam Fa Do Sol", "A minor"),
    ],
)
def test_estimate_key_from_well_known_progressions(progression, key):
    assert estimate_key(progression.split()) == key


@pytest.mark.parametrize(
    ("chords", "key"),
    [
        (["Cmaj7", "Am7", "Dm7", "G7", "Cmaj7"], "C"),
        (["Bm7b5", "E7", "Am", "Am/G", "F", "E7", "Am"], "A minor"),
        (["C(add9)", "Fadd9", "G6", "Gsus4", "G", "C"], "C"),
        (["Em", "Am", "B7#9", "Em"], "E minor"),
        (["D", "Dsus2", "G/D", "A7sus4", "D"], "D"),
        (["AmMaj7", "Am", "Dm", "E7", "Am"], "A minor"),
        (["Cmaj9", "Am7", "Dm9", "G13", "Cmaj9"], "C"),
        (["C7M", "Am7", "Dm7", "G7", "C7M"], "C"),  # LaCuerda's Cmaj7
    ],
)
def test_estimate_key_reads_extended_slash_and_suspended_chords(chords, key):
    assert all(_chord(c) is not None for c in chords)
    assert estimate_key(chords) == key


@pytest.mark.parametrize(
    ("name", "triad", "notes"),
    [
        ("C", "major", {0, 4, 7}),
        ("C7", "major", {0, 4, 7, 10}),
        ("C9", "major", {0, 4, 7, 10}),
        ("Cmaj7", "major", {0, 4, 7, 11}),
        ("Cmaj9", "major", {0, 4, 7, 11}),
        ("Cmaj13", "major", {0, 4, 7, 11}),
        ("CMaj7", "major", {0, 4, 7, 11}),
        ("CM9", "major", {0, 4, 7, 11}),
        ("CΔ", "major", {0, 4, 7, 11}),
        ("C7M", "major", {0, 4, 7, 11}),  # Spanish and Portuguese sheets' Cmaj7
        ("C7M(9)", "major", {0, 4, 7, 11}),
        ("Cmaj", "major", {0, 4, 7}),
        ("Am7", "minor", {9, 0, 4, 7}),
        ("AmMaj7", "minor", {9, 0, 4, 8}),  # BTC's minmaj7
        ("Am(maj7)", "minor", {9, 0, 4, 8}),
        ("Am7M", "minor", {9, 0, 4, 8}),
        ("Asus4", "open", {9, 2, 4}),
        ("A7sus4", "open", {9, 2, 4, 7}),
        ("A9sus4", "open", {9, 2, 4, 7}),
        ("A7sus2", "open", {9, 11, 4, 7}),
        ("Cº", None, {0, 3, 6}),
        ("Cº7", None, {0, 3, 6, 9}),
        ("Cdim7", None, {0, 3, 6, 9}),
        ("Cadd9", "major", {0, 4, 7}),
    ],
)
def test_chord_names_give_their_triad_and_notes(name, triad, notes):
    root, _, got_triad, tones = _chord(name)
    assert got_triad == triad
    assert {(root + interval) % 12 for interval, _ in tones} == notes


def test_the_estimate_spells_the_tonic_as_the_chords_do():
    assert estimate_key("C#m A E B C#m A E B".split()) == "C# minor"
    assert estimate_key("Gb Db Ebm Cb Gb Db Ebm Cb".split()) == "Gb"
    assert estimate_key("F# C# D#m B F# C# D#m B".split()) == "F#"


def test_the_estimate_weighs_each_chord_by_its_duration():
    # The same four chords: the one that rings longest is home.
    assert estimate_key([("Am", 1.0), ("C", 20.0), ("G", 4.0), ("F", 4.0), ("C", 20.0)]) == "C"
    assert estimate_key([("C", 1.0), ("Am", 20.0), ("G", 4.0), ("F", 4.0), ("Am", 20.0)]) == "A minor"


def test_how_long_each_chord_sounds_decides_between_the_same_chords():
    # The same chords in another order: the one that rings longest is home.
    assert estimate_key([("Am", 1.0), ("C", 10.0), ("G", 4.0), ("C", 10.0), ("F", 4.0), ("C", 20.0)]) == "C"
    assert estimate_key([("C", 1.0), ("G", 2.0), ("Am", 15.0), ("F", 4.0), ("Am", 5.0), ("G", 2.0),
                         ("Am", 20.0)]) == "A minor"


def test_one_reader_for_tabs_and_audio():
    assert estimate_key("C7 C7 C7 C7 F7 F7 C7 C7 G7 F7 C7 G7".split()) == "C"
    assert estimate_key("Em C G D Em".split()) == "E minor"
    assert estimate_key([("Am", 1.0), ("C", 20.0), ("G", 4.0), ("F", 4.0), ("C", 20.0)]) == "C"


@pytest.mark.parametrize("times", [2, 4, 8])
@pytest.mark.parametrize(("loop", "key"), [("Am G F G", "A minor"), ("Em D C D", "E minor"), ("Bm A G A", "B minor")])
def test_a_minor_loop_played_over_reads_its_tonic_not_its_flat_seventh(loop, key, times):
    # The bVII is played twice a loop and ends it, the loop's start is the tonic: All Along the Watchtower.
    assert estimate_key(loop.split() * times) == key


def test_a_chord_name_is_parsed_once_and_its_answer_cannot_be_changed():
    assert _chord("C7") is _chord("C7")  # cached: a sheet repeats a handful of chords
    assert isinstance(_chord("C7")[3], tuple)  # shared by every caller, so never a list


@pytest.mark.parametrize(
    "chords",
    [[], ["N.C.", "x2", "N"], ["C7", "F#7", "C7", "F#7"], ["C", "C#m", "D", "D#m", "E", "Fm", "F#"]],
)
def test_no_estimate_without_chords_or_from_chords_that_fit_no_key(chords):
    assert estimate_key(chords) is None


# --- a song's key ------------------------------------------------------------------------

AM_F_C_G = "[Verse]\n[ch]Am[/ch]  [ch]F[/ch]  [ch]C[/ch]  [ch]G[/ch]\nWords go here\n" * 4
AUTO_SHEET = (
    "auto-generated, unverified\nA - T\n\n[Chords]\n| [ch]Em[/ch] | [ch]C[/ch] | [ch]G[/ch] | [ch]D[/ch] |\n"
)


def keep_sheet(conn, cfg, song, *, content=AM_F_C_G, raw=None, provider="ug", tab_id="85053", meta=None):
    """A human sheet as the fetch steps keep it: sheet.json with the markup (and UG's ``meta``, its capo), then
    sheet.txt."""
    url = f"https://example.invalid/{tab_id}"
    vid = upsert_version(conn, provider=provider, tab_id=tab_id, song_id=song.id, slot="sheet",
                         kind="chords" if provider == "ug" else "acordes", rating=4.5, votes=10,
                         version=1, label=None, url=url, raw=raw or {}, now="2026-10-18T00:00:00Z")
    doc = {"version": raw or {}, "content": content, "url": url, **({"meta": meta} if meta is not None else {})}
    keep_file(conn, cfg.library_dir, song=song, version_id=vid, name="sheet.json",
              data=json.dumps(doc).encode(), rank=1)
    keep_file(conn, cfg.library_dir, song=song, version_id=vid, name="sheet.txt",
              data=content.replace("[ch]", "").replace("[/ch]", "").encode(), rank=1)
    return vid


def keep_auto_sheet(conn, cfg, song, *, raw=None):
    vid = upsert_version(conn, provider="auto", tab_id=str(song.id), song_id=song.id, slot="sheet",
                         kind="auto", rating=0, votes=0, version=1, label=None, url="file:///x.flac",
                         raw=raw if raw is not None else {"model": "btc_large_voca"},
                         now="2026-10-18T00:00:00Z")
    keep_file(conn, cfg.library_dir, song=song, version_id=vid, name="sheet (auto).txt",
              data=AUTO_SHEET.encode(), rank=1)
    return vid


def test_ugs_key_for_the_kept_version_is_the_tabs(conn, cfg):
    s = add_song(conn)
    keep_sheet(conn, cfg, s, raw={"tonality_name": "Bm"})
    assert song_key(conn, cfg.library_dir, s) == SongKey("B minor", "tab")


def test_a_key_the_sheet_states_is_the_tabs(conn, cfg):
    s = add_song(conn)
    keep_sheet(conn, cfg, s, content="Key: G\n\n" + AM_F_C_G)
    assert song_key(conn, cfg.library_dir, s) == SongKey("G", "tab")


def test_a_lacuerda_sheets_tono_is_the_tabs(conn, cfg):
    s = add_song(conn)
    keep_sheet(conn, cfg, s, provider="lacuerda", content="Tono: Re\n\n" + AM_F_C_G)
    assert song_key(conn, cfg.library_dir, s) == SongKey("D", "tab")


HOTEL = (
    "[Intro]\n[ch]Am[/ch]  [ch]E7[/ch]  [ch]G[/ch]  [ch]D[/ch]  [ch]F[/ch]  [ch]C[/ch]  [ch]Dm[/ch]  [ch]E[/ch]\n"
    + "[Verse]\n[ch]Am[/ch]  [ch]E7[/ch]\nWords go here\n[ch]G[/ch]  [ch]D[/ch]\nmore words\n"
    "[ch]F[/ch]  [ch]C[/ch]\nand more\n[ch]Dm[/ch]  [ch]E7[/ch]\nand back\n" * 3
)  # as UG writes Hotel California: tonality "A", capo 2


@pytest.mark.parametrize(
    ("raw", "content", "capo", "key"),
    [
        ({"tonality_name": "A"}, HOTEL, 2, "A minor"),  # its chords say A minor, never A major
        ({"tonality_name": "B"}, HOTEL, 2, "B minor"),  # the same named by the sound: B is A a capo higher
        ({"tonality_name": "A"}, HOTEL, None, "A minor"),
        ({}, "Key: A\n\n" + HOTEL, 2, "A minor"),  # a key the sheet states
        ({}, "Key: A major\n\n" + HOTEL, 2, "A"),  # named with its mode: as named
        ({"tonality_name": "Am"}, HOTEL, 2, "A minor"),
        ({"tonality_name": "G"}, "[ch]G[/ch] [ch]C[/ch] [ch]D[/ch] [ch]Em[/ch] [ch]G[/ch]\nwords\n", None, "G"),
        ({"tonality_name": "C"}, "[ch]C[/ch] [ch]F[/ch] [ch]G[/ch] [ch]Am[/ch] [ch]C[/ch]\nwords\n", 3, "C"),
        # capo 9: C major, the major key a capo below A, has A minor's notes too, but the chords play A minor
        ({"tonality_name": "A"}, "[ch]Am[/ch] [ch]F[/ch] [ch]C[/ch] [ch]G[/ch] [ch]Am[/ch]\nwords\n", 9, "A minor"),
        # the chords centre on A minor, which has C major's notes: that minor (A minor shapes, sounding C minor)
        ({"tonality_name": "C"}, "[ch]Am[/ch] [ch]F[/ch] [ch]C[/ch] [ch]G[/ch] [ch]Am[/ch]\nwords\n", 3, "A minor"),
        ({"tonality_name": "Eb"}, "[ch]Cm[/ch] [ch]Ab[/ch] [ch]Eb[/ch] [ch]Bb[/ch] [ch]Cm[/ch]\nwords\n", None,
         "C minor"),
    ],
    ids=("hotel-california", "named-by-the-sound", "no-capo", "stated", "stated-major", "named-minor", "G-major",
         "C-capo-3", "A-capo-9", "relative-minor-capo-3", "relative-minor-flats"),
)
def test_a_key_the_tab_names_by_its_letter_alone_is_minor_when_its_chords_say_the_parallel_minor(
        conn, cfg, raw, content, capo, key):
    s = add_song(conn)
    keep_sheet(conn, cfg, s, raw=raw, content=content, meta=None if capo is None else {"capo": capo})
    assert song_key(conn, cfg.library_dir, s) == SongKey(key, "tab")


@pytest.mark.parametrize("capo", [2, "2", "2.0", 2.0])
def test_the_capo_is_read_from_sheet_json_as_the_sheets_chordpro_file_reads_it(conn, cfg, capo):
    # render.py's .cho takes UG's capo as a whole number of a guitar's frets (keys.sheet_capo), so the key is read with
    # that capo too: "B" names the sound of Hotel California's A minor shapes only with the capo on fret 2
    from caracole.render import _capo

    assert _capo({"capo": capo}) == 2
    s = add_song(conn)
    keep_sheet(conn, cfg, s, raw={"tonality_name": "B"}, content=HOTEL, meta={"capo": capo})
    assert song_key(conn, cfg.library_dir, s) == SongKey("B minor", "tab")


@pytest.mark.parametrize(("capo", "fret"), [(24, 24), ("24", 24), (25, None), ("40", None), (40.0, None),
                                           (3000000000, None), (-3, None), (0, None)])
def test_a_capo_past_a_guitars_24_frets_is_no_capo_as_the_sheet_reads_it(capo, fret):
    from caracole.keys import sheet_capo
    from caracole.render import _chordpro_text
    from caracole.viewer.sheet import parse_sheet

    assert sheet_capo({"capo": capo}) == fret
    # the .cho render.py writes with it reads the same capo
    assert parse_sheet(_chordpro_text("[ch]Am[/ch]\n", title="T", artist="A", capo=sheet_capo({"capo": capo}))).capo \
        == fret


def test_a_lacuerda_sheets_tono_named_by_its_letter_alone_is_minor_when_its_chords_say_so(conn, cfg):
    s = add_song(conn)
    keep_sheet(conn, cfg, s, provider="lacuerda", content="Tono: La\n\n" + AM_F_C_G)
    assert song_key(conn, cfg.library_dir, s) == SongKey("A minor", "tab")


def test_without_the_tabs_word_the_key_is_estimated_from_the_chords(conn, cfg):
    s = add_song(conn)
    keep_sheet(conn, cfg, s, raw={"tonality_name": ""})
    assert song_key(conn, cfg.library_dir, s) == SongKey("A minor", "chords")


def test_a_key_ug_gives_that_is_no_key_is_passed_over(conn, cfg):
    s = add_song(conn)
    keep_sheet(conn, cfg, s, raw={"tonality_name": "Standard"})
    assert song_key(conn, cfg.library_dir, s) == SongKey("A minor", "chords")


def test_an_auto_sheet_has_the_key_the_audio_model_heard(conn, cfg):
    s = add_song(conn)
    keep_auto_sheet(conn, cfg, s, raw={"model": "btc_large_voca", "key": "B minor"})
    assert song_key(conn, cfg.library_dir, s) == SongKey("B minor", "audio")


def test_an_older_auto_sheet_has_the_key_of_its_chords_which_came_from_the_audio(conn, cfg):
    s = add_song(conn)
    keep_auto_sheet(conn, cfg, s)
    assert song_key(conn, cfg.library_dir, s) == SongKey("E minor", "audio")


def test_a_human_sheet_with_no_chords_leaves_the_key_to_the_audio(conn, cfg):
    s = add_song(conn)
    keep_sheet(conn, cfg, s, content="Just the words\nand no chords\n")
    keep_auto_sheet(conn, cfg, s, raw={"key": "C"})
    assert song_key(conn, cfg.library_dir, s) == SongKey("C", "audio")


def test_the_human_sheet_wins_over_the_audio(conn, cfg):
    s = add_song(conn)
    keep_sheet(conn, cfg, s)
    keep_auto_sheet(conn, cfg, s, raw={"key": "C"})
    assert song_key(conn, cfg.library_dir, s) == SongKey("A minor", "chords")


def test_a_song_without_a_sheet_has_no_key(conn, cfg):
    assert song_key(conn, cfg.library_dir, add_song(conn)) is None


def test_a_link_in_place_of_sheet_json_is_never_read(conn, cfg, tmp_path):
    s = add_song(conn)
    keep_sheet(conn, cfg, s)
    elsewhere = tmp_path / "private.json"
    elsewhere.write_text(json.dumps({"content": "Key: G\n\n[ch]G[/ch]\n"}))
    sheet_json = song_dir(cfg.library_dir, s) / "sheet.json"
    sheet_json.unlink()
    sheet_json.symlink_to(elsewhere)
    assert song_key(conn, cfg.library_dir, s) is None


def test_a_sheet_json_that_is_no_json_gives_no_estimate_but_ugs_key_still_counts(conn, cfg):
    s = add_song(conn)
    keep_sheet(conn, cfg, s, raw={"tonality_name": "F"})
    (song_dir(cfg.library_dir, s) / "sheet.json").write_text("{not json")
    assert song_key(conn, cfg.library_dir, s) == SongKey("F", "tab")
    other = add_song(conn, "Radiohead", "Creep")
    keep_sheet(conn, cfg, other, tab_id="1")
    (song_dir(cfg.library_dir, other) / "sheet.json").write_text("[1, 2]")
    assert song_key(conn, cfg.library_dir, other) is None


def test_a_sheet_json_nested_too_deep_to_decode_is_no_json_either(conn, cfg):
    # Any synced device can write one; json.loads raises RecursionError, not ValueError, on it.
    s = add_song(conn)
    keep_sheet(conn, cfg, s, raw={"tonality_name": "F"})
    keep = add_song(conn, "Radiohead", "Creep")
    keep_sheet(conn, cfg, keep, tab_id="1")
    for song in (s, keep):
        (song_dir(cfg.library_dir, song) / "sheet.json").write_text("[" * 100_000 + "]" * 100_000)
    assert song_key(conn, cfg.library_dir, s) == SongKey("F", "tab")
    assert song_key(conn, cfg.library_dir, keep) is None


def test_info_json_written_before_keys_gets_them_once(conn, cfg):
    s = add_song(conn)
    keep_sheet(conn, cfg, s, raw={"tonality_name": "Bm"})
    info = song_dir(cfg.library_dir, s) / "info.json"
    info.write_text(json.dumps({"key": s.key}))  # as an older caracole wrote it: the song's identity
    assert refresh_info_keys(conn, cfg.library_dir) == 1
    assert json.loads(info.read_text())["key"] == "B minor"
    info.write_text("{}")
    assert refresh_info_keys(conn, cfg.library_dir) == 0
    assert info.read_text() == "{}"


def test_info_json_an_older_caracole_wrote_gets_a_key_read_as_now_once(conn, cfg):
    # caracole read a tab's "A" as A major whatever its chords until INFO_VERSION 2
    from caracole.db import kv_set_json
    from caracole.keys import INFO_VERSION_KEY

    s = add_song(conn)
    keep_sheet(conn, cfg, s, raw={"tonality_name": "A"}, content=HOTEL, meta={"capo": 2})
    info = song_dir(cfg.library_dir, s) / "info.json"
    info.write_text(json.dumps({"key": "A", "key_source": "tab"}))
    kv_set_json(conn, INFO_VERSION_KEY, 1)
    assert refresh_info_keys(conn, cfg.library_dir) == 1
    assert json.loads(info.read_text())["key"] == "A minor"


def test_info_json_of_a_letter_alone_over_its_relative_minor_gets_that_minor_once(conn, cfg):
    # until INFO_VERSION 4, a tab's "C" over A minor's chords with capo 3 was read as C major
    from caracole.db import kv_set_json
    from caracole.keys import INFO_VERSION_KEY

    s = add_song(conn)
    keep_sheet(conn, cfg, s, raw={"tonality_name": "C"}, meta={"capo": 3},
               content="[ch]Am[/ch] [ch]F[/ch] [ch]C[/ch] [ch]G[/ch] [ch]Am[/ch]\nwords\n")
    info = song_dir(cfg.library_dir, s) / "info.json"
    info.write_text(json.dumps({"key": "C", "key_source": "tab"}))
    kv_set_json(conn, INFO_VERSION_KEY, 3)
    assert refresh_info_keys(conn, cfg.library_dir) == 1
    assert json.loads(info.read_text())["key"] == "A minor"


def test_info_json_of_a_letter_alone_with_capo_9_gets_its_minor_key_once(conn, cfg):
    # until INFO_VERSION 3, a tab's "A" over A minor's chords with capo 9 was read as A major (C major shapes)
    from caracole.db import kv_set_json
    from caracole.keys import INFO_VERSION_KEY

    s = add_song(conn)
    keep_sheet(conn, cfg, s, raw={"tonality_name": "A"}, meta={"capo": 9},
               content="[ch]Am[/ch] [ch]F[/ch] [ch]C[/ch] [ch]G[/ch] [ch]Am[/ch]\nwords\n")
    info = song_dir(cfg.library_dir, s) / "info.json"
    info.write_text(json.dumps({"key": "A", "key_source": "tab"}))
    kv_set_json(conn, INFO_VERSION_KEY, 2)
    assert refresh_info_keys(conn, cfg.library_dir) == 1
    assert json.loads(info.read_text())["key"] == "A minor"


def test_refreshing_makes_no_folder_for_a_song_without_files(conn, cfg):
    s = add_song(conn)
    assert refresh_info_keys(conn, cfg.library_dir) == 0
    assert not song_dir(cfg.library_dir, s).exists()


def test_an_info_json_that_cant_be_written_is_tried_again_next_time(conn, cfg, monkeypatch, caplog):
    s = add_song(conn)
    keep_sheet(conn, cfg, s)

    def refuse(*args, **kwargs):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr("caracole.keys.write_info", refuse)
    assert refresh_info_keys(conn, cfg.library_dir) == 0
    assert "Permission denied" in caplog.text
    monkeypatch.undo()
    assert refresh_info_keys(conn, cfg.library_dir) == 1
    info = json.loads((song_dir(cfg.library_dir, s) / "info.json").read_text())
    assert (info["key"], info["key_source"]) == ("A minor", "chords")


def test_the_pages_bring_info_json_up_to_date(conn, cfg):
    from caracole.overrides import Overrides
    from caracole.todo import write_pages

    s = add_song(conn)
    keep_sheet(conn, cfg, s, raw={"tonality_name": "G"})
    write_pages(conn, cfg, Overrides(), datetime(2026, 10, 19, tzinfo=UTC))
    assert json.loads((song_dir(cfg.library_dir, s) / "info.json").read_text())["key"] == "G"


def test_a_song_key_reads_as_its_source_says():
    assert SongKey("A minor", "tab").describe() == "A minor (from the tab)"
    assert SongKey("C", "chords").describe() == "C major (guessed from the chords)"
    assert SongKey("F#", "audio").describe() == "F# major (from the audio)"


def test_one_info_json_that_cant_be_written_leaves_the_others_alone(conn, cfg, monkeypatch):
    from caracole import library

    good, bad = add_song(conn), add_song(conn, "Radiohead", "Creep")
    keep_sheet(conn, cfg, good)
    keep_sheet(conn, cfg, bad, tab_id="1")
    real = library.write_atomic

    def refuse(path, data):
        if path.parent == song_dir(cfg.library_dir, bad):
            raise PermissionError(13, "Permission denied")
        return real(path, data)

    monkeypatch.setattr(library, "write_atomic", refuse)
    assert refresh_info_keys(conn, cfg.library_dir) == 1
    info = song_dir(cfg.library_dir, good) / "info.json"
    inode = info.stat().st_ino
    refresh_info_keys(conn, cfg.library_dir)  # tries the other one again, every time
    assert info.stat().st_ino == inode  # and leaves this one, whose bytes are the same, alone
