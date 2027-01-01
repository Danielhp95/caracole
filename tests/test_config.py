import re
from pathlib import Path

import pytest

from caracole.config import ConfigError, MatchPolicy, NtfyConfig, ProviderPolicy, RankPolicy, load_config


def write(tmp_path: Path, text: str) -> Path:
    p = tmp_path / "caracole.toml"
    p.write_text(text, encoding="utf-8")
    return p


def test_defaults(tmp_path):
    cfg = load_config(None, env={"HOME": str(tmp_path)})
    assert cfg.library_dir == tmp_path / "Tabs"
    assert cfg.music_dir == tmp_path / "Music"
    assert cfg.state_dir == tmp_path / ".local/state/caracole"
    assert cfg.cache_dir == tmp_path / ".cache/caracole"
    assert cfg.overrides_file == tmp_path / "Tabs/overrides.toml"
    assert cfg.wanted_file == tmp_path / "Tabs/wanted.txt"
    assert cfg.db_path == tmp_path / ".local/state/caracole/caracole.sqlite"
    assert cfg.user_agent == "caracole/0.1 (personal tab library)"
    assert cfg.chordpro_bin == "chordpro"
    assert cfg.providers["ug"] == ProviderPolicy(budget=100, delay=(2.5, 5.0), lookup_requests=10)
    assert cfg.providers["lrclib"] == ProviderPolicy(budget=200, delay=(0.25, 0.5))
    assert cfg.providers["lacuerda"] == ProviderPolicy(budget=30, delay=(2.5, 5.0))
    assert cfg.providers["gametabs"] == ProviderPolicy(budget=20, delay=(0.25, 0.25))
    assert cfg.providers["ireal"] == ProviderPolicy(budget=20, delay=(2.5, 5.0))
    assert cfg.match == MatchPolicy(accept=90, margin=8, review=75, artist_gate=90)
    assert cfg.rank == RankPolicy(
        coverage_threshold=0.8, line_match=85, prior_votes=10, scored_sheets=3,
        label_penalty=0.5, variant_bonus=0.25,
    )
    assert cfg.ntfy == NtfyConfig(url=None)


def test_xdg_directories(tmp_path):
    env = {"HOME": str(tmp_path), "XDG_STATE_HOME": "/x/state", "XDG_CACHE_HOME": "/x/cache"}
    cfg = load_config(None, env=env)
    assert cfg.state_dir == Path("/x/state/caracole")
    assert cfg.cache_dir == Path("/x/cache/caracole")


def test_systemd_directories_win_over_xdg(tmp_path):
    env = {
        "HOME": str(tmp_path), "XDG_STATE_HOME": "/x/state",
        "STATE_DIRECTORY": "/var/lib/caracole", "CACHE_DIRECTORY": "/var/cache/caracole:/other",
    }
    cfg = load_config(None, env=env)
    assert cfg.state_dir == Path("/var/lib/caracole")
    assert cfg.cache_dir == Path("/var/cache/caracole")


def test_toml_values_tilde_and_relative_paths(tmp_path):
    p = write(tmp_path, """
library_dir = "~/Lib"
music_dir = "music"
state_dir = "/srv/state"

[providers.ug]
budget = 20
delay = [12, 18]

[match]
accept = 92

[ntfy]
url = "https://ntfy.sh/caracole-test"
""")
    cfg = load_config(p, env={"HOME": "/home/u", "STATE_DIRECTORY": "/var/lib/caracole"})
    assert cfg.library_dir == Path("/home/u/Lib")
    assert cfg.music_dir == tmp_path / "music"
    assert cfg.state_dir == Path("/srv/state")
    assert cfg.overrides_file == Path("/home/u/Lib/overrides.toml")
    assert cfg.providers["ug"] == ProviderPolicy(budget=20, delay=(12.0, 18.0), lookup_requests=10)
    assert cfg.providers["lrclib"].budget == 200
    assert cfg.match.accept == 92 and cfg.match.margin == 8
    assert cfg.ntfy.url == "https://ntfy.sh/caracole-test"


