"""``caracole transcribe``: a song's lyrics transcribed from its YouTube audio, then its auto sheet made again.

Every model the command would build is a fake (demucs-rs, Whisper, BTC, beat_this, librosa's loudness), chordpro a
script that writes a PDF, and every site a client the test refuses to make: nothing reaches the network, and no
model runs.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import subprocess_pythonpath
from test_transcribe_job import MIX, SAID, STEM, WORDS, offered
from test_youtube_sheet import wav
from typer.testing import CliRunner

import caracole.autochords.run as ac_run
import caracole.youtube_fetch as yf
from caracole.autochords import ChordSegment, separate
from caracole.autochords import transcribe as tx
from caracole.cli import build_app
from caracole.commands import _common
from caracole.config import load_config
from caracole.db import kv_get
from caracole.get import read_progress_line
from caracole.songs import update_song

FAKE_CHORDPRO = """\
#!{python}
import sys

out = next(a.split("=", 1)[1] for a in sys.argv if a.startswith("--output="))
with open(out, "w", encoding="utf-8") as f:
    f.write("%PDF-1.4 fake")
"""
# Settings a shell could leak in (the auto-chords shells set the model files): none may reach a test.
OUTSIDE_SETTINGS = ("CARACOLE_CONFIG", "CARACOLE_BTC_WEIGHTS", "CARACOLE_BEAT_CHECKPOINT", "CARACOLE_WHISPER_MODEL",
                    "CARACOLE_DEMUCS_MODEL", "CARACOLE_TORCH_CUDA")


@pytest.fixture
def config(tmp_path, monkeypatch) -> Path:
    """caracole.toml beside conftest's database, with a chordpro that writes a PDF and model files (unread)."""
    for name in OUTSIDE_SETTINGS:
        monkeypatch.delenv(name, raising=False)

    def transport(provider):
        pytest.fail(f"a client for {provider} was made")

    monkeypatch.setattr(_common, "transport_for", transport)
    chordpro = tmp_path / "bin" / "chordpro"
    chordpro.parent.mkdir(parents=True)
    chordpro.write_text(FAKE_CHORDPRO.format(python=sys.executable), encoding="utf-8")
    chordpro.chmod(0o755)
    models = tmp_path / "models"
    models.mkdir()
    for name in ("btc.pt", "final0.ckpt", "large-v3.pt", "htdemucs.safetensors"):
        (models / name).write_bytes(b"model")
    folders = (("library_dir", "lib"), ("music_dir", "music"), ("state_dir", "state"), ("cache_dir", "cache"))
    lines = [f'{key} = "{tmp_path / name}"' for key, name in folders]
    lines += [f'chordpro_bin = "{chordpro}"', "[autochords]", f'btc_weights = "{models / "btc.pt"}"',
              f'beat_checkpoint = "{models / "final0.ckpt"}"', f'whisper_model = "{models / "large-v3.pt"}"',
              f'separator_model = "{models / "htdemucs.safetensors"}"']
    path = tmp_path / "caracole.toml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def models(monkeypatch) -> list[str]:
    """The models the command builds, each a fake noting what it heard: demucs-rs, Whisper, BTC and beat_this."""
    heard: list[str] = []

    class Demucs:
        def __init__(self, binary, model, cache_dir, timeout=0.0):
            pass

        def vocals(self, audio, workdir, **kwargs):
            heard.append(f"demucs {Path(audio).name}")
            return wav(Path(workdir) / "stems" / "vocals.wav", 1.0)

    class Whisper:
        def __init__(self, model_path, *, device, cache_dir):
            self.device = device

        def hear(self, mix, stem, first_sung_s, **kwargs):
            heard.append(f"whisper {Path(mix).name}")
            return tx.Heard("es", list(WORDS))

    class BTC:
        def __init__(self, weights, *, device="cpu"):
            pass

        def recognize(self, path):
            heard.append(f"btc {Path(path).name}")
            return [ChordSegment(0.0, 30.0, "D"), ChordSegment(30.0, 60.0, "A")]

    monkeypatch.setattr(separate, "DemucsSeparator", Demucs)
    monkeypatch.setattr(separate, "frame_db",
                        lambda path, **kw: list(STEM if Path(path).name == "vocals.wav" else MIX))
    monkeypatch.setattr(tx, "WhisperTranscriber", Whisper)
    monkeypatch.setattr(tx, "resolve_device", lambda setting: "cpu")
    monkeypatch.setattr(ac_run, "BTCRecognizer", BTC)
    monkeypatch.setattr(ac_run, "detect_beats", lambda path, checkpoint, device="cpu": (
        [0.5 * i for i in range(121)], [2.0 * i for i in range(31)]))
    return heard


