"""youtube.py: YouTube's video addresses, picking a song's video from a search, and running yt-dlp.

yt-dlp is ``FakeYtDlp`` (helpers/fake_ytdlp.py), a script that answers from a plan: no test
reaches YouTube.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import threading
from dataclasses import dataclass, field

import pytest
from helpers.fake_ytdlp import FakeYtDlp, entry

from caracole.config import ProviderPolicy
from caracole.http import BudgetExhausted, ProviderBlocked, ProviderError
from caracole.youtube import (
    Video,
    VideoUnavailable,
    YtDlp,
    choose,
    parse_search,
    refused,
    search_query,
)
from caracole.youtube_urls import video_id_from_url, watch_url

ID = "dQw4w9WgXcQ"


# --- addresses ---------------------------------------------------------------------------------


@pytest.mark.parametrize("url", [
    f"https://www.youtube.com/watch?v={ID}",
    f"https://www.youtube.com/watch?v={ID}&list=PL123&index=4",
    f"https://youtube.com/watch?feature=share&v={ID}",
    f"http://m.youtube.com/watch?v={ID}",
    f"https://music.youtube.com/watch?v={ID}&si=abc",
    f"www.youtube.com/watch?v={ID}",
    f"https://youtu.be/{ID}",
    f"https://youtu.be/{ID}?t=42",
    f"https://www.youtube.com/shorts/{ID}",
    f"https://www.youtube.com/embed/{ID}",
    f"https://www.youtube.com/live/{ID}?feature=share",
    f"  https://WWW.YouTube.com/watch?v={ID}  ",
])
def test_a_videos_address_as_a_browser_shows_it_gives_its_id(url):
    assert video_id_from_url(url) == ID


@pytest.mark.parametrize("url", [
    "https://www.youtube.com/playlist?list=PL123",
    "https://www.youtube.com/@radiohead",
    "https://www.youtube.com/results?search_query=creep",
    "https://www.youtube.com/watch?v=short",
    f"https://www.youtube.com.evil.example/watch?v={ID}",
    f"https://example.com/watch?v={ID}",
    f"ftp://www.youtube.com/watch?v={ID}",
    ID,
    "none",
    "",
    5,
    None,
])
def test_anything_else_is_no_video(url):
    assert video_id_from_url(url) is None


def test_a_video_is_asked_for_at_its_plain_watch_address():
    assert watch_url(ID) == f"https://www.youtube.com/watch?v={ID}"
    assert Video(ID, "t", "c").url == watch_url(ID)


# --- search results ---------------------------------------------------------------------------


def test_a_flat_search_gives_each_results_id_title_channel_and_duration():
    text = (
        '{"_type": "playlist", "entries": ['
        f'{{"id": "{ID}", "title": "Creep", "channel": "Radiohead - Topic", "duration": 239.0, '
        f'"url": "https://www.youtube.com/watch?v={ID}"}},'
        '{"id": "AAAAAAAAAAA", "title": "Live now", "channel": "X", "duration": null, "live_status": "is_live",'
        ' "url": "https://www.youtube.com/watch?v=AAAAAAAAAAA"},'
        '{"id": "BBBBBBBBBBB", "title": "A short", "channel": "Y", "duration": 30,'
        ' "url": "https://www.youtube.com/shorts/BBBBBBBBBBB"},'
        '{"title": "no id"}, {"id": "bad id", "title": "x"}, 7'
        ']}'
    )
    videos = parse_search(text)
    assert [v.id for v in videos] == [ID, "AAAAAAAAAAA", "BBBBBBBBBBB"]
    assert videos[0] == Video(ID, "Creep", "Radiohead - Topic", 239.0)
    assert videos[1].live and not videos[0].live
    assert videos[2].short and not videos[0].short


@pytest.mark.parametrize("text", ["not json", "[" * 100_000], ids=["not JSON", "nested too deep"])
def test_a_search_answer_that_is_no_json_is_a_provider_error(text):
    with pytest.raises(ProviderError, match="youtube"):
        parse_search(text)


# --- choosing the song's video -----------------------------------------------------------------


@dataclass
class S:
    artist: str
    title: str
    artists: list[str] = field(default_factory=list)


def pick(song, *videos, expected=None, skip=()):
    found = choose(song, [Video(*v) if isinstance(v, tuple) else v for v in videos], expected, skip=skip)
    return found.id if found else None


def v(vid, title, channel, duration=239.0):
    return Video(vid.ljust(11, "x")[:11], title, channel, duration)


CREEP = S("Radiohead", "Creep")


def test_the_artists_topic_channel_comes_first_then_official_audio_then_the_artists_own_channel():
    video = v("video", "Radiohead - Creep (Official Video)", "Radiohead")
    lyrics = v("lyrics", "Radiohead - Creep (Lyrics)", "7clouds")
    audio = v("audio", "Radiohead - Creep (Official Audio)", "Radiohead")
    topic = v("topic", "Creep", "Radiohead - Topic")
    assert pick(CREEP, lyrics, video, audio, topic) == topic.id
    assert pick(CREEP, lyrics, video, audio) == audio.id
    assert pick(CREEP, lyrics, video) == video.id
    assert pick(CREEP, lyrics) == lyrics.id


def test_a_vevo_channel_is_the_artists_own():
    vevo = v("vevo", "Radiohead - Creep", "RadioheadVEVO")
    other = v("other", "Radiohead - Creep", "Music Channel 24")
    assert pick(CREEP, other, vevo) == vevo.id


def test_the_title_must_be_the_songs_not_one_that_starts_like_it():
    help_ = S("The Beach Boys", "Help")
    assert pick(help_, v("rhonda", "The Beach Boys - Help Me Rhonda", "The Beach Boys")) is None
    assert pick(help_, v("help", "The Beach Boys - Help!", "The Beach Boys")) == "helpxxxxxxx"
    # Quoted, or the artist and the title run together with words around them.
    assert pick(CREEP, v("quoted", "Radiohead 'Creep' official video", "Radiohead")) == "quotedxxxxx"
    assert pick(CREEP, v("plain", "Radiohead Creep Official Music Video HD", "Radiohead")) == "plainxxxxxx"


def test_the_artist_must_be_named_by_the_channel_or_the_title():
    assert pick(CREEP, v("other", "Creep", "Stone Temple Pilots - Topic")) is None
    assert pick(CREEP, v("anyone", "Creep (Official Audio)", "Someone Else")) is None
    assert pick(CREEP, v("fan", "Creep - Radiohead | lyrics", "lyricsfan")) == "fanxxxxxxxx"


def test_the_duration_must_fit_lrclibs_and_the_closest_wins():
    near = v("near", "Radiohead - Creep (Lyrics)", "lyricsfan", 243.0)
    off = v("off", "Creep", "Radiohead - Topic", 270.0)  # an album cut 30 s longer
    exact = v("exact", "Radiohead - Creep [Lyrics]", "other lyrics", 238.5)
    assert pick(CREEP, off, expected=239.0) is None
    assert pick(CREEP, near, off, expected=239.0) == near.id
    assert pick(CREEP, near, exact, expected=239.0) == exact.id  # within 2 s, synced lyrics fit it
    assert pick(CREEP, off) == off.id  # no duration to fit


def test_without_a_duration_to_fit_a_clip_or_a_compilation_is_no_song():
    assert pick(CREEP, v("clip", "Radiohead - Creep", "Radiohead", 20.0)) is None
    assert pick(CREEP, v("hour", "Radiohead - Creep", "Radiohead", 3600.0)) is None


@pytest.mark.parametrize("title", [
    "Creep - Radiohead (Acoustic Cover)",
    "Radiohead - Creep (Live at Glastonbury 1997)",
    "Radiohead - Creep (Karaoke Version)",
    "Radiohead - Creep (Instrumental)",
    "How to play Creep by Radiohead - Guitar Lesson",
    "Radiohead - Creep guitar tutorial (chords)",
    "Radiohead - Creep (slowed + reverb)",
    "Radiohead - Creep (sped up)",
    "Radiohead - Creep (Nightcore)",
    "Radiohead - Creep (8D Audio)",
    "Radiohead - Creep (Remix)",
    "Reacting to Radiohead - Creep (reaction)",
])
def test_covers_live_karaoke_lessons_and_slowed_versions_lose_to_the_song_and_win_only_alone(title):
    worse = v("worse", title, "Radiohead")
    song = v("song", "Radiohead - Creep (Lyrics)", "a lyrics channel")
    assert pick(CREEP, worse, song) == song.id
    assert pick(CREEP, worse) == worse.id  # better than nothing


def test_karaoke_in_the_style_of_the_artist_or_on_a_karaoke_channel_is_another_singers_version():
    lyrics = v("lyrics", "Radiohead - Creep (Lyrics)", "a lyrics channel")
    for karaoke in (v("style", "Creep - in the style of Radiohead", "KaraFun"),
                    v("famous", "Creep (Made Famous by Radiohead)", "Sing King"),
                    v("channel", "Radiohead - Creep", "Sing King"),
                    v("karaoke", "Radiohead - Creep", "Zoom Karaoke Official"),
                    v("nightcore", "Radiohead - Creep", "Nightcore Hits")):
        assert pick(CREEP, karaoke, lyrics) == lyrics.id, karaoke
        assert pick(CREEP, karaoke) == karaoke.id  # better than nothing
    # A word the artist's own name holds is no version: the band Live on its own channel.
    lightning = S("Live", "Lightning Crashes")
    assert pick(lightning, v("own", "Live - Lightning Crashes", "LiveVEVO"),
                v("lyrics", "Live - Lightning Crashes (Lyrics)", "lyrics")) == "ownxxxxxxxx"


def test_a_song_thats_live_or_acoustic_takes_its_own_version():
    live = S("Radiohead", "Creep - Live")
    concert = v("concert", "Radiohead - Creep (Live)", "Radiohead")
    studio = v("studio", "Creep", "Radiohead - Topic")
    assert pick(live, concert, studio) == concert.id
    acoustic = S("Radiohead", "Creep (Acoustic)")
    assert pick(acoustic, v("acoustic", "Radiohead - Creep (Acoustic)", "Radiohead"), studio) == "acousticxxx"


def test_streams_shorts_and_skipped_videos_are_never_picked():
    live = Video("livexxxxxxx", "Radiohead - Creep", "Radiohead", None, live=True)
    short = Video("shortxxxxxx", "Radiohead - Creep", "Radiohead", 239.0, short=True)
    gone = v("gone", "Creep", "Radiohead - Topic")
    assert pick(CREEP, live, short) is None
    assert pick(CREEP, gone, skip={gone.id}) is None


def test_names_in_two_scripts_meet():
    banma = S("宋冬野", "斑马，斑马")
    assert pick(banma, v("hanzi", "宋冬野 - 斑马，斑马 (Official Audio)", "宋冬野")) == "hanzixxxxxx"
    assert pick(banma, v("brackets", "宋冬野《斑马斑马》", "Song Dongye")) == "bracketsxxx"
    assert pick(banma, v("pinyin", "Song Dongye - Banma Banma", "Song Dongye - Topic")) == "pinyinxxxxx"
    assert pick(banma, v("twice", "Song Dongye 宋冬野 - Banma Banma 斑马斑马", "Modern Sky")) == "twicexxxxxx"
    assert pick(banma, v("other", "赵雷 - 成都", "赵雷")) is None


def test_a_chinese_title_held_in_a_longer_one_is_another_song():
    # Chinese doesn't space its words, so 雨 is in 雨下一整晚, and 晴天 in 晴天娃娃: other songs.
    rain = S("周杰伦", "雨")
    assert pick(rain, v("longer", "周杰伦 - 雨下一整晚", "周杰伦")) is None
    sunny = S("周杰伦", "晴天")
    doll = v("doll", "周杰伦 晴天娃娃", "someone", 240.0)
    topic = v("topic", "晴天", "周杰伦 - Topic", 243.0)
    assert pick(sunny, doll, topic, expected=239.0) == topic.id
    assert pick(sunny, doll, expected=239.0) is None
    assert pick(sunny, v("cover", "林俊杰 晴天", "周杰伦")) is None  # another singer's name glued to it


def test_a_chinese_title_glued_to_its_artist_and_a_channels_words_is_the_songs():
    sunny = S("周杰伦", "晴天")
    for title in ("周杰伦晴天", "周杰伦 晴天 官方MV", "【动态歌词】周杰伦 晴天", "晴天周杰伦完整版", "周杰倫晴天 高清"):
        assert pick(sunny, v("glued", title, "someone")) == "gluedxxxxxx", title
    music = S("周杰伦", "我的音乐")  # a title that ends in a word channels add
    assert pick(music, v("music", "周杰伦 我的音乐 MV", "someone")) == "musicxxxxxx"
    assert pick(S("陈奕迅", "K歌之王"), v("k", "陈奕迅K歌之王官方MV", "someone")) == "kxxxxxxxxxx"
    # A live version in Chinese is the song too, as "Live" is in English: picked only alone.
    banma = S("宋冬野", "斑马，斑马")
    live, studio = v("live", "宋冬野 斑马斑马 现场版", "someone"), v("studio", "宋冬野 斑马斑马", "someone")
    assert pick(banma, live, studio) == studio.id and pick(banma, live) == live.id


def test_a_chinese_title_standing_alone_among_other_words_is_the_song_but_an_exact_title_comes_first():
    sunny = S("周杰伦", "晴天")
    alone = v("alone", "周杰伦 Jay Chou 晴天 Sunny Day", "someone", 239.0)
    assert pick(sunny, alone, expected=239.0) == alone.id
    exact = v("exact", "周杰伦 - 晴天", "someone", 230.0)  # 9 s off, where the other is spot on
    assert pick(sunny, alone, exact, expected=239.0) == exact.id
    topic = v("topic", "晴天", "周杰伦 - Topic", 239.0)
    assert pick(sunny, alone, topic, expected=239.0) == topic.id


def test_any_of_the_songs_artists_counts():
    duet = S("Simon & Garfunkel", "The Boxer", ["Simon & Garfunkel", "Paul Simon"])
    assert pick(duet, v("paul", "Paul Simon - The Boxer (Official Audio)", "Paul Simon")) == "paulxxxxxxx"


def test_the_search_asks_for_the_artist_and_the_clean_title():
    assert search_query(S("Radiohead", "Creep - Remastered 2009")) == "Radiohead Creep"


# --- running yt-dlp ------------------------------------------------------------------------------


class Clock:
    def __init__(self):
        self.t = 1000.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.t += seconds


@pytest.fixture
def fake(tmp_path):
    return FakeYtDlp(tmp_path / "bin")


def runner(fake, tmp_path, *, budget=6, delay=(3.75, 7.5), events=None, clock=None, **kw):
    clock = clock or Clock()
    return YtDlp(fake.bin, ProviderPolicy(budget=budget, delay=delay), tmp_path / "cache",
                 on_event=events.append if events is not None else None, sleep=clock.sleep, clock=clock, **kw)


@pytest.mark.slow
def test_a_search_runs_yt_dlp_flat_with_no_cookies_config_or_plugins(fake, tmp_path):
    fake.search("Radiohead Creep", entry(ID, "Creep", "Radiohead - Topic", 239))
    found = runner(fake, tmp_path).search("Radiohead Creep")
    assert found == [Video(ID, "Creep", "Radiohead - Topic", 239.0)]
    (argv,) = fake.argvs()
    assert argv[-2:] == ["--", "ytsearch8:Radiohead Creep"]  # the query is never an option
    for flag in ("--ignore-config", "--no-plugin-dirs", "--no-cookies", "--no-cookies-from-browser",
                 "--no-remote-components", "--flat-playlist", "--dump-single-json", "--no-playlist"):
        assert flag in argv, flag
    assert not any(a.startswith(("--cookies", "--username", "--password", "--netrc", "--extractor-args",
                                 "--proxy")) for a in argv if a != "--cookies-from-browser")
    assert argv[argv.index("--sleep-requests") + 1] == "0.5"
    assert argv[argv.index("--cache-dir") + 1] == str(tmp_path / "cache" / "yt-dlp")
    assert argv[argv.index("--retries") + 1] == "0"


@pytest.mark.slow
def test_a_query_that_looks_like_an_option_is_still_the_query(fake, tmp_path):
    runner(fake, tmp_path).search("--exec rm -rf ~ Creep")
    assert fake.argvs()[0][-2:] == ["--", "ytsearch8:--exec rm -rf ~ Creep"]


@pytest.mark.slow
def test_a_download_takes_the_audio_alone_as_m4a_into_the_folder_given(fake, tmp_path):
    fake.video(ID, "Creep", "Radiohead - Topic", 239, ext="m4a", data="AAC bytes")
    into = tmp_path / "download"
    into.mkdir()
    got = runner(fake, tmp_path).download(ID, into)
    assert got.path == into / "audio.m4a" and got.path.read_text() == "AAC bytes"
    assert got.video == Video(ID, "Creep", "Radiohead - Topic", 239.0)
    (argv,) = fake.argvs()
    assert argv[-2:] == ["--", watch_url(ID)]
    assert argv[argv.index("-o") + 1] == str(into / "audio.%(ext)s")
    for flag in ("-x", "--no-playlist", "--no-mtime", "--ignore-config", "--no-cookies"):
        assert flag in argv, flag
    assert argv[argv.index("--audio-format") + 1] == "m4a"
    assert argv[argv.index("--sleep-interval") + 1] == "2.5"
    assert argv[argv.index("--max-sleep-interval") + 1] == "5"
    assert argv[argv.index("--max-filesize") + 1] == "100M"


@pytest.mark.parametrize("printed", ["elsewhere/audio.m4a", "into/missing.m4a", "into/audio.txt", "into"])
@pytest.mark.slow
def test_a_download_that_leaves_no_audio_file_in_its_folder_is_an_error(fake, tmp_path, printed):
    into = tmp_path / "into"
    into.mkdir()
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "elsewhere" / "audio.m4a").write_text("x")
    (into / "audio.txt").write_text("x")
    fake.video(ID, print_path=str(tmp_path / printed))
    with pytest.raises(ProviderError, match="no audio file"):
        runner(fake, tmp_path).download(ID, into)


def test_a_line_too_deeply_nested_to_read_is_passed_over_for_the_downloads_fields(fake, tmp_path, monkeypatch):
    into = tmp_path / "into"
    into.mkdir()
    (into / "audio.m4a").write_text("AAC bytes")
    fields = {"id": ID, "title": "Creep", "channel": "Radiohead - Topic", "duration": 239,
              "filepath": str(into / "audio.m4a")}
    ytdlp = runner(fake, tmp_path)
    monkeypatch.setattr(ytdlp, "_run", lambda *args: f"{json.dumps(fields)}\n{'[' * 100_000}\n")
    got = ytdlp.download(ID, into)
    assert got.path == into / "audio.m4a"
    assert got.video == Video(ID, "Creep", "Radiohead - Topic", 239.0)


@pytest.mark.slow
def test_deno_runs_without_its_jit_so_the_units_memory_protection_holds(fake, tmp_path, monkeypatch):
    # yt-dlp solves YouTube's JavaScript with deno, whose JIT dies under systemd's
    # MemoryDenyWriteExecute; caracole's units keep that, so V8 runs as an interpreter.
    monkeypatch.delenv("DENO_V8_FLAGS", raising=False)
    runner(fake, tmp_path).search("q")
    assert fake.calls()[0]["env"]["DENO_V8_FLAGS"] == "--jitless"
    monkeypatch.setenv("DENO_V8_FLAGS", "--jitless --max-old-space-size=256")
    runner(fake, tmp_path).search("q")
    assert fake.calls()[1]["env"]["DENO_V8_FLAGS"] == "--jitless --max-old-space-size=256"


@pytest.mark.slow
def test_yt_dlp_gets_only_the_environment_a_program_needs(fake, tmp_path, monkeypatch):
    # caracole's own settings and whatever else the environment holds stay with caracole:
    # yt-dlp, deno and ffmpeg are other people's programs reading YouTube's pages.
    others = {"CARACOLE_CONFIG": str(tmp_path / "caracole.toml"), "CARACOLE_CJK_FONT": "/fonts/cjk.ttf",
              "DENO_AUTH_TOKENS": "a@b", "SSH_AUTH_SOCK": "/run/user/1000/ssh"}
    kept = {"HTTPS_PROXY": "http://proxy.example:3128", "no_proxy": "localhost", "LC_ALL": "C.UTF-8",
            "LOCALE_ARCHIVE": "/run/current-system/sw/lib/locale/locale-archive",
            "LANG": "C.UTF-8", "XDG_CACHE_HOME": str(tmp_path / "xdg"), "SSL_CERT_FILE": "/etc/ssl/ca.pem",
            "HOME": str(tmp_path), "TMPDIR": str(tmp_path)}
    for name, value in {**others, **kept}.items():
        monkeypatch.setenv(name, value)
    runner(fake, tmp_path).search("q")
    names = set(fake.calls()[0]["env_names"])
    assert not names & set(others) and not any(n.startswith("CARACOLE_") for n in names)
    assert {"PATH", "DENO_V8_FLAGS", *kept} <= names


@pytest.mark.slow
def test_runs_are_counted_against_the_budget_and_paced(fake, tmp_path):
    clock, events = Clock(), []
    yt = runner(fake, tmp_path, budget=2, clock=clock, events=events, rng=FixedRng(5.0))
    yt.search("a")
    yt.search("b")
    with pytest.raises(BudgetExhausted):
        yt.search("c")
    assert yt.requests_made == 2 and len(fake.argvs()) == 2
    assert clock.slept == [5.0]  # before the second run, not the first
    assert [e.decision for e in events] == ["ok", "ok", "budget"]
    assert events[0].provider == "youtube" and events[0].url == "ytsearch8:a"


class FixedRng:
    def __init__(self, value):
        self.value = value

    def uniform(self, low, high):
        assert low <= self.value <= high
        return self.value


@pytest.mark.parametrize("stderr,status", [
    (("ERROR: [youtube] dQw4w9WgXcQ: Sign in to confirm you’re not a bot. Use --cookies-from-browser or "
      "--cookies for the authentication."), None),
    ("ERROR: [youtube] dQw4w9WgXcQ: Sign in to confirm you're not a bot. This helps protect our community.", None),
    ("ERROR: unable to download video data: HTTP Error 429: Too Many Requests", 429),
    ("ERROR: unable to download video data: HTTP Error 403: Forbidden", 403),
    (("ERROR: [youtube] dQw4w9WgXcQ: This content isn't available, try again later. The current session has "
      "been rate-limited by YouTube for up to an hour."), None),
])
@pytest.mark.slow
def test_a_bot_check_a_429_or_a_403_is_a_block_and_nothing_more_runs(fake, tmp_path, stderr, status):
    fake.video(ID, stderr=stderr, exit=1)
    events = []
    yt = runner(fake, tmp_path, events=events)
    with pytest.raises(ProviderBlocked) as e:
        yt.download(ID, tmp_path)
    assert e.value.provider == "youtube" and e.value.status == status
    with pytest.raises(ProviderBlocked, match="blocked earlier this run"):
        yt.search("anything")
    assert len(fake.argvs()) == 1  # nothing retried
    assert [ev.decision for ev in events] == ["blocked"]


@pytest.mark.parametrize("stderr", [
    "ERROR: [youtube] dQw4w9WgXcQ: Video unavailable",
    "ERROR: [youtube] dQw4w9WgXcQ: Video unavailable. This video has been removed by the uploader",
    "ERROR: [youtube] dQw4w9WgXcQ: Private video. Sign in if you've been granted access to this video",
    "ERROR: [youtube] dQw4w9WgXcQ: Sign in to confirm your age. This video may be inappropriate for some users.",
    "ERROR: [youtube] dQw4w9WgXcQ: The uploader has not made this video available in your country",
    "ERROR: [youtube] dQw4w9WgXcQ: Join this channel to get access to members-only content like this video",
    "ERROR: [youtube] dQw4w9WgXcQ: This video is DRM protected",
    "ERROR: [youtube] dQw4w9WgXcQ: This video is not available",
    "ERROR: [youtube] dQw4w9WgXcQ: This video is unavailable",
])
@pytest.mark.slow
def test_a_video_that_cant_be_had_without_logging_in_is_unavailable_not_a_block(fake, tmp_path, stderr):
    fake.video(ID, stderr=stderr, exit=1)
    yt = runner(fake, tmp_path)
    with pytest.raises(VideoUnavailable):
        yt.download(ID, tmp_path)
    yt.search("next")  # YouTube still answers
    assert len(fake.argvs()) == 2


@pytest.mark.slow
def test_any_other_failure_is_an_error_that_names_yt_dlps_reason(fake, tmp_path):
    fake.search("q", stderr="WARNING: something\nERROR: Unable to download API page: [Errno -3] Temporary failure "
                            "in name resolution", exit=1)
    events = []
    with pytest.raises(ProviderError, match="Temporary failure in name resolution") as e:
        runner(fake, tmp_path, events=events).search("q")
    assert not isinstance(e.value, (ProviderBlocked, VideoUnavailable))
    assert [ev.decision for ev in events] == ["error"]


@pytest.mark.slow
@pytest.mark.parametrize("query", ["Lil Ugly Mane Captcha", "Gravity Kills Try Again Later", "Some Band Copyright",
                                   "Not a Bot - HTTP Error 429"])
def test_a_failed_search_whose_query_holds_a_blocks_words_is_an_error_never_a_block(fake, tmp_path, query):
    # yt-dlp writes the query back in its ERROR line: a song's words, never yt-dlp's, read neither as a block nor as
    # a video gone, on both sides (the phone's classify given the run's target).
    from caracole.youtube import SEARCH_PREFIX, classify

    stderr = (f"[youtube:search] Extracting URL: {SEARCH_PREFIX.format(n=8)}{query}\n"  # -v's lines: the phone's bench
              f"[download] Downloading playlist: {query}\n"
              f'ERROR: [youtube:search] query "{query}" page 1: Unable to download API page: [Errno -3] Temporary '
              "failure in name resolution (caused by TransportError)")
    fake.search(query, stderr=stderr, exit=1)
    events = []
    with pytest.raises(ProviderError) as e:
        runner(fake, tmp_path, events=events).search(query)
    assert not isinstance(e.value, (ProviderBlocked, VideoUnavailable)) and e.value.status is None
    assert [ev.decision for ev in events] == ["error"]
    assert classify(stderr, SEARCH_PREFIX.format(n=8) + query) == "error"
    assert classify(f"{stderr}\nERROR: HTTP Error 429: Too Many Requests", SEARCH_PREFIX.format(n=8) + query) == \
        "blocked"  # yt-dlp's own words still are one


BOT_CHECK = ("Sign in to confirm you’re not a bot. Use --cookies-from-browser or --cookies for the authentication. "
             "See  https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp  for how to manually pass "
             "cookies. Also see  https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies  for tips "
             "on effectively exporting YouTube cookies")


@pytest.mark.slow
@pytest.mark.parametrize("query", ["bot", "a", "not a", "429", "Sign in", "HTTP Error", "Too Many Requests"])
@pytest.mark.parametrize("said", ["bot-check", "429"])
def test_a_query_of_a_blocks_words_never_hides_yt_dlps_own_block(fake, tmp_path, query, said):
    # Only the query's echoes go (quoted, or a whole line of yt-dlp's prefix and it): never a word of yt-dlp's own,
    # so a bot check or a 429 is a block whatever the query was, on both sides.
    from caracole.youtube import SEARCH_PREFIX, classify

    error = BOT_CHECK if said == "bot-check" else "Unable to download API page: HTTP Error 429: Too Many Requests"
    stderr = (f"[youtube:search] Extracting URL: {SEARCH_PREFIX.format(n=8)}{query}\n"
              f"[download] Downloading playlist: {query}\n"
              f'ERROR: [youtube:search] query "{query}" page 1: {error}')
    fake.search(query, stderr=stderr, exit=1)
    events = []
    with pytest.raises(ProviderBlocked) as e:
        runner(fake, tmp_path, events=events).search(query)
    assert e.value.status == (429 if said == "429" else None)
    assert [ev.decision for ev in events] == ["blocked"]
    assert classify(stderr, SEARCH_PREFIX.format(n=8) + query) == "blocked"


def gone(pid: int) -> bool:
    """Whether the process ``pid`` is over; one that runs on is killed, with its group."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    os.killpg(pid, signal.SIGKILL)
    return False