def test_data_dir_holds_the_library_music_state_and_cache(tmp_path):
    p = write(tmp_path, 'data_dir = "/data/caracole"\n')
    cfg = load_config(p, env={"HOME": str(tmp_path / "home")})
    assert cfg.library_dir == Path("/data/caracole/library")
    assert cfg.music_dir == Path("/data/caracole/music")
    assert cfg.state_dir == Path("/data/caracole/state")
    assert cfg.cache_dir == Path("/data/caracole/cache")
    assert cfg.overrides_file == Path("/data/caracole/library/overrides.toml")
    assert cfg.wanted_file == Path("/data/caracole/library/wanted.txt")
    assert cfg.db_path == Path("/data/caracole/state/caracole.sqlite")


def test_explicit_folders_win_over_data_dir(tmp_path):
    p = write(tmp_path, """
data_dir = "/data/caracole"
library_dir = "/srv/tabs"
cache_dir = "/var/cache/caracole"
""")
    cfg = load_config(p, env={"HOME": str(tmp_path / "home")})
    assert cfg.library_dir == Path("/srv/tabs")
    assert cfg.wanted_file == Path("/srv/tabs/wanted.txt")
    assert cfg.cache_dir == Path("/var/cache/caracole")
    assert cfg.music_dir == Path("/data/caracole/music")
    assert cfg.state_dir == Path("/data/caracole/state")


def test_data_dir_wins_over_the_systemd_and_xdg_directories(tmp_path):
    env = {
        "HOME": str(tmp_path / "home"), "XDG_STATE_HOME": "/x/state", "XDG_CACHE_HOME": "/x/cache",
        "STATE_DIRECTORY": "/var/lib/caracole", "CACHE_DIRECTORY": "/var/cache/caracole",
    }
    cfg = load_config(write(tmp_path, 'data_dir = "/data/caracole"\n'), env=env)
    assert cfg.state_dir == Path("/data/caracole/state")
    assert cfg.cache_dir == Path("/data/caracole/cache")


def test_data_dir_tilde_and_relative_paths(tmp_path):
    home = tmp_path / "home"
    cfg = load_config(write(tmp_path, 'data_dir = "~/caracole"\n'), env={"HOME": str(home)})
    assert cfg.library_dir == home / "caracole/library"
    assert cfg.state_dir == home / "caracole/state"
    cfg = load_config(write(tmp_path, 'data_dir = "data"\n'), env={"HOME": str(home)})
    assert cfg.music_dir == tmp_path / "data/music"
    assert cfg.cache_dir == tmp_path / "data/cache"


def test_an_empty_data_dir_leaves_the_defaults(tmp_path):
    home = tmp_path / "home"
    cfg = load_config(write(tmp_path, 'data_dir = ""\n'), env={"HOME": str(home)})
    assert cfg.library_dir == home / "Tabs"
    assert cfg.music_dir == home / "Music"
    assert cfg.state_dir == home / ".local/state/caracole"
    assert cfg.cache_dir == home / ".cache/caracole"


def test_ntfy_is_its_topic_url_alone_and_caracole_reads_no_secret(tmp_path):
    # No token: an alert goes to the topic's URL as it is. Nothing is read from systemd's credentials, a file
    # or the environment.
    creds = tmp_path / "creds"
    creds.mkdir()
    (creds / "ntfy_token").write_text("tk_123\n")
    p = write(tmp_path, '[ntfy]\nurl = "https://ntfy.sh/my-caracole-topic"\n')
    cfg = load_config(p, env={"HOME": str(tmp_path), "CREDENTIALS_DIRECTORY": str(creds),
                              "CARACOLE_NTFY_TOKEN": "from-env"})
    assert cfg.ntfy == NtfyConfig(url="https://ntfy.sh/my-caracole-topic")


def test_a_token_file_for_ntfy_is_an_unknown_key(tmp_path):
    p = write(tmp_path, '[ntfy]\nurl = "https://ntfy.sh/t"\ntoken_file = "/run/agenix/ntfy"\n')
    with pytest.raises(ConfigError, match=r"unknown key\(s\) in \[ntfy\]: token_file"):
        load_config(p, env={"HOME": str(tmp_path)})


def test_unknown_key_is_config_error(tmp_path):
    p = write(tmp_path, "[providers.ug]\nbudgte = 5\n")
    with pytest.raises(ConfigError, match="budgte"):
        load_config(p, env={"HOME": str(tmp_path)})


def test_unknown_top_level_key_is_config_error(tmp_path):
    p = write(tmp_path, 'libary_dir = "/x"\n')
    with pytest.raises(ConfigError, match="libary_dir"):
        load_config(p, env={"HOME": str(tmp_path)})