def invoke(config: Path, *args: str):
    return CliRunner().invoke(build_app(), ["--config", str(config), "transcribe", *args])


@pytest.mark.slow
def test_transcribe_says_each_stage_and_exits_0(tmp_path, config, conn, models, monkeypatch):
    monkeypatch.setattr(yf, "transcribe_problem", lambda cfg: None)  # as with Whisper, its models and demucs-rs
    song = offered(conn, load_config(config, env={}))
    result = invoke(config, "--song", "Nick Cani - Vikingos veganos", "--progress")
    assert result.exit_code == 0, result.output
    lines = result.output.splitlines()
    for said in ("Song: in the library.", "Vocals: sung from 24.8 s, 1 stretch.",
                 f"Words: {SAID}.", "Chords: chords over the transcribed lyrics.",
                 "PDF: made.", "Pages: _todo.md and index.html rewritten."):
        assert said in lines, result.output
    sheet = tmp_path / "lib" / "Nick Cani" / "Vikingos veganos" / "sheet (auto).txt"
    assert any(line.startswith(f"Sheet: {sheet}, readable after") for line in lines)
    events = [e for e in map(read_progress_line, lines) if e is not None]
    assert {"stage": "words", "state": "done", "detail": SAID} in events
    assert {"song": {"id": song.id, "display": "Nick Cani - Vikingos veganos"}} in events
    assert events[-1]["done"]["ok"] is True and events[-1]["done"]["refused"] is None
    assert any(line.startswith("Done in ") for line in lines)
    # Whisper and BTC heard a test tone before the song's audio; demucs-rs, the song alone.
    audio = Path(song.audio_path).name
    assert models == [f"demucs {audio}", "whisper test-tone.wav", f"whisper {audio}", "btc test-tone.wav",
                      f"btc {audio}"]
    assert kv_get(conn, f"transcript:{song.id}") is not None


@pytest.mark.slow
def test_by_hand_each_long_stage_says_what_it_does_on_a_live_line_cleared_for_each_stages_own(
        tmp_path, config, conn, models, monkeypatch):
    # Without --progress, what a long stage is doing goes to the ticker (progress.py): on a terminal a live line on
    # stderr, taken off before each stage's line on stdout, and none left once the job ends; stdout says what it did
    # without it.
    from helpers.screens import on_screen

    monkeypatch.setattr(yf, "transcribe_problem", lambda cfg: None)
    offered(conn, load_config(config, env={}))
    screen = on_screen(monkeypatch)
    result = invoke(config, "--song", "Nick Cani - Vikingos veganos")
    assert result.exit_code == 0, result.output
    shown = screen.shown()
    assert shown[:2] == ["Song…", "Vocals…"] and "Words · loading Whisper" in shown, shown
    assert any(line.startswith("Vocals · ~") and line.endswith(" min") for line in shown), shown
    assert any(line.startswith("Words · 0:00 of ") for line in shown), shown
    assert any(line.startswith("Chords · ") for line in shown), shown
    assert screen.getvalue().endswith("\r")  # the live line cleared at the end
    assert " · " not in result.stdout and f"Words: {SAID}." in result.stdout.splitlines()