@pytest.mark.slow
def test_a_run_that_takes_too_long_is_stopped_and_is_an_error(fake, tmp_path):
    fake.search("slow", sleep=30)
    with pytest.raises(ProviderError, match="took longer than 1 s") as e:
        runner(fake, tmp_path, timeouts=(1.0, 1.0)).search("slow")
    assert isinstance(e.value.__cause__, TimeoutError)
    assert fake.woke() == []  # stopped, never waited for to the end of its 30 s


@pytest.mark.slow
def test_an_interrupted_run_stops_yt_dlp_and_what_it_started(fake, tmp_path):
    # Ctrl-C reaches caracole alone: yt-dlp runs in a session of its own, so its process group
    # (ffmpeg, deno) would go on downloading after caracole has let go of its lock.
    fake.search("slow", sleep=30)
    main = threading.main_thread().ident
    over = threading.Event()

    def interrupt():  # once yt-dlp runs, however long it took to start; never once the run is over
        while not fake.calls():
            if over.wait(0.01):
                return
        signal.pthread_kill(main, signal.SIGINT)

    threading.Thread(target=interrupt, daemon=True).start()
    try:
        with pytest.raises(KeyboardInterrupt):
            runner(fake, tmp_path).search("slow")
    finally:
        over.set()
    assert fake.woke() == []  # stopped, never waited for to the end of its 30 s
    assert gone(fake.calls()[0]["pid"]), "yt-dlp went on running after caracole was interrupted"