@pytest.mark.parametrize("toml,named", [
    ('[spotify]\nclient_id = "abc"\n', r"unknown key\(s\) in caracole\.toml: spotify"),
    ('guitar_pro_mode = "assisted"\n', r"unknown key\(s\) in caracole\.toml: guitar_pro_mode"),
    ("[rank]\nkeep_guitar_pro = 2\n", r"unknown key\(s\) in \[rank\]: keep_guitar_pro"),
], ids=["spotify", "guitar_pro_mode", "keep_guitar_pro"])
def test_settings_caracole_has_none_of_are_unknown_keys(tmp_path, toml, named):
    # caracole reads no Spotify and picks no Guitar Pro file on Ultimate Guitar: these are typos like any other.
    with pytest.raises(ConfigError, match=named):
        load_config(write(tmp_path, toml), env={"HOME": str(tmp_path)})


def test_gtptabs_downloads_are_on_by_default_with_a_small_budget(tmp_path):
    cfg = load_config(None, env={"HOME": str(tmp_path)})
    assert cfg.provider("gtptabs") == ProviderPolicy(budget=20, delay=(2.5, 5.0), enabled=True)


def test_gtptabs_can_be_turned_off_and_keeps_its_other_settings(tmp_path):
    p = write(tmp_path, "[providers.gtptabs]\nenabled = false\ndelay = [12, 18]\n")
    policy = load_config(p, env={"HOME": str(tmp_path)}).provider("gtptabs")
    assert policy == ProviderPolicy(budget=20, delay=(12.0, 18.0), enabled=False)


def test_ug_lrclib_and_lacuerda_cannot_be_turned_off(tmp_path):
    # UG, LRCLIB and LaCuerda are what caracole is built on: no switch, so a typo can't pass for one.
    for name in ("ug", "lrclib", "lacuerda"):
        p = write(tmp_path, f"[providers.{name}]\nenabled = false\n")
        with pytest.raises(ConfigError, match=rf"unknown key\(s\) in \[providers\.{name}\]: enabled"):
            load_config(p, env={"HOME": str(tmp_path)})


def test_musescore_is_no_provider_any_more(tmp_path):
    # The owner dropped MuseScore on 2026-12-10: a table for it is a typo's, refused as any unknown provider.
    from caracole.config import DEFAULT_PROVIDERS, SWITCHABLE

    assert "musescore" not in DEFAULT_PROVIDERS and "musescore" not in SWITCHABLE
    p = write(tmp_path, "[providers.musescore]\nenabled = false\n")
    with pytest.raises(ConfigError, match=r"unknown provider \[providers\.musescore\]"):
        load_config(p, env={"HOME": str(tmp_path)})


def test_azlyrics_is_a_switchable_provider_with_no_pause_and_no_budget(tmp_path):
    from caracole.config import NO_BUDGET

    cfg = load_config(None, env={"HOME": str(tmp_path)})
    assert cfg.provider("azlyrics") == ProviderPolicy(budget=NO_BUDGET, delay=(0.0, 0.0), lookup_delay=(0.0, 0.0))
    p = write(tmp_path, "[providers.azlyrics]\nenabled = false\n")
    assert load_config(p, env={"HOME": str(tmp_path)}).provider("azlyrics").enabled is False


def test_megalobiz_is_a_switchable_provider_under_its_apis_rate_limits(tmp_path):
    # 1,000 a day from one address: 900 a UTC day at most, and 60 a run. Its API asks 30 requests a minute at most,
    # which 0.5-1 s apart (a lookup's 0.5-0.75 s) can pass: the owner's choice of 2026-11-03, wait times divided by 4.
    cfg = load_config(None, env={"HOME": str(tmp_path)})
    assert cfg.provider("megalobiz") == ProviderPolicy(budget=60, delay=(0.5, 1.0), lookup_delay=(0.5, 0.75),
                                                       per_day=900)
    p = write(tmp_path, "[providers.megalobiz]\nenabled = false\nbudget = 30\n")
    assert load_config(p, env={"HOME": str(tmp_path)}).provider("megalobiz") == ProviderPolicy(
        budget=30, delay=(0.5, 1.0), enabled=False, lookup_delay=(0.5, 0.75), per_day=900)


