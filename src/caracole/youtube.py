"""YouTube, through yt-dlp: picking a song's video from a search, running yt-dlp.

The one place caracole runs yt-dlp, and the one exception to its rule of honouring
robots.txt: YouTube's closes ``/results`` and ``/youtubei/`` to crawlers, and yt-dlp's
search and downloads use both. The owner chose this, for a handful of their own songs a
night, on these terms (youtube_fetch.py runs it, AGENTS.md says why):

- **A budget and pauses** (``ProviderPolicy``, provider ``youtube``): each yt-dlp run, a
  search or a download, counts as a request against the budget, one at a time, with a
  random pause from the policy's ``delay`` between two runs; inside a run, yt-dlp's own
  pauses (``--sleep-requests``, ``--sleep-interval``) space out its requests.
- **Blocks honoured**: a "Sign in to confirm you're not a bot", an HTTP 429 or 403, a
  rate limit or a captcha is a ``ProviderBlocked``: nothing more runs, nothing is retried
  (``--retries 0``), and the run's cooldown follows as for any provider.
- **No cookies, no login, no PO tokens, no plugins, no config files**: yt-dlp gets
  ``--ignore-config``, ``--no-cookies``, ``--no-cookies-from-browser``,
  ``--no-plugin-dirs`` and ``--no-remote-components``, and nothing that logs in. A video
  that needs a login (private, age-restricted, members-only) is ``VideoUnavailable``.
  yt-dlp runs in an environment of its own (``ytdlp_env``): what a program needs, and
  none of caracole's own settings.
- **Audio alone**: ``-x`` to m4a, never a playlist, at most 100 MB.

yt-dlp runs as a program, its arguments a list and never a shell, and whatever comes from
a song's name follows ``--``, so it is never read as an option. A run that takes too long,
or that caracole is interrupted in (Ctrl-C reaches caracole alone), is stopped with its
whole process group (yt-dlp, ffmpeg, deno), even one interrupted or stopped (SIGTERM) as it starts (``_CtrlCHeld``).

YouTube's player needs JavaScript solved, which yt-dlp does with deno. Its JIT dies under
systemd's MemoryDenyWriteExecute, which caracole's units keep, so deno gets
``DENO_V8_FLAGS=--jitless`` unless the environment says otherwise.

A video's address (``video_id_from_url``, ``watch_url``) is youtube_urls.py's, which
overrides.py reads without this module and its HTTP errors.

The phone's half, which the computer never runs (the conformance corpus's youtube/youtube.json carries it to the
Android app): ``phone_argv``, the computer's arguments but audio chosen by its format alone (``PHONE_DOWNLOAD_ARGS``:
no FFmpeg there to extract it), QuickJS as the challenges' runtime and the app's gate as the proxy; and ``classify``,
which tells a run that failed out of date (``_OUTDATED``: yt-dlp can't read YouTube's page) or passed over
(``PHONE_PASS_OVER``: the video has no stream of that format) apart from blocked and unavailable; ``PHONE_GATE``,
the hosts the app's gate lets yt-dlp reach (the computer has no gate); and the runner's words (``BUDGET_SPENT``…),
which the phone's runner says as ``YtDlp`` does.
"""

from __future__ import annotations

import contextlib
import json
import logging
import math
import os
import random
import re
import signal
import subprocess
import time
import unicodedata
from collections.abc import Callable, Container, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from caracole.config import ProviderPolicy
from caracole.http import BudgetExhausted, Event, ProviderBlocked, ProviderError
from caracole.logs import request_line
from caracole.normalize import _APOSTROPHES, clean_title, compact, fold, name_forms, simplified, slug_key, title_variant
from caracole.youtube_urls import VIDEO_ID, watch_url

log = logging.getLogger(__name__)

PROVIDER = "youtube"
SEARCH_RESULTS = 8
SEARCH_TIMEOUT = 120.0  # seconds: a search is one or two pages
DOWNLOAD_TIMEOUT = 900.0  # a download, its pauses and ffmpeg's remux
AUDIO_FORMAT = "m4a"  # AAC, which auto-chords decodes (btc.py, through torchaudio)
MAX_FILESIZE = "100M"
# What a download may leave: -x to m4a, or yt-dlp's best audio when that can't be converted.
AUDIO_SUFFIXES = (".m4a", ".mp4", ".aac", ".opus", ".ogg", ".oga", ".mp3", ".flac", ".wav")


@dataclass(frozen=True)
class Video:
    """A video, as a search lists it or a download reports it."""

    id: str
    title: str = ""
    channel: str = ""
    duration: float | None = None
    live: bool = False
    short: bool = False

    @property
    def url(self) -> str:
        return watch_url(self.id)

    def as_json(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.title, "channel": self.channel, "duration": self.duration,
                "url": self.url}

    @classmethod
    def from_json(cls, data: Any) -> Video | None:
        if not isinstance(data, dict) or not isinstance(data.get("id"), str) or not VIDEO_ID.fullmatch(data["id"]):
            return None
        return cls(data["id"], str(data.get("title") or ""), str(data.get("channel") or ""),
                   _number(data.get("duration")))


LIVE_STATUSES = ("is_live", "is_upcoming")  # a search result's or a video's live_status: a stream, never a song
SHORTS_PATH = "/shorts/"  # in a search result's url: a short
SEARCH_NOT_JSON = "yt-dlp's search answer isn't JSON: {}"
VIDEO_NOT_JSON = "yt-dlp's answer isn't JSON: {}"
NO_SUCH_VIDEO = "yt-dlp answered for no such video"