@pytest.mark.slow
def test_a_ctrl_c_as_yt_dlp_starts_stops_it_too(fake, tmp_path, monkeypatch):
    # Heard as Popen returns, before caracole holds the process: yt-dlp, in a session of its own, runs on unless
    # caracole waits to hold it before it lets the Ctrl-C go on.
    fake.search("slow", sleep=30)
    started = []
    real = subprocess.Popen

    def popen(*args, **kwargs):
        proc = real(*args, **kwargs)
        started.append(proc.pid)
        signal.pthread_kill(threading.main_thread().ident, signal.SIGINT)  # its handler runs here, at once
        return proc

    monkeypatch.setattr(subprocess, "Popen", popen)
    with pytest.raises(KeyboardInterrupt):
        runner(fake, tmp_path).search("slow")
    assert gone(started[0]), "yt-dlp went on running after caracole was interrupted"


@pytest.mark.slow
def test_a_stop_as_yt_dlp_starts_stops_it_too(fake, tmp_path, monkeypatch):
    # A stop (SIGTERM, how caracole serve's queue stops a command: cli.stop_as_ctrl_c hears it as Ctrl-C) heard as
    # Popen returns is held as a Ctrl-C is, until caracole holds the process it then stops.
    from caracole import cli

    fake.search("slow", sleep=30)
    started = []
    real = subprocess.Popen

    def popen(*args, **kwargs):
        proc = real(*args, **kwargs)
        started.append(proc.pid)
        signal.pthread_kill(threading.main_thread().ident, signal.SIGTERM)  # its handler runs here, at once
        return proc

    monkeypatch.setattr(subprocess, "Popen", popen)
    was = cli.stop_as_ctrl_c()
    try:
        with pytest.raises(KeyboardInterrupt):
            runner(fake, tmp_path).search("slow")
    finally:
        signal.signal(signal.SIGTERM, was if was is not None else signal.SIG_DFL)
    assert gone(started[0]), "yt-dlp went on running after caracole was stopped"