def test_gtptabs_enabled_must_be_true_or_false(tmp_path):
    p = write(tmp_path, '[providers.gtptabs]\nenabled = "no"\n')
    with pytest.raises(ConfigError, match=r'\[providers\.gtptabs\]\.enabled must be true or false, not "no"'):
        load_config(p, env={"HOME": str(tmp_path)})


def test_default_config_file_location(tmp_path):
    cfgdir = tmp_path / ".config/caracole"
    cfgdir.mkdir(parents=True)
    (cfgdir / "caracole.toml").write_text('library_dir = "/srv/tabs"\n')
    cfg = load_config(None, env={"HOME": str(tmp_path)})
    assert cfg.library_dir == Path("/srv/tabs")


def test_missing_explicit_config_file_is_error(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "nope.toml", env={"HOME": str(tmp_path)})


def test_autochords_settings(tmp_path):
    p = write(tmp_path, '[autochords]\nbtc_weights = "/w/btc.pt"\ndevice = "cpu"\n')
    cfg = load_config(p, env={"HOME": str(tmp_path), "CARACOLE_BEAT_CHECKPOINT": "/w/beat.ckpt"})
    assert cfg.autochords.btc_weights == Path("/w/btc.pt")
    assert cfg.autochords.beat_checkpoint == Path("/w/beat.ckpt")
    assert cfg.autochords.device == "cpu"


def test_transcription_settings(tmp_path):
    p = write(tmp_path, '[autochords]\nwhisper_model = "w.pt"\nseparator_model = "h.safetensors"\n'
                        'transcribe_device = "cpu"\n')
    cfg = load_config(p, env={"HOME": str(tmp_path)})
    assert cfg.autochords.whisper_model == tmp_path / "w.pt"
    assert cfg.autochords.separator_model == tmp_path / "h.safetensors"
    assert cfg.autochords.transcribe_device == "cpu"
    env = {"HOME": str(tmp_path), "CARACOLE_WHISPER_MODEL": "/m/w.pt", "CARACOLE_DEMUCS_MODEL": "/m/h.st"}
    cfg = load_config(None, env=env)
    assert cfg.autochords.whisper_model == Path("/m/w.pt")
    assert cfg.autochords.separator_model == Path("/m/h.st")
    cfg = load_config(None, env={"HOME": str(tmp_path)})
    assert (cfg.autochords.whisper_model, cfg.autochords.separator_model) == (None, None)
    assert cfg.autochords.transcribe_device == "auto"


def test_the_words_are_heard_wherever_a_sheet_is_made_unless_transcribe_is_off(tmp_path):
    # On by default: a sheet from a video hears its words where no lyrics site has them. Off, the song is offered
    # Transcribe the lyrics on its card alone, as before.
    assert load_config(None, env={"HOME": str(tmp_path)}).autochords.transcribe is True
    p = write(tmp_path, "[autochords]\ntranscribe = false\n")
    assert load_config(p, env={"HOME": str(tmp_path)}).autochords.transcribe is False
    p = write(tmp_path, '[autochords]\ntranscribe = "no"\n')
    with pytest.raises(ConfigError, match=r'^\[autochords\]\.transcribe must be true or false, not "no"$'):
        load_config(p, env={"HOME": str(tmp_path)})


@pytest.mark.parametrize("device", ["auto", "cpu", "cuda"])
def test_transcribe_device_is_auto_cpu_or_cuda(tmp_path, device):
    p = write(tmp_path, f'[autochords]\ntranscribe_device = "{device}"\n')
    assert load_config(p, env={"HOME": str(tmp_path)}).autochords.transcribe_device == device


@pytest.mark.parametrize("device", ["gpu", "cuda:0", "CPU", ""])
def test_any_other_transcribe_device_is_a_config_error(tmp_path, device):
    p = write(tmp_path, f'[autochords]\ntranscribe_device = "{device}"\n')
    with pytest.raises(ConfigError, match=r'^\[autochords\]\.transcribe_device must be "auto", "cpu" or "cuda", '
                                          rf'not "{re.escape(device)}"$'):
        load_config(p, env={"HOME": str(tmp_path)})


def test_demucs_bin_from_the_file_then_the_environment(tmp_path):
    assert load_config(None, env={"HOME": str(tmp_path)}).demucs_bin == "demucs"
    env = {"HOME": str(tmp_path), "CARACOLE_DEMUCS_BIN": "/env/demucs"}
    assert load_config(None, env=env).demucs_bin == "/env/demucs"
    p = write(tmp_path, 'demucs_bin = "/opt/demucs"\n')
    assert load_config(p, env=env).demucs_bin == "/opt/demucs"


