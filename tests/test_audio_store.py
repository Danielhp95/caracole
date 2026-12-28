"""audio_store.py: the audio files you give caracole for a song, kept in caracole's own folder, ``state_dir/audio/``."""

from __future__ import annotations

import hashlib
import io
import os
import stat
import struct
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import add_song, subprocess_pythonpath
from helpers.audio_files import FORMATS as MADE
from helpers.audio_files import audio, mp4, ogg_speex, write

from caracole import audio_store
from caracole.audio_store import (
    AUDIO_MAX,
    EXPIRES,
    FORMATS,
    HEAD,
    MAX_SECONDS,
    NO_ROOM,
    NOT_AUDIO,
    ROOM,
    TOO_BIG,
    TOO_LONG,
    AudioError,
    drop,
    keep,
    stage,
    staged,
    sweep,
    tidy,
    uploaded,
)
from caracole.songs import get_song, update_song


@pytest.fixture(autouse=True)
def room(monkeypatch):
    """Room on the disk for every file kept (``ROOM`` is a GiB); test_too_little_room_is_refused says less."""
    monkeypatch.setattr(audio_store, "disk_usage", lambda path: SimpleNamespace(total=10**15, used=0, free=10**15))


def store(cfg) -> Path:
    return cfg.state_dir / "audio"


def names(cfg) -> list[str]:
    """What the store holds, by name, a moved upload's marker (``.upload-<id>.kept``) aside: none with no store."""
    return sorted(p.name for p in store(cfg).iterdir() if not p.name.endswith(".kept")) if store(cfg).exists() else []


def mode(path: Path) -> int:
    return stat.S_IMODE(os.lstat(path).st_mode)


def refused(status: int, call, *args, **kwargs) -> AudioError:
    with pytest.raises(AudioError) as e:
        call(*args, **kwargs)
    assert e.value.status == status, e.value
    return e.value


def ftyp(major: bytes, *compatible: bytes) -> bytes:
    body = major + b"\x00\x00\x00\x00" + b"".join(compatible)
    return struct.pack(">I", 8 + len(body)) + b"ftyp" + body


# --- what a file is ---------------------------------------------------------------------------------------------


def test_the_limits_and_the_formats():
    assert AUDIO_MAX == 128 * 1024 * 1024 and MAX_SECONDS == 30 * 60
    assert FORMATS == {"MP3": ".mp3", "M4A": ".m4a", "FLAC": ".flac", "WAV": ".wav", "Ogg": ".ogg", "AIFF": ".aiff"}
    assert set(MADE) == set(FORMATS)


@pytest.mark.parametrize("fmt", MADE)
def test_sniff_knows_each_format_by_its_bytes(fmt, tmp_path):
    assert audio_store.sniff(audio(fmt)[:HEAD]) == fmt
    tagged = write(tmp_path / f"tagged{FORMATS[fmt]}", fmt, artist="Radiohead", title="Creep")  # an MP3's ID3 tag comes first
    assert audio_store.sniff(tagged.read_bytes()[:HEAD]) == fmt


@pytest.mark.parametrize("head, fmt", [
    (b"ID3\x04\x00\x00\x00\x00\x00\x00", "MP3"),
    (b"\xff\xfb\x90\xc0", "MP3"),  # MPEG-1 Layer III
    (b"\xff\xf3\x48\xc4", "MP3"),  # MPEG-2 Layer III
    (b"\xff\xe3\x18\xc4", "MP3"),  # MPEG-2.5 Layer III
    (b"\xff\xfd\x90\xc0", "MP3"),  # MPEG-1 Layer II
    (ftyp(b"M4A ", b"M4A ", b"isom"), "M4A"),
    (ftyp(b"mp42", b"isom"), "M4A"),
    (ftyp(b"isom", b"iso2"), "M4A"),
    (ftyp(b"M4B "), "M4A"),
    (ftyp(b"dash", b"iso6", b"mp41"), "M4A"),  # YouTube's audio as yt-dlp takes it, before FFmpeg's fix-up
    (ftyp(b"M4A ", b"M4A ", b"isom", b"iso2"), "M4A"),  # FFmpeg's .m4a
    (ftyp(b"isom", b"iso2", b"mp41"), "M4A"),  # FFmpeg's .mp4
    (ftyp(b"iso5", b"iso6", b"mp41"), "M4A"),  # FFmpeg's for DASH
    (ftyp(b"mp41"), "M4A"),
    (ftyp(b"iso2"), "M4A"),
    (ftyp(b"M4V ", b"M4A ", b"mp42", b"isom"), "M4A"),  # one of its compatible brands: its audio track decides
    (b"fLaC\x00\x00\x00\x22", "FLAC"),
    (b"RIFF\x24\x00\x00\x00WAVEfmt ", "WAV"),
    (b"OggS\x00\x02", "Ogg"),
    (b"FORM\x00\x00\x00\x00AIFF", "AIFF"),
    (b"FORM\x00\x00\x00\x00AIFC", "AIFF"),
    (b"", None),
    (b"not really audio", None),
    (b"\xff\xf1\x50\x80", None),  # ADTS AAC, layer 0: no MP3
    (b"\xff\xfb\xf0\xc0", None),  # a bitrate no MPEG frame has
    (b"\xff\xfb\x9c\xc0", None),  # a sample rate no MPEG frame has
    (b"\xff\xeb\x90\xc0", None),  # MPEG version 1 is reserved
    (ftyp(b"qt  ", b"qt  "), None),  # QuickTime
    (ftyp(b"heic", b"mif1"), None),  # a picture
    (ftyp(b"avif", b"mif1", b"miaf"), None),
    (ftyp(b"M4V ", b"M4V "), None),  # iTunes' video
    (ftyp(b"3gp4", b"3gp4"), None),
    (ftyp(b"crx ", b"isom")[:12], None),  # brands cut off where the bytes end
    (b"RIFF\x24\x00\x00\x00AVI LIST", None),
    (b"FORM\x00\x00\x00\x008SVX", None),
    (b"\x89PNG\r\n\x1a\n", None),
    (b"%PDF-1.7", None),
])
def test_sniff_reads_the_bytes_alone(head, fmt):
    assert audio_store.sniff(head) == fmt