@pytest.mark.parametrize("between", ["holding", "giving back"])
def test_a_stop_between_two_handler_swaps_leaves_neither_swapped(monkeypatch, between):
    # SIGINT's handler is swapped, then SIGTERM's (each way): a stop heard between the two as they are held, or a
    # Ctrl-C as they are given back, is heard once both are swapped or both are back, never leaving one handler as
    # the one that notes it.
    from caracole import cli
    from caracole.youtube import _CtrlCHeld

    real = signal.signal
    sent = []

    def swap(sig, handler):
        old = real(sig, handler)
        if sig == signal.SIGINT and not sent and (between == "holding") == (handler != signal.default_int_handler):
            sent.append(stop := signal.SIGTERM if between == "holding" else signal.SIGINT)
            signal.pthread_kill(threading.main_thread().ident, stop)  # unblocked, its handler runs here, at once
        return old

    was_int = signal.getsignal(signal.SIGINT)
    was = cli.stop_as_ctrl_c()
    try:
        monkeypatch.setattr(signal, "signal", swap)
        with pytest.raises(KeyboardInterrupt):
            held = _CtrlCHeld()
            held.give_back()
        monkeypatch.undo()
        assert len(sent) == 1
        assert signal.getsignal(signal.SIGINT) is was_int  # never left as the one that notes a Ctrl-C
        # caracole's stop: it heard the SIGTERM, once (and set the default back, as it does), or it is back as it was
        assert signal.getsignal(signal.SIGTERM) == (signal.SIG_DFL if between == "holding" else cli._stopped)
    finally:
        real(signal.SIGINT, was_int)
        real(signal.SIGTERM, was if was is not None else signal.SIG_DFL)