def test_cjk_font_setting_and_env(tmp_path):
    p = write(tmp_path, 'cjk_font = "/fonts/NotoSansCJK.ttc"\n')
    assert load_config(p, env={"HOME": str(tmp_path)}).cjk_font == Path("/fonts/NotoSansCJK.ttc")
    cfg = load_config(None, env={"HOME": str(tmp_path), "CARACOLE_CJK_FONT": "/env/font.otf"})
    assert cfg.cjk_font == Path("/env/font.otf")
    assert load_config(None, env={"HOME": str(tmp_path)}).cjk_font is None


def test_pdf_fonts_setting_and_env(tmp_path):
    p = write(tmp_path, 'pdf_fonts = "~/fonts/pdf"\n')
    env = {"HOME": str(tmp_path), "CARACOLE_PDF_FONTS": "/env/fonts"}
    assert load_config(p, env=env).pdf_fonts == tmp_path / "fonts/pdf"  # the file's wins
    assert load_config(None, env=env).pdf_fonts == Path("/env/fonts")
    assert load_config(None, env={"HOME": str(tmp_path)}).pdf_fonts is None
    with pytest.raises(ConfigError, match="pdf_fonts"):
        load_config(write(tmp_path, "pdf_fonts = 3\n"), env={"HOME": str(tmp_path)})


def test_youtube_is_a_switchable_provider_of_a_few_yt_dlp_runs_a_night(tmp_path):
    # A run is a search or a download: six are three songs. Its pauses are longer than a site's,
    # since each run sends several requests of its own (which yt-dlp's own pauses space out).
    cfg = load_config(None, env={"HOME": str(tmp_path)})
    assert cfg.provider("youtube") == ProviderPolicy(budget=100, delay=(3.75, 7.5), enabled=True)
    p = write(tmp_path, "[providers.youtube]\nenabled = false\nbudget = 2\n")
    assert load_config(p, env={"HOME": str(tmp_path)}).provider("youtube") == ProviderPolicy(
        budget=2, delay=(3.75, 7.5), enabled=False)


def test_ytdlp_bin_setting_and_env(tmp_path):
    # As chordpro_bin, a program found on PATH by default; CARACOLE_YTDLP_BIN points elsewhere, and
    # the file's own key wins over both.
    assert load_config(None, env={"HOME": str(tmp_path)}).ytdlp_bin == "yt-dlp"
    env = {"HOME": str(tmp_path), "CARACOLE_YTDLP_BIN": "/opt/yt-dlp/bin/yt-dlp"}
    assert load_config(None, env=env).ytdlp_bin == "/opt/yt-dlp/bin/yt-dlp"
    p = write(tmp_path, 'ytdlp_bin = "/srv/yt-dlp"\n')
    assert load_config(p, env=env).ytdlp_bin == "/srv/yt-dlp"


# --- values of the wrong type or out of range -----------------------------------------------
#
# Unknown keys are errors so that a typo never falls back to a default unnoticed (usage.md);
# a value of the wrong type must not either, nor end in a traceback.


def load(tmp_path, text):
    return load_config(write(tmp_path, text), env={"HOME": str(tmp_path)})


@pytest.mark.parametrize(
    "toml,named",
    [
        ('data_dir = ["/data/caracole"]\n', "data_dir"),
        ("library_dir = 5\n", "library_dir"),
        ("music_dir = true\n", "music_dir"),
        ('state_dir = ["/srv/state"]\n', "state_dir"),
        ("cache_dir = 1.5\n", "cache_dir"),
        ("overrides_file = 5\n", "overrides_file"),
        ("wanted_file = 5\n", "wanted_file"),
        ("cjk_font = 5\n", "cjk_font"),
        ("[autochords]\nbtc_weights = 5\n", "btc_weights"),
        ("[autochords]\nbeat_checkpoint = 5\n", "beat_checkpoint"),
        ("[autochords]\nwhisper_model = 5\n", "whisper_model"),
        ("[autochords]\nseparator_model = 5\n", "separator_model"),
    ],
)
def test_a_path_that_is_not_a_string_is_a_config_error(tmp_path, toml, named):
    with pytest.raises(ConfigError, match=f"{named} must be a string, not "):
        load(tmp_path, toml)