def _number(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _duration(value: Any, url: str | None, words: str) -> float | None:
    """An answer's duration (``_number``); an int too big for a float makes the answer unusable, in ``words``."""
    try:
        return _number(value)
    except OverflowError as e:
        raise ProviderError(PROVIDER, url, None, words.format(e)) from e


def parse_search(text: str) -> list[Video]:
    """The videos of yt-dlp's flat search (``--flat-playlist --dump-single-json``), in its order."""
    try:
        data = json.loads(text)
    except (ValueError, RecursionError) as e:  # or nested deeper than the parser goes
        raise ProviderError(PROVIDER, None, None, SEARCH_NOT_JSON.format(e)) from e
    entries = data.get("entries") if isinstance(data, dict) else None
    videos = []
    for e in entries if isinstance(entries, list) else []:
        if not isinstance(e, dict) or not isinstance(e.get("id"), str) or not VIDEO_ID.fullmatch(e["id"]):
            continue
        videos.append(Video(
            e["id"], str(e.get("title") or ""), str(e.get("channel") or e.get("uploader") or ""),
            _duration(e.get("duration"), None, SEARCH_NOT_JSON),
            live=e.get("live_status") in LIVE_STATUSES,
            short=SHORTS_PATH in str(e.get("url") or ""),
        ))
    return videos


def parse_video(text: str, video_id: str) -> Video:
    """A video's fields from yt-dlp's ``--dump-single-json`` of it; an answer of another video, or none, is an error."""
    try:
        data = json.loads(text)
    except (ValueError, RecursionError) as e:
        raise ProviderError(PROVIDER, watch_url(video_id), None, VIDEO_NOT_JSON.format(e)) from e
    if not isinstance(data, dict) or data.get("id") != video_id:
        raise ProviderError(PROVIDER, watch_url(video_id), None, NO_SUCH_VIDEO)
    return Video(video_id, str(data.get("title") or ""), str(data.get("channel") or data.get("uploader") or ""),
                 _duration(data.get("duration"), watch_url(video_id), VIDEO_NOT_JSON),
                 live=data.get("live_status") in LIVE_STATUSES)


# --- choosing the song's video ---------------------------------------------------------------------


class _Song(Protocol):
    artist: str
    title: str
    artists: list[str]


SEARCH_QUERY = "{artist} {title}"


def search_query(song: _Song) -> str:
    """What yt-dlp's search is asked: the artist and the title without its version suffix."""
    return SEARCH_QUERY.format(artist=song.artist.strip(), title=clean_title(song.title))


TOLERANCE_S = 20.0  # how far a video's length may be from LRCLIB's: an intro, not another cut
SYNCED_S = 2.0  # close enough for the synced lyrics' timings (autochords/run.py)
CLOSE_S = 5.0
SHORTEST_S, LONGEST_S = 45.0, 15 * 60.0  # with no length to fit: no clip, no compilation
EXACT, ALONE = 2, 1  # how surely a video's title is the song's (_Names.title_in)

# Where a video's title breaks into parts: a spaced dash, slash or bar, a bar, and brackets of
# every width ("Radiohead - Creep (Official Audio)", "宋冬野《斑马斑马》").
_PARTS = re.compile(r"\s+[-–—~/|｜:]\s+|\s*[|｜]\s*|[()\[\]{}（）［］｛｝【】「」『』《》〈〉〔〕〖〗]")
_QUOTED = re.compile(r"[\"“”«»]([^\"“”«»]+)[\"“”«»]|(?<!\w)['‘’]([^'‘’]+)['‘’](?!\w)")
# Words around a title that name no song: what a channel adds, and the versions below.
_DECORATION = frozenset({
    "official", "oficial", "officiel", "video", "videoclip", "clip", "audio", "music", "musica", "lyric", "lyrics",
    "letra", "paroles", "hd", "hq", "4k", "1080p", "mv", "m", "v", "visualizer", "version", "ver", "full",
    "remastered", "remaster", "by", "ft", "feat", "how", "to", "play", "learn", "easy", "guitar", "lesson",
    "tutorial", "chords", "chord", "tab", "tabs", "cover", "live", "karaoke", "instrumental", "slowed", "reverb",
    "sped", "up", "nightcore", "8d", "remix", "acoustic", "reaction", "piano", "bass", "drum", "boosted",
    "original", "single", "new", "premiere", "explicit", "radio", "edit", "with", "and", "the", "en", "vivo",
})
# Versions of a song that aren't the song as recorded, for chords: another key, another tempo, or
# talk over it. One is picked only when nothing better fits.
_UNWANTED = re.compile(
    r"\bcover(?:s|ed)?\b|翻唱|カバー|\blive\b|\ben vivo\b|\bao vivo\b|\ben directo\b|\bconcert\b|\bunplugged\b"
    r"|现场|現場|演唱会|演唱會|ライブ|\bkaraoke\b|\binstrumental\b|\bbacking track\b|\bminus one\b|伴奏|カラオケ"
    r"|노래방|\blesson\b|\btutorial\b|\bhow to play\b|\bchords?\b|\btabs?\b|\bguitar\b|教学|教學|吉他"
    r"|\bslowed\b|\breverb\b|\bsped up\b|\bspeed up\b|\bnightcore\b|\b8d\b|\bbass boosted\b|\b\d+ hours?\b"
    r"|\bloop\b|\breact(?:s|ion|ing)?\b|\bremix\b|\bmashup\b|\bparody\b|\bacoustic\b|\bpiano\b|\bdrum\b"
    r"|\bin the style of\b|\b(?:as )?made famous by\b|\boriginally performed by\b"
)
# Channels that upload karaoke versions whatever their titles say ("Creep - in the style of Radiohead").
_KARAOKE_CHANNEL = re.compile(r"karafun|sing ?king|sunfly|party ?tyme")
_TOPIC = re.compile(r"^(.*\S)\s+-\s+topic$", re.IGNORECASE)
_CHANNEL_SUFFIX = re.compile(r"\s*(?:vevo|official|oficial|officiel)(?:\s+channel)?$", re.IGNORECASE)
_OWN_CHANNEL = ("", "vevo", "official", "oficial", "officiel", "music", "tv", "band", "channel", "officialchannel")
_OFFICIAL_AUDIO = re.compile(r"\bofficial (?:hd )?audio\b")
_OFFICIAL_VIDEO = re.compile(r"\bofficial (?:hd )?(?:music )?video\b|\(official\)")
# A song that is itself live or acoustic (normalize.title_variant): a video whose title doesn't say so is another
# version.
_VARIANT = r"\b{variant}\b|unplugged"
# A censored word of a title, as ``fold`` writes it: marks standing for letters between letters that are written
# ("suic*de", "su!cide", "motherf**ker"). ``_Names.uncensored`` reads one as a word of the song's title.
_CENSORED = re.compile(r"[^\W_]+(?:[*!#@$]+[^\W_]+)+")
_CENSOR_MARK = re.compile(r"[*!#@$]")
# A censored word read so is at least this long, with at most one mark to this many characters: "p!nk" is a name,
# "m*a*s*h" and "f**k" could be too many words.
CENSORED_LEAST, CENSORED_PER_MARK = 5, 3
CJK_WIDTH = "W"  # unicodedata.east_asian_width of a letter of those scripts (_cjk)


# Letters of Chinese, Japanese and Korean (Han, kana, Hangul and the jamo it folds to), and runs of one
# script or the other.
_CJK_CHARS = "ᄀ-ᇿ぀-ヿ㐀-䶿一-鿿가-힯豈-﫿\U00020000-\U0002ebef"
_CJK_LETTER = re.compile(f"[{_CJK_CHARS}]")
_SCRIPT_RUN = re.compile(f"[{_CJK_CHARS}]+|[^{_CJK_CHARS}]+")
# What a channel adds around a title in those scripts, and the versions _UNWANTED names, as
# _DECORATION in Latin letters (Simplified: a title is read in Simplified characters too).
_CJK_DECORATION = frozenset(compact(slug_key(w)) for w in (
    "官方", "官方版", "完整版", "正式版", "高清", "高音质", "无损", "音乐", "视频", "影片", "歌词", "动态歌词",
    "歌词版", "字幕", "中字", "首播", "音频", "公式", "フル", "가사", "공식", "뮤직비디오",
    "现场", "现场版", "演唱会", "翻唱", "伴奏", "吉他", "弹唱", "教学", "ライブ", "カバー", "カラオケ", "노래방",
))


def _compact_forms(name: str) -> set[str]:
    return {compact(f) for f in name_forms(name) if f}


def _fits(censored: str, word: str) -> bool:
    """Whether a censored word is ``word``, each mark standing for one letter of it."""
    return len(censored) == len(word) and all(
        c == w or (_CENSOR_MARK.match(c) is not None and w.isalpha()) for c, w in zip(censored, word, strict=True))


class _Squeezed:
    """A video's title as a name is looked for in it with no space between words, as Chinese,
    Japanese and Korean write them: its words as ``slug_key`` reads them, a run of those scripts
    apart from Latin letters glued to it ("k歌之王" is "k" and "歌之王"), run together; and
    where each word starts and ends."""

    def __init__(self, text: str):
        words = [run for token in slug_key(text).split("-") if token for run in _SCRIPT_RUN.findall(token)]
        self.text = "".join(words)
        self.ends: dict[int, int] = {}  # each word's start, and its end
        at = 0
        for word in words:
            self.ends[at] = at + len(word)
            at += len(word)

    def word_around(self, start: int, end: int) -> tuple[int, int]:
        """Where the words holding ``text[start:end]`` start and end."""
        first = max(s for s in self.ends if s <= start)
        last = min(e for e in self.ends.values() if e >= end)
        return first, last


def _parts(text: str) -> list[str]:
    """The title whole, each part of it, and each quoted run in it."""
    found = [text, *_PARTS.split(text)]
    for m in _QUOTED.finditer(text):
        found.append(m.group(1) or m.group(2))
    return [p.strip() for p in found if p and p.strip()]


def _cjk(form: str) -> bool:
    return any(unicodedata.east_asian_width(c) == CJK_WIDTH for c in form)


class _Names:
    """A song's artists and title as a video's names are compared with them."""

    def __init__(self, song: _Song):
        artists = [a for a in (song.artists or [song.artist]) if a and a.strip()] or [song.artist]
        self.artist = song.artist
        self.artists = set().union(*(_compact_forms(a) for a in artists))
        # name_forms' order, the whole name first: the first of them _stripped_to_title takes off decides, so never a set.
        self.artist_slugs = tuple(dict.fromkeys(f for a in artists for f in name_forms(a) if f))
        title = clean_title(song.title)
        self.titles = _compact_forms(title)
        self.cjk_titles = {t for t in self.titles if _CJK_LETTER.search(t)}
        self.cjk_words = {a for a in self.artists if _CJK_LETTER.search(a)} | _CJK_DECORATION
        self.latin_artists = self.artists - self.cjk_words
        self.whole = fold(f"{song.title} {' '.join(artists)}")  # a version word here is the song's own
        self.variant = title_variant(song.title)
        # The words a censored one is read as (uncensored), and those it never is: the artists'.
        self.title_words = [w for w in dict.fromkeys(slug_key(title).split("-"))
                            if len(w) >= CENSORED_LEAST and not _CJK_LETTER.search(w)]
        self.artist_words = [w for slug in self.artist_slugs for w in slug.split("-") if w]

    def names(self, forms: set[str], text: str) -> bool:
        """Whether a part of ``text`` is one of these names, or, for one in Chinese, Japanese or
        Korean, whether the text holds it at all (those scripts don't space their words): for
        the artists, whom the title must name somewhere."""
        if any(forms & _compact_forms(part) for part in _parts(text)):
            return True
        squeezed = {compact(slug_key(t)) for t in (text, simplified(text))}
        return any(_cjk(f) and f in s for f in forms for s in squeezed)

    def title_in(self, title: str) -> int:
        """How surely the video's title is the song's: ``EXACT`` when a part of it is (quoted, or
        between dashes or brackets), or all that is left once the artist and words such as
        "official video" or 官方 are taken off; ``ALONE`` when a title in Chinese, Japanese or
        Korean is a word of its own among others ("周杰伦 Jay Chou 晴天 Sunny Day"); else 0. A title
        in those scripts that is only the start of a longer word is another song's: 雨 isn't
        雨下一整晚, nor 晴天 晴天娃娃. A title whose words are censored is read with the song's own
        (``uncensored``): "Suic*de" is Suicide."""
        found = self._title_in(title)
        if found:
            return found
        plain = self.uncensored(title)
        return self._title_in(plain) if plain is not None else 0

    def uncensored(self, title: str) -> str | None:
        """The title, folded, each censored word in it (``_CENSORED``) that fits a word of the song's title written
        as that word; None when none does. One fits when it is as long, every letter written is the word's, and each
        mark stands for one letter; a short word, one of too many marks, or one that is or fits an artist's
        ("Ke$ha") is left as it is. Its apostrophes are dropped, as the song's words have none."""
        replaced = False

        def plain(m: re.Match[str]) -> str:
            nonlocal replaced
            word = m.group(0)
            marks = len(_CENSOR_MARK.findall(word))
            if len(word) < CENSORED_LEAST or marks * CENSORED_PER_MARK > len(word):
                return word
            if compact(slug_key(word)) in self.artists or any(_fits(word, w) for w in self.artist_words):
                return word
            meant = next((w for w in self.title_words if _fits(word, w)), None)
            if meant is None:
                return word
            replaced = True
            return meant

        # Its apostrophes dropped, as slug_key drops them from the song's words: "sh*uldn't" is one word, "shouldnt".
        text = _CENSORED.sub(plain, _APOSTROPHES.sub("", fold(title)))
        return text if replaced else None

    def _title_in(self, title: str) -> int:
        """``title_in`` of the title as it is written."""
        if any(self.titles & _compact_forms(part) for part in _parts(title)) or self._stripped_to_title(title):
            return EXACT
        return self._cjk_title_in(title)

    def _cjk_title_in(self, title: str) -> int:
        if not self.cjk_titles:
            return 0
        found = 0
        for text in dict.fromkeys((title, simplified(title))):
            squeezed = _Squeezed(text)
            for form in self.cjk_titles:
                start = squeezed.text.find(form)
                while start >= 0:
                    end = start + len(form)
                    if self._covered(squeezed, 0, start) and self._covered(squeezed, end, len(squeezed.text)):
                        return EXACT
                    first, last = squeezed.word_around(start, end)
                    if self._covered(squeezed, first, start, latin=False) and \
                            self._covered(squeezed, end, last, latin=False):
                        found = ALONE
                    start = squeezed.text.find(form, start + 1)
        return found

    def _covered(self, squeezed: _Squeezed, start: int, end: int, *, latin: bool = True) -> bool:
        """Whether ``squeezed.text[start:end]`` is only the artist's names and words such as 官方, or,
        with ``latin``, also whole Latin words such as "official" or "mv" and numbers. A run that
        ends inside a Latin word is never covered: "Creep" isn't in "Creeper"."""
        text, ends = squeezed.text, squeezed.ends
        if start < end and ((start not in ends and not _CJK_LETTER.match(text[start]))
                            or (end not in ends.values() and not _CJK_LETTER.match(text[end - 1]))):
            return False
        reached, todo = {start}, [start]
        while todo:
            at = todo.pop()
            if at == end:
                return True
            steps = [at + len(w) for w in self.cjk_words if text.startswith(w, at)]
            if latin and at in ends and not _CJK_LETTER.match(text[at]):
                word = text[at:ends[at]]
                if word in _DECORATION or word.isdigit():
                    steps.append(ends[at])
                steps += [at + len(a) for a in self.latin_artists
                          if text.startswith(a, at) and at + len(a) in ends.values()]
            for step in steps:
                if step <= end and step not in reached:
                    reached.add(step)
                    todo.append(step)
        return False

    def _stripped_to_title(self, title: str) -> bool:
        """Whether the title, its artist and the words around it taken off its ends, is the song's:
        "Radiohead Creep Official Music Video HD", "How to play Creep by Radiohead"."""
        tokens = slug_key(title).split("-")
        artists = [a.split("-") for a in self.artist_slugs]
        while tokens:
            if compact("".join(tokens)) in self.titles:
                return True
            for a in artists:
                if tokens[: len(a)] == a and len(a) < len(tokens):
                    tokens = tokens[len(a):]
                    break
                if tokens[-len(a):] == a and len(a) < len(tokens):
                    tokens = tokens[: -len(a)]
                    break
            else:
                if tokens[-1] in _DECORATION or tokens[-1].isdigit():
                    tokens = tokens[:-1]
                elif tokens[0] in _DECORATION or tokens[0].isdigit():
                    tokens = tokens[1:]
                else:
                    return False
        return False

    def channel_is_artist(self, channel: str) -> bool:
        if not channel.strip():
            return False
        topic = _TOPIC.match(channel.strip())
        bare = _CHANNEL_SUFFIX.sub("", topic.group(1) if topic else channel.strip())
        if bare and self.names(self.artists, bare):
            return True
        squeezed = compact(slug_key(channel))
        return any(squeezed == a + suffix for a in self.artists for suffix in _OWN_CHANNEL)

    def artist_in(self, title: str) -> bool:
        if self.names(self.artists, title):
            return True
        tokens = slug_key(title).split("-")
        return any(tokens[: len(a)] == a or tokens[-len(a):] == a for a in (s.split("-") for s in self.artist_slugs))

    def unwanted(self, title: str, channel: str = "") -> bool:
        """Whether the video is a version of the song other than the song's own: a cover, live,
        karaoke, a lesson, slowed..., by its title or its channel's name (a karaoke channel's
        upload is karaoke). A word the song's own title or artist holds doesn't count."""
        if _KARAOKE_CHANNEL.search(fold(channel)) and not _KARAOKE_CHANNEL.search(self.whole):
            return True
        return any(m.group(0) not in self.whole for text in (title, channel) for m in _UNWANTED.finditer(fold(text)))


def _official(names: _Names, video: Video) -> int:
    """How official the upload is: the artist's Topic channel (YouTube's own upload of the
    release), official audio, the artist's own channel or an official video, or anyone's."""
    topic = _TOPIC.match(video.channel.strip())
    if topic and names.channel_is_artist(video.channel):
        return 3
    folded = fold(video.title)
    own = names.channel_is_artist(video.channel)
    if _OFFICIAL_AUDIO.search(folded) and (own or names.artist_in(video.title)):
        return 2
    if own or _OFFICIAL_VIDEO.search(folded):
        return 1
    return 0


def _closeness(video: Video, expected: float | None) -> int | None:
    """0 to 3, closest first, or None when the length doesn't fit."""
    if video.duration is None:
        return 3
    if expected is None:
        return 0 if SHORTEST_S <= video.duration <= LONGEST_S else None
    off = abs(video.duration - expected)
    if off > TOLERANCE_S:
        return None
    return 0 if off <= SYNCED_S else 1 if off <= CLOSE_S else 2


# Why a video of a search isn't the song's (``_refusal``), in the Journal's words.
TRIED = "tried before, and it couldn't be downloaded"
LIVE = "a live stream"
SHORT = "a YouTube Short"
OTHER_TITLE = "another title"
OTHER_ARTIST = "another artist: neither its title nor its channel names {artist}"
TOO_LONG = "too long: {length}, and the song is {expected}"
TOO_SHORT = "too short: {length}, and the song is {expected}"
LONG_UNKNOWN = "too long: {length}, and we don't know the song's length"
SHORT_UNKNOWN = "too short: {length}, and we don't know the song's length"
NO_REAL_LENGTH = "its length makes no sense"
REFUSED_CHARS = 200  # of a refused video's title, and of its channel's name, kept


def _refusal(names: _Names, video: Video, expected: float | None, skipped: Container[str]) -> str | None:
    """Why the video isn't the song's, in words; None when it fits. The one reading of the rules ``choose`` keeps
    (``_ranked``) and the Journal says (``refused``): what a title says before what a length does, so that another
    song's video is never only "too long"."""
    if video.id in skipped:
        return TRIED
    if video.live:
        return LIVE
    if video.short:
        return SHORT
    if not names.title_in(video.title):
        return OTHER_TITLE
    if not (names.channel_is_artist(video.channel) or names.artist_in(video.title)):
        return OTHER_ARTIST.format(artist=names.artist)
    if _closeness(video, expected) is None:
        length = video.duration
        if length is None or not math.isfinite(length):
            return NO_REAL_LENGTH
        if expected is None:
            return (LONG_UNKNOWN if length > LONGEST_S else SHORT_UNKNOWN).format(length=_length(length))
        return (TOO_LONG if length > expected else TOO_SHORT).format(length=_length(length),
                                                                    expected=_length(expected))
    return None


def _length(seconds: float) -> str:
    """A length as the pages say it: "3:33"."""
    from caracole.wanted import format_duration

    return format_duration(round(seconds * 1000))


def refused(song: _Song, videos: Sequence[Video], expected: float | None, *,
            skip: Iterable[str] = ()) -> list[dict[str, str]]:
    """The videos a search answered that ``choose`` didn't take because they don't fit, in the search's order,
    ``SEARCH_RESULTS`` at most: each its ``id``, ``title``, ``channel``, ``length`` ("3:33", "" for none told) and
    ``why``, in ``_refusal``'s words. The texts are YouTube's: whoever shows them shows text, never markup."""
    names, skipped = _Names(song), set(skip)
    found = []
    for video in videos:
        why = _refusal(names, video, expected, skipped)
        if why is not None:
            told = video.duration is not None and math.isfinite(video.duration)
            found.append({"id": video.id, "title": video.title[:REFUSED_CHARS], "channel": video.channel[:REFUSED_CHARS],
                          "length": _length(video.duration) if told else "", "why": why})
    return found[:SEARCH_RESULTS]


def choose(song: _Song, videos: Sequence[Video], expected: float | None, *,
           skip: Iterable[str] = ()) -> Video | None:
    """The video of the song among a search's, or None when none fits.

    A video fits when its title is the song's title (a part of it, quoted in it, or what is
    left once the artist and words such as "official video" or 官方 are taken off; a title in
    Chinese, Japanese or Korean also as a word of its own among others, never as the start
    of a longer one), the artist is its channel or named in its title (names in two scripts
    meet, by ``normalize.name_forms``), its length is within 20 s of ``expected`` (LRCLIB's
    or the song's own; with none, from 45 s to 15 min), and it is no stream, short or
    ``skip``ped.

    Of those, a cover, live, karaoke, lesson, slowed or remixed version loses to any other
    (and a song that is itself live or acoustic prefers its own version); then a title that
    is exactly the song's beats one that only stands among other words; then the closest
    length (within 2 s the synced lyrics fit); then the artist's Topic channel, official
    audio, the artist's own channel or an official video; then the search's order.
    """
    ranked = _ranked(song, videos, expected, skip=skip)
    return min(ranked, key=lambda r: r[0])[1] if ranked else None


def _ranked(song: _Song, videos: Sequence[Video], expected: float | None, *,
            skip: Iterable[str] = ()) -> list[tuple[tuple[int, int, int, int, int], Video]]:
    """``choose``'s videos that fit, each with its key, the least of which ``choose`` takes: ``(tier, -title,
    closeness, -official, rank)``."""
    names = _Names(song)
    skipped = set(skip)
    ranked = []
    for rank, video in enumerate(videos):
        if _refusal(names, video, expected, skipped) is not None:
            continue
        close, title = _closeness(video, expected), names.title_in(video.title)
        tier = 1 if names.unwanted(video.title, video.channel) else 0
        if names.variant and not re.search(_VARIANT.format(variant=names.variant), fold(video.title)):
            tier = max(tier, 1)
        ranked.append(((tier, -title, close, -_official(names, video), rank), video))
    return ranked


# --- running yt-dlp -----------------------------------------------------------------------------------

# What every run is given: no config file, plugin, cookie or remote code; no retry; paced requests.
_BASE_ARGS = (
    "--ignore-config", "--no-plugin-dirs", "--no-cookies", "--no-cookies-from-browser",
    "--no-remote-components", "--no-playlist", "--no-progress", "--socket-timeout", "30",
    "--retries", "0", "--extractor-retries", "0", "--fragment-retries", "0", "--sleep-requests", "0.5",
)
SEARCH_PREFIX = "ytsearch{n}:"  # a search's target: this, n its results, then the query
SEARCH_ARGS = ("--flat-playlist", "--dump-single-json")  # a search's, after the base
VIDEO_ARGS = ("--skip-download", "--flat-playlist", "--dump-single-json")  # a video's metadata, no download
_DOWNLOAD_ARGS = (
    "--sleep-interval", "2.5", "--max-sleep-interval", "5", "-f", "bestaudio[ext=m4a]/bestaudio/best",
    "-x", "--audio-format", AUDIO_FORMAT, "--max-filesize", MAX_FILESIZE, "--no-mtime",
    "--print", "after_move:%(.{id,title,channel,uploader,duration,filepath})j",
)
OUTPUT_NAME = "audio.%(ext)s"  # a download's file in the folder it is given (-o)
# The phone's download: the computer's, but m4a by its format alone, with no fallback and no -x to m4a (the phone has
# no FFmpeg): a video with no such stream fails PHONE_PASS_OVER's words, and is passed over.
PHONE_FORMAT = "bestaudio[ext=m4a]"
PHONE_DOWNLOAD_ARGS = tuple(
    PHONE_FORMAT if before == "-f" else arg
    for before, arg in zip(("", *_DOWNLOAD_ARGS), _DOWNLOAD_ARGS)
    if arg not in ("-x", "--audio-format") and before != "--audio-format"
)
PHONE_KINDS = {"search": SEARCH_ARGS, "video": VIDEO_ARGS, "download": PHONE_DOWNLOAD_ARGS}
NO_NUL = ("target", "cache_dir", "qjs", "proxy", "into")  # phone_argv's values, none of which may hold a NUL
# A block: YouTube's bot check, a refusal, a rate limit or a captcha.
_BLOCKED = re.compile(r"not a bot|HTTP Error 4(?:03|29)|Too Many Requests|rate[- ]limited|try again later|captcha",
                      re.IGNORECASE)
# A video that can't be had without logging in, or at all.
_UNAVAILABLE = re.compile(
    r"Video unavailable|Private video|confirm your age|age[- ]restricted|available in your country"
    r"|members[- ]only|has been removed|has been terminated|copyright|live event will begin|Premieres in"
    r"|DRM protected|This video is (?:un|not )available",
    re.IGNORECASE,
)
_STATUS = re.compile(r"HTTP Error (\d{3})")
# A search's target's prefix (SEARCH_PREFIX, any count): yt-dlp writes the query back in its lines, so the patterns
# above are read with its echoes taken out (``unechoed``), and those alone, never a word of yt-dlp's own: its ERROR and
# WARNING lines' `query "<query>"` (extractor/youtube/_tab.py's display id), the query between ECHO_QUOTE; and, under
# -v (the phone's bench), whole lines that are an ECHO_LINES prefix and then the run's target or query, nothing else.
# No pattern holds a quote, so none can begin or end inside a quoted echo; a line is dropped only when it holds no
# word but the prefix's and the query's. Any other place the query stands bare is left: a false block at worst.
SEARCH_TARGET = re.compile(r"^ytsearch[0-9]*:")
ECHO_QUOTE = '"'
ECHO_LINES = (  # (prefix, "target" or "query"): YoutubeDL.to_screen's lines, on stderr under --quiet and -v alone
    ("[youtube:search] Extracting URL: ", "target"),
    ("[download] Downloading playlist: ", "query"),
    ("[download] Finished downloading playlist: ", "query"),
)
REASON_CHARS = 300
REASON_CUT = "…"  # what ends a reason cut to REASON_CHARS
# The phone's alone, read on a failed run's ERROR line (classify): yt-dlp can't read YouTube's page (its extractor is
# out of date), and the video has no stream of the format the phone asks.
_OUTDATED = re.compile(
    r"Unable to extract|nsig extraction failed|Signature extraction failed|Failed to extract any player response"
    r"|Precondition check failed|challenge solving failed",
    re.IGNORECASE,
)
PHONE_PASS_OVER = re.compile(r"Requested format is not available", re.IGNORECASE)
# A challenge solver that failed, on a WARNING line: yt-dlp then leaves out the formats that needed it, and with m4a
# alone a pass-over's words follow for every video. yt-dlp 2026.08.19's words (extractor/youtube/_video.py: "n
# challenge solving failed", "Signature solving failed", "No supported JavaScript runtime could be found";
# jsc/_director.py: "Error solving <type> challenge request(s) using"; jsc/_builtin/ejs.py, its solver script:
# "Challenge solver <type> script version … is not supported", "Hash mismatch on challenge solver", "Failed to load
# challenge solver", "Failed to read builtin challenge solver"), and earlier yt-dlp's "nsig extraction failed" and
# "Signature extraction failed".
_DEGRADED = re.compile(
    r"n challenge solving failed|Signature solving failed|Error solving .{0,40}challenge request"
    r"|No supported JavaScript runtime could be found|Challenge solver \S+ script version"
    r"|Hash mismatch on challenge solver|Failed to (?:load|read builtin) challenge solver"
    r"|nsig extraction failed|Signature extraction failed",
    re.IGNORECASE,
)
DEBUG_PREFIX, ERROR_PREFIX, WARNING_PREFIX = "[debug]", "ERROR:", "WARNING:"
RUN_CLASSES = ("blocked", "unavailable", "pass_over", "outdated", "error")  # what classify answers
# classify's steps in order: (the class, the lines it reads, the pattern, and, for a step that needs one, a second
# (lines, pattern) that must match too). "stderr" is every line read; "error_line" the last ERROR line, less that word;
# "warning_lines" each WARNING line. A broken solver turns a pass-over out of date.
_PATTERNS = {"blocked": _BLOCKED, "unavailable": _UNAVAILABLE, "pass_over": PHONE_PASS_OVER, "outdated": _OUTDATED,
             "degraded": _DEGRADED}
CLASSIFY_STEPS = (
    ("blocked", "stderr", "blocked", None),
    ("unavailable", "stderr", "unavailable", None),
    ("outdated", "error_line", "pass_over", ("warning_lines", "degraded")),
    ("pass_over", "error_line", "pass_over", None),
    ("outdated", "error_line", "outdated", None),
)


# The runner's words (YtDlp): its events' and errors', which the phone's runner says alike (youtube.json's ``runner``).
CACHE_FOLDER = "yt-dlp"  # in the cache folder given: the player's code and signatures, between runs
BUDGET_SPENT = "budget of {budget} yt-dlp runs spent"
BLOCKED_EARLIER = "blocked earlier this run"
UNAVAILABLE_SAID = "video unavailable: {reason}"
TIMED_OUT = "yt-dlp took longer than {timeout:g} s and was stopped"
SAID_NOTHING = "yt-dlp failed and said nothing"
CANT_RUN = "can't run yt-dlp ({binary}): {why}"
NO_AUDIO_LEFT = "yt-dlp left no audio file in {folder}"
BLOCK_STATUSES = (403, 429)  # a block's status, when stderr names one of these; else none


@dataclass(frozen=True)
class PhoneGate:
    """The phone's gate (the app's HostGate, the phone-YouTube design's §3.3): the proxy every yt-dlp run on the phone
    is given, and the hosts it lets yt-dlp reach. The computer itself has no gate: its yt-dlp is given no proxy, and
    nothing here is read on the computer; the conformance corpus carries it to the Android app (youtube.json's
    ``gate``).

    - ``names``, and any name under one of ``suffixes``, on ``port`` alone, by CONNECT: the YouTube rule;
    - ``apart``: allowed, and reported apart (the owner is in the EU: the consent page, and the redirector);
    - ``refused``: refused by name, and any name under it, in every mode and by every rule (Google's attestation,
      BotGuard's ``Waa``: a CONNECT hides the path, so the host is the rule);
    - ``refusal``: a run whose gate refused a host is an error in these words (``{host}`` the host), decided from the
      gate's log before stderr is read: never a block, never unavailable, never retried;
    - ``stopped``: the name the gate's log lists when it stopped accepting connections by a bug of its own (no host
      ever has it: a host is a lowercased name or address), and ``stopped_said`` the words of a run that met it, an
      error decided from the gate's log before stderr is read, as a refusal is;
    - ``malformed``: the name its log lists the requests it couldn't read under (no host, a bad method or target), and
      ``other_hosts`` the one it counts every host under once it has named as many as it keeps (no host has either).
    """

    names: tuple[str, ...] = ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com",
                              "consent.youtube.com")
    suffixes: tuple[str, ...] = (".googlevideo.com",)
    port: int = 443
    apart: tuple[str, ...] = ("consent.youtube.com", "redirector.googlevideo.com")
    refused: tuple[str, ...] = ("jnn-pa.googleapis.com",)
    refusal: str = "yt-dlp asked for {host}, which caracole doesn't allow"
    stopped: str = "(the gate stopped)"
    stopped_said: str = "caracole's gate stopped taking yt-dlp's connections"
    malformed: str = "(malformed)"
    other_hosts: str = "(other hosts)"


