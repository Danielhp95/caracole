"""caracole.toml: settings and directories.

Directories resolve in this order: an explicit key in the TOML file, then the
``library``, ``music``, ``state`` or ``cache`` folder in ``data_dir`` when that
key is set, then the systemd-provided ``$STATE_DIRECTORY`` /
``$CACHE_DIRECTORY``, then the XDG base directories, then ``~``. caracole reads
no secret: ntfy is a topic's URL alone.
Unknown keys are errors, and so are values of the wrong type or out of range,
so a typo never silently falls back to a default or turns into another value.
"""

from __future__ import annotations

import json
import math
import os
import sys
import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Mapping

DEFAULT_USER_AGENT = "caracole/0.1 (personal tab library)"


NO_BUDGET = sys.maxsize  # a site with no count of requests a run: the owner's choice for AZLyrics, the one such site


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class ProviderPolicy:
    """A site's two paces.

    Bulk work (the nightly run, ``caracole index build``, every command but
    ``caracole get`` and ``caracole lacuerda --artist``) sends ``budget`` requests
    at most per run, a random pause from ``delay`` apart. An interactive lookup,
    one song asked for just now (``caracole get``, or caracole serve's lookups),
    or one LaCuerda artist's page (``caracole lacuerda --artist``), sends
    ``lookup_requests`` at most, a random gap from ``lookup_delay`` apart, and
    every lookup of an hour together ``lookup_per_hour``. A site that counts
    each address's requests a day (Megalobiz's API) has ``per_day``: what every
    run and lookup of the UTC day sent it together never goes past it
    (``_common.make_client`` gives a client what the day leaves, at most).
    """

    budget: int
    delay: tuple[float, float]
    enabled: bool = True  # only a provider in SWITCHABLE can be off
    lookup_delay: tuple[float, float] = (0.125, 0.375)
    # 10 a lookup's song at every site since 2026-12-06, the owner's choice that day ("10 for all sites"); 6 before,
    # Ultimate Guitar's 10 a day earlier. A shared link's services keep what a share needs (SHARE_PROVIDERS).
    lookup_requests: int = 10
    lookup_per_hour: int = 60
    per_day: int | None = None  # requests a UTC day, every run's and lookup's together; caracole.toml can't set it