@pytest.mark.parametrize("fmt", MADE)
def test_each_format_is_read_with_its_length_and_tags(fmt, cfg, tmp_path):
    data = write(tmp_path / f"song{FORMATS[fmt]}", fmt, 2.0, artist="Radiohead", title="Creep",
                 album="Pablo Honey").read_bytes()
    up = stage(cfg, data, "song", named=())
    assert (up.format, up.path.suffix) == (fmt, FORMATS[fmt]) and abs(up.duration - 2.0) < 0.05
    assert up.tags == {"artist": "Radiohead", "title": "Creep", "album": "Pablo Honey"}


@pytest.mark.parametrize("fmt", MADE)
def test_a_file_of_your_own_is_read_as_an_upload_is(fmt, tmp_path):
    path = write(tmp_path / f"song{FORMATS[fmt]}", fmt, 2.0, artist="Radiohead", title="Creep", album="Pablo Honey")
    found = audio_store.examine(path)
    assert found.format == fmt and abs(found.duration - 2.0) < 0.05
    assert found.tags == {"artist": "Radiohead", "title": "Creep", "album": "Pablo Honey"}


def test_a_file_of_your_own_that_isnt_audio_is_refused(tmp_path):
    fake = tmp_path / "creep.mp3"
    fake.write_bytes(b"not really audio" * 10)
    assert str(refused(415, audio_store.examine, fake)) == NOT_AUDIO
    refused(415, audio_store.examine, tmp_path)  # a folder
    long = write(tmp_path / "long.flac", "FLAC", MAX_SECONDS + 1)
    assert str(refused(422, audio_store.examine, long)) == TOO_LONG
    with pytest.raises(FileNotFoundError):  # the disk's: no refusal
        audio_store.examine(tmp_path / "gone.mp3")


@pytest.mark.parametrize("major, compatible", [(b"dash", (b"iso6", b"mp41")), (b"isom", (b"iso2", b"mp41")),
                                               (b"iso5", (b"iso6", b"mp41")), (b"mp42", (b"isom", b"mp42"))])
def test_an_mp4_of_any_audio_brand_is_an_m4a(cfg, major, compatible):
    up = stage(cfg, mp4(1.5, major=major, compatible=compatible), "yt.webm", named=())
    assert (up.format, up.path.suffix, up.duration) == ("M4A", ".m4a", 1.5)


def test_an_mp4_with_no_audio_track_is_refused(cfg):
    # mutagen reads a video alone as long as the movie (its mvhd): the audio track it lacks is what refuses it.
    from mutagen.mp4 import MP4

    video = mp4(3.0, major=b"isom", compatible=(b"isom", b"iso2", b"avc1", b"mp41"), video=True)
    assert audio_store.sniff(video[:HEAD]) == "M4A" and MP4(io.BytesIO(video)).info.length == 3.0
    said = refused(415, stage, cfg, video, "clip.mp4", named=())
    assert str(said) == NOT_AUDIO and names(cfg) == []


def test_whatever_a_hostile_file_makes_the_tag_reader_raise_is_a_refusal(conn, cfg, tmp_path, monkeypatch):
    # mutagen 1.48's OggSpeex divides by its header's rate, unguarded: a rate of 0 raised ZeroDivisionError.
    said = refused(415, stage, cfg, ogg_speex(rate=0), "speex.ogg", named=())
    assert str(said) == NOT_AUDIO and names(cfg) == []
    from mutagen.wave import WAVE

    def raising(error):
        def load(self, *args, **kwargs):
            raise error
        return load

    for error in (ArithmeticError("anything"), AttributeError("a reader's bug"), MemoryError(), OSError("bytes")):
        monkeypatch.setattr(WAVE, "load", raising(error))
        refused(415, stage, cfg, audio("WAV"), "song.wav", named=())  # bytes in memory: whatever it is, theirs
    assert names(cfg) == []
    song = add_song(conn, "Radiohead", "Creep")
    with pytest.raises(OSError, match="the disk's"):  # reading a file of the disk: the disk's, no refusal
        monkeypatch.setattr(WAVE, "load", raising(OSError("the disk's")))
        keep(cfg, conn, song, write(tmp_path / "song.wav", "WAV"), move=False)
    with pytest.raises(KeyboardInterrupt):
        monkeypatch.setattr(WAVE, "load", raising(KeyboardInterrupt()))
        stage(cfg, audio("WAV"), "song.wav", named=())
    monkeypatch.undo()
    monkeypatch.setattr(audio_store, "disk_usage", lambda path: SimpleNamespace(total=10**15, used=0, free=10**15))
    up = stage(cfg, ogg_speex(rate=8000), "speex.ogg", named=())  # the same file at a rate is read
    assert (up.format, up.duration) == ("Ogg", 2.0)