def test_with_progress_no_live_line_is_drawn(tmp_path, config, conn, models, monkeypatch):
    from helpers.screens import on_screen

    monkeypatch.setattr(yf, "transcribe_problem", lambda cfg: None)
    offered(conn, load_config(config, env={}))
    screen = on_screen(monkeypatch)
    result = invoke(config, "--song", "Nick Cani - Vikingos veganos", "--progress")
    assert result.exit_code == 0, result.output
    assert screen.getvalue() == ""


def test_transcribe_refuses_a_song_not_offered_and_exits_1(tmp_path, config, conn, models, monkeypatch):
    monkeypatch.setattr(yf, "transcribe_problem", lambda cfg: None)
    song = offered(conn, load_config(config, env={}))
    update_song(conn, song.id, lyrics_status="found")
    result = invoke(config, "--song", "Nick Cani - Vikingos veganos")
    assert result.exit_code == 1, result.output
    assert ("No transcript made: Nick Cani - Vikingos veganos isn't offered a transcription: its lyrics are "
            "found.") in result.output
    assert models == []


@pytest.mark.parametrize("force", [[], ["--force"]], ids=["asked", "force"])
def test_transcribe_refuses_a_record_written_by_hand_on_a_song_missing_under_its_own_name(tmp_path, config, conn,
                                                                                         models, monkeypatch, force):
    # A hand edit's state: the song missing under its own name, then a record written, not read yet. Refused, --force
    # or not.
    from caracole.overrides import set_lyrics_record

    monkeypatch.setattr(yf, "transcribe_problem", lambda cfg: None)
    cfg = load_config(config, env={})
    offered(conn, cfg)
    set_lyrics_record(cfg.overrides_file, "Nick Cani - Vikingos veganos", "megalobiz:8")
    result = invoke(config, "--song", "Nick Cani - Vikingos veganos", *force)
    assert result.exit_code == 1, result.output
    assert ("No transcript made: Nick Cani - Vikingos veganos isn't offered a transcription: the record you picked "
            "(megalobiz 8) has given no lyrics: pick another, or clear the pick.") in result.output
    assert models == []


def test_a_transcription_that_fails_ends_saying_so_never_done_and_exits_1(tmp_path, config, conn, models,
                                                                           monkeypatch):
    # The separator can't run here: the last line says what stopped it, as a refusal's does, never "Done in …".
    monkeypatch.setattr(yf, "transcribe_problem", lambda cfg: None)

    class NoAdapter:
        def __init__(self, *args, **kwargs):
            pass

        def vocals(self, audio, workdir, **kwargs):
            raise separate.SeparatorFailed("No possible adapter")

    monkeypatch.setattr(separate, "DemucsSeparator", NoAdapter)
    offered(conn, load_config(config, env={}))
    result = invoke(config, "--song", "Nick Cani - Vikingos veganos")
    assert result.exit_code == 1, result.output
    lines = result.output.splitlines()
    assert "Vocals: failed: the separator can't run here (No possible adapter)." in lines
    assert lines[-1] == "No transcript made: the separator can't run here (No possible adapter)."
    assert not any(line.startswith("Done in ") for line in lines)