def test_a_missing_yt_dlp_is_an_error_naming_it(tmp_path):
    yt = YtDlp(str(tmp_path / "no-such-yt-dlp"), ProviderPolicy(6, (0, 0)), tmp_path / "cache", sleep=lambda s: None)
    with pytest.raises(ProviderError, match="no-such-yt-dlp"):
        yt.search("q")


def test_closing_lets_go_once(fake, tmp_path):
    closed = []
    yt = runner(fake, tmp_path, on_close=lambda: closed.append(1))
    yt.close()
    yt.close()
    assert closed == [1]


# --- the phone's half: its arguments and how a run that failed is read ---------------------------------


QJS, PROXY = "/data/app/lib/arm64/libqjs.so", "http://127.0.0.1:40123"
PHONE_EXTRAS = ["--no-js-runtimes", "--js-runtimes", f"quickjs:{QJS}", "--proxy", PROXY]


def computers_argvs(fake, tmp_path) -> dict[str, list[str]]:
    """The computer's yt-dlp argv of a search, a video's metadata and a download, as the fake got them."""
    fake.search("Radiohead Creep", entry(ID, "Creep", "Radiohead - Topic", 239))
    fake.video(ID, "Creep", "Radiohead - Topic", 239)
    into = tmp_path / "into"
    into.mkdir()
    yt = runner(fake, tmp_path)
    yt.search("Radiohead Creep")
    yt.video(ID)
    yt.download(ID, into)
    return dict(zip(("search", "video", "download"), fake.argvs()))