# The pauses are a quarter of what they were before 2026-11-03, the owner's choice that day ("reduce by a factor of 4
# the wait times"); the budgets and limits are as they were.
DEFAULT_PROVIDERS: dict[str, ProviderPolicy] = {
    # 100 a run, 60 before 2026-12-05, the owner's choice that day ("Increase the limit for lookup to 10, and the
    # nightly to 100"): an artist page's list costs a song one more request. Its lookup's 10 is every site's now.
    "ug": ProviderPolicy(budget=100, delay=(2.5, 5.0)),
    "lrclib": ProviderPolicy(budget=200, delay=(0.25, 0.5)),
    # Timed lyrics for the songs LRCLIB has none of, or none timed (megalobiz.py): a search and a record a song. Its
    # API allows 1,000 requests a day from one address: 900 a UTC day at most, every run's and lookup's together,
    # which leaves its own count some slack. It allows 30 a minute too, which 0.5-1 s apart (a lookup's 0.5-0.75 s)
    # can go past: the owner's choice of 2026-11-03 (a 429 is a block, as at any site).
    "megalobiz": ProviderPolicy(budget=60, delay=(0.5, 1.0), lookup_delay=(0.5, 0.75), per_day=900),
    # Plain lyrics for the songs LRCLIB and Megalobiz left without (azlyrics.py): an artist's page and a song's, one
    # right after the other. No pause and no budget, the owner's choice of 2026-10-30: it is asked only about songs
    # with no lyrics, each at most once in 30 days, and a lookup keeps its own limits.
    "azlyrics": ProviderPolicy(budget=NO_BUDGET, delay=(0.0, 0.0), lookup_delay=(0.0, 0.0)),
    "lacuerda": ProviderPolicy(budget=30, delay=(2.5, 5.0)),
    # Guitar Pro files, downloaded for you: its robots.txt allows /tabs/download/ (gtptabs.py).
    "gtptabs": ProviderPolicy(budget=20, delay=(2.5, 5.0)),
    # Harmonica tabs, kept for your wanted songs alone (harptabs.py): its sitemap, then a song's candidate pages.
    "harptabs": ProviderPolicy(budget=20, delay=(2.5, 5.0)),
    # Text tabs of game music, kept for your wanted songs alone (gametabs.py): its sitemaps, a song's candidate pages,
    # then its game pages, four requests a second.
    "gametabs": ProviderPolicy(budget=20, delay=(0.25, 0.25)),
    # Chord charts of jazz standards from iReal Pro's forum, kept as the sheet of a song the sheet sites left with none
    # (ireal.py): its sitemaps once in 30 days, a song's candidate threads (three at most), then its playlist threads.
    # No Crawl-delay asked; the bulk pace of the other sites.
    "ireal": ProviderPolicy(budget=20, delay=(2.5, 5.0)),
    # yt-dlp, for the audio of a song nobody has charted (youtube.py): a budget of yt-dlp runs,
    # each a search or a download, so a hundred are fifty songs a night (six until 2026-11-27 and fifty until
    # 2027-01-01, the owner's choices: "Double YouTube limits for this", each search the page sends being one). A run sends several requests,
    # which yt-dlp's own pauses space out; these pauses go between two runs.
    "youtube": ProviderPolicy(budget=100, delay=(3.75, 7.5)),
    # YouTube's image host, i.ytimg.com: the thumbnails of the three videos the library page offers for a search, one
    # image a video, never asked twice (youtube_search.py). No pause, the owner's choice of 2026-10-29: a provider of its own,
    # so that YouTube's pause between yt-dlp runs never holds it back, and a block of either cools the other nothing.
    "ytimg": ProviderPolicy(budget=20, delay=(0.0, 0.0), lookup_delay=(0.0, 0.0)),
    # A link shared to the phone whose text names no song, read by asking its service once, the owner's choice of
    # 2026-11-10 (the phone's core.share.ShareLinks): Apple's catalogue for an Apple Music link (one lookup), Spotify's
    # and TIDAL's track page for theirs (a short link's one hop more), YouTube's oEmbed for a video's title and channel
    # (never yt-dlp). The phone alone asks them, at the lookup pace: no bulk work, so no budget, and one share's
    # requests at most (lookup_requests). This side's settings document gives the phone their switches.
    "itunes": ProviderPolicy(budget=0, delay=(0.0, 0.0), lookup_requests=1),
    "spotify": ProviderPolicy(budget=0, delay=(0.0, 0.0), lookup_requests=2),
    "tidal": ProviderPolicy(budget=0, delay=(0.0, 0.0), lookup_requests=2),
    "youtube-oembed": ProviderPolicy(budget=0, delay=(0.0, 0.0), lookup_requests=1),
    # The picture such a link's answer names, on that service's image host (i.scdn.co, resources.tidal.com, Apple's
    # is*-ssl.mzstatic.com): the song's cover or the artist's photo at the head of the share's page, one image a share,
    # right after its page with no pause, the owner's choice of 2026-12-28. A provider of its own, as ytimg is, whose
    # thumbnail a shared video's page shows: a block of an image host closes no service's links.
    "covers": ProviderPolicy(budget=0, delay=(0.0, 0.0), lookup_delay=(0.0, 0.0), lookup_requests=1),
}
# What a link shared to the phone is read from (above), its picture's hosts too: no run, command or lookup of this side
# asks them.
SHARE_PROVIDERS = ("itunes", "spotify", "tidal", "youtube-oembed", "covers")
# The providers [providers.<name>] can turn off with `enabled = false`. The others are what
# caracole is built on, so for them `enabled` is an unknown key like any other.
SWITCHABLE = frozenset({"megalobiz", "azlyrics", "gtptabs", "harptabs", "gametabs", "ireal", "youtube",
                        "ytimg", *SHARE_PROVIDERS})


@dataclass(frozen=True)
class MatchPolicy:
    accept: float = 90
    margin: float = 8
    review: float = 75
    artist_gate: float = 90


@dataclass(frozen=True)
class RankPolicy:
    coverage_threshold: float = 0.8
    line_match: int = 85
    prior_votes: int = 10
    scored_sheets: int = 3
    label_penalty: float = 0.5
    variant_bonus: float = 0.25


# What each [match] and [rank] value may be: (lowest, highest or None, whole numbers only).
_MATCH_RANGES = {
    "accept": (0, 100, False),
    "margin": (0, 100, False),
    "review": (0, 100, False),
    "artist_gate": (0, 100, False),
}
_RANK_RANGES = {
    "coverage_threshold": (0, 1, False),  # a fraction of the lyric lines
    "line_match": (0, 100, False),
    "prior_votes": (0, None, False),
    "scored_sheets": (1, None, True),
    "label_penalty": (0, None, False),
    "variant_bonus": (0, None, False),
}


