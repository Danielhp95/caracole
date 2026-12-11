import os
import subprocess
import sys
import wave
from pathlib import Path

import pytest
from mutagen.id3 import TALB, TIT2, TPE1
from mutagen.wave import WAVE

from caracole.lyrics import Lyrics
from caracole.music import AUDIO_EXTENSIONS, read_audio, scan_music
from caracole.songs import get_song, update_song

from conftest import add_song, subprocess_pythonpath


def make_wav(path: Path, seconds: float = 1.0, *, artist=None, title=None, album=None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"\x00\x00" * int(8000 * seconds))
    if artist or title or album:
        f = WAVE(path)
        f.add_tags()
        if artist:
            f.tags.add(TPE1(encoding=3, text=artist))
        if title:
            f.tags.add(TIT2(encoding=3, text=title))
        if album:
            f.tags.add(TALB(encoding=3, text=album))
        f.save()
    return path


def test_read_audio_tags_and_duration(tmp_path):
    p = make_wav(tmp_path / "x.wav", 2.0, artist="Radiohead", title="Creep", album="Pablo Honey")
    af = read_audio(p)
    assert (af.artist, af.title, af.album) == ("Radiohead", "Creep", "Pablo Honey")
    assert abs(af.duration_s - 2.0) < 0.01
    assert af.mtime == os.stat(p).st_mtime


def test_read_audio_filename_fallback(tmp_path):
    af = read_audio(make_wav(tmp_path / "Soda Stereo - De Música Ligera.wav"))
    assert (af.artist, af.title) == ("Soda Stereo", "De Música Ligera")
    af = read_audio(make_wav(tmp_path / "Soda Stereo" / "Canción Animal" / "03 - De Música Ligera.wav"))
    assert (af.artist, af.title) == ("Soda Stereo", "De Música Ligera")


def test_read_audio_unreadable_file(tmp_path):
    p = tmp_path / "Radiohead - Creep.mp3"
    p.write_bytes(b"not really audio")
    af = read_audio(p)
    assert (af.artist, af.title, af.duration_s) == ("Radiohead", "Creep", None)


def test_a_damaged_file_whose_reader_raises_something_else_is_read_by_its_name(conn, tmp_path):
    # A WavPack header whose sample-rate bits are out of mutagen's table makes it raise IndexError: one damaged file
    # anywhere in Music/ never stops the scan.
    p = tmp_path / "Soda Stereo - De Musica Ligera.wv"
    p.write_bytes(b"wvpk \x00\x00\x00\x10\x04" + bytes(16) + b"\xde?" + bytes(10))
    af = read_audio(p)
    assert (af.artist, af.title, af.duration_s) == ("Soda Stereo", "De Musica Ligera", None)
    s = add_song(conn)
    assert scan_music(conn, tmp_path).matched == 1
    assert get_song(conn, s.id).audio_path == str(p)


def test_tags_matched(conn, tmp_path):
    s = add_song(conn, "Radiohead", "Creep", duration_ms=2000)
    make_wav(tmp_path / "music" / "a.wav", 2.0, artist="Radiohead", title="Creep (Remastered)")
    stats = scan_music(conn, tmp_path / "music")
    assert (stats.seen, stats.matched, stats.unmatched) == (1, 1, [])
    song = get_song(conn, s.id)
    assert song.audio_path == str(tmp_path / "music" / "a.wav") and song.audio_mtime


def test_cjk_tags_matched(conn, tmp_path):
    s = add_song(conn, "宋冬野", "斑马，斑马", duration_ms=1000)
    make_wav(tmp_path / "music" / "banma.wav", 1.0, artist="宋冬野", title="斑马斑马")
    scan_music(conn, tmp_path / "music")
    assert get_song(conn, s.id).audio_path.endswith("banma.wav")


def test_fuzzy_match(conn, tmp_path):
    s = add_song(conn, "Enanitos Verdes", "Lamento Boliviano", duration_ms=None)
    make_wav(tmp_path / "music" / "x.wav", artist="Los Enanitos Verdes", title="Lamento Boliviano")
    scan_music(conn, tmp_path / "music")
    assert get_song(conn, s.id).audio_path is not None


def test_duration_mismatch_rejected(conn, tmp_path):
    s = add_song(conn, "Radiohead", "Creep", duration_ms=238000)
    make_wav(tmp_path / "music" / "a.wav", 2.0, artist="Radiohead", title="Creep")
    stats = scan_music(conn, tmp_path / "music")
    assert stats.matched == 0 and len(stats.unmatched) == 1
    assert get_song(conn, s.id).audio_path is None