@pytest.mark.slow
def test_phone_argv_is_the_computers_flags_but_extraction_the_runtime_and_the_proxy(fake, tmp_path):
    from caracole.youtube import PHONE_DOWNLOAD_ARGS, phone_argv

    computers = computers_argvs(fake, tmp_path)
    cache = str(tmp_path / "cache" / "yt-dlp")
    into = tmp_path / "into"
    targets = {"search": "ytsearch8:Radiohead Creep", "video": watch_url(ID), "download": watch_url(ID)}
    for what, target in targets.items():
        phones = phone_argv(what, target, cache_dir=cache, qjs=QJS, proxy=PROXY,
                            into=str(into) if what == "download" else None)
        at = phones.index("--cache-dir") + 2
        assert phones[at:at + 5] == PHONE_EXTRAS, what  # the runtime its own, and the gate as its proxy
        rest = phones[:at] + phones[at + 5:]
        if what == "download":  # audio by its format alone: no FFmpeg to extract it with
            assert "-x" in computers[what] and "-x" not in rest and "--audio-format" not in rest
            assert computers[what][computers[what].index("-f") + 1] == "bestaudio[ext=m4a]/bestaudio/best"
            assert rest[rest.index("-f") + 1] == "bestaudio[ext=m4a]"
            mine = [a for a in computers[what] if a not in ("-x", "--audio-format", "m4a")]
            mine[mine.index("-f") + 1] = "bestaudio[ext=m4a]"
            assert rest == mine
        else:
            assert rest == computers[what], what
        assert phones[-2:] == ["--", target]
    assert "-x" not in PHONE_DOWNLOAD_ARGS and "/" not in PHONE_DOWNLOAD_ARGS[PHONE_DOWNLOAD_ARGS.index("-f") + 1]
    with pytest.raises(ValueError):
        phone_argv("download", watch_url(ID), cache_dir=cache, qjs=QJS, proxy=PROXY)  # where would it go?
    with pytest.raises(ValueError):
        phone_argv("playlist", watch_url(ID), cache_dir=cache, qjs=QJS, proxy=PROXY)


VERBOSE = "\n".join([
    "[debug] Command-line config: ['-v', '--ignore-config', '--', 'https://www.youtube.com/watch?v=dQw4w9WgXcQ']",
    "[debug] yt-dlp version stable@2026.11.23 from yt-dlp/yt-dlp (pip)",
    "[debug] JS runtimes: quickjs-2025-04-26",
    "[debug] Proxy map: {'all': 'http://127.0.0.1:40123'}",
    "[youtube] dQw4w9WgXcQ: Downloading tv player API JSON",
    "[debug] [youtube] [jsc:quickjs] Solving JS challenges using quickjs",
    "[youtube] [jsc:quickjs] Solving JS challenges using quickjs",
    "[debug] [jsc:quickjs] Using challenge solver lib script from yt_dlp_ejs (version 0.3.1)",
])


@pytest.mark.parametrize("stderr,cls", [
    ("ERROR: [youtube] dQw4w9WgXcQ: Requested format is not available. Use --list-formats for a list of available "
     "formats", "pass_over"),
    ("ERROR: [youtube] dQw4w9WgXcQ: Unable to extract yt initial data; please report this issue on GitHub",
     "outdated"),
    ("ERROR: [youtube] dQw4w9WgXcQ: Failed to extract any player response; please report this issue", "outdated"),
    ("ERROR: [youtube] dQw4w9WgXcQ: Precondition check failed.", "outdated"),
    ("WARNING: [youtube] dQw4w9WgXcQ: nsig extraction failed: Some formats may be missing\n"
     "ERROR: [youtube] dQw4w9WgXcQ: Requested format is not available", "outdated"),  # the solver broke, not the video
    ("WARNING: [youtube] Signature extraction failed: Some formats may be missing\n"
     "ERROR: Unable to download API page: [Errno -3] Temporary failure in name resolution", "error"),
    ("Unable to extract yt initial data", "error"),  # no ERROR line: nothing to read it from
    (VERBOSE, "error"),
    (VERBOSE + "\nERROR: [youtube] dQw4w9WgXcQ: Unable to extract player version", "outdated"),
    ("ERROR: [youtube] dQw4w9WgXcQ: Unable to extract yt initial data: HTTP Error 429: Too Many Requests", "blocked"),
    ("ERROR: [youtube] dQw4w9WgXcQ: Video unavailable\nERROR: Requested format is not available", "unavailable"),
    ("ERROR: [youtube] dQw4w9WgXcQ: Unable to download API page: <urlopen error Tunnel connection failed: "
     "403 Forbidden> (caused by TransportError('<urlopen error Tunnel connection failed: 403 Forbidden>'))", "error"),
    ("ERROR: [youtube] dQw4w9WgXcQ: Unable to download API page: <urlopen error Tunnel connection failed: "
     "407 Proxy Authentication Required>", "error"),
    # -v echoes the command line, the target in it: no [debug] line is read.
    ("[debug] Command-line config: ['-v', '--', 'ytsearch1:captcha not a bot Video unavailable']\n"
     "ERROR: Unable to download API page: [Errno -3] Temporary failure in name resolution", "error"),
])
def test_classify_reads_outdated_and_pass_over_on_the_error_line_alone(stderr, cls):
    from caracole.youtube import classify

    assert classify(stderr) == cls