PHONE_GATE = PhoneGate()


class VideoUnavailable(ProviderError):
    """YouTube answered that the video can't be had without logging in, or at all: removed,
    private, age-restricted, members-only, not in this country. No block, and no miss."""


@dataclass(frozen=True)
class Download:
    path: Path
    video: Video


def _lines(stderr: str) -> list[str]:
    return [line.strip() for line in stderr.splitlines() if line.strip()]


def _error_line(stderr: str) -> str | None:
    """yt-dlp's last ``ERROR:`` line, less that word, or None when it wrote none."""
    errors = [line.removeprefix("ERROR:").strip() for line in _lines(stderr) if line.startswith("ERROR:")]
    return errors[-1] if errors else None


def _reason(stderr: str) -> str:
    """yt-dlp's reason, one line: its last error, else its last word."""
    error = _error_line(stderr)
    text = error if error is not None else (_lines(stderr) or [SAID_NOTHING])[-1]
    return text if len(text) <= REASON_CHARS else text[: REASON_CHARS - 1] + REASON_CUT


def unechoed(stderr: str, target: str | None) -> str:
    """``stderr`` with yt-dlp's echoes of the run's ``target`` taken out (``ECHO_QUOTE``, ``ECHO_LINES``): the query,
    the target less a search's prefix (``SEARCH_TARGET``), is a song's or a typed search's words, never yt-dlp's (a
    "Captcha" or a "Try Again Later" in a title is no block, a "Copyright" no video gone), and only where it is quoted
    or makes a whole line with a prefix of yt-dlp's, so that no word of yt-dlp's own goes with it (a query "bot" leaves
    "not a bot" whole). Its lines by str.splitlines, joined by a newline. None, or an empty query: as it is."""
    query = SEARCH_TARGET.sub("", target) if target is not None else ""
    if not query:
        return stderr
    given = {"target": target, "query": query}
    whole = {prefix + given[of] for prefix, of in ECHO_LINES}
    quoted = ECHO_QUOTE + query + ECHO_QUOTE
    return "\n".join(line.replace(quoted, "") for line in stderr.splitlines() if line.strip() not in whole)


