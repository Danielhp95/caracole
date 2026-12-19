"""caracole/video.py: a video's sound, by the machine's ffmpeg over small videos it makes (helpers/videos.py)."""

import os
import stat
import subprocess
import threading
import time
from dataclasses import replace

import pytest
from helpers.videos import FFMPEG, clip, cut, needs_ffmpeg, run

from caracole import audio_store, video
from caracole.audio_store import AudioError


@pytest.fixture
def with_ffmpeg(cfg):
    return replace(cfg, ffmpeg_bin=FFMPEG or "ffmpeg")


def taken(cfg, path, *, audio=None, **kw):
    """What the store would stage of the file: its bytes' format, length and tags; None for an audio file as it is."""
    head = path.read_bytes()[:audio_store.HEAD]
    with video.folder(cfg) as into:
        sound = video.sound_of(cfg, path, into, video.sniff(head),
                               audio=audio_store.sniff(head) is not None if audio is None else audio, **kw)
        return None if sound is None else (audio_store.examine(sound), sound.read_bytes())


def left(cfg):
    return sorted(p.name for p in cfg.cache_dir.glob("video-*")) if cfg.cache_dir.exists() else []


def test_the_first_bytes_say_what_may_be_a_video():
    assert video.sniff(b"\x00\x00\x00\x14ftypqt  ") == "MP4"
    assert video.sniff(b"\x1a\x45\xdf\xa3\x01") == "Matroska"
    for head in (b"", b"ftyp", b"ID3\x04", b"RIFF\x00\x00\x00\x00AVI "):
        assert video.sniff(head) is None


@needs_ffmpeg
@pytest.mark.parametrize("name, codec, fmt", [
    ("a.mp4", "aac", "M4A"), ("a.m4v", "aac", "M4A"), ("a.mov", "aac", "M4A"), ("a.mkv", "aac", "M4A"),
    ("a.mkv", "libmp3lame", "MP3"), ("a.mkv", "flac", "FLAC"), ("a.webm", "libopus", "Ogg"),
    ("a.webm", "libvorbis", "Ogg"), ("a.mkv", "ac3", "FLAC"), ("a.mov", "pcm_s16le", "FLAC"),
])
def test_each_containers_sound_is_an_audio_file_the_store_reads(with_ffmpeg, tmp_path, name, codec, fmt):
    path = clip(tmp_path / name, codec)
    found, data = taken(with_ffmpeg, path)
    assert found.format == fmt and found.duration == pytest.approx(2, abs=0.1)
    assert (found.tags["artist"], found.tags["title"]) == ("Nick Cani", "Vikingos veganos")
    assert b"mp4v" not in data
    assert taken(with_ffmpeg, path)[1] == data  # the same video, the same file
    assert left(with_ffmpeg) == []


@needs_ffmpeg
@pytest.mark.parametrize("name", ["live: at home.mp4", "-first.mkv", "100%d.mkv"])
def test_a_files_name_is_never_read_as_an_address_or_an_option(with_ffmpeg, tmp_path, monkeypatch, name):
    clip(tmp_path / name)
    monkeypatch.chdir(tmp_path)
    from pathlib import Path

    assert taken(with_ffmpeg, Path(name))[0].format == "M4A"


@needs_ffmpeg
def test_an_m4a_with_a_cover_is_the_audio_file_it_is(with_ffmpeg, tmp_path):
    run("-f", "lavfi", "-i", "sine=d=1", "-f", "lavfi", "-i", "testsrc=s=32x32:d=1", "-map", "0", "-map", "1",
        "-frames:v", "1", "-c:v", "png", "-disposition:v", "attached_pic", tmp_path / "song.m4a")
    assert taken(with_ffmpeg, tmp_path / "song.m4a") is None


@needs_ffmpeg
def test_a_video_with_no_sound_or_that_cant_be_read_is_refused(with_ffmpeg, tmp_path):
    for name in ("mute.mp4", "mute.mkv"):
        with pytest.raises(AudioError) as e:
            taken(with_ffmpeg, clip(tmp_path / name, None))
        assert (str(e.value), e.value.status) == (audio_store.NO_SOUND, 415)
    (tmp_path / "junk.mkv").write_bytes(b"\x1a\x45\xdf\xa3" + b"junk" * 100)
    with pytest.raises(AudioError) as e:
        taken(with_ffmpeg, tmp_path / "junk.mkv")
    assert (str(e.value), e.value.status) == (audio_store.UNREAD_VIDEO, 415)
    assert left(with_ffmpeg) == []