def test_audio_whisper_cant_load_is_noted_and_exits_1_saying_what_to_do(tmp_path, config, conn, models, monkeypatch):
    # Its words are all this job is for: audio Whisper can't load is noted as Whisper's, as the nightly pass and a
    # sheet from a video note it (never as audio auto-chords can't read, which reads it), so the song is offered no
    # transcription again until its audio changes, and the job says what to do.
    from caracole.autochords.transcript import why_not_offered
    from caracole.overrides import Overrides
    from caracole.songs import get_song

    class Undecodable:
        def __init__(self, model_path, *, device, cache_dir):
            self.device = device

        def hear(self, mix, stem, first_sung_s, **kwargs):
            if Path(mix).name == "test-tone.wav":
                return tx.Heard("en", [])
            raise RuntimeError("Failed to load audio: [mov,mp4] moov atom not found")

    monkeypatch.setattr(yf, "transcribe_problem", lambda cfg: None)
    monkeypatch.setattr(tx, "WhisperTranscriber", Undecodable)
    cfg = load_config(config, env={})
    song = offered(conn, cfg)
    result = invoke(config, "--song", "Nick Cani - Vikingos veganos")
    assert result.exit_code == 1, result.output
    lines = result.output.splitlines()
    said = ("Whisper can't read the audio: a new file, or another video under [youtube], gets its words heard; after "
            "an ffmpeg or Whisper upgrade, caracole transcribe --force tries it again")
    assert f"Words: failed: {said}." in lines
    assert lines[-1] == f"No transcript made: {said}."
    assert kv_get(conn, f"autochords:failed:{song.id}") is None
    assert kv_get(conn, f"transcribe:unreadable:{song.id}") is not None
    assert why_not_offered(conn, cfg, get_song(conn, song.id), Overrides()) == "Whisper can't read its audio"


def test_a_transcription_refused_at_its_chords_says_its_transcript_is_kept(tmp_path, config, conn, models,
                                                                            monkeypatch):
    # A lookup that went first before the chords kept UG's chords: the job ends there, a refusal, but the words were
    # heard and kept, which its last line says (never "No transcript made").
    from test_youtube_sheet import keep_human_sheet

    monkeypatch.setattr(yf, "transcribe_problem", lambda cfg: None)
    cfg = load_config(config, env={})
    song = offered(conn, cfg)
    handed: list[int] = []
    monkeypatch.setattr(_common, "_handoffs", _common.handoffs())  # put back as it was after the test

    def hand_over(cfg_, conn_=None) -> bool:
        handed.append(1)
        _common._handoffs += 1
        if len(handed) == 3:  # before vocals, words, then the chords
            keep_human_sheet(conn_, cfg_, song)
        return True

    monkeypatch.setattr(_common, "hand_over", hand_over)
    result = invoke(config, "--song", "Nick Cani - Vikingos veganos")
    assert result.exit_code == 1, result.output
    assert result.output.splitlines()[-1] == ("Transcript kept; no sheet made: Nick Cani - Vikingos veganos needs no "
                                              "sheet over its transcript now: has a human sheet.")
    assert kv_get(conn, f"transcript:{song.id}") is not None


def test_chords_that_fail_after_the_words_kept_the_transcript_say_it_is_kept(tmp_path, config, conn, models,
                                                                            monkeypatch):
    # The words keep the transcript before the chords run; auto-chords then can't keep the sheet (a full disk): the
    # last line says the transcript is kept, which Try again makes the sheet over, never "No transcript made".
    def full_disk(*args, **kwargs):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(yf, "transcribe_problem", lambda cfg: None)
    monkeypatch.setattr(ac_run, "_keep", full_disk)
    song = offered(conn, load_config(config, env={}))
    result = invoke(config, "--song", "Nick Cani - Vikingos veganos")
    assert result.exit_code == 1, result.output
    last = result.output.splitlines()[-1]
    assert last.startswith("Transcript kept; no sheet made: auto-chords can't run here ("), result.output
    assert kv_get(conn, f"transcript:{song.id}") is not None


def test_a_bug_after_the_sheet_over_the_transcript_says_both_are_kept(tmp_path, config, conn, models, monkeypatch):
    # A bug once the chords kept the sheet (here in the pages): the transcript and the sheet over it are kept, which
    # the last line says, never "no sheet made".
    from caracole import todo

    def bug(*args, **kwargs):
        raise RuntimeError("a bug")

    monkeypatch.setattr(yf, "transcribe_problem", lambda cfg: None)
    monkeypatch.setattr(todo, "write_pages", bug)
    offered(conn, load_config(config, env={}))
    result = invoke(config, "--song", "Nick Cani - Vikingos veganos")
    assert result.exit_code == 1, result.output
    assert "Chords: chords over the transcribed lyrics." in result.output.splitlines()
    assert result.output.splitlines()[-1] == ("Transcript and sheet kept: a bug in caracole (pages: RuntimeError: a "
                                              "bug)."), result.output