def test_missing_file_clears_audio_path(conn, tmp_path):
    s = add_song(conn, "Radiohead", "Creep", duration_ms=None)
    p = make_wav(tmp_path / "music" / "a.wav", artist="Radiohead", title="Creep")
    make_wav(tmp_path / "music" / "b.wav", artist="Soda Stereo", title="Sobredosis de TV")
    scan_music(conn, tmp_path / "music")
    p.unlink()
    scan_music(conn, tmp_path / "music")
    assert get_song(conn, s.id).audio_path is None


def test_a_file_gone_while_the_scan_reads_tags_is_skipped(conn, tmp_path, monkeypatch):
    import mutagen

    s = add_song(conn, "Radiohead", "Creep", duration_ms=None)
    make_wav(tmp_path / "music" / "a.wav", artist="Radiohead", title="Creep")
    gone = make_wav(tmp_path / "music" / "b.wav", artist="Blur", title="Song 2")
    real = mutagen.File

    def a_synced_device_deletes_it_meanwhile(path, *args, **kwargs):
        if Path(path) == gone:
            gone.unlink()  # after the scan listed the folder
        return real(path, *args, **kwargs)

    monkeypatch.setattr(mutagen, "File", a_synced_device_deletes_it_meanwhile)
    stats = scan_music(conn, tmp_path / "music")
    assert (stats.seen, stats.matched, stats.unmatched) == (1, 1, [])
    assert get_song(conn, s.id).audio_path == str(tmp_path / "music" / "a.wav")


def test_missing_music_dir_is_fine(conn, tmp_path):
    stats = scan_music(conn, tmp_path / "nope")
    assert (stats.seen, stats.matched) == (0, 0)


def test_extensions():
    assert {".mp3", ".flac", ".m4a", ".ogg", ".opus", ".wav"} <= set(AUDIO_EXTENSIONS)


@pytest.mark.slow
def test_the_pages_load_no_tag_reader():
    # inbox.py, which the pages and the server import for its constants, compares names with this
    # module's Names: mutagen is imported only to read a file's tags.
    code = ("import sys; import caracole.library_page, caracole.todo, caracole.web.files; "
            "print(sorted(m for m in sys.modules if m.startswith('mutagen')))")
    src = Path(__file__).resolve().parents[1] / "src"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                         env={"PYTHONPATH": subprocess_pythonpath(src)})
    assert out.stdout.strip() == "[]"


@pytest.mark.slow
def test_the_inbox_loads_no_http_client():
    # web/files.py imports inbox.py for its extensions: scoring a download's names with Names reads
    # no lyrics, so neither brings in lyrics.py, http.py and the httpx they load.
    code = ("import sys; import caracole.inbox, caracole.web.files; print(sorted(m for m in sys.modules "
            "if m in ('caracole.lyrics', 'caracole.http') or m.startswith(('httpx', 'rich'))))")
    src = Path(__file__).resolve().parents[1] / "src"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                         env={"PYTHONPATH": subprocess_pythonpath(src)})
    assert out.stdout.strip() == "[]"


# --- a disk that isn't there tonight --------------------------------------------------------


def linked_purchase(conn, music: Path):
    s = add_song(conn, "Soda Stereo", "Persiana Americana", duration_ms=None)
    make_wav(music / "Soda Stereo" / "Soda Stereo - Persiana Americana.wav")
    scan_music(conn, music)
    path = get_song(conn, s.id).audio_path
    assert path
    return s, path


def test_a_missing_music_folder_unlinks_nothing(conn, tmp_path):
    music = tmp_path / "music"
    s, path = linked_purchase(conn, music)
    music.rename(tmp_path / "music-unmounted")
    assert scan_music(conn, music).seen == 0
    assert get_song(conn, s.id).audio_path == path


def test_an_empty_music_folder_unlinks_nothing(conn, tmp_path):
    # An unmounted disk leaves its mount point behind: an empty folder.
    music = tmp_path / "music"
    s, path = linked_purchase(conn, music)
    (music / "Soda Stereo").rename(tmp_path / "elsewhere")
    assert scan_music(conn, music).seen == 0
    assert get_song(conn, s.id).audio_path == path


# --- an audio file you gave caracole ------------------------------------------------------------