@pytest.mark.parametrize(
    "toml,named",
    [
        ("user_agent = 5\n", "user_agent"),
        ("chordpro_bin = 5\n", "chordpro_bin"),
        ("ytdlp_bin = 5\n", "ytdlp_bin"),
        ("[ntfy]\nurl = 5\n", "url"),
        ("[autochords]\ndevice = 0\n", "device"),
        ("[autochords]\ntranscribe_device = 0\n", "transcribe_device"),
        ("demucs_bin = 5\n", "demucs_bin"),
    ],
)
def test_a_setting_that_is_not_a_string_is_a_config_error(tmp_path, toml, named):
    with pytest.raises(ConfigError, match=f"{named} must be a string, not "):
        load(tmp_path, toml)


@pytest.mark.parametrize(
    "toml",
    [
        "[providers.ug]\nbudget = true\n",
        "[providers.ug]\nbudget = 2.5\n",
        '[providers.ug]\nbudget = "60"\n',
        "[providers.ug]\nbudget = -1\n",
        "[providers.ug]\ndelay = [true, 20]\n",
        "[providers.ug]\ndelay = [10, nan]\n",
    ],
)
def test_a_provider_budget_or_delay_of_the_wrong_kind_is_a_config_error(tmp_path, toml):
    with pytest.raises(ConfigError, match=r"\[providers\.ug\]\.(budget|delay) must be"):
        load(tmp_path, toml)


def test_an_unknown_provider_is_a_config_error(tmp_path):
    with pytest.raises(ConfigError, match="lrclb"):
        load(tmp_path, "[providers.lrclb]\nbudget = 5\n")


@pytest.mark.parametrize(
    "toml,named",
    [
        ('[match]\naccept = "90"\n', "accept"),
        ("[match]\naccept = true\n", "accept"),
        ("[match]\naccept = 120\n", "accept"),
        ("[match]\nmargin = -1\n", "margin"),
        ("[match]\nartist_gate = 101\n", "artist_gate"),
        ("[match]\nreview = nan\n", "review"),
        ("[rank]\ncoverage_threshold = 80\n", "coverage_threshold"),  # a fraction, not a percentage
        ('[rank]\nline_match = "85"\n', "line_match"),
        ("[rank]\nprior_votes = -1\n", "prior_votes"),
        ("[rank]\nprior_votes = inf\n", "prior_votes"),
        ("[rank]\nscored_sheets = 0\n", "scored_sheets"),
        ("[rank]\nscored_sheets = 2.5\n", "scored_sheets"),
        ("[rank]\nlabel_penalty = -0.5\n", "label_penalty"),
        ("[rank]\nvariant_bonus = false\n", "variant_bonus"),
    ],
)
def test_match_and_rank_values_of_the_wrong_kind_are_config_errors(tmp_path, toml, named):
    table = toml.split("]")[0].lstrip("[")
    with pytest.raises(ConfigError, match=rf"\[{table}\]\.{named} must be a (whole )?number"):
        load(tmp_path, toml)


def test_review_above_accept_is_a_config_error(tmp_path):
    with pytest.raises(ConfigError, match=r"\[match\]\.review .* above \[match\]\.accept"):
        load(tmp_path, "[match]\naccept = 85\nreview = 88\n")


def test_match_and_rank_numbers_in_range_load(tmp_path):
    cfg = load(tmp_path, (
        "[match]\naccept = 92.5\nreview = 70\nmargin = 0\n"
        "[rank]\ncoverage_threshold = 0.75\nline_match = 80.5\n"
        "scored_sheets = 2\n"
    ))
    assert (cfg.match.accept, cfg.match.review, cfg.match.margin) == (92.5, 70, 0)
    assert (cfg.rank.coverage_threshold, cfg.rank.line_match) == (0.75, 80.5)
    assert cfg.rank.scored_sheets == 2


@pytest.mark.parametrize(
    "toml,named",
    [
        ("[rank]\nkeep_sheet = 1\n", "keep_sheet"),
        ("[rank]\nkeep_tab = 1\n", "keep_tab"),
        ('[autochords]\nbtc_config = "/models/btc.yaml"\n', "btc_config"),
    ],
)
def test_settings_caracole_never_reads_are_unknown_keys(tmp_path, toml, named):
    with pytest.raises(ConfigError, match=f"unknown key.*{named}"):
        load(tmp_path, toml)