def test_transcribe_where_it_cant_run_says_why_and_exits_1(tmp_path, config, conn, models, monkeypatch):
    monkeypatch.setattr(yf, "autochords_missing", lambda: ["torch"])
    song = offered(conn, load_config(config, env={}))
    result = invoke(config, "--song", "Nick Cani - Vikingos veganos")
    assert result.exit_code == 1
    assert ("caracole transcribes nothing here: built without auto-chords (missing: torch): nothing to make of the "
            "audio") in result.output
    assert models == [] and kv_get(conn, f"transcript:{song.id}") is None
    assert not (tmp_path / "state" / "caracole.lock").exists()  # it asked for nothing, the lock included


@pytest.mark.parametrize("args", [("--song", "Nick Cani"), ()], ids=["no title", "no song"])
def test_a_song_that_isnt_artist_and_title_is_a_usage_error(tmp_path, config, models, args):
    result = invoke(config, *args)
    assert result.exit_code == 2, result.output
    assert models == []


@pytest.mark.slow
def test_registering_the_command_imports_no_model(tmp_path):
    # Every command module is imported on every start, and the default package has neither Whisper nor torch.
    code = (
        "import sys\n"
        "from caracole.cli import build_app\n"
        "build_app()\n"
        "print([m for m in ('whisper', 'torch', 'librosa', 'caracole.transcribe_job', 'caracole.autochords.transcribe')"
        " if m in sys.modules])\n"
    )
    src = Path(__file__).resolve().parents[1] / "src"
    env = {"HOME": str(tmp_path), "PATH": os.environ.get("PATH", ""), "PYTHONPATH": subprocess_pythonpath(src)}
    out = subprocess.run([sys.executable, "-c", code], env=env, cwd=tmp_path, capture_output=True, text=True,
                         check=False)
    assert out.returncode == 0, out.stderr[-2000:]
    assert out.stdout.strip() == "[]"


def test_force_and_none_together_are_refused_before_anything_runs(config):
    result = invoke(config, "--song", "Nick Cani - Vikingos veganos", "--force", "--none")
    assert result.exit_code == 2 and "--force and --none say opposite things" in result.output


@pytest.mark.slow
def test_none_drops_the_transcript_and_says_so_then_force_hears_it_again(tmp_path, config, conn, models, monkeypatch):
    monkeypatch.setattr(yf, "transcribe_problem", lambda cfg: None)
    song = offered(conn, load_config(config, env={}))
    assert invoke(config, "--song", "Nick Cani - Vikingos veganos").exit_code == 0
    models.clear()
    result = invoke(config, "--song", "Nick Cani - Vikingos veganos", "--none")
    assert result.exit_code == 0, result.output
    lines = result.output.splitlines()
    for said in ("Vocals: skipped: you said nothing is sung.", "Words: transcript dropped.",
                 "Chords: chords only: you said it isn't sung."):
        assert said in lines, result.output
    assert kv_get(conn, f"transcript:{song.id}") is None and not any(m.startswith(("demucs", "whisper"))
                                                                     for m in models)
    refused = invoke(config, "--song", "Nick Cani - Vikingos veganos")
    assert refused.exit_code == 1 and refused.output.splitlines()[-1] == (
        "No transcript made: Nick Cani - Vikingos veganos isn't offered a transcription: you said it isn't sung.")
    assert invoke(config, "--song", "Nick Cani - Vikingos veganos", "--force").exit_code == 0
    assert kv_get(conn, f"transcript:{song.id}") is not None