@dataclass(frozen=True)
class DirectoryPolicy:
    """How UG's artist directory is read (ug/directory.py, ``[ug_directory]``): its letter listings, then every bare
    artist's page, ``concurrency`` requests in flight at once, a random pause from ``delay`` before each, and
    ``budget`` requests a run, of its own beside UG's. The owner's choice of 2026-11-17 ("Ignore the politeness for
    this"): the whole read in about an hour, some 20,000 requests at about five a second, where every other UG request
    goes one at a time, 2.5–5 s apart, 100 a night. Politeness, so never a setting the phone takes (politeness.py)."""

    concurrency: int = 6
    delay: tuple[float, float] = (0.0, 0.0)
    budget: int = 25_000


@dataclass(frozen=True)
class NtfyConfig:
    url: str | None = None  # the topic's URL, posted to as it is; None: no alerts


@dataclass(frozen=True)
class AutochordsConfig:
    btc_weights: Path | None = None
    beat_checkpoint: Path | None = None
    device: str = "cpu"
    # Lyrics transcribed from a song's audio: Whisper large-v3's file, HTDemucs's (demucs-rs's safetensors), and
    # where Whisper runs ("auto": the GPU when there is one).
    whisper_model: Path | None = None
    separator_model: Path | None = None
    transcribe_device: str = "auto"
    # Whether a sheet made from a song's audio hears its words first, where no lyrics site has them (a sheet from a
    # YouTube video); off, the song is offered Transcribe the lyrics on its card alone.
    transcribe: bool = True
    # How many songs the nightly auto-chords pass hears the words of, at most, newest first (0: none): on a CPU a song
    # heard takes about 7 times its length.
    transcribe_per_run: int = 3


@dataclass(frozen=True)
class Config:
    library_dir: Path
    music_dir: Path
    state_dir: Path
    cache_dir: Path
    overrides_file: Path
    wanted_file: Path
    # What the pages call the library (caracole.toml's ``name``); None: its folder's name (``library_name``).
    name: str | None = None
    user_agent: str = DEFAULT_USER_AGENT
    chordpro_bin: str = "chordpro"
    ytdlp_bin: str = "yt-dlp"
    demucs_bin: str = "demucs"
    ffmpeg_bin: str = "ffmpeg"  # its ffprobe beside it (video.py)
    cjk_font: Path | None = None
    # The folder of fonts the PDFs are set in (pdf_fonts.py: nix/pdf-fonts.nix's Adwaita Sans and Mono); None
    # without one, when they keep ChordPro's built-in Helvetica and Courier.
    pdf_fonts: Path | None = None
    # alphaTab's three files (nix/alphatab.nix), for caracole serve's Guitar Pro page (web/alphatab.py); None
    # without them, when Guitar Pro files are downloads alone.
    alphatab_dir: Path | None = None
    providers: Mapping[str, ProviderPolicy] = field(default_factory=lambda: dict(DEFAULT_PROVIDERS))
    match: MatchPolicy = field(default_factory=MatchPolicy)
    rank: RankPolicy = field(default_factory=RankPolicy)
    ug_directory: DirectoryPolicy = field(default_factory=DirectoryPolicy)
    ntfy: NtfyConfig = field(default_factory=NtfyConfig)
    autochords: AutochordsConfig = field(default_factory=AutochordsConfig)

    @property
    def db_path(self) -> Path:
        return self.state_dir / "caracole.sqlite"

    @property
    def library_name(self) -> str:
        """What the pages call the library (library_name.py): caracole.toml's ``name``, else its folder's name
        ("Tabs" for ~/Tabs), else "library"."""
        return self.name or self.library_dir.name or "library"

    def provider(self, name: str) -> ProviderPolicy:
        return self.providers[name]


_TOP_KEYS = {
    "name", "data_dir", "library_dir", "music_dir", "state_dir", "cache_dir", "overrides_file",
    "wanted_file",
    "user_agent", "chordpro_bin", "ytdlp_bin", "demucs_bin", "ffmpeg_bin", "cjk_font", "pdf_fonts",
    "providers", "match", "rank", "ug_directory", "ntfy", "autochords",
}
_PROVIDER_KEYS = {"budget", "delay", "lookup_delay", "lookup_requests", "lookup_per_hour"}
_NTFY_KEYS = {"url"}
_DIRECTORY_KEYS = {"concurrency", "delay", "budget"}
DIRECTORY_CONCURRENCY_MAX = 32  # requests in flight at once that [ug_directory].concurrency may ask, at most
_AUTOCHORDS_KEYS = {"btc_weights", "beat_checkpoint", "device", "whisper_model", "separator_model", "transcribe_device",
                    "transcribe", "transcribe_per_run"}