# --- the interactive pace: one song you asked for just now -----------------------------------------


def test_every_provider_has_an_interactive_pace_by_default(tmp_path):
    # Bulk work keeps 2.5-5 s between requests; a lookup sends its few requests a quarter of a second apart.
    cfg = load_config(None, env={"HOME": str(tmp_path)})
    # A song gets 10 requests of a site: Ultimate Guitar's since the owner's choice of 2026-12-05 ("Increase the
    # limit for lookup to 10, and the nightly to 100"), every site's since 2026-12-06 ("10 for all sites"); 6 before.
    for name in ("ug", "lrclib", "lacuerda", "gtptabs"):
        policy = cfg.provider(name)
        assert policy.lookup_delay == (0.125, 0.375), name
        assert policy.lookup_requests == 10, name
        assert policy.lookup_per_hour == 60, name


def test_the_interactive_pace_is_set_per_provider(tmp_path):
    cfg = load(tmp_path, "[providers.ug]\nlookup_delay = [0, 0]\nlookup_requests = 4\nlookup_per_hour = 100\n")
    ug = cfg.provider("ug")
    assert (ug.budget, ug.delay) == (100, (2.5, 5.0))  # the bulk pace is untouched
    assert (ug.lookup_delay, ug.lookup_requests, ug.lookup_per_hour) == ((0.0, 0.0), 4, 100)
    assert cfg.provider("lacuerda").lookup_requests == 10


def test_every_wait_between_two_requests_is_a_quarter_of_what_it_was_and_nothing_else_changed(tmp_path):
    # The owner's choice of 2026-11-03, "reduce by a factor of 4 the wait times": each pause between two requests
    # (bulk work's delay, a lookup's lookup_delay, the icons') is a quarter of what it was; the budgets, the hour's
    # and the day's caps are as they were (but Ultimate Guitar's budget, 100 since the owner's choice of 2026-12-05,
    # and a lookup's requests of a site, 10 at every site since their choice of 2026-12-06: "10 for all sites").
    from caracole.commands.icons import ICON_POLICY
    from caracole.config import NO_BUDGET, SHARE_PROVIDERS

    cfg = load_config(None, env={"HOME": str(tmp_path)})
    lookup, none = (0.125, 0.375), (0.0, 0.0)
    assert {name: (p.delay, p.lookup_delay) for name, p in cfg.providers.items()} == {
        "ug": ((2.5, 5.0), lookup), "lrclib": ((0.25, 0.5), lookup), "megalobiz": ((0.5, 1.0), (0.5, 0.75)),
        "azlyrics": (none, none), "lacuerda": ((2.5, 5.0), lookup), "gtptabs": ((2.5, 5.0), lookup),
        "harptabs": ((2.5, 5.0), lookup), "gametabs": ((0.25, 0.25), lookup),
        "ireal": ((2.5, 5.0), lookup), "youtube": ((3.75, 7.5), lookup), "ytimg": (none, none),
        "itunes": (none, lookup), "spotify": (none, lookup), "tidal": (none, lookup), "youtube-oembed": (none, lookup),
        "covers": (none, none),
    }
    assert {name: p.budget for name, p in cfg.providers.items()} == {
        "ug": 100, "lrclib": 200, "megalobiz": 60, "azlyrics": NO_BUDGET, "lacuerda": 30, "gtptabs": 20,
        "harptabs": 20, "gametabs": 20, "ireal": 20, "youtube": 100, "ytimg": 20,
        "itunes": 0, "spotify": 0, "tidal": 0, "youtube-oembed": 0, "covers": 0,
    }
    assert {(p.lookup_requests, p.lookup_per_hour) for name, p in cfg.providers.items()
            if name not in SHARE_PROVIDERS} == {(10, 60)}
    # A shared link's services keep what a share needs: one request, or two for a short link's hop; its picture one.
    assert {name: cfg.provider(name).lookup_requests for name in sorted(SHARE_PROVIDERS)} == {
        "covers": 1, "itunes": 1, "spotify": 2, "tidal": 2, "youtube-oembed": 1}
    assert {name: p.per_day for name, p in cfg.providers.items() if p.per_day is not None} == {"megalobiz": 900}
    assert (ICON_POLICY.budget, ICON_POLICY.delay) == (4, (2.5, 5.0))