def classify(stderr: str, target: str | None = None) -> str:
    """What a run that failed came to, for the phone (``RUN_CLASSES``), by ``CLASSIFY_STEPS``: its stderr less what
    it wrote back of the run's ``target`` (``unechoed``), its lines as
    ``_lines`` reads them less the ``[debug]`` ones (under ``-v`` they echo the target); ``blocked`` and
    ``unavailable`` over every one, the patterns ``YtDlp._run`` reads over the whole of stderr (the computer's, its
    ``[debug]`` lines and all, ``-v`` never being given there); then on the last ERROR line alone a pass-over's
    words are ``outdated`` where a WARNING line says the challenge solver failed (``_DEGRADED``), else ``pass_over``;
    then ``outdated`` (``_OUTDATED``); else ``error``. The computer's runs never ask it: an extraction error there is
    an error, counted against the video as ever."""
    lines = [line for line in _lines(unechoed(stderr, target)) if not line.startswith(DEBUG_PREFIX)]
    errors = [line.removeprefix(ERROR_PREFIX).strip() for line in lines if line.startswith(ERROR_PREFIX)]
    read = {"stderr": lines, "error_line": errors[-1:],
            "warning_lines": [line for line in lines if line.startswith(WARNING_PREFIX)]}

    def found(over: str, pattern: str) -> bool:
        return any(_PATTERNS[pattern].search(line) for line in read[over])

    for cls, over, pattern, also in CLASSIFY_STEPS:
        if found(over, pattern) and (also is None or found(*also)):
            return cls
    return "error"