def test_a_purchase_the_scan_finds_never_takes_an_uploads_place(conn, cfg):
    # The owner's decision of 2026-11-25: a file you give a song (audio_store.py) is its audio, and stays so.
    from helpers.audio_files import given

    from caracole.audio_store import folder

    s = add_song(conn, "Radiohead", "Creep", duration_ms=2000)
    mine = given(conn, cfg.state_dir, s, "FLAC", 2.0)
    before = get_song(conn, s.id)
    bought = make_wav(cfg.music_dir / "Radiohead - Creep.wav", 2.0, artist="Radiohead", title="Creep")
    stats = scan_music(conn, cfg.music_dir, uploads=folder(cfg))
    after = get_song(conn, s.id)
    assert (after.audio_path, after.audio_mtime) == (str(mine), before.audio_mtime) and mine.exists()
    assert stats.unmatched == []  # the purchase is the song's, all the same
    # An upload that is gone is let go of, as a purchase that is: the purchase is the song's audio then.
    mine.unlink()
    scan_music(conn, cfg.music_dir, uploads=folder(cfg))
    assert get_song(conn, s.id).audio_path == str(bought)


# --- which file is the song's -----------------------------------------------------------------

BRICK = "Another Brick in the Wall, Pt. 2"


def test_the_exact_track_wins_over_an_album_sibling(conn, tmp_path):
    # A wanted.txt line gives no duration, and the files are named, not tagged. Pt. 1 sorts
    # first, and its title is 97% alike.
    s = add_song(conn, "Pink Floyd", BRICK, duration_ms=None)
    album = tmp_path / "music" / "Pink Floyd" / "The Wall"
    for part in (1, 2, 3):
        make_wav(album / f"Pink Floyd - Another Brick in the Wall, Pt. {part}.wav")
    stats = scan_music(conn, tmp_path / "music")
    assert Path(get_song(conn, s.id).audio_path).name == f"Pink Floyd - {BRICK}.wav"
    assert stats.matched == 1 and len(stats.unmatched) == 2


def test_the_exact_track_replaces_a_sibling_linked_before_it_arrived(conn, tmp_path):
    s = add_song(conn, "Pink Floyd", BRICK, duration_ms=None)
    music = tmp_path / "music"
    make_wav(music / "Pink Floyd - Another Brick in the Wall, Pt. 1.wav")
    scan_music(conn, music)  # nothing tells it from Pt. 2: no tags, no duration
    make_wav(music / f"Pink Floyd - {BRICK}.wav")
    scan_music(conn, music)
    assert Path(get_song(conn, s.id).audio_path).name == f"Pink Floyd - {BRICK}.wav"


def with_lrclib_duration(conn, song, seconds: float):
    record = {"id": 1, "trackName": song.title, "artistName": song.artist, "duration": seconds,
              "plainLyrics": "words to sing", "syncedLyrics": None}
    lyrics = Lyrics.from_record(record).to_json()
    update_song(conn, song.id, lyrics_status="found", lyrics_json=lyrics)


def test_lrclib_duration_guards_a_fuzzy_match_when_the_song_has_none(conn, tmp_path):
    s = add_song(conn, "Pink Floyd", BRICK, duration_ms=None)
    with_lrclib_duration(conn, s, 239.0)
    make_wav(tmp_path / "music" / "Pink Floyd - Another Brick in the Wall, Pt. 1.wav", 2.0)
    stats = scan_music(conn, tmp_path / "music")
    assert stats.matched == 0 and get_song(conn, s.id).audio_path is None


def test_lrclib_duration_does_not_overrule_the_exact_track(conn, tmp_path):
    # The file is the song by name; LRCLIB may have timed another edit of it.
    s = add_song(conn, "Radiohead", "Creep", duration_ms=None)
    with_lrclib_duration(conn, s, 238.0)
    make_wav(tmp_path / "music" / "Radiohead - Creep.wav", 2.0)
    scan_music(conn, tmp_path / "music")
    assert get_song(conn, s.id).audio_path is not None


def test_a_fuzzy_title_needs_a_clear_lead_over_the_next_title(conn, tmp_path):
    # Tagged "(Part 1)" and "(Part 2)": neither is "Pt. 2" by identity, and both come close.
    s = add_song(conn, "Pink Floyd", BRICK, duration_ms=None)
    music = tmp_path / "music"
    make_wav(music / "1.wav", artist="Pink Floyd", title="Another Brick in the Wall (Part 1)")
    make_wav(music / "2.wav", artist="Pink Floyd", title="Another Brick in the Wall (Part 2)")
    stats = scan_music(conn, music)
    assert get_song(conn, s.id).audio_path is None
    assert stats.matched == 0 and len(stats.unmatched) == 2