@pytest.mark.parametrize(
    "toml,where",
    [
        ("lookup_delay = [2, 1]", "lookup_delay"),
        ("lookup_delay = 1", "lookup_delay"),
        ("lookup_requests = -1", "lookup_requests"),
        ("lookup_requests = 2.5", "lookup_requests"),
        ("lookup_per_hour = true", "lookup_per_hour"),
        ('lookup_per_hour = "60"', "lookup_per_hour"),
    ],
)
def test_an_interactive_pace_of_the_wrong_kind_is_a_config_error(tmp_path, toml, where):
    with pytest.raises(ConfigError, match=rf"\[providers\.ug\]\.{where} must be"):
        load(tmp_path, f"[providers.ug]\n{toml}\n")


def test_irealpros_forum_is_a_switchable_provider_at_the_bulk_pace(tmp_path):
    from caracole.config import SWITCHABLE

    assert "ireal" in SWITCHABLE
    p = write(tmp_path, "[providers.ireal]\nenabled = false\n")
    assert load_config(p, env={"HOME": str(tmp_path)}).provider("ireal").enabled is False


def test_youtubes_image_host_is_a_switchable_provider_with_no_pause(tmp_path):
    # The thumbnail of a video suggested for a search, one image a video, with no wait: the owner's choice.
    cfg = load_config(None, env={"HOME": str(tmp_path)})
    assert cfg.provider("ytimg") == ProviderPolicy(budget=20, delay=(0.0, 0.0), lookup_delay=(0.0, 0.0))
    p = write(tmp_path, "[providers.ytimg]\nenabled = false\n")
    assert load_config(p, env={"HOME": str(tmp_path)}).provider("ytimg").enabled is False


def test_a_shared_links_services_are_switchable_on_and_asked_one_share_at_a_time(tmp_path):
    # The owner's choice of 2026-11-10: a link shared to the phone that names no song is read by asking its service
    # once. The phone alone asks them, at the lookup pace (no budget: no bulk work), a share's requests at most: one
    # lookup of Apple's catalogue, one oEmbed of YouTube's, Spotify's and TIDAL's page and a short link's one hop; and
    # since 2026-12-28 the picture that answer names, the song's cover or the artist's photo, right after it with no
    # pause ("covers"), a provider of its own, so that a block of an image host closes no service's links.
    from caracole.config import SHARE_PROVIDERS, SWITCHABLE

    cfg = load_config(None, env={"HOME": str(tmp_path)})
    assert SHARE_PROVIDERS == ("itunes", "spotify", "tidal", "youtube-oembed", "covers")
    assert {name: (p.enabled, p.budget, p.lookup_requests, p.lookup_per_hour, p.lookup_delay)
            for name, p in cfg.providers.items() if name in SHARE_PROVIDERS} == {
        "itunes": (True, 0, 1, 60, (0.125, 0.375)), "spotify": (True, 0, 2, 60, (0.125, 0.375)),
        "tidal": (True, 0, 2, 60, (0.125, 0.375)), "youtube-oembed": (True, 0, 1, 60, (0.125, 0.375)),
        "covers": (True, 0, 1, 60, (0.0, 0.0)),
    }
    assert set(SHARE_PROVIDERS) <= SWITCHABLE
    p = write(tmp_path, "[providers.spotify]\nenabled = false\n[providers.youtube-oembed]\nenabled = false\n")
    off = load_config(p, env={"HOME": str(tmp_path)})
    assert [name for name in SHARE_PROVIDERS if not off.provider(name).enabled] == ["spotify", "youtube-oembed"]
    assert off.provider("youtube").enabled  # yt-dlp's switch is its own


def test_the_nightly_pass_hears_up_to_transcribe_per_run_songs(tmp_path):
    assert load_config(None, env={"HOME": str(tmp_path)}).autochords.transcribe_per_run == 3
    p = write(tmp_path, "[autochords]\ntranscribe_per_run = 0\n")
    assert load_config(p, env={"HOME": str(tmp_path)}).autochords.transcribe_per_run == 0
    p = write(tmp_path, "[autochords]\ntranscribe_per_run = -1\n")
    with pytest.raises(ConfigError, match=r"^\[autochords\]\.transcribe_per_run must be a non-negative integer, "
                                          r"not -1$"):
        load_config(p, env={"HOME": str(tmp_path)})