def phone_argv(what: str, target: str, *, cache_dir: str, qjs: str, proxy: str,
               into: str | None = None) -> list[str]:
    """The phone's yt-dlp arguments for a run (``PHONE_KINDS``: a search, a video's metadata or a download, ``into``
    the folder a download's audio goes to), with no program name: the computer's (``_BASE_ARGS``, ``--cache-dir``,
    the kind's, ``--`` and the target), but QuickJS as the one runtime for YouTube's challenges (``qjs`` its program)
    and ``proxy``, the app's gate, as the proxy, after the cache folder; and a download's audio by its format alone
    (``PHONE_DOWNLOAD_ARGS``). ``cache_dir`` is given to ``--cache-dir`` as it is (the computer's runner adds
    ``yt-dlp`` to its own); ``into`` loses its trailing slashes before ``/`` and ``OUTPUT_NAME``. A video's or a
    download's target is a video's plain address (``watch_url``) of an id ``VIDEO_ID`` matches whole, as the
    computer's ``video`` and ``download`` give it, else a ValueError; so is a value that holds a NUL (``NO_NUL``: no
    program's argument can), an empty search and a download's folder that is empty or ``/`` alone (its audio would go
    to the root)."""
    given = {"target": target, "cache_dir": cache_dir, "qjs": qjs, "proxy": proxy, "into": into}
    for name in NO_NUL:
        if given[name] is not None and "\0" in given[name]:
            raise ValueError(f"{name} holds a NUL")  # never the value: the proxy's holds the gate's secret
    if what == "search" and not target:
        raise ValueError("an empty search")
    if what == "download" and into is not None and not into.rstrip("/"):
        raise ValueError(f"an empty folder to download into: {into!r}")
    if what in PHONE_KINDS and what != "search":
        video_id = target.removeprefix(watch_url(""))
        if not VIDEO_ID.fullmatch(video_id) or target != watch_url(video_id):
            raise ValueError(f"not a YouTube video's address: {target!r}")
    return _phone_args(what, target, cache_dir=cache_dir, qjs=qjs, proxy=proxy, into=into)


