"""What the Nix checks read of caracole's source, read here from the Nix files themselves, so that an edit to src/
that would break ``nix flake check`` fails in the suite first:

- nix/package.nix's installCheck runs the default package's commands that need auto-chords and greps their
  error for words (``caracole autochords 2> autochords.err``, ``grep -qF "…" autochords.err``): here each such
  command is run with the CLI, auto-chords missing, and its error must hold those words; the auto-chords package's
  lines (``grep -qFx``) must be the source's words, each part between its numbers;
- nix/module.nix's units run ``caracole --config FILE <command> …`` (ExecStart), which nix/module-check.nix parses
  with caracole's own CLI: here each ExecStart's arguments, its Nix values stood in for, reach the command it names.

The rest of module-check.nix (the caracole.toml the module writes, loaded with config.py) needs Nix to evaluate:
the flake gate runs for an edit to cli.py, config.py or service.py (tests/helpers/gates.py).
"""

from __future__ import annotations

import importlib.util
import re
import shlex
from pathlib import Path

import pytest
import typer.main
from typer.testing import CliRunner

from caracole.cli import build_app

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / "nix").is_dir():  # the package check's tree: pyproject.toml, README.md, LICENSE, src/, tests/
    pytest.skip("nix/ is not in this tree", allow_module_level=True)
PACKAGE = (ROOT / "nix/package.nix").read_text("utf-8")
MODULE = (ROOT / "nix/module.nix").read_text("utf-8")
SRC = "\n".join(p.read_text("utf-8") for p in sorted((ROOT / "src/caracole").rglob("*.py")))

# The default package's half of installCheck: each command run, its error read.
_DEFAULT = PACKAGE[PACKAGE.index("if $out/bin/caracole autochords 2>"):]
RAN = dict((err, args) for args, err in re.findall(r"\$out/bin/caracole ([\w -]+?) 2> (\S+\.err)", _DEFAULT))
GREPPED = re.findall(r'grep -qF "([^"$]+)" (\S+\.err)', _DEFAULT)
# The auto-chords package's: a line a command prints, as it is.
LINES = re.findall(r'grep -qFx "([^"]+)" \S+', PACKAGE)

# What module.nix's ExecStart lines give their Nix values here.
STOOD_IN = {"${configFile}": "/etc/caracole.toml", "${cfg.publish.folder}": "/var/lib/caracole/publish"}
# An example value for each option of `webArgs`.
WEB_VALUES = {"--address": "100.64.0.7", "--port": "8740", "--allow-host": "lenovo"}


def test_the_nix_files_say_what_this_reads():
    assert RAN and GREPPED and LINES, (RAN, GREPPED, LINES)
    assert {err for _, err in GREPPED} <= set(RAN), (GREPPED, RAN)


def test_each_line_the_autochords_package_greps_is_one_the_source_says():
    """Each part of the line between its numbers (a count the source formats) is in the source as it is."""
    assert [line for line in LINES if any(part not in SRC for part in re.split(r"\d+", line) if part.strip())] == []


@pytest.mark.skipif(all(importlib.util.find_spec(name) for name in ("torch", "librosa", "beat_this")),
                    reason="auto-chords is here: the default package's errors need it missing")
@pytest.mark.parametrize(("words", "err"), GREPPED, ids=[f"{RAN.get(err)}: {words}" for words, err in GREPPED])
def test_the_default_packages_commands_that_need_auto_chords_say_what_installcheck_greps(tmp_path, monkeypatch,
                                                                                          words, err):
    config = tmp_path / "caracole.toml"
    config.write_text(f'library_dir = "{tmp_path / "library"}"\nstate_dir = "{tmp_path / "state"}"\n'
                      f'cache_dir = "{tmp_path / "cache"}"\n', encoding="utf-8")
    for name in ("CARACOLE_BTC_WEIGHTS", "CARACOLE_BEAT_CHECKPOINT", "CARACOLE_CONFIG"):
        monkeypatch.delenv(name, raising=False)
    result = CliRunner().invoke(build_app(), ["--config", str(config), *RAN[err].split()])
    assert result.exit_code != 0, result.output
    assert words in result.output, result.output


def _exec_starts() -> dict[str, list[str]]:
    """Each ExecStart of module.nix that runs caracole with a config: its arguments after the program, its Nix values
    stood in for."""
    flags = re.findall(r'"(--[\w-]+)"', MODULE[MODULE.index("webArgs = "):MODULE.index("ntfyUrl = ")])
    web = " ".join(f"{flag} {WEB_VALUES[flag]}" for flag in flags)
    found = {}
    for line in re.findall(r'ExecStart = "\$\{lib\.getExe [\w.]+\} (--config [^"]+)";', MODULE):
        line = line.replace("${webArgs}", web)
        for nix, value in STOOD_IN.items():
            line = line.replace(nix, value)
        assert "${" not in line, f"stand in for its Nix value: {line}"
        found[line] = shlex.split(line)
    return found


def test_module_nix_has_the_units_this_parses():
    assert {argv[2] for argv in _exec_starts().values()} == {"run", "index", "autochords", "serve"}


@pytest.mark.parametrize("argv", list(_exec_starts().values()), ids=list(_exec_starts()))
def test_each_units_command_line_parses_with_caracoles_own_cli_and_reaches_its_command(argv):
    root = typer.main.get_command(build_app())
    ran = []
    for name in ("run", "autochords", "serve"):
        root.commands[name].callback = lambda name=name, **params: ran.append(name)
    root.commands["index"].commands["publish"].callback = lambda **params: ran.append("index")
    root.main(argv, prog_name="caracole", standalone_mode=False)
    assert ran == [argv[2]], (argv, ran)