def _check_keys(table: Mapping[str, Any], allowed: set[str], where: str) -> None:
    unknown = sorted(set(table) - allowed)
    if unknown:
        raise ConfigError(f"unknown key(s) in {where}: {', '.join(unknown)}")


def _table(data: Mapping[str, Any], key: str) -> Mapping[str, Any]:
    value = data.get(key, {})
    if not isinstance(value, Mapping):
        raise ConfigError(f"[{key}] must be a table")
    return value


def _shown(value: Any) -> str:
    """A value about as TOML writes it, for an error message: true, "false", 5."""
    if isinstance(value, bool):
        return "true" if value else "false"
    try:
        return json.dumps(value, ensure_ascii=False)
    except (TypeError, ValueError):  # a TOML date, say
        return str(value)


def _string(value: Any, where: str) -> str:
    if not isinstance(value, str):
        raise ConfigError(f"{where} must be a string, not {_shown(value)}")
    return value


TRANSCRIBE_DEVICES = ("auto", "cpu", "cuda")


def _transcribe_device(value: Any) -> str:
    """Where Whisper runs: "auto" (the GPU when torch can allocate on it), "cpu" or "cuda"."""
    where = "[autochords].transcribe_device"
    device = _string(value, where)
    if device not in TRANSCRIBE_DEVICES:
        raise ConfigError(f'{where} must be "auto", "cpu" or "cuda", not {_shown(device)}')
    return device


def _optional_string(table: Mapping[str, Any], key: str, where: str) -> str | None:
    """The string at ``key``, or None when it's absent or empty."""
    value = table.get(key)
    if value is None:
        return None
    return _string(value, where) or None


NAME_LIMIT = 80  # characters of caracole.toml's ``name``


def _name(data: Mapping[str, Any]) -> str | None:
    """caracole.toml's ``name``, one line of ``NAME_LIMIT`` characters at most, its ends trimmed; None when it's
    absent or blank."""
    value = _optional_string(data, "name", "name")
    if value is None or not value.strip():
        return None
    value = value.strip()
    if any(c in value for c in "\r\n\t\v\f") or not value.isprintable():
        raise ConfigError(f"name must be one line of text, not {_shown(value)}")
    if len(value) > NAME_LIMIT:
        raise ConfigError(f"name must be {NAME_LIMIT} characters at most, not {len(value)}")
    return value


def _bool(value: Any, where: str) -> bool:
    if not isinstance(value, bool):
        raise ConfigError(f"{where} must be true or false, not {_shown(value)}")
    return value


def _number(value: Any, where: str, low: float, high: float | None, whole: bool) -> float:
    """A finite number (never a boolean) from ``low`` up to ``high``; ``whole`` wants an integer."""
    kinds = int if whole else (int, float)
    if (
        isinstance(value, bool)
        or not isinstance(value, kinds)
        or not math.isfinite(value)
        or value < low
        or (high is not None and value > high)
    ):
        kind = "a whole number" if whole else "a number"
        span = f"from {low:g} to {high:g}" if high is not None else f"of {low:g} or more"
        raise ConfigError(f"{where} must be {kind} {span}, not {_shown(value)}")
    return value


def _numbers(table: Mapping[str, Any], ranges: Mapping[str, tuple], where: str) -> dict[str, Any]:
    _check_keys(table, set(ranges), where)
    return {key: _number(value, f"{where}.{key}", *ranges[key]) for key, value in table.items()}


class _Paths:
    def __init__(self, env: Mapping[str, str], base: Path | None):
        self.env = env
        self.base = base

    @property
    def home(self) -> Path:
        home = self.env.get("HOME")
        return Path(home) if home else Path.home()

    def resolve(self, value: str) -> Path:
        if value == "~" or value.startswith("~/"):
            return self.home / value[2:] if value != "~" else self.home
        p = Path(value)
        if not p.is_absolute() and self.base is not None:
            p = self.base / p
        return p

    def xdg(self, systemd_var: str, xdg_var: str, fallback: str) -> Path:
        systemd = self.env.get(systemd_var)
        if systemd:
            return Path(systemd.split(":")[0])
        xdg = self.env.get(xdg_var)
        if xdg:
            return Path(xdg) / "caracole"
        return self.home / fallback / "caracole"