def _phone_args(what: str, target: str, *, cache_dir: str, qjs: str, proxy: str, into: str | None) -> list[str]:
    """``phone_argv``'s arguments, its target not checked: the corpus's templates are made of it."""
    if what not in PHONE_KINDS:
        raise ValueError(f"no such yt-dlp run: {what!r}")
    args = list(PHONE_KINDS[what])
    if (what == "download") != (into is not None):
        raise ValueError("a download, and it alone, is given the folder its audio goes into")
    if into is not None:
        args += ["-o", f"{into.rstrip('/')}/{OUTPUT_NAME}"]
    return [*_BASE_ARGS, "--cache-dir", str(cache_dir), "--no-js-runtimes", "--js-runtimes", f"quickjs:{qjs}",
            "--proxy", proxy, *args, "--", target]


class YtDlp:
    """yt-dlp for one run: budgeted, paced, one run at a time, stopping at the first block.

    ``requests_made`` counts yt-dlp runs, which is what the budget counts; ``policy`` is the
    provider's, for the run's summary. Every run is an ``Event`` for ``on_event``: ``ok``
    (a video unavailable is an answer too), ``error`` or ``blocked``, and ``budget`` once
    the budget stops one. ``on_close`` is called once, at ``close``: caracole's lock goes.
    """

    def __init__(
        self,
        binary: str,
        policy: ProviderPolicy,
        cache_dir: Path,
        *,
        on_event: Callable[[Event], None] | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        rng: Any = None,
        timeouts: tuple[float, float] = (SEARCH_TIMEOUT, DOWNLOAD_TIMEOUT),
        on_close: Callable[[], None] | None = None,
    ):
        self.provider = PROVIDER
        self.binary = binary
        self.policy = policy
        self.cache_dir = cache_dir / CACHE_FOLDER  # the player's code and signatures, between runs
        self.requests_made = 0
        self._on_event = on_event
        self._sleep = sleep
        self._clock = clock
        self._rng = rng or random.Random()
        self._timeouts = timeouts
        self._on_close = on_close
        self._last: float | None = None
        self._blocked: ProviderBlocked | None = None
        self._budget_reported = False

    def search(self, query: str, n: int = SEARCH_RESULTS) -> list[Video]:
        target = SEARCH_PREFIX.format(n=n) + query
        out = self._run([*SEARCH_ARGS], target, "search", self._timeouts[0])
        return parse_search(out)

    def video(self, video_id: str) -> Video:
        """A video's metadata, one run and no download (``--skip-download --dump-single-json``, the video's plain
        address after ``--``): its title, channel and length."""
        if not VIDEO_ID.fullmatch(video_id):
            raise ValueError(f"not a YouTube video id: {video_id!r}")
        url = watch_url(video_id)
        out = self._run([*VIDEO_ARGS], url, "video", self._timeouts[0])
        return parse_video(out, video_id)

    def download(self, video_id: str, into: Path) -> Download:
        """The video's audio, in ``into`` as ``audio.<ext>``, and the video as yt-dlp reported it."""
        if not VIDEO_ID.fullmatch(video_id):
            raise ValueError(f"not a YouTube video id: {video_id!r}")
        url = watch_url(video_id)
        out = self._run([*_DOWNLOAD_ARGS, "-o", str(into / OUTPUT_NAME)], url, "download", self._timeouts[1])
        info: dict[str, Any] = {}
        for line in reversed(out.splitlines()):
            try:
                found = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if isinstance(found, dict) and found.get("filepath"):
                info = found
                break
        path = Path(str(info.get("filepath") or ""))
        if not _audio_in(path, into):
            raise ProviderError(PROVIDER, url, None, NO_AUDIO_LEFT.format(folder=into.name))
        duration = _duration(info.get("duration"), url, VIDEO_NOT_JSON)  # an int no float holds: an answer error
        video = Video(video_id, str(info.get("title") or ""), str(info.get("channel") or info.get("uploader") or ""),
                      duration)
        return Download(path, video)

    def close(self) -> None:
        on_close, self._on_close = self._on_close, None
        if on_close is not None:
            on_close()

    def __enter__(self) -> YtDlp:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # -- one run --------------------------------------------------------------------------

    def _run(self, args: list[str], target: str, what: str, timeout: float) -> str:
        if self._blocked is not None:
            raise ProviderBlocked(PROVIDER, target, self._blocked.status, BLOCKED_EARLIER)
        if self.requests_made >= self.policy.budget:
            if not self._budget_reported:
                self._budget_reported = True
                self._event(target, None, "budget", BUDGET_SPENT.format(budget=self.policy.budget))
            raise BudgetExhausted(PROVIDER)
        self._pause()
        argv = [self.binary, *_BASE_ARGS, "--cache-dir", str(self.cache_dir), *args, "--", target]
        env = ytdlp_env(os.environ)
        held = _CtrlCHeld()  # until caracole holds the process, which a Ctrl-C or a stop then stops with it
        try:
            proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    env=env, start_new_session=True)
        except OSError as e:  # no yt-dlp there: nothing was sent
            held.give_back()
            raise ProviderError(PROVIDER, target, None,
                                CANT_RUN.format(binary=self.binary, why=e.strerror or e)) from e
        except BaseException:
            held.give_back()
            raise
        try:
            self.requests_made += 1
            self._last = self._clock()
            held.give_back()
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            _stop(proc)
            self._last = self._clock()
            message = TIMED_OUT.format(timeout=timeout)
            self._log(what, target, "timed out")
            self._event(target, None, "error", message)
            raise ProviderError(PROVIDER, target, None, message) from TimeoutError(message)
        except BaseException:  # Ctrl-C, a stop: its own session hears neither, so it goes with caracole
            _stop(proc)
            raise
        self._last = self._clock()
        stdout, stderr = out.decode("utf-8", "replace"), err.decode("utf-8", "replace")
        if proc.returncode == 0:
            self._log(what, target, "ok")
            self._event(target, None, "ok", None)
            return stdout
        reason = _reason(stderr)
        said = unechoed(stderr, target)  # yt-dlp's own words: the query it writes back is the song's, never a block
        status_m = _STATUS.search(said)
        status = int(status_m.group(1)) if status_m else None
        self._log(what, target, reason)
        if _BLOCKED.search(said):
            self._blocked = ProviderBlocked(PROVIDER, target, status if status in BLOCK_STATUSES else None, reason)
            self._event(target, status, "blocked", reason)
            raise self._blocked
        if _UNAVAILABLE.search(said):
            self._event(target, status, "ok", UNAVAILABLE_SAID.format(reason=reason))
            raise VideoUnavailable(PROVIDER, target, status, reason)
        self._event(target, status, "error", reason)
        raise ProviderError(PROVIDER, target, status, reason)

    def _pause(self) -> None:
        if self._last is None:
            return
        remaining = self._rng.uniform(*self.policy.delay) - (self._clock() - self._last)
        if remaining > 0:
            self._sleep(remaining)

    def _log(self, what: str, target: str, answer: str) -> None:
        if log.isEnabledFor(logging.INFO):
            log.info("%s", request_line(PROVIDER, what, target, answer, used=self.requests_made,
                                        budget=self.policy.budget))

    def _event(self, target: str, status: int | None, decision: str, message: str | None) -> None:
        if self._on_event is not None:
            self._on_event(Event(provider=PROVIDER, url=target, status=status, decision=decision, message=message))


