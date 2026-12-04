"""The merge gates a change needs, run at once: ``python3 -m tests.helpers.gates`` from the repository's root (no nix
shell: each gate enters its own).

- A change is what differs from the merge base with ``--base`` (main by default), committed or not, untracked files
  included (``changed``).
- Each gate of ``GATES`` runs only when the change touches a path its pattern matches, pytest always (``needed``); a
  gate that ``supersedes`` another runs in its place (the ml shell's Gradle test is the plain one's and :ml's).
- The gates of one ``lane`` run one after another in GATES' order, the lanes at once (``run``): those that build
  android/ share one, as two Gradle builds of one project must not overlap.
- Each writes its output to OUT/<gate>.log (``--out``, a new folder by default); the summary says each one's exit
  status, seconds and last line, and the command exits 1 when any failed. ``--list`` names the gates and stops,
  ``--only NAME`` runs those named whatever the change, and ``--all`` every gate whatever the change, a superseded
  one left out (``every``): a release's checks, where nothing differs from main.

The standard library alone.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Gate:
    name: str
    command: tuple[str, ...]
    paths: str | None  # a regular expression a changed path (repository-relative, "/"-separated) must match; None: all
    lane: str = ""  # "" is a lane of its own
    supersedes: tuple[str, ...] = ()
    env: dict[str, str] = field(default_factory=dict)

    def wanted(self, changed: list[str]) -> bool:
        return self.paths is None or any(re.search(self.paths, path) for path in changed)


GRADLE_TEST = ("gradle", "-p", "android", "test", "-x", "testReleaseUnitTest")

# AGENTS.md's "Before a change is done", as data.
GATES: tuple[Gate, ...] = (
    Gate("pytest", ("nix", "develop", "-c", "pytest", "-q"), None),
    # What the Gradle build reads: android/, the corpus, the fixtures, and the assets it copies byte for byte.
    Gate("gradle", ("nix", "develop", "./android", "-c", *GRADLE_TEST),
         r"^(android/|tests/(conformance|fixtures)/|src/caracole/(library_assets|viewer|web)/)", lane="android"),
    Gate("gradle-ml", ("nix", "develop", "./android#ml", "-c", *GRADLE_TEST),
         r"^(android/(ml/|app/src/(ml|noMl|debugMl|testDebugMl|androidTestMl)/|flake\.(nix|lock)"
         r"|scripts/(build-onnxruntime|onnxruntime-ops)\.sh)|nix/onnxruntime)",
         lane="android", supersedes=("gradle",)),
    Gate("e2e", ("nix", "develop", "-c", "pytest", "-q", "-n", "0", "-p", "no:cacheprovider",
                 "tests/test_android_e2e.py"),
         r"^(android/|tests/conformance/|tests/(test_android_e2e|helpers/e2e_library)\.py"
         r"|src/caracole/(peer_\w+|index_transfer|canonical|politeness)\.py"
         r"|src/caracole/web/(peer|sync|sync_file|offline)_routes\.py|src/caracole/library_assets/sync)",
         lane="android", env={"CARACOLE_ANDROID_E2E": "1"}),
    # The release's packaging, and the release variant's unit tests the everyday Gradle gate leaves out.
    Gate("release", ("bash", "-c", "android/scripts/release-check.sh && "
                                   "nix develop ./android#ml -c gradle -p android testReleaseUnitTest"),
         r"^(android/(.*\.gradle\.kts|gradle\.properties|flake\.(nix|lock)|[\w-]+/native/"
         r"|scripts/(release|native)-check\.sh|app/src/main/AndroidManifest\.xml)|nix/onnxruntime)",
         lane="android"),
    Gate("autochords", ("nix", "develop", ".#autochords", "-c", "pytest", "-q", "-p", "no:cacheprovider",
                        "-m", "autochords"),
         r"^(src/caracole/(autochords/|transcribe_job\.py)|tests/(test_autochords|test_conformance_autochords"
         r"|test_transcribe)|tests/fixtures/autochords/|tests/helpers/(autochords_reference|synth_music)\.py"
         r"|nix/autochords|flake\.(nix|lock))"),
    # What the package is built from (nix/package.nix's fileset), and Nix itself.
    Gate("flake", ("nix", "flake", "check"), r"^(pyproject\.toml|README\.md|LICENSE|src/|tests/|nix/|flake\.(nix|lock))"),
)


def needed(changed: list[str], gates: tuple[Gate, ...] = GATES) -> list[Gate]:
    """The gates a change of these paths needs, in GATES' order. An AGENTS.md, in any folder, is notes for whoever
    changes the code beside it: no build reads one (the wheel leaves them out), so it asks for the suite alone."""
    changed = [path for path in changed if path.rsplit("/", 1)[-1] != "AGENTS.md"]
    wanted = [gate for gate in gates if gate.wanted(changed)]
    superseded = {name for gate in wanted for name in gate.supersedes}
    return [gate for gate in wanted if gate.name not in superseded]


def every(gates: tuple[Gate, ...] = GATES) -> list[Gate]:
    """Every gate, as for a change that touched everything: those another supersedes left out."""
    superseded = {name for gate in gates for name in gate.supersedes}
    return [gate for gate in gates if gate.name not in superseded]


def changed(base: str, cwd: Path | None = None) -> list[str]:
    """The paths the change touches: committed since the merge base with ``base``, uncommitted, or untracked."""
    def git(*args: str) -> list[str]:
        return subprocess.run(("git", *args), cwd=cwd, capture_output=True, text=True, check=True).stdout.split("\n")
    fork = git("merge-base", base, "HEAD")[0]
    paths = git("diff", "--name-only", fork) + git("ls-files", "--others", "--exclude-standard")
    return sorted({path for path in paths if path})


@dataclass
class Result:
    status: int | None = None  # None: not run
    seconds: float = 0.0
    last: str = ""


def run(gates: list[Gate], out: Path, *, cwd: Path | None = None, said=print) -> dict[str, Result]:
    """Each gate's command, its output to OUT/<name>.log: one thread a lane, a lane's gates in order."""
    results = {gate.name: Result() for gate in gates}
    lanes: dict[str, list[Gate]] = {}
    for gate in gates:
        lanes.setdefault(gate.lane or gate.name, []).append(gate)

    def lane(members: list[Gate]) -> None:
        for gate in members:
            log = out / f"{gate.name}.log"
            started = time.monotonic()
            said(f"{gate.name}: started ({' '.join(gate.command)})")
            with log.open("w") as sink:
                try:
                    status = subprocess.run(gate.command, cwd=cwd, stdout=sink, stderr=subprocess.STDOUT,
                                            stdin=subprocess.DEVNULL, env={**os.environ, **gate.env}).returncode
                except OSError as error:
                    sink.write(f"{error}\n")
                    status = 127
            lines = log.read_text(errors="replace").strip().splitlines()
            results[gate.name] = Result(status, time.monotonic() - started, lines[-1] if lines else "")
            said(f"{gate.name}: exit {status} after {results[gate.name].seconds:.0f} s")

    threads = [threading.Thread(target=lane, args=(members,)) for members in lanes.values()]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m tests.helpers.gates", description=__doc__.split("\n\n")[0])
    parser.add_argument("--base", default="main", help="what the change is compared with (default: main)")
    parser.add_argument("--list", action="store_true", help="name the gates the change needs, and stop")
    which = parser.add_mutually_exclusive_group()
    which.add_argument("--only", action="append", metavar="NAME", choices=[gate.name for gate in GATES],
                       help="run this gate whatever the change (repeatable)")
    which.add_argument("--all", action="store_true",
                       help="run every gate whatever the change, a superseded one left out (a release's checks)")
    parser.add_argument("--out", type=Path, help="the folder for the gates' logs (default: a new one)")
    args = parser.parse_args(argv)

    paths = changed(args.base)
    if args.all:
        gates = every()
    elif args.only:
        gates = [gate for gate in GATES if gate.name in args.only]
    else:
        gates = needed(paths)
    print(f"{len(paths)} paths changed since {args.base}; gates: {', '.join(gate.name for gate in gates)}")
    if args.list:
        return 0
    out = args.out or Path(tempfile.mkdtemp(prefix="caracole-gates-"))
    out.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    results = run(gates, out)
    print(f"\nall gates over in {time.monotonic() - started:.0f} s (logs: {out})")
    for gate in gates:
        result = results[gate.name]
        print(f"  {gate.name:<11} exit {result.status}  {result.seconds:5.0f} s  {result.last[:100]}")
    return 0 if all(result.status == 0 for result in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