def _delay(value: Any, where: str, key: str = "delay") -> tuple[float, float]:
    if (
        not isinstance(value, (list, tuple))
        or len(value) != 2
        or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value)
        or not all(math.isfinite(v) for v in value)
        or value[0] < 0
        or value[1] < value[0]
    ):
        raise ConfigError(f"{where}.{key} must be [min, max] seconds, not {_shown(value)}")
    return (float(value[0]), float(value[1]))


def _count(value: Any, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ConfigError(f"{where} must be a non-negative integer, not {_shown(value)}")
    return value


def _directory(table: Mapping[str, Any]) -> DirectoryPolicy:
    """``[ug_directory]``: its concurrency (1 to ``DIRECTORY_CONCURRENCY_MAX``), its delay and its budget."""
    where = "[ug_directory]"
    _check_keys(table, _DIRECTORY_KEYS, where)
    base = DirectoryPolicy()
    concurrency = int(_number(table.get("concurrency", base.concurrency), f"{where}.concurrency", 1,
                              DIRECTORY_CONCURRENCY_MAX, True))
    delay = _delay(table["delay"], where) if "delay" in table else base.delay
    return DirectoryPolicy(concurrency=concurrency, delay=delay,
                           budget=_count(table.get("budget", base.budget), f"{where}.budget"))


def _default_config_path(paths: _Paths) -> Path | None:
    xdg = paths.env.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else paths.home / ".config"
    candidate = base / "caracole" / "caracole.toml"
    return candidate if candidate.is_file() else None


def load_config(path: Path | None = None, env: Mapping[str, str] | None = None) -> Config:
    """Load ``caracole.toml``; with no path, use ``~/.config/caracole/caracole.toml`` if present."""
    env = dict(os.environ) if env is None else dict(env)
    probe = _Paths(env, None)
    if path is None:
        path = _default_config_path(probe)
    data: Mapping[str, Any] = {}
    if path is not None:
        if not path.is_file():
            raise ConfigError(f"config file not found: {path}")
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as e:
            raise ConfigError(f"{path}: {e}") from e
    paths = _Paths(env, path.parent if path is not None else None)
    _check_keys(data, _TOP_KEYS, "caracole.toml")

    def dir_value(key: str, default: Path) -> Path:
        value = _optional_string(data, key, key)
        return paths.resolve(value) if value else default

    data_value = _optional_string(data, "data_dir", "data_dir")
    data_dir = paths.resolve(data_value) if data_value else None

    def default_dir(name: str, fallback: Path) -> Path:
        """The folder ``name`` in data_dir when that is set, else ``fallback``."""
        return data_dir / name if data_dir is not None else fallback

    xdg_state = paths.xdg("STATE_DIRECTORY", "XDG_STATE_HOME", ".local/state")
    xdg_cache = paths.xdg("CACHE_DIRECTORY", "XDG_CACHE_HOME", ".cache")
    library_dir = dir_value("library_dir", default_dir("library", paths.home / "Tabs"))
    music_dir = dir_value("music_dir", default_dir("music", paths.home / "Music"))
    state_dir = dir_value("state_dir", default_dir("state", xdg_state))
    cache_dir = dir_value("cache_dir", default_dir("cache", xdg_cache))
    overrides_file = dir_value("overrides_file", library_dir / "overrides.toml")
    wanted_file = dir_value("wanted_file", library_dir / "wanted.txt")


    providers = dict(DEFAULT_PROVIDERS)
    for name, table in _table(data, "providers").items():
        if name not in DEFAULT_PROVIDERS:
            known = ", ".join(sorted(DEFAULT_PROVIDERS))
            raise ConfigError(
                f"unknown provider [providers.{name}]; caracole's providers are {known}"
            )
        if not isinstance(table, Mapping):
            raise ConfigError(f"[providers.{name}] must be a table")
        keys = _PROVIDER_KEYS | ({"enabled"} if name in SWITCHABLE else set())
        _check_keys(table, keys, f"[providers.{name}]")
        base, where = providers[name], f"[providers.{name}]"
        budget = _count(table.get("budget", base.budget), f"{where}.budget")
        delay = _delay(table["delay"], where) if "delay" in table else base.delay
        enabled = _bool(table.get("enabled", base.enabled), f"{where}.enabled")
        lookup_delay = (_delay(table["lookup_delay"], where, "lookup_delay") if "lookup_delay" in table
                        else base.lookup_delay)
        providers[name] = replace(  # what caracole.toml can't set (per_day) stays the default's
            base, budget=budget, delay=delay, enabled=enabled, lookup_delay=lookup_delay,
            lookup_requests=_count(table.get("lookup_requests", base.lookup_requests), f"{where}.lookup_requests"),
            lookup_per_hour=_count(table.get("lookup_per_hour", base.lookup_per_hour), f"{where}.lookup_per_hour"),
        )

    match = MatchPolicy(**_numbers(_table(data, "match"), _MATCH_RANGES, "[match]"))
    if match.review > match.accept:
        raise ConfigError(
            f"[match].review ({match.review:g}) must not be above [match].accept ({match.accept:g})"
        )
    rank = RankPolicy(**_numbers(_table(data, "rank"), _RANK_RANGES, "[rank]"))
    ug_directory = _directory(_table(data, "ug_directory"))

    ntfy_t = _table(data, "ntfy")
    _check_keys(ntfy_t, _NTFY_KEYS, "[ntfy]")
    ntfy = NtfyConfig(url=_optional_string(ntfy_t, "url", "[ntfy].url"))

    ac_t = _table(data, "autochords")
    _check_keys(ac_t, _AUTOCHORDS_KEYS, "[autochords]")

    def ac_path(key: str, env_var: str) -> Path | None:
        value = _optional_string(ac_t, key, f"[autochords].{key}") or env.get(env_var)
        return paths.resolve(value) if value else None

    autochords = AutochordsConfig(
        btc_weights=ac_path("btc_weights", "CARACOLE_BTC_WEIGHTS"),
        beat_checkpoint=ac_path("beat_checkpoint", "CARACOLE_BEAT_CHECKPOINT"),
        device=_string(ac_t.get("device", "cpu"), "[autochords].device"),
        whisper_model=ac_path("whisper_model", "CARACOLE_WHISPER_MODEL"),
        separator_model=ac_path("separator_model", "CARACOLE_DEMUCS_MODEL"),
        transcribe_device=_transcribe_device(ac_t.get("transcribe_device", "auto")),
        transcribe=_bool(ac_t.get("transcribe", True), "[autochords].transcribe"),
        transcribe_per_run=_count(ac_t.get("transcribe_per_run", 3), "[autochords].transcribe_per_run"),
    )

    cjk_font_value = _optional_string(data, "cjk_font", "cjk_font") or env.get("CARACOLE_CJK_FONT")
    pdf_fonts_value = _optional_string(data, "pdf_fonts", "pdf_fonts") or env.get("CARACOLE_PDF_FONTS")
    ytdlp_bin = _optional_string(data, "ytdlp_bin", "ytdlp_bin") or env.get("CARACOLE_YTDLP_BIN") or "yt-dlp"
    demucs_bin = _optional_string(data, "demucs_bin", "demucs_bin") or env.get("CARACOLE_DEMUCS_BIN") or "demucs"
    ffmpeg_bin = _optional_string(data, "ffmpeg_bin", "ffmpeg_bin") or env.get("CARACOLE_FFMPEG_BIN") or "ffmpeg"
    alphatab_value = env.get("CARACOLE_ALPHATAB_DIR")

    return Config(
        library_dir=library_dir,
        music_dir=music_dir,
        state_dir=state_dir,
        cache_dir=cache_dir,
        overrides_file=overrides_file,
        wanted_file=wanted_file,
        name=_name(data),
        user_agent=_string(data.get("user_agent", DEFAULT_USER_AGENT), "user_agent"),
        chordpro_bin=_string(data.get("chordpro_bin", "chordpro"), "chordpro_bin"),
        ytdlp_bin=ytdlp_bin,
        demucs_bin=demucs_bin,
        ffmpeg_bin=ffmpeg_bin,
        cjk_font=paths.resolve(cjk_font_value) if cjk_font_value else None,
        pdf_fonts=paths.resolve(pdf_fonts_value) if pdf_fonts_value else None,
        alphatab_dir=paths.resolve(alphatab_value) if alphatab_value else None,
        providers=providers,
        match=match,
        rank=rank,
        ug_directory=ug_directory,
        ntfy=ntfy,
        autochords=autochords,
    )