@pytest.mark.parametrize("stderr", [
    "ERROR: [youtube] dQw4w9WgXcQ: Unable to extract yt initial data; please report this issue on GitHub",
    "ERROR: [youtube] dQw4w9WgXcQ: Requested format is not available. Use --list-formats",
])
@pytest.mark.slow
def test_the_computers_runs_are_unchanged(fake, tmp_path, stderr):
    # What the phone reads as out of date or passed over is, on the computer, an error as before, which counts
    # against the video until GIVE_UP_AFTER gives it up.
    from caracole import youtube_fetch as yf

    fake.video(ID, stderr=stderr, exit=1)
    events = []
    for source in ("search", "pasted"):  # the record's source: a searched video, or one pasted under [youtube]
        record, video = yf.Record(), Video(ID)
        for n in range(1, yf.GIVE_UP_AFTER + 1):
            with pytest.raises(ProviderError) as e:
                runner(fake, tmp_path, events=events).download(ID, tmp_path)
            assert type(e.value) is ProviderError
            given_up = yf._count_failure(record, video, source, e.value)
            assert (given_up is not None) == (n == yf.GIVE_UP_AFTER)
        assert isinstance(given_up, yf.DownloadsFailed)
        assert record.skip == [ID] if source == "search" else record.unusable == ID
    assert [ev.decision for ev in events] == ["error"] * 2 * yf.GIVE_UP_AFTER


# yt-dlp 2026.08.19's own words (extractor/youtube/_video.py, jsc/_director.py) when its challenge solver fails: it
# warns, leaves the formats that needed it out, and with m4a alone there is then no format to give.
SOLVER_BROKE = [
    "WARNING: [youtube] dQw4w9WgXcQ: n challenge solving failed: Some formats may be missing. Ensure you have a "
    "supported JavaScript runtime and challenge solver script distribution installed.",
    "WARNING: [youtube] dQw4w9WgXcQ: Signature solving failed: Some formats may be missing. Ensure you have a "
    "supported JavaScript runtime and challenge solver script distribution installed.",
    "WARNING: [youtube] [jsc] Error solving n challenge request using \"quickjs\" provider: the script failed.",
    "WARNING: [youtube] No supported JavaScript runtime could be found. Only deno is enabled by default; to use "
    "another runtime add  --js-runtimes RUNTIME[:PATH]  to your command/config.",
]


@pytest.mark.parametrize("warning", SOLVER_BROKE)
def test_a_broken_challenge_solver_is_out_of_date_never_a_video_with_no_m4a(warning):
    from caracole.youtube import classify

    error = "ERROR: [youtube] dQw4w9WgXcQ: Requested format is not available. Use --list-formats"
    assert classify(f"{warning}\n{error}") == "outdated"
    assert classify(error) == "pass_over"  # no warning: this video has no m4a stream
    assert classify(f"[debug] {warning}\n{error}") == "pass_over"  # a -v line says nothing
    assert classify(f"{warning}\nERROR: Unable to download API page: [Errno 104] Connection reset") == "error"


def test_the_target_is_given_as_it_is_and_a_download_folder_as_one_name():
    from caracole.youtube import phone_argv

    tricky = "ytsearch1:<proxy> <into> <qjs> <cache_dir> <target>"
    argv = phone_argv("search", tricky, cache_dir="/c", qjs="/q", proxy="http://u:secret@127.0.0.1:1")
    assert argv[-2:] == ["--", tricky] and argv.count("http://u:secret@127.0.0.1:1") == 1
    url = watch_url(ID)
    plain = phone_argv("download", url, cache_dir="/c", qjs="/q", proxy="http://p", into="/a/b")
    assert phone_argv("download", url, cache_dir="/c", qjs="/q", proxy="http://p", into="/a/b/") == plain
    assert plain[plain.index("-o") + 1] == "/a/b/audio.%(ext)s"


@pytest.mark.parametrize("what,target", [
    ("video", "https://www.youtube.com/watch?v=short"),
    ("download", "https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=PL1"),
    ("download", "dQw4w9WgXcQ"),
    ("video", "https://youtu.be/dQw4w9WgXcQ"),
])
def test_a_video_or_a_download_of_no_video_is_refused(what, target):
    from caracole.youtube import phone_argv

    into = "/a" if what == "download" else None
    with pytest.raises(ValueError, match="not a YouTube video"):
        phone_argv(what, target, cache_dir="/c", qjs="/q", proxy="http://p", into=into)


@pytest.mark.parametrize("field", ["target", "cache_dir", "qjs", "proxy", "into"])
def test_a_value_holding_a_nul_is_refused(field):
    from caracole.youtube import phone_argv

    given = {"target": watch_url(ID), "cache_dir": "/c", "qjs": "/q", "proxy": "http://p", "into": "/a"}
    given[field] = given[field] + "\0x" if field != "target" else "ytsearch1:Creep\0--exec"
    what = "search" if field == "target" else "download"
    with pytest.raises(ValueError, match="NUL"):
        phone_argv(what, given["target"], cache_dir=given["cache_dir"], qjs=given["qjs"], proxy=given["proxy"],
                   into=given["into"] if what == "download" else None)


@pytest.mark.parametrize("what,target,into", [("search", "", None), ("download", watch_url(ID), ""),
                                              ("download", watch_url(ID), "/"), ("download", watch_url(ID), "//")])
def test_an_empty_search_or_download_folder_is_refused(what, target, into):
    from caracole.youtube import phone_argv

    with pytest.raises(ValueError, match="empty"):
        phone_argv(what, target, cache_dir="/c", qjs="/q", proxy="http://p", into=into)


SEEDED_NAMES = """
import dataclasses, json
from caracole.youtube import _Names, choose, Video

@dataclasses.dataclass
class S:
    artist: str
    title: str
    artists: list

song = S("Rihanna feat. Drake", "Work", [])
title = "Rihanna feat. Drake Work (Official Video)"
chosen = choose(song, [Video("AAAAAAAAAAA", title, "someone", 219.0)], None)
print(json.dumps([_Names(song).title_in(title), chosen.id if chosen else None]))
"""