def test_a_file_named_mp3_that_isnt_one_is_refused(conn, cfg, tmp_path):
    said = refused(415, stage, cfg, b"not really audio, whatever its name says" * 10, "song.mp3", named=())
    assert str(said) == NOT_AUDIO == "Not an audio file caracole reads (MP3, M4A, FLAC, WAV, Ogg or AIFF), nor a video."
    refused(415, stage, cfg, b"ID3\x04\x00\x00\x00\x00\x00\x00" + b"junk" * 100, "song.mp3", named=())  # no frame
    refused(415, stage, cfg, audio("WAV", 0), "silence.wav", named=())  # mutagen reads no length
    assert names(cfg) == []
    # A WAV named song.mp3 is a WAV, kept as one: the extension is caracole's, from the bytes.
    wav = stage(cfg, audio("WAV"), "song.mp3", named=())
    assert (wav.format, wav.path.suffix, wav.name) == ("WAV", ".wav", "song.mp3")
    song = add_song(conn, "Radiohead", "Creep")
    fake = tmp_path / "creep.mp3"
    fake.write_bytes(b"not really audio" * 10)
    refused(415, keep, cfg, conn, song, fake, move=False)
    refused(415, keep, cfg, conn, song, tmp_path, move=False)  # a folder
    assert get_song(conn, song.id).audio_path is None
    assert names(cfg) == sorted([wav.path.name, f".upload-{wav.id}.json"])


def test_a_file_past_the_limits_is_refused(conn, cfg, tmp_path, monkeypatch):
    said = refused(422, stage, cfg, audio("FLAC", MAX_SECONDS + 1), "long.flac", named=())
    assert str(said) == TOO_LONG == "That file is longer than 30 minutes."
    assert stage(cfg, audio("FLAC", MAX_SECONDS), "long.flac", named=()).duration == MAX_SECONDS
    song = add_song(conn, "Radiohead", "Creep")
    refused(422, keep, cfg, conn, song, write(tmp_path / "long.flac", "FLAC", MAX_SECONDS + 1), move=False)
    data = audio("MP3")
    monkeypatch.setattr(audio_store, "AUDIO_MAX", len(data) - 1)
    said = refused(413, stage, cfg, data, "song.mp3", named=())
    assert str(said) == TOO_BIG == ("That file is too big: an audio file is 128 MiB at most; `caracole audio FILE` "
                                    "takes any.")
    # The command takes any size: a file of its own is no upload.
    assert keep(cfg, conn, song, write(tmp_path / "big.mp3", "MP3"), move=False).exists()
    refused(400, stage, cfg, b"", "song.mp3", named=())
    refused(400, stage, cfg, data[:10], "\x00\x1f/", named=())  # no name left


# --- a staged upload ----------------------------------------------------------------------------------------------


def test_an_upload_is_staged_privately_and_one_unconfirmed_at_a_time(cfg, tmp_path):
    data = write(tmp_path / "creep.mp3", "MP3", artist="Radiohead", title="Creep", album="Pablo Honey").read_bytes()
    first = stage(cfg, data, "../../Music/01 Creep.mp3", named=())
    assert mode(store(cfg)) == 0o700
    assert audio_store.ID.fullmatch(first.id) and first.path == store(cfg) / f".upload-{first.id}.mp3"
    assert mode(first.path) == 0o600 and mode(store(cfg) / f".upload-{first.id}.json") == 0o600
    assert first.path.read_bytes() == data
    assert first.name == "01 Creep.mp3"  # its last part, a name to show: never a path
    assert (first.size, first.sha256, first.format) == (len(data), hashlib.sha256(data).hexdigest(), "MP3")
    assert abs(first.duration - 1.0) < 0.05
    assert first.tags == {"artist": "Radiohead", "title": "Creep", "album": "Pablo Honey"}
    assert staged(cfg, first.id) == first
    # Control characters out, and 255 characters at most; a job names the first, which stays.
    odd = stage(cfg, audio("WAV"), "C:\\Users\\me\\a\x00b\x1f\n" + "x" * 300 + ".wav", named={first.id})
    assert odd.name == ("ab" + "x" * 300)[:255] and odd.tags == {"artist": None, "title": None, "album": None}
    assert staged(cfg, first.id) == first and staged(cfg, odd.id) == odd
    # A new one lets go of every earlier one no job names.
    third = stage(cfg, audio("FLAC"), "c.flac", named={odd.id})
    refused(404, staged, cfg, first.id)
    assert staged(cfg, odd.id) == odd and staged(cfg, third.id) == third
    assert names(cfg) == sorted([odd.path.name, f".upload-{odd.id}.json", third.path.name,
                                 f".upload-{third.id}.json"])


def test_a_staged_id_names_one_regular_file_in_the_store_never_a_path_or_a_link(conn, cfg, tmp_path):
    for bad in ("../../caracole.sqlite", "0123456789ABCDEF", "0123456789abcde", "0123456789abcdef0",
                "0123456789abcdef/../x", "0123456789abcdef\n", "０１２３４５６７８９ａｂｃｄｅｆ", 42, None):
        refused(400, staged, cfg, bad)
        refused(400, drop, cfg, bad)
    refused(404, staged, cfg, "0123456789abcdef")
    secret = tmp_path / "secret"
    secret.write_bytes(audio("MP3"))
    up = stage(cfg, audio("MP3"), "a.mp3", named=())
    up.path.unlink()
    up.path.symlink_to(secret)  # a link planted in its place is never followed
    refused(404, staged, cfg, up.id)
    song = add_song(conn, "Radiohead", "Creep")
    refused(404, keep, cfg, conn, song, up.path, move=True)
    refused(404, keep, cfg, conn, song, secret, move=True)  # a move takes a staged upload alone
    assert secret.read_bytes() == audio("MP3") and get_song(conn, song.id).audio_path is None
    drop(cfg, up.id)  # the link goes, never what it points at
    assert not os.path.lexists(up.path) and secret.exists()
    # Two audio files under one id: neither is the upload.
    two = stage(cfg, audio("MP3"), "b.mp3", named=())
    (store(cfg) / f".upload-{two.id}.wav").write_bytes(audio("WAV"))
    refused(404, staged, cfg, two.id)


