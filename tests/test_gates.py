"""tests/helpers/gates.py: the merge gates a change needs, run at once."""

from __future__ import annotations

import shutil
import subprocess

import pytest

from helpers import gates
from helpers.gates import Gate


@pytest.mark.parametrize(("paths", "expected"), [
    pytest.param(["docs/usage.md", "AGENTS.md"], ["pytest"], id="docs"),
    pytest.param(["android/AGENTS.md", "src/caracole/web/AGENTS.md"], ["pytest"], id="a folder's AGENTS.md"),
    pytest.param(["src/caracole/search.py"], ["pytest", "flake"], id="python"),
    pytest.param(["tests/test_search.py"], ["pytest", "flake"], id="a test"),
    pytest.param(["android/core/src/main/kotlin/Core.kt"], ["pytest", "gradle", "e2e"], id="kotlin"),
    pytest.param(["android/app/build.gradle.kts"], ["pytest", "gradle", "e2e", "release"], id="a build script"),
    pytest.param(["android/ml/src/main/kotlin/Ml.kt"], ["pytest", "gradle-ml", "e2e"], id=":ml"),
    pytest.param(["android/flake.nix"], ["pytest", "gradle-ml", "e2e", "release"], id="android's flake"),
    pytest.param(["src/caracole/peer_sync.py"], ["pytest", "e2e", "flake"], id="sync"),
    pytest.param(["src/caracole/library_assets/sync.js"], ["pytest", "gradle", "e2e", "flake"], id="the sync sheet"),
    pytest.param(["src/caracole/viewer/viewer.js"], ["pytest", "gradle", "flake"], id="the viewer"),
    pytest.param(["tests/conformance/vectors/web/requests.jsonl"], ["pytest", "gradle", "e2e", "flake"],
                 id="the corpus"),
    pytest.param(["src/caracole/autochords/run.py"], ["pytest", "autochords", "flake"], id="auto-chords"),
    pytest.param(["nix/package.nix"], ["pytest", "flake"], id="nix"),
    pytest.param(["flake.lock"], ["pytest", "autochords", "flake"], id="the lock"),
])
def test_a_change_runs_the_gates_its_paths_need(paths, expected):
    assert [gate.name for gate in gates.needed(paths)] == expected


def quiet(_: str) -> None:
    pass


def test_the_lanes_run_at_once_and_a_lanes_gates_one_after_another(tmp_path):
    # a and c meet, each waiting for the other's mark, which they can do only at once; b, in a's lane, starts once a
    # has ended.
    def meet(mine: str, theirs: str) -> str:
        return f"touch {mine}; i=0; until [ -e {theirs} ]; do i=$((i+1)); [ $i -lt 2000 ] || exit 3; sleep 0.01; done"
    a = Gate("a", ("sh", "-c", meet("a-up", "c-up") + "; touch a-done"), None, lane="android")
    b = Gate("b", ("sh", "-c", "test -e a-done"), None, lane="android")
    c = Gate("c", ("sh", "-c", meet("c-up", "a-up")), None)
    results = gates.run([a, b, c], tmp_path, cwd=tmp_path, said=quiet)
    assert {name: result.status for name, result in results.items()} == {"a": 0, "b": 0, "c": 0}


def test_a_gate_that_fails_says_so_and_its_lane_goes_on(tmp_path):
    bad = Gate("bad", ("sh", "-c", "echo broken; exit 2"), None, lane="x", env={"MARK": "set"})
    then = Gate("then", ("sh", "-c", 'test "$MARK" = ""'), None, lane="x")
    results = gates.run([bad, then], tmp_path, cwd=tmp_path, said=quiet)
    assert (results["bad"].status, results["bad"].last, results["then"].status) == (2, "broken", 0)
    assert (tmp_path / "bad.log").read_text() == "broken\n"


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git (the package build's sandbox has none)")
def test_list_names_the_gates_of_what_changed_since_main_committed_or_not(tmp_path, monkeypatch, capsys):
    def git(*args: str) -> None:
        subprocess.run(("git", "-c", "user.name=t", "-c", "user.email=t@t", *args), cwd=tmp_path, check=True,
                       capture_output=True)
    git("init", "-q", "-b", "main")
    git("commit", "-q", "--allow-empty", "-m", "base")
    git("checkout", "-q", "-b", "work")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "usage.md").write_text("committed\n")
    git("add", "docs")
    git("commit", "-q", "-m", "docs")
    (tmp_path / "src" / "caracole").mkdir(parents=True)
    (tmp_path / "src" / "caracole" / "peer_sync.py").write_text("untracked\n")
    monkeypatch.chdir(tmp_path)
    assert gates.main(["--list"]) == 0
    assert capsys.readouterr().out == "2 paths changed since main; gates: pytest, e2e, flake\n"


def test_every_gate_is_every_one_but_those_another_supersedes():
    assert [gate.name for gate in gates.every()] == ["pytest", "gradle-ml", "e2e", "release", "autochords", "flake"]


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git (the package build's sandbox has none)")
def test_all_names_every_gate_even_with_nothing_changed(tmp_path, monkeypatch, capsys):
    subprocess.run(("git", "init", "-q", "-b", "main"), cwd=tmp_path, check=True)
    subprocess.run(("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "base"),
                   cwd=tmp_path, check=True)
    monkeypatch.chdir(tmp_path)
    assert gates.main(["--all", "--list"]) == 0
    assert capsys.readouterr().out == (
        "0 paths changed since main; gates: pytest, gradle-ml, e2e, release, autochords, flake\n")


def test_all_and_only_are_not_asked_together(capsys):
    with pytest.raises(SystemExit):
        gates.main(["--all", "--only", "pytest"])