@needs_ffmpeg
def test_a_video_cut_short_is_refused_and_a_track_shorter_than_the_picture_is_not(with_ffmpeg, tmp_path):
    """ffmpeg ends well on each."""
    piped = clip(tmp_path / "whole.mkv", seconds=4)
    run("-i", piped, "-c", "copy", "-map_metadata", "-1", "-f", "matroska", "-live", "0", tmp_path / "b.mkv")
    for path in (clip(tmp_path / "a.mkv", seconds=4), tmp_path / "b.mkv",
                 clip(tmp_path / "a.mp4", seconds=4, extra=("-movflags", "faststart"))):
        with pytest.raises(AudioError) as e:
            taken(with_ffmpeg, cut(path, 0.5))
        assert str(e.value) == audio_store.UNREAD_VIDEO
    for name in ("short.mkv", "short.mp4"):
        found, _ = taken(with_ffmpeg, clip(tmp_path / name, seconds=1, picture=5))
        assert found.duration == pytest.approx(1, abs=0.1)


def delayed(path, sound, *extra, seconds=3, delay="2"):
    """A picture and, from ``delay`` on, ``seconds`` of a tone."""
    run("-f", "lavfi", "-i", "testsrc=s=64x64:r=5:d=6", "-itsoffset", delay, "-f", "lavfi", "-i", f"sine=d={seconds}",
        "-c:v", "libvpx" if path.suffix == ".webm" else "mpeg4", "-c:a", sound, *extra, path)
    return path


@needs_ffmpeg
@pytest.mark.parametrize("name, codec", [("a.mkv", "aac"), ("a.mkv", "ac3"), ("a.mkv", "flac"), ("a.mkv", "libmp3lame"),
                                         ("a.mkv", "libopus"), ("a.webm", "libvorbis"), ("a.mp4", "aac")])
def test_a_sound_that_starts_late_or_whose_clock_does_is_whole(with_ffmpeg, tmp_path, name, codec):
    for path in (delayed(tmp_path / name, codec),
                 delayed(tmp_path / f"on-{name}", codec, "-output_ts_offset", "1000")):
        assert taken(with_ffmpeg, path)[0].duration == pytest.approx(3, abs=0.1), path.name
    if not name.endswith(".mp4"):
        with pytest.raises(AudioError, match="damaged"):
            taken(with_ffmpeg, cut(tmp_path / name, 0.6))


@needs_ffmpeg
@pytest.mark.parametrize("codec", ["libmp3lame", "ac3", "flac", "aac", "libopus"])
def test_a_video_that_states_no_length_is_whole_unless_its_bytes_end_early(with_ffmpeg, tmp_path, codec):
    path = tmp_path / "live.mkv"
    with open(path, "wb") as f:  # to a pipe: no length, as a recording still being written has none
        subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=64x64:r=5:d=5", "-f", "lavfi",
                        "-i", "sine=d=3", "-c:v", "mpeg4", "-c:a", codec, "-f", "matroska", "pipe:1"], stdout=f,
                       check=True)
    assert taken(with_ffmpeg, path)[0].duration == pytest.approx(3, abs=0.1)
    with pytest.raises(AudioError, match="damaged"):
        taken(with_ffmpeg, cut(path, 0.4))


@needs_ffmpeg
@pytest.mark.parametrize("codec", ["ac3", "libmp3lame", "flac"])
def test_a_sound_stretched_to_its_picture_is_whole(with_ffmpeg, tmp_path, codec):
    """Its packets 1.3 times as far apart (mkvmerge --sync 0:0,1.3): the track ends at 3.9 s and holds 3 s."""
    path = tmp_path / "stretched.mkv"
    run("-i", clip(tmp_path / "a.mkv", codec, seconds=3), "-c", "copy", "-map_metadata:s", "-1",
        "-bsf:a", "setts=ts=TS*1.3", path)
    assert taken(with_ffmpeg, path)[0].duration == pytest.approx(3, abs=0.1)
    with pytest.raises(AudioError, match="damaged"):
        taken(with_ffmpeg, cut(path, 0.5))