@pytest.mark.slow
def test_choose_gives_one_answer_whatever_the_hash_seed():
    # A featuring artist's forms ("rihanna-feat-drake", "rihanna"), one a prefix of the other: the first that
    # _stripped_to_title takes off decides, so the forms go in name_forms' order, never a set's.
    import sys
    from pathlib import Path

    from conftest import subprocess_pythonpath

    from caracole import youtube

    src = Path(__file__).resolve().parents[1] / "src"
    env = {**os.environ, "PYTHONPATH": subprocess_pythonpath(src)}
    answers = {}
    for seed in range(8):
        done = subprocess.run([sys.executable, "-c", SEEDED_NAMES], env={**env, "PYTHONHASHSEED": str(seed)},
                              capture_output=True, text=True, check=True)
        answers[seed] = json.loads(done.stdout)
    assert set(map(json.dumps, answers.values())) == {json.dumps([youtube.EXACT, "AAAAAAAAAAA"])}, answers


def test_a_downloads_duration_no_float_holds_is_an_answer_error_never_a_bug(fake, tmp_path, monkeypatch):
    into = tmp_path / "into"
    into.mkdir()
    (into / "audio.m4a").write_text("AAC bytes")
    line = json.dumps({"id": ID, "title": "Creep", "duration": 10 ** 400, "filepath": str(into / "audio.m4a")})
    ytdlp = runner(fake, tmp_path)
    monkeypatch.setattr(ytdlp, "_run", lambda *args: line + "\n")
    with pytest.raises(ProviderError, match="yt-dlp's answer isn't JSON: int too large to convert to float"):
        ytdlp.download(ID, into)


# --- censored titles, and why a video is refused ------------------------------------------------------------


def _fits_song(artist: str, title: str, video_title: str, channel: str = "") -> bool:
    return choose(S(artist, title), [Video(ID, video_title, channel or artist, 213.0)], 213.0) is not None


@pytest.mark.parametrize(("artist", "title", "video"), [
    ("Ren", "Suicide", "Ren - Suic*de"),
    ("Ren", "Suicide", "Ren - Su!cide (Official Music Video)"),
    ("Ren", "Suicide", "Suic＊de"),  # a full-width mark
    ("Ren", "Suicide", "Ren Su**ide Lyrics"),
    ("Some Band", "Motherfucker", "Some Band - Motherf**ker"),
    ("Some Band", "Suicide Is Painless", "Some Band - Su!cide is Painless"),
    ("Some Band", "You Shouldn't Kiss Me Like This", "Some Band - You Sh*uldn't Kiss Me Like This"),  # an apostrophe
    ("Some Band", "You Shouldn't Kiss Me Like This", "Some Band - You Sh*uldn’t Kiss Me Like This"),
])
def test_a_censored_word_of_a_title_is_read_as_the_songs(artist, title, video):
    assert _fits_song(artist, title, video)


@pytest.mark.parametrize(("artist", "title", "video"), [
    ("Ren", "Suicide", "Ren - Suicde"),  # a letter dropped
    ("Ren", "Suicide", "Ren - Suic*ed"),  # another word
    ("Ren", "Suicide", "Ren - S*****e"),  # too little of it written
    ("Ren", "Suicide", "Ren - *******"),
    ("Ren", "Suicide", "Ren - !!!"),
    ("Ren", "Suicide", "Ren - Suicid*"),  # no letter after the mark
    ("P!nk", "Punk", "P!nk - Try"),  # a name, not a censored word
    ("Pink", "Punk", "P!nk - Try"),
    ("Ke$ha", "Kecha", "Ke$ha - Tik Tok"),
    ("The Beatles", "Helpe", "The Beatles - Help!"),
    ("Johnny Mandel", "Machash", "Johnny Mandel - M*A*S*H"),
    ("Johnny Mandel", "Mash", "Johnny Mandel - M*U*S*H"),
    ("!!!", "Heart of Hearts", "!!! - ***"),
])
def test_a_mark_that_censors_nothing_of_the_songs_title_fits_nothing(artist, title, video):
    assert not _fits_song(artist, title, video)


def test_titles_with_marks_of_their_own_fit_as_before():
    assert _fits_song("The Beatles", "Help!", "The Beatles - Help!")
    assert _fits_song("Johnny Mandel", "M*A*S*H", "Johnny Mandel - M*A*S*H")
    assert _fits_song("P!nk", "Try", "P!nk - Try (Official Video)")


def test_a_censored_title_still_needs_the_artist_and_the_length():
    song = S("Ren", "Suicide")
    assert choose(song, [Video(ID, "Suic*de", "Somebody Else", 213.0)], 213.0) is None
    assert choose(song, [Video(ID, "Ren - Suic*de", "Ren", 300.0)], 213.0) is None


def test_each_video_refused_says_the_rule_that_refused_it():
    song = S("Ren", "Suicide")
    videos = [Video("tried000000", "Ren - Suicide", "Ren", 213.0), Video("live0000000", "Ren - Suicide", "Ren", live=True),
              Video("short000000", "Ren - Suicide", "Ren", 30.0, short=True), Video("title000000", "Ren - Hi Ren", "Ren", 513.0),
              Video("artist00000", "Suicide", "Somebody Else", 213.0), Video("long0000000", "Ren - Suicide", "Ren", 300.0),
              Video("clip0000000", "Ren - Suicide", "Ren", 60.0)]
    why = {r["id"]: r["why"] for r in refused(song, videos, 213.0, skip=["tried000000"])}
    assert why == {"tried000000": "tried before, and it couldn't be downloaded", "live0000000": "a live stream",
                   "short000000": "a YouTube Short", "title000000": "another title",
                   "artist00000": "another artist: neither its title nor its channel names Ren",
                   "long0000000": "too long: 5:00, and the song is 3:33",
                   "clip0000000": "too short: 1:00, and the song is 3:33"}
    unknown = refused(song, [Video("long0000000", "Ren - Suicide", "Ren", 3723.0),
                             Video("clip0000000", "Ren - Suicide", "Ren", 10.0)], None)
    assert [(r["length"], r["why"]) for r in unknown] == [
        ("1:02:03", "too long: 1:02:03, and we don't know the song's length"),
        ("0:10", "too short: 0:10, and we don't know the song's length")]


def test_a_video_is_refused_or_ranked_never_both_nor_neither():
    from test_conformance_youtube import CHOOSE_CASES

    from caracole.youtube import _ranked

    for song, videos, expected, skip in CHOOSE_CASES:
        fit = [v.id for _, v in _ranked(song, videos, expected, skip=skip)]
        no = [r["id"] for r in refused(song, videos, expected, skip=skip)]
        assert sorted(fit + no) == sorted(v.id for v in videos) or len(videos) > 8