def test_a_file_as_close_to_two_songs_links_to_neither(conn, tmp_path):
    one = add_song(conn, "Pink Floyd", "Another Brick in the Wall, Pt. 1", duration_ms=None)
    two = add_song(conn, "Pink Floyd", BRICK, duration_ms=None)
    title = "Another Brick in the Wall (Part 2)"
    make_wav(tmp_path / "music" / "x.wav", artist="Pink Floyd", title=title)
    scan_music(conn, tmp_path / "music")
    assert get_song(conn, one.id).audio_path is None and get_song(conn, two.id).audio_path is None


# Tags cut short, each scoring on the song's title less than MATCH_MARGIN ahead of the other's: a
# title that close is a rival only when its artist is close too. "Lamento Bolivia" scores 94 and 88;
# "Lamento Bolivi" 90.3 and 82.4, just above where Names.score stops comparing artists.
ALMOST_AS_CLOSE = pytest.mark.parametrize(
    ("tag", "rival"), [("Lamento Bolivia", "Lamento Bolivariano"), ("Lamento Bolivi", "Mi Lamento Boliviano")]
)


def tagged_lamento(conn, tmp_path, other_artist: str, tag: str, rival: str):
    song = add_song(conn, "Enanitos Verdes", "Lamento Boliviano", duration_ms=None)
    other = add_song(conn, other_artist, rival, duration_ms=None)
    make_wav(tmp_path / "music" / "x.wav", artist="Enanitos Verdes", title=tag)
    scan_music(conn, tmp_path / "music")
    return get_song(conn, song.id), get_song(conn, other.id)


@ALMOST_AS_CLOSE
def test_a_title_almost_as_close_by_the_same_artist_links_neither_song(conn, tmp_path, tag, rival):
    song, other = tagged_lamento(conn, tmp_path, "Enanitos Verdes", tag, rival)
    assert song.audio_path is None and other.audio_path is None


@ALMOST_AS_CLOSE
def test_a_title_almost_as_close_by_another_artist_is_no_rival(conn, tmp_path, tag, rival):
    song, other = tagged_lamento(conn, tmp_path, "Rafael Hernández", tag, rival)
    assert song.audio_path is not None and other.audio_path is None


def test_a_second_copy_of_the_track_leaves_the_link_alone(conn, tmp_path):
    s = add_song(conn, "Radiohead", "Creep", duration_ms=None)
    music = tmp_path / "music"
    first = make_wav(music / "b" / "Radiohead - Creep.wav")
    scan_music(conn, music)
    make_wav(music / "a" / "Radiohead - Creep.wav")  # sorts first
    stats = scan_music(conn, music)
    assert get_song(conn, s.id).audio_path == str(first)
    assert stats.matched == 2


def test_traditional_tags_link_to_the_simplified_song(conn, tmp_path):
    # 斑馬斑馬 and 斑马斑马 are the same title, compared as pinyin.
    s = add_song(conn, "宋冬野", "斑马斑马", duration_ms=None)
    make_wav(tmp_path / "music" / "banma.wav", artist="宋冬野", title="斑馬斑馬")
    scan_music(conn, tmp_path / "music")
    assert get_song(conn, s.id).audio_path.endswith("banma.wav")


def test_tags_in_two_scripts_link_to_the_song_written_in_one(conn, tmp_path):
    # Stores tag non-Latin music the way UG names it: the original, a romanization, a translation.
    banma = add_song(conn, "宋冬野", "斑马斑马", duration_ms=None)
    other = add_song(conn, "宋冬野", "董小姐", duration_ms=None)
    make_wav(tmp_path / "music" / "a.wav", artist="Song Dongye (宋冬野)", title="斑马 斑马 Banma Banma Zebra Zebra")
    make_wav(tmp_path / "music" / "b.wav", artist="Song Dongye", title="董小姐 Miss Dong")

    stats = scan_music(conn, tmp_path / "music")

    assert stats.matched == 2
    assert get_song(conn, banma.id).audio_path.endswith("a.wav")
    assert get_song(conn, other.id).audio_path.endswith("b.wav")