@needs_ffmpeg
def test_a_flac_says_the_length_of_what_was_taken(with_ffmpeg, tmp_path, monkeypatch):
    path = clip(tmp_path / "a.mkv", "flac", seconds=6)
    monkeypatch.setattr(video, "MAX_SECONDS", 2)
    assert taken(with_ffmpeg, path)[0].duration == pytest.approx(3, abs=0.1)
    monkeypatch.undo()
    with pytest.raises(AudioError, match="damaged"):
        taken(replace(with_ffmpeg), cut(path, 0.5))


@needs_ffmpeg
def test_no_more_than_the_longest_song_is_taken(with_ffmpeg, tmp_path, monkeypatch):
    monkeypatch.setattr(video, "MAX_SECONDS", 1)
    found, _ = taken(with_ffmpeg, clip(tmp_path / "film.mkv", seconds=6))
    assert 1 < found.duration < 2.2


@needs_ffmpeg
def test_an_uploads_sound_past_the_stores_size_is_seen_to_be(with_ffmpeg, tmp_path, monkeypatch):
    monkeypatch.setattr(video, "AUDIO_MAX", 20_000)
    monkeypatch.setattr(video, "OVER", 4_000)
    path = clip(tmp_path / "big.mov", "pcm_s16le", seconds=20)
    with video.folder(with_ffmpeg) as into:
        sound = video.sound_of(with_ffmpeg, path, into, "MP4", audio=False)
        assert 20_000 < sound.stat().st_size < 200_000
    assert taken(with_ffmpeg, path, upload=False)[0].duration == pytest.approx(20, abs=0.1)


def stub(tmp_path, body):
    """An ffmpeg of the test's own (with an ffprobe that lists a picture and a sound): its path."""
    tmp_path.mkdir(exist_ok=True)
    for name, text in (("ffmpeg", body), ("ffprobe", """echo '{"streams":[{"codec_type":"video"},
        {"codec_type":"audio","codec_name":"aac","channels":2}],"format":{"duration":"2"}}'""")):
        (tmp_path / name).write_text(f"#!/bin/sh\n{text}\n")
        (tmp_path / name).chmod(0o755)
    return str(tmp_path / "ffmpeg")


def alive(pid_file):
    try:
        os.kill(int(pid_file.read_text()), 0)
    except ProcessLookupError:
        return False
    return True


@pytest.mark.slow
@pytest.mark.parametrize("ends", ["time", "client", "interrupt"])
def test_a_run_is_killed_at_its_time_when_its_client_goes_or_on_an_interrupt(cfg, tmp_path, monkeypatch, ends):
    pid = tmp_path / "pid"
    cfg = replace(cfg, ffmpeg_bin=stub(tmp_path / "bin", f"echo $$ > {pid}; exec sleep 60"))
    (tmp_path / "a.mkv").write_bytes(b"\x1a\x45\xdf\xa3")
    monkeypatch.setattr(video, "SLICE", 0.02)

    def gone():
        if pid.exists() and pid.read_text() and ends == "interrupt":
            raise KeyboardInterrupt
        return ends == "client" and pid.exists() and bool(pid.read_text())

    if ends == "time":
        monkeypatch.setattr(video, "UPLOAD_TIMEOUT", 0.5)
    with pytest.raises(KeyboardInterrupt if ends == "interrupt" else AudioError) as e:
        taken(cfg, tmp_path / "a.mkv", gone=gone)
    if ends != "interrupt":
        assert str(e.value) == (audio_store.GONE if ends == "client" else audio_store.UNREAD_VIDEO)
    assert not alive(pid) and left(cfg) == []