# What yt-dlp, and the deno and ffmpeg it starts, are given of caracole's environment: where
# programs and home are, the language, temporary and cache folders, proxies, certificates, and
# deno's flags. Nothing else, not caracole's own settings (CARACOLE_*) nor whatever else the
# environment holds: these are other people's programs reading YouTube's pages.
_KEPT_ENV = frozenset({
    "PATH", "HOME", "USER", "LOGNAME", "LANG", "LANGUAGE", "LOCALE_ARCHIVE", "TZ", "TZDIR", "TMPDIR", "TEMP", "TMP",
    "XDG_CACHE_HOME",
    "XDG_RUNTIME_DIR", "SSL_CERT_FILE", "SSL_CERT_DIR", "NIX_SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE",
    "DENO_V8_FLAGS", "DENO_DIR", "DENO_NO_UPDATE_CHECK", "DENO_CERT", "DENO_TLS_CA_STORE",
})
_PROXY_ENV = frozenset({"http_proxy", "https_proxy", "all_proxy", "no_proxy"})


def ytdlp_env(environ: Mapping[str, str]) -> dict[str, str]:
    """The environment yt-dlp runs in (``_KEPT_ENV``, ``LC_*`` and the proxy variables), with
    ``DENO_V8_FLAGS=--jitless`` unless it says otherwise."""
    env = {k: v for k, v in environ.items()
           if k in _KEPT_ENV or k.startswith("LC_") or k.lower() in _PROXY_ENV}
    env.setdefault("DENO_V8_FLAGS", "--jitless")
    return env


