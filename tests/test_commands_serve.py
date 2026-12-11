"""``caracole serve``: its options, its lack of a sign-in, and what it imports on every start."""

import subprocess
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from caracole.cli import build_app
from caracole.web.app import Request

from conftest import subprocess_pythonpath


def config(tmp_path: Path) -> Path:
    path = tmp_path / "caracole.toml"
    path.write_text(f'library_dir = "{tmp_path / "lib"}"\nstate_dir = "{tmp_path / "state"}"\n'
                    f'cache_dir = "{tmp_path / "cache"}"\nmusic_dir = "{tmp_path / "music"}"\n', encoding="utf-8")
    return path


@pytest.fixture
def started(monkeypatch):
    """What `caracole serve` would serve, without listening."""
    seen = {}

    def serve(app, address, port, *, announce):
        seen.update(app=app, address=address, port=port)
        announce("listening")

    monkeypatch.setattr("caracole.web.server.serve", serve)
    return seen


def invoke(tmp_path, *args):
    return CliRunner().invoke(build_app(), ["--config", str(config(tmp_path)), "serve", *args])


def test_by_default_it_listens_on_this_machine_alone(tmp_path, started):
    result = invoke(tmp_path)
    assert result.exit_code == 0, result.output
    assert (started["address"], started["port"]) == ("127.0.0.1", 8737)
    app = started["app"]
    assert {"localhost", "127.0.0.1", "::1"} <= app.allowed
    assert "listening" in result.output


def test_the_page_it_serves_keeps_its_own_timers(tmp_path, started):
    # Only the tests that drive the page on real time shorten its timers (test_web_page.py's QUICK).
    result = invoke(tmp_path)
    assert result.exit_code == 0, result.output
    assert started["app"].timers is None


def test_options_set_the_address_port_and_names(tmp_path, started):
    result = invoke(tmp_path, "--address", "100.64.0.7", "--port", "9000", "--allow-host", "nuc.example.ts.net",
                    "--allow-host", "music.lan")
    assert result.exit_code == 0, result.output
    assert (started["address"], started["port"]) == ("100.64.0.7", 9000)
    assert {"100.64.0.7", "nuc.example.ts.net", "music.lan"} <= started["app"].allowed


def test_there_is_no_sign_in_and_no_token_to_give(tmp_path, started, monkeypatch):
    # Whoever can reach the server may use it: it is for a network you trust. A web_token credential systemd
    # would pass is read by nothing, and --token-file is no option.
    creds = tmp_path / "creds"
    creds.mkdir()
    (creds / "web_token").write_text("a-long-random-access-token", encoding="utf-8")
    monkeypatch.setenv("CREDENTIALS_DIRECTORY", str(creds))
    result = invoke(tmp_path, "--address", "0.0.0.0")
    assert result.exit_code == 0, result.output
    assert "warning" not in result.output
    asked = started["app"].handle(Request("GET", "/favicon.ico", {"host": "192.168.1.20:8737"}))
    assert asked.status == 200
    started.clear()
    result = invoke(tmp_path, "--token-file", str(creds / "web_token"))
    assert result.exit_code == 2 and "--token-file" in result.output and not started


def test_a_host_name_that_isnt_one_exits_2(tmp_path, started):
    result = invoke(tmp_path, "--allow-host", "my nuc")
    assert result.exit_code == 2 and "--allow-host: 'my nuc' isn't a host name" in result.output
    assert not started


def test_an_address_it_cant_listen_on_exits_1(tmp_path, monkeypatch):
    def serve(app, address, port, *, announce):
        raise OSError(98, "Address already in use")

    monkeypatch.setattr("caracole.web.server.serve", serve)
    result = invoke(tmp_path, "--port", "8737")
    assert result.exit_code == 1 and "can't listen on 127.0.0.1:8737: Address already in use" in result.output


@pytest.mark.slow
def test_registering_the_command_imports_no_server_code():
    code = "import sys; import caracole.cli; print(sorted(m for m in sys.modules if m.startswith('caracole.web')))"
    src = Path(__file__).resolve().parents[1] / "src"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                         env={"PYTHONPATH": subprocess_pythonpath(src)})
    assert out.stdout.strip() == "[]"


def test_its_lookups_run_in_a_lane_of_their_own(tmp_path, started):
    from caracole.web.jobs import LANE

    result = invoke(tmp_path)
    assert result.exit_code == 0, result.output
    assert started["app"].queue.lanes == LANE


def test_a_second_server_on_the_same_state_folder_refuses_to_start_while_the_first_runs(tmp_path, monkeypatch):
    # Its request history, requests.jsonl, has one writer: a second server would show the first one's running
    # request as interrupted, give its next request the same number, and lose one of the two at a restart.
    from caracole.web.history import FILE_NAME

    seen = []

    def serve(app, address, port, *, announce):
        seen.append(port)
        if port == 8737:  # the first, running: the second is started beside it
            second = invoke(tmp_path, "--port", "9000")
            seen.append(second)

    monkeypatch.setattr("caracole.web.server.serve", serve)
    first = invoke(tmp_path)
    assert first.exit_code == 0, first.output
    port, second = seen
    assert port == 8737 and second.exit_code == 1, second.output
    assert "another caracole serve" in second.output and str(tmp_path / "state") in second.output
    assert not (tmp_path / "state" / FILE_NAME).exists()  # nothing of the first's history read or written again
    # The first stopped: the next starts (a killed one's lock goes with its process).
    again = invoke(tmp_path, "--port", "9000")
    assert again.exit_code == 0, again.output
    assert seen[-1] == 9000