def test_a_generic_part_of_a_tag_links_nothing(conn, tmp_path):
    s = add_song(conn, "宋冬野", "Remix", duration_ms=None)
    make_wav(tmp_path / "music" / "a.wav", artist="宋冬野", title="斑马斑马 Remix")
    scan_music(conn, tmp_path / "music")
    assert get_song(conn, s.id).audio_path is None


def test_the_scan_counts_a_headerless_mp3s_frames_once_until_the_file_changes(conn, tmp_path, monkeypatch):
    import json

    from caracole import mpeg_frames
    from caracole.db import kv_get

    fixtures = Path(__file__).parent / "fixtures" / "audio"
    music = tmp_path / "Music"
    music.mkdir()
    for name in ("short-guess.mp3", "xing.mp3"):
        (music / name).write_bytes((fixtures / name).read_bytes())
    counted: list[str] = []
    real = mpeg_frames.counted_length

    def counting(source):
        counted.append(Path(source).name)
        return real(source)

    monkeypatch.setattr(mpeg_frames, "counted_length", counting)

    scan_music(conn, music)
    assert counted == ["short-guess.mp3", "xing.mp3"]
    scan_music(conn, music)  # nothing changed: the headerless one from the record, the other's first frame read again
    assert counted == ["short-guess.mp3", "xing.mp3", "xing.mp3"]
    record = json.loads(kv_get(conn, "music:frames"))
    assert list(record) == [str(music / "short-guess.mp3")]
    assert record[str(music / "short-guess.mp3")][2] == pytest.approx(386 * 1152 / 44100)

    (music / "short-guess.mp3").write_bytes((fixtures / "short-guess.mp3").read_bytes() + b"\x00")  # changed
    (music / "xing.mp3").unlink()
    scan_music(conn, music)
    assert counted[3:] == ["short-guess.mp3"]
    (music / "short-guess.mp3").unlink()
    make_wav(music / "x.wav")
    scan_music(conn, music)
    assert json.loads(kv_get(conn, "music:frames")) == {}  # a file gone leaves the record


# --- a purchase moved keeps what was heard of it ---------------------------------------------------------------------


@pytest.mark.parametrize("to", ["renamed", "another folder", "touched"])
def test_a_purchase_relinked_where_it_moved_takes_its_transcript_and_verdicts_with_it(conn, tmp_path, to):
    from caracole.autochords import transcript as tr
    from caracole.db import kv_get_json

    music = tmp_path / "music"
    s, path = linked_purchase(conn, music)
    song = get_song(conn, s.id)
    tr.keep_transcript(conn, song, tr.Transcript("[00:01.00]hola\n", song.audio_path, song.audio_mtime, tr.MODEL,
                                                 "es", "cpu", 0, "2026-11-20T00:00:00Z"))
    tr.note_hearing_failed(conn, song, "2026-11-20T00:00:00Z", "the GPU")
    old = Path(path)
    new = {"renamed": old.with_name("01 Soda Stereo - Persiana Americana.wav"),
           "another folder": music / "Old" / old.name, "touched": old}[to]
    new.parent.mkdir(parents=True, exist_ok=True)
    os.rename(old, new)
    if to == "touched":
        os.utime(new, (song.audio_mtime + 60, song.audio_mtime + 60))
    scan_music(conn, music)
    after = get_song(conn, s.id)
    assert after.audio_path == str(new)
    for prefix in (tr.TRANSCRIPT, tr.HEARING_FAILED):
        record = kv_get_json(conn, f"{prefix}{s.id}")
        assert (record["audio"], record["audio_mtime"]) == (after.audio_path, after.audio_mtime), prefix


def test_a_purchase_replaced_by_other_bytes_leaves_its_transcript_unpointed(conn, tmp_path):
    from caracole.autochords import transcript as tr
    from caracole.db import kv_get_json

    music = tmp_path / "music"
    s, path = linked_purchase(conn, music)
    song = get_song(conn, s.id)
    tr.keep_transcript(conn, song, tr.Transcript("[00:01.00]hola\n", song.audio_path, song.audio_mtime, tr.MODEL,
                                                 "es", "cpu", 0, "2026-11-20T00:00:00Z"))
    Path(path).unlink()
    make_wav(music / "Persiana Americana (live).wav", 2.0, artist="Soda Stereo", title="Persiana Americana")
    scan_music(conn, music)
    after = get_song(conn, s.id)
    assert after.audio_path != path
    assert kv_get_json(conn, f"{tr.TRANSCRIPT}{s.id}")["audio"] == path
    assert tr.transcript_of(conn, after) is None