class _CtrlCHeld:
    """A Ctrl-C, or a stop caracole hears as one (SIGTERM, whose handler cli.py's ``stop_as_ctrl_c`` set: how caracole
    serve's queue stops a command), held while yt-dlp starts, and given back once caracole holds its process
    (``give_back``, where either stops it): heard as Popen returns, it would leave yt-dlp running in a session of its
    own, which neither reaches. The main thread alone hears them, each handler swapped meanwhile for one that notes
    it; a SIGTERM whose handler is the default (no caracole's) is left as it is. Both are blocked while the handlers
    are swapped, each way (``_HELD``, ``_unheard``): one heard between two swaps would run a handler of the other
    side and leave the other one swapped for good."""

    def __init__(self) -> None:
        self.heard: list[int] = []
        self._was: dict[int, Any] = {}
        with _unheard():
            for sig in _HELD:
                handler = signal.getsignal(sig)
                if handler is None or (sig == signal.SIGTERM and not callable(handler)):
                    continue  # a handler Python didn't set, or a stop that ends the process as ever: none to hold
                try:
                    self._was[sig] = signal.signal(sig, self._note)
                except ValueError:  # not the main thread: nothing to hold
                    return

    def _note(self, signum: int, frame: object) -> None:
        self.heard.append(signum)

    def give_back(self) -> None:
        """The handlers as they were, and what was heard meanwhile, now."""
        was, self._was = self._was, {}
        with _unheard():
            for sig, handler in was.items():
                signal.signal(sig, handler)
        for sig in dict.fromkeys(self.heard):
            signal.raise_signal(sig)


_HELD = (signal.SIGINT, signal.SIGTERM)


@contextlib.contextmanager
def _unheard() -> Iterator[None]:
    """``_HELD`` blocked meanwhile, then as they were: one sent meanwhile waits, and is heard as they are unblocked,
    by the handler set then. ``pthread_sigmask`` runs the handler of one Python noted before it blocked them, before
    it returns, so none runs inside."""
    was = signal.pthread_sigmask(signal.SIG_BLOCK, _HELD)
    try:
        yield
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, was)


def _stop(proc: subprocess.Popen) -> None:
    """Stop a run and what it started (ffmpeg, deno), then reap it."""
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except OSError:
        proc.kill()
    proc.communicate()


def _audio_in(path: Path, folder: Path) -> bool:
    """Whether ``path`` is an audio file of some size right inside ``folder``, and no link."""
    try:
        if path.parent.resolve() != folder.resolve() or path.is_symlink() or not path.is_file():
            return False
        return path.suffix.lower() in AUDIO_SUFFIXES and path.stat().st_size > 0
    except OSError:
        return False