@pytest.mark.slow
def test_one_extraction_runs_at_a_time_and_one_waiting_ends_with_its_client(cfg, tmp_path, monkeypatch):
    cfg = replace(cfg, ffmpeg_bin=stub(tmp_path / "bin", "exit 1"))
    (tmp_path / "a.mkv").write_bytes(b"\x1a\x45\xdf\xa3")
    monkeypatch.setattr(video, "SLICE", 0.02)
    with video._one:
        with pytest.raises(AudioError) as e:
            taken(cfg, tmp_path / "a.mkv", gone=lambda: True)
    assert str(e.value) == audio_store.GONE
    with pytest.raises(AudioError) as e:  # let go of: the next one runs
        taken(cfg, tmp_path / "a.mkv")
    assert str(e.value) == audio_store.UNREAD_VIDEO


@pytest.mark.slow
def test_a_disk_that_fills_is_said_so_and_a_killed_programs_child_holds_nothing_up(cfg, tmp_path, monkeypatch):
    (tmp_path / "a.mkv").write_bytes(b"\x1a\x45\xdf\xa3")
    full = replace(cfg, ffmpeg_bin=stub(tmp_path / "full", "echo 'x: No space left on device' >&2; exit 228"))
    with pytest.raises(AudioError) as e:
        taken(full, tmp_path / "a.mkv")
    assert (str(e.value), e.value.status) == (audio_store.NO_ROOM, 507)
    monkeypatch.setattr(video, "UPLOAD_TIMEOUT", 0.3)
    wrapped = replace(cfg, ffmpeg_bin=stub(tmp_path / "wrapped", "sleep 8"))
    started = time.monotonic()
    with pytest.raises(AudioError):
        taken(wrapped, tmp_path / "a.mkv")
    assert time.monotonic() - started < 5


def test_its_folder_is_private_and_one_no_process_holds_goes(cfg):
    cfg.cache_dir.mkdir(parents=True, exist_ok=True)
    old = cfg.cache_dir / "video-0123456789abcdef"
    old.mkdir()
    (old / "video").write_bytes(b"x")
    other = cfg.cache_dir / "video-mine"
    other.mkdir()
    with video.folder(cfg) as held:
        assert not old.exists()  # as the next one is made
        assert stat.S_IMODE(held.stat().st_mode) == 0o700
        old.mkdir()
        assert video.sweep(cfg.cache_dir) == [old.name]  # never one in use
        assert held.is_dir()
    assert not held.exists() and other.is_dir()


def test_a_sweep_never_takes_a_folder_between_its_making_and_its_lock(cfg, monkeypatch):
    real, swept = os.mkdir, []

    def mkdir(path, *args, **kw):
        real(path, *args, **kw)
        if "video-" in str(path):
            sweeping = threading.Thread(target=lambda: swept.append(video.sweep(cfg.cache_dir)))
            sweeping.start()
            sweeping.join(0.2)

    monkeypatch.setattr(video.os, "mkdir", mkdir)
    with video.folder(cfg) as held:
        for _ in range(100):
            if swept:
                break
            time.sleep(0.02)
        assert swept == [[]] and held.is_dir()


@pytest.mark.slow
def test_serves_stop_ends_the_extraction_running_and_leaves_no_folder(cfg, tmp_path):
    pid, ended = tmp_path / "pid", []
    slow = replace(cfg, ffmpeg_bin=stub(tmp_path / "bin", f"echo $$ > {pid}; exec sleep 60"))
    (tmp_path / "a.mkv").write_bytes(b"\x1a\x45\xdf\xa3")

    def take():
        try:
            taken(slow, tmp_path / "a.mkv")
        except AudioError as e:
            ended.append(str(e))

    with video.serving(cfg.cache_dir):
        running = threading.Thread(target=take, daemon=True)
        running.start()
        while not (pid.exists() and pid.read_text()):
            time.sleep(0.02)
    assert not alive(pid) and left(cfg) == []
    running.join(5)
    assert ended == [audio_store.GONE]
    with video.serving(cfg.cache_dir), video.folder(cfg) as held:  # served again in this process
        assert held.is_dir()


def test_without_ffmpeg_or_its_ffprobe_there_are_no_programs(cfg, tmp_path):
    assert video.programs(cfg) is None
    alone = tmp_path / "ffmpeg"
    alone.write_text("#!/bin/sh\n")
    alone.chmod(0o755)
    assert video.programs(replace(cfg, ffmpeg_bin=str(alone))) is None