def test_a_link_in_place_of_the_store_is_refused(cfg, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir(mode=0o755)
    cfg.state_dir.mkdir(parents=True, exist_ok=True)
    store(cfg).symlink_to(elsewhere)
    refused(500, stage, cfg, audio("MP3"), "a.mp3", named=())
    assert list(elsewhere.iterdir()) == [] and mode(elsewhere) == 0o755


def test_a_staged_upload_is_dropped_now_or_swept_after_an_hour_unless_a_job_names_it(cfg):
    import time

    one = stage(cfg, audio("MP3"), "a.mp3", named=())
    two = stage(cfg, audio("WAV"), "b.wav", named={one.id})
    (store(cfg) / ".upload-0123456789abcdef.ogg").write_bytes(b"what a stopped upload left")
    (store(cfg) / "notes.txt").write_text("not caracole's")
    assert sweep(cfg, set()) == []  # nothing an hour old
    later = time.time() + EXPIRES + 1
    assert sorted(sweep(cfg, {two.id}, now=later)) == sorted([one.id, "0123456789abcdef"])
    refused(404, staged, cfg, one.id)
    assert staged(cfg, two.id) == two and (store(cfg) / "notes.txt").exists()
    drop(cfg, two.id)
    refused(404, staged, cfg, two.id)
    refused(404, drop, cfg, two.id)
    assert names(cfg) == ["notes.txt"]


# --- a song's own audio --------------------------------------------------------------------------------------------


def test_keep_names_it_by_song_and_digest_and_links_it(conn, cfg, tmp_path):
    song = add_song(conn, "Radiohead", "Creep")
    given = write(tmp_path / "home" / "creep.flac", "FLAC", 2.0)
    kept = keep(cfg, conn, song, given, move=False)
    digest = hashlib.sha256(given.read_bytes()).hexdigest()
    assert kept == store(cfg) / f"{song.id}-{digest[:16]}.flac"
    assert kept.read_bytes() == given.read_bytes() and given.exists()  # a file of yours is copied
    assert mode(kept) == 0o600 and mode(store(cfg)) == 0o700
    after = get_song(conn, song.id)
    assert (after.audio_path, after.audio_mtime) == (str(kept), kept.stat().st_mtime)
    assert uploaded(cfg, after) == kept
    # The same file again is the song's audio already: nothing changes.
    assert keep(cfg, conn, song, given, move=False) == kept
    assert get_song(conn, song.id).audio_mtime == after.audio_mtime
    # A staged upload is moved, and its record goes with it.
    other = add_song(conn, "Oasis", "Wonderwall")
    up = stage(cfg, audio("Ogg", 1.5), "wonderwall.opus", named=())
    moved = keep(cfg, conn, other, up.path, move=True)
    assert moved == store(cfg) / f"{other.id}-{up.sha256[:16]}.ogg" and mode(moved) == 0o600
    refused(404, staged, cfg, up.id)
    assert names(cfg) == sorted([kept.name, moved.name])  # nothing left over
    assert uploaded(cfg, get_song(conn, other.id)) == moved


def test_keep_remembers_the_name_the_file_was_given_under(conn, cfg, tmp_path):
    # Its auto sheet's raw names it (audio_name), a remake as the first sheet: kv audio:name:<id>, its name alone, as
    # a name to show, replaced by the next file given.
    from caracole.audio_store import NAME_KEY, given_name
    from caracole.db import kv_get

    song = add_song(conn, "Radiohead", "Creep")
    assert given_name(conn, song) is None
    keep(cfg, conn, song, write(tmp_path / "home" / "Creep (Live).flac", "FLAC", 2.0), move=False)
    assert given_name(conn, song) == kv_get(conn, f"{NAME_KEY}{song.id}") == "Creep (Live).flac"
    up = stage(cfg, audio("WAV", 2.0), "C:\\Users\\me\\creep\x07 take 2.wav", named=())
    keep(cfg, conn, song, up.path, move=True)
    assert given_name(conn, song) == "creep take 2.wav"  # the name it was sent under, shown: no folder, no control


def test_the_row_and_the_name_are_written_together_or_not_at_all(conn, cfg, tmp_path, monkeypatch):
    # One upload replacing another: a failure between the row's update and the name's write left the row naming the
    # new file under the old file's name, which the next auto sheet's raw would carry (audio_name).
    from caracole.audio_store import given_name

    song = add_song(conn, "Radiohead", "Creep")
    first = keep(cfg, conn, song, write(tmp_path / "home" / "Creep (Live).flac", "FLAC", 2.0), move=False)
    before = get_song(conn, song.id)

    def failing(conn, key, value):
        raise OSError("the name's write fails")

    monkeypatch.setattr(audio_store, "kv_set", failing)
    with pytest.raises(OSError):
        keep(cfg, conn, before, write(tmp_path / "home" / "Creep (Studio).flac", "FLAC", 3.0), move=False)
    after = get_song(conn, song.id)
    assert (after.audio_path, after.audio_mtime) == (str(first), before.audio_mtime)
    assert given_name(conn, after) == "Creep (Live).flac"


def test_the_name_key_is_one_of_the_per_song_records_a_merge_or_removal_deletes():
    from caracole.audio_store import NAME_KEY
    from caracole.songs import _PER_SONG_KV

    assert NAME_KEY in _PER_SONG_KV


def test_a_keep_finished_after_its_cut_off_remembers_the_name_too(conn, cfg, monkeypatch):
    from caracole.audio_store import adopt, given_name

    song = add_song(conn, "Radiohead", "Creep")
    up = stage(cfg, audio("MP3"), "creep take 3.mp3", named=())
    real = audio_store.update_song

    def killed(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(audio_store, "update_song", killed)
    with pytest.raises(KeyboardInterrupt):
        keep(cfg, conn, song, staged(cfg, up.id).path, move=True)
    monkeypatch.setattr(audio_store, "update_song", real)
    adopt(cfg, conn, song, up.id)
    assert given_name(conn, song) == "creep take 3.mp3"


def test_keep_refuses_a_song_no_longer_in_the_book(conn, cfg, tmp_path):
    song = add_song(conn, "Radiohead", "Creep")
    conn.execute("DELETE FROM songs WHERE id = ?", (song.id,))
    said = refused(404, keep, cfg, conn, song, write(tmp_path / "creep.mp3", "MP3"), move=False)
    assert str(said) == "Radiohead - Creep isn't in the library any more."
    up = stage(cfg, audio("MP3"), "creep.mp3", named=())
    refused(404, keep, cfg, conn, song, up.path, move=True)
    assert staged(cfg, up.id) == up  # the upload left where it was
    assert names(cfg) == sorted([up.path.name, f".upload-{up.id}.json"])


def test_a_songs_audio_is_an_upload_only_when_it_is_a_kept_file_of_the_store(conn, cfg, tmp_path):
    song = add_song(conn, "Radiohead", "Creep")
    kept = keep(cfg, conn, song, write(tmp_path / "creep.mp3", "MP3"), move=False)
    assert uploaded(cfg, get_song(conn, song.id)) == kept
    for path in (cfg.music_dir / "Creep.mp3", cfg.cache_dir / "youtube" / f"{song.id}-XFkzRNyygfk.m4a",
                 store(cfg) / "sub" / kept.name, store(cfg) / "notes.mp3"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"audio")
        update_song(conn, song.id, audio_path=str(path))
        assert uploaded(cfg, get_song(conn, song.id)) is None, path
    link = store(cfg) / f"{song.id}-{'0' * 16}.mp3"
    link.symlink_to(kept)
    update_song(conn, song.id, audio_path=str(link))
    assert uploaded(cfg, get_song(conn, song.id)) is None
    update_song(conn, song.id, audio_path=None)
    assert uploaded(cfg, get_song(conn, song.id)) is None


def test_an_upload_spelled_through_another_path_to_the_store_is_still_the_songs_upload(conn, cfg, tmp_path):
    # A process may spell state_dir otherwise (a link to it, ".."): the folder is the same, its files the song's.
    from caracole.music import scan_music
    from caracole.removal import plan_removal

    song = add_song(conn, "Radiohead", "Creep", duration_ms=None)
    given = write(tmp_path / "creep.mp3", "MP3")
    kept = keep(cfg, conn, song, given, move=False)
    alias = tmp_path / "alias"
    alias.symlink_to(cfg.state_dir)
    write(cfg.music_dir / "Radiohead - Creep.wav", "WAV", artist="Radiohead", title="Creep")
    for spelled in (alias / "audio" / kept.name, store(cfg) / ".." / "audio" / kept.name):
        update_song(conn, song.id, audio_path=str(spelled))
        assert uploaded(cfg, get_song(conn, song.id)) == kept
        assert plan_removal(conn, cfg, get_song(conn, song.id)).uploaded_audio == str(kept)
        assert tidy(conn, cfg) == 0 and kept.exists()
        scan_music(conn, cfg.music_dir, uploads=store(cfg))
        assert get_song(conn, song.id).audio_path == str(spelled)  # no purchase took its place
        assert keep(cfg, conn, song, given, move=False) == kept and kept.exists()  # the same file, never deleted
        assert get_song(conn, song.id).audio_path == str(kept)


def test_a_new_upload_replaces_the_songs_old_one(conn, cfg, tmp_path):
    song = add_song(conn, "Radiohead", "Creep")
    other = add_song(conn, "Oasis", "Wonderwall")
    first = keep(cfg, conn, song, write(tmp_path / "a.mp3", "MP3"), move=False)
    theirs = keep(cfg, conn, other, write(tmp_path / "b.mp3", "MP3", 2.0), move=False)
    up = stage(cfg, audio("WAV", 2.0), "creep.wav", named=())
    second = keep(cfg, conn, song, up.path, move=True)
    assert not first.exists() and second.exists() and theirs.exists()
    assert get_song(conn, song.id).audio_path == str(second)
    assert get_song(conn, other.id).audio_path == str(theirs)


def test_keep_takes_a_purchases_place_and_leaves_its_file_in_music(conn, cfg, tmp_path):
    # The owner's decision of 2026-11-25: a file you give a song is its audio, whatever it had.
    song = add_song(conn, "Radiohead", "Creep")
    bought = write(cfg.music_dir / "Radiohead - Creep.wav", "WAV", 2.0, artist="Radiohead", title="Creep")
    update_song(conn, song.id, audio_path=str(bought), audio_mtime=bought.stat().st_mtime)
    before = bought.read_bytes()
    kept = keep(cfg, conn, song, write(tmp_path / "mine.flac", "FLAC", 2.0), move=False)
    assert get_song(conn, song.id).audio_path == str(kept)
    assert bought.read_bytes() == before and sorted(cfg.music_dir.iterdir()) == [bought]
    # YouTube's audio too: the song's audio is the file now (youtube_fetch.tidy lets go of YouTube's).
    youtube = cfg.cache_dir / "youtube" / f"{song.id}-XFkzRNyygfk.m4a"
    youtube.parent.mkdir(parents=True)
    youtube.write_bytes(audio("M4A"))
    update_song(conn, song.id, audio_path=str(youtube))
    again = keep(cfg, conn, song, write(tmp_path / "mine.ogg", "Ogg"), move=False)
    assert get_song(conn, song.id).audio_path == str(again) and youtube.exists()


def test_too_little_room_is_refused(conn, cfg, tmp_path, monkeypatch):
    data = audio("MP3")
    free = {"bytes": 2 * len(data) + ROOM - 1}
    monkeypatch.setattr(audio_store, "disk_usage", lambda path: SimpleNamespace(total=10**12, used=0,
                                                                                 free=free["bytes"]))
    said = refused(507, stage, cfg, data, "song.mp3", named=())
    assert str(said) == NO_ROOM == "No room to keep it here."
    song = add_song(conn, "Radiohead", "Creep")
    refused(507, keep, cfg, conn, song, write(tmp_path / "song.mp3", "MP3"), move=False)
    assert names(cfg) == [] and get_song(conn, song.id).audio_path is None
    free["bytes"] += 1
    up = stage(cfg, data, "song.mp3", named=())
    free["bytes"] = 0  # a move takes no room
    assert keep(cfg, conn, song, up.path, move=True).exists()


def test_tidy_deletes_files_no_song_names(conn, cfg, tmp_path):
    song = add_song(conn, "Radiohead", "Creep")
    kept = keep(cfg, conn, song, write(tmp_path / "creep.mp3", "MP3"), move=False)
    orphan = store(cfg) / f"999-{'a' * 16}.mp3"  # a song merged into another, say
    orphan.write_bytes(b"audio")
    leftover = store(cfg) / ".keep-0123456789abcdef.part"  # what a copy cut short left
    leftover.write_bytes(b"half")
    up = stage(cfg, audio("WAV"), "b.wav", named=())  # serve's, until a job takes it or sweep
    mine = store(cfg) / "notes.txt"
    mine.write_text("not caracole's")
    assert tidy(conn, cfg) == 2
    assert kept.exists() and staged(cfg, up.id) == up and mine.exists()
    assert not orphan.exists() and not leftover.exists()
    conn.execute("DELETE FROM songs WHERE id = ?", (song.id,))
    assert tidy(conn, cfg) == 1 and not kept.exists()
    assert tidy(conn, cfg) == 0


def test_tidy_with_no_store_does_nothing(conn, cfg):
    assert tidy(conn, cfg) == 0 and not store(cfg).exists()


@pytest.mark.slow
def test_the_store_imports_no_tag_reader():
    # The pages and the server import it: mutagen is imported only to read a file.
    code = ("import sys; import caracole.audio_store, caracole.removal, caracole.pipeline, caracole.music; "
            "print(sorted(m for m in sys.modules if m.startswith('mutagen')))")
    src = Path(__file__).resolve().parents[1] / "src"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                         env={"PYTHONPATH": subprocess_pythonpath(src)})
    assert out.stdout.strip() == "[]"


# --- a song merged into another keeps the file given (songs._merge) --------------------------------------------------


def _two_spellings(conn):
    """Two records an older normalizer kept apart, which today's merges into the older one (test_songs.py's)."""
    from test_songs import older_song

    older = older_song(conn, "Los Enanitos Verdes", "Lamento Boliviano", "los-enanitos-verdes/lamento-boliviano",
                       source="wanted", source_id="los-enanitos-verdes/lamento-boliviano")
    newer = older_song(conn, "Enanitos Verdes", "Lamento Boliviano", "enanitos-verdes/lamento-boliviano",
                       source="wanted", source_id="enanitos-verdes/lamento-boliviano",
                       added_at="2026-09-05T00:00:00Z")
    return get_song(conn, older), get_song(conn, newer)


@pytest.mark.parametrize("on", ["newer", "older", "newer over a purchase on the older"])
def test_a_merge_keeps_the_file_given_and_tidy_lets_it_be(conn, cfg, tmp_path, on):
    # An upload always wins: whichever record held it, the merged song's audio is that file, under its own name (the
    # other song's id in it: every reader goes by the song's audio_path), so tidy keeps it, an auto sheet is due from
    # it, and removing the merged song deletes it.
    from helpers.audio_files import given

    from caracole.autochords.run import _skip_reason
    from caracole.overrides import Overrides
    from caracole.removal import plan_removal, remove_song
    from caracole.audio_store import NAME_KEY, given_name
    from caracole.db import kv_get, kv_set
    from caracole.songs import ensure_current_keys, list_songs

    older, newer = _two_spellings(conn)
    if on == "newer over a purchase on the older":
        bought = tmp_path / "Music" / "lamento.flac"
        bought.parent.mkdir()
        bought.write_bytes(audio("FLAC"))
        update_song(conn, older.id, audio_path=str(bought), audio_mtime=bought.stat().st_mtime)
    file = given(conn, cfg.state_dir, older if on == "older" else newer, "MP3")
    for who, record in (("older", older), ("newer", newer)):
        if who == on or (who == "newer" and on != "older"):
            kv_set(conn, f"{NAME_KEY}{record.id}", f"given to the {who}.mp3")
    ensure_current_keys(conn)
    (song,) = list_songs(conn)
    assert song.id == older.id and song.audio_path == str(file) and song.audio_mtime == file.stat().st_mtime
    assert tidy(conn, cfg) == 0 and file.exists()
    assert uploaded(cfg, song) == file
    assert _skip_reason(conn, song, Overrides()) is None  # its auto sheet is due, from the file
    # The name it was given under goes with the file: the merged song's
    assert given_name(conn, song) == f"given to the {'older' if on == 'older' else 'newer'}.mp3"
    assert kv_get(conn, f"{NAME_KEY}{newer.id}") is None
    remove_song(conn, cfg, plan_removal(conn, cfg, song))
    assert not file.exists()
    assert kv_get(conn, f"{NAME_KEY}{song.id}") is None  # and goes with a removal


@pytest.mark.parametrize("last_on", ["older", "newer"])
def test_a_merge_of_two_uploads_keeps_the_newer_and_lets_the_other_go(conn, cfg, last_on):
    # The file given last (its audio_mtime, the upload's time) is the owner's latest word, as a new upload replaces
    # the one before: the other file is no song's audio now, and the next tidy lets it go.
    from helpers.audio_files import given

    from caracole.audio_store import NAME_KEY, given_name
    from caracole.db import kv_set
    from caracole.songs import ensure_current_keys, list_songs

    older, newer = _two_spellings(conn)
    first_on, last_song = (newer, older) if last_on == "older" else (older, newer)
    first = given(conn, cfg.state_dir, first_on, "MP3")
    os.utime(first, (1_000_000, 1_000_000))
    update_song(conn, first_on.id, audio_mtime=first.stat().st_mtime)
    last = given(conn, cfg.state_dir, last_song, "WAV")
    kv_set(conn, f"{NAME_KEY}{first_on.id}", "first.mp3")
    kv_set(conn, f"{NAME_KEY}{last_song.id}", "last.wav")
    ensure_current_keys(conn)
    (song,) = list_songs(conn)
    assert song.audio_path == str(last)
    assert given_name(conn, song) == "last.wav"  # the name of the file it keeps
    assert tidy(conn, cfg) == 1 and last.exists() and not first.exists()


# --- the marker a moved upload leaves (``.upload-<id>.kept``) ------------------------------------------------------


def markers(cfg) -> list[str]:
    return sorted(p.name for p in store(cfg).iterdir() if p.name.endswith(".kept"))


def test_a_keep_cut_off_after_the_move_leaves_its_marker_and_tidy_spares_the_file(conn, cfg, monkeypatch):
    # The marker is written before the move, the staged record goes only once the song's row names the kept file: cut
    # off between the move and the row, the marker and the record name the kept file, which tidy leaves alone.
    song = add_song(conn, "Radiohead", "Creep")
    up = stage(cfg, audio("MP3"), "creep.mp3", named=())

    def killed(*args, **kwargs):
        raise KeyboardInterrupt  # the job stopped, a kill's place

    monkeypatch.setattr(audio_store, "update_song", killed)
    with pytest.raises(KeyboardInterrupt):
        keep(cfg, conn, song, staged(cfg, up.id).path, move=True)
    moved = store(cfg) / f"{song.id}-{up.sha256[:16]}.mp3"
    assert moved.exists() and get_song(conn, song.id).audio_path is None
    assert markers(cfg) == [f".upload-{up.id}.kept"]
    assert audio_store.marked(cfg, up.id).path == moved
    assert tidy(conn, cfg) == 0 and moved.exists()  # its keep isn't over: the upload's still
    assert sweep(cfg, (), now=up.at + EXPIRES + 1) == [] and moved.exists()  # nor is it a staged upload no job names


def test_stage_and_sweep_leave_markers_alone_and_sweep_lets_go_of_one_whose_file_is_gone(conn, cfg):
    song = add_song(conn, "Radiohead", "Creep")
    up = stage(cfg, audio("MP3"), "creep.mp3", named=())
    kept = keep(cfg, conn, song, staged(cfg, up.id).path, move=True)
    assert markers(cfg) == [f".upload-{up.id}.kept"]
    other = stage(cfg, audio("WAV"), "other.wav", named=())  # another file: every staged upload no job names goes
    assert markers(cfg) == [f".upload-{up.id}.kept"]
    assert sweep(cfg, (), now=other.at + EXPIRES + 1) == [other.id] and markers(cfg) == [f".upload-{up.id}.kept"]
    assert audio_store.marked(cfg, up.id).path == kept
    kept.unlink()
    sweep(cfg, ())
    assert markers(cfg) == [] and audio_store.marked(cfg, up.id) is None
    # One past the Journal's history (web/history.py DAYS) goes too: Try again can't come later.
    up2 = stage(cfg, audio("MP3", 2.0), "b.mp3", named=())
    keep(cfg, conn, song, staged(cfg, up2.id).path, move=True)
    sweep(cfg, (), now=time.time() + audio_store.MARKED + 1)
    assert markers(cfg) == []


def test_the_markers_life_is_the_journals_history(conn, cfg):
    from caracole.web.history import DAYS

    assert audio_store.MARKED == DAYS * 86400


# --- two rows naming one kept file ---------------------------------------------------------------------------------


def test_a_kept_file_another_song_names_is_never_deleted(conn, cfg, tmp_path):
    # However two rows came to name one file (identical bytes given to a song that took a merged song's id), removing
    # one song or replacing its audio leaves the file and the other song's audio.
    from helpers.audio_files import given

    from caracole.removal import brief, describe, plan_removal, remove_song

    one = add_song(conn, "Radiohead", "Creep")
    two = add_song(conn, "Oasis", "Wonderwall")
    shared = given(conn, cfg.state_dir, one, "MP3")
    update_song(conn, two.id, audio_path=str(shared), audio_mtime=shared.stat().st_mtime)
    keep(cfg, conn, get_song(conn, one.id), write(tmp_path / "new.wav", "WAV"), move=False)
    assert shared.exists() and get_song(conn, two.id).audio_path == str(shared)
    update_song(conn, one.id, audio_path=str(shared), audio_mtime=shared.stat().st_mtime)
    plan = plan_removal(conn, cfg, get_song(conn, one.id))
    assert plan.uploaded_audio is None and plan.audio is None
    goes, stays, _ = describe(plan, cfg)
    assert not any("audio file you gave" in line for line in goes) and "audio file you gave" not in brief(plan)
    remove_song(conn, cfg, plan)
    assert shared.exists() and get_song(conn, two.id).audio_path == str(shared)


def test_a_file_let_go_is_no_songs_audio_any_more_and_only_a_given_one_is(conn, cfg, tmp_path):
    from helpers.audio_files import given

    from caracole.audio_store import given_name, let_go

    one, two = add_song(conn, "Radiohead", "Creep"), add_song(conn, "Oasis", "Wonderwall")
    kept = keep(cfg, conn, one, write(tmp_path / "home" / "Creep (Live).flac", "FLAC", 2.0), move=False)
    assert let_go(cfg, conn, get_song(conn, one.id))
    after = get_song(conn, one.id)
    assert (after.audio_path, after.audio_mtime, given_name(conn, one)) == (None, None, None) and not kept.exists()
    assert not let_go(cfg, conn, after)  # nothing to let go of
    bought = write(cfg.music_dir / "Radiohead - Creep.wav", "WAV", 2.0)
    update_song(conn, one.id, audio_path=str(bought), audio_mtime=bought.stat().st_mtime)
    assert not let_go(cfg, conn, get_song(conn, one.id))  # yours: never deleted, still the song's
    assert bought.exists() and get_song(conn, one.id).audio_path == str(bought)
    shared = given(conn, cfg.state_dir, one, "MP3")  # one another song's row names too stays its audio
    update_song(conn, two.id, audio_path=str(shared), audio_mtime=shared.stat().st_mtime)
    assert let_go(cfg, conn, get_song(conn, one.id))
    assert shared.exists() and get_song(conn, two.id).audio_path == str(shared)


# --- sweep and a marker written before its move ---------------------------------------------------------------------


def _stopped_before_the_move(cfg, conn, monkeypatch):
    """A keep stopped after its marker and before the data's move (the data's rename raising): the song, the upload."""
    song = add_song(conn, "Radiohead", "Creep")
    up = stage(cfg, audio("MP3"), "creep.mp3", named=())
    real = audio_store.os.rename

    def rename(src, dst, *args, **kwargs):
        if str(src).endswith(".mp3"):
            raise KeyboardInterrupt
        return real(src, dst, *args, **kwargs)

    monkeypatch.setattr(audio_store.os, "rename", rename)
    with pytest.raises(KeyboardInterrupt):
        keep(cfg, conn, song, staged(cfg, up.id).path, move=True)
    monkeypatch.setattr(audio_store.os, "rename", real)
    assert markers(cfg) == [f".upload-{up.id}.kept"] and staged(cfg, up.id).path.exists()
    return song, up


def test_sweep_leaves_a_marker_and_its_staged_data_before_the_move(conn, cfg, monkeypatch):
    song, up = _stopped_before_the_move(cfg, conn, monkeypatch)
    sweep(cfg, ())  # no job holds it: still the keep's to finish
    sweep(cfg, (), now=up.at + EXPIRES + 1)
    assert markers(cfg) == [f".upload-{up.id}.kept"] and staged(cfg, up.id).path.exists()
    kept = keep(cfg, conn, song, staged(cfg, up.id).path, move=True)
    assert get_song(conn, song.id).audio_path == str(kept)


def test_sweep_lets_a_pre_move_marker_go_with_its_data_past_its_window(conn, cfg, monkeypatch):
    song, up = _stopped_before_the_move(cfg, conn, monkeypatch)
    sweep(cfg, (), now=time.time() + audio_store.MARKED + 1)
    assert markers(cfg) == [] and names(cfg) == []


def test_sweep_leaves_a_marker_a_job_holds_and_drops_one_with_neither_file_nor_data_at_once(conn, cfg, monkeypatch):
    song, up = _stopped_before_the_move(cfg, conn, monkeypatch)
    staged(cfg, up.id).path.unlink()  # the data gone, no kept file: only a job naming it keeps the marker
    sweep(cfg, (up.id,))
    assert markers(cfg) == [f".upload-{up.id}.kept"]
    sweep(cfg, ())
    assert markers(cfg) == [] and names(cfg) == []


def test_a_given_files_digits_are_read_from_its_kept_name_alone():
    from caracole.audio_store import given_sha16

    assert given_sha16("/var/lib/caracole/audio/12-0123456789abcdef.m4a") == "0123456789abcdef"
    for other in (None, "", "/music/12-0123456789abcdef.m4a", "/state/audio/12-0123456789abcdeg.m4a",
                  "/state/audio/12-0123456789abcdef.mkv", "/state/audio/.upload-0123456789abcdef.mp3"):
        assert given_sha16(other) is None, other
