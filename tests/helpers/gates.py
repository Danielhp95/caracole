"""The merge gates a change needs, run at once: ``python3 -m tests.helpers.gates`` from the repository's root (no nix
shell: each gate enters its own).

- A change is what differs from the merge base with ``--base`` (main by default), committed or not, and the untracked
  files a gate could want (``statuses``: each path's git status, an untracked one ``A``; ``counted_untracked``: under
  src/, tests/, android/ or nix/, or matching a gate's pattern or PRESENTATION; any other decides nothing).
- A presentation-only change (``presentation_only``: the stylesheets, scripts and templates of viewer/,
  library_assets/ and web/, their page tests, docs, notes; nothing added or removed under src/) runs the ``ui`` gate
  alone: the smoke set (``SMOKE``), the tests of what the diff touched (``related_tests``, at most ``RELATED``) and
  the docs' readers, on four workers; and ``shots``, the pages before and after (tests/helpers/shots.py).
- Any other change runs each gate of ``GATES`` whose pattern a changed path matches (``needed``), the whole suite
  always; ``--targeted`` runs instead what it touched (``targeted``): the tests named after its modules and those
  related to its assets, the corpus areas they write (in check mode), the Gradle modules that read them, and the
  e2e, release, auto-chords and flake gates where their paths say; the whole suite where it selects no test for a change
  to src/ or tests/. The whole suite and every gate run at a release (``--all``).
- The gates of one ``lane`` run one after another in GATES' order, the lanes at once (``run``): those that build
  android/ share one, as two Gradle builds of one project must not overlap.
- Each writes its output to OUT/<gate>.log (``--out``, a new folder by default); the summary says each one's exit
  status, seconds and last line, and the command exits 1 when any failed. ``--list`` names the gates and their commands and stops,
  ``--ui-tests`` prints the ui gate's test files, ``--only NAME`` runs those named whatever the change, and ``--all``
  every gate whatever the change, a superseded one left out (``every``): a release's checks, where nothing differs
  from main.

The standard library alone.
"""

from __future__ import annotations

import argparse
import dataclasses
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
    added_or_removed: str | None = None  # and a path added or removed that this matches asks for it too

    def wanted(self, changed: list[str], status: dict[str, str] | None = None) -> bool:
        if self.paths is None or any(re.search(self.paths, path) for path in changed):
            return True
        return self.added_or_removed is not None and any(
            (status or {}).get(path) in ("A", "D") and re.search(self.added_or_removed, path) for path in changed)


GRADLE_TEST = ("gradle", "-p", "android", "test", "-x", "testReleaseUnitTest")

# A viewer's or the library page's stylesheet, script or template: inlined into the pages as it is, on both sides (the
# phone copies them byte for byte), so the corpus holds none of their bytes (lane C's masking). Some Kotlin tests read
# them (:server's and :viewer's: their bytes copied, their hashes, no swap's words in them), which their test tasks
# declare as inputs: the gradle gate runs for one where the change is more than presentation.
PAGE_ASSET = r"src/caracole/(viewer|library_assets)/[^/]+\.(css|js|html)"

# AGENTS.md's "Before a change is done", as data.
GATES: tuple[Gate, ...] = (
    Gate("pytest", ("nix", "develop", "-c", "pytest", "-q"), None),
    # What the Gradle build reads: android/, the corpus, the fixtures, and what it copies of src/.
    Gate("gradle", ("nix", "develop", "./android", "-c", *GRADLE_TEST),
         r"^(android/|tests/(conformance|fixtures)/|src/caracole/(web|library_assets|viewer)/)", lane="android"),
    Gate("gradle-ml", ("nix", "develop", "./android#ml", "-c", *GRADLE_TEST),
         r"^(android/(ml/|app/src/(ml|noMl|debugMl|testDebugMl|androidTestMl)/|flake\.(nix|lock)"
         r"|scripts/(build-onnxruntime|onnxruntime-ops)\.sh)|nix/onnxruntime"
         r"|tests/conformance/vectors/autochords/models\.jsonl)",  # :ml's EndToEndTest reads it
         lane="android", supersedes=("gradle",)),
    Gate("e2e", ("nix", "develop", "-c", "pytest", "-q", "-n", "0", "-p", "no:cacheprovider",
                 "tests/test_android_e2e.py"),
         r"^(android/|tests/conformance/|tests/(test_android_e2e|helpers/e2e_library)\.py"
         r"|src/caracole/(peer_\w+|index_transfer|canonical|politeness)\.py"
         r"|src/caracole/web/(peer|sync|sync_file|offline)_routes\.py)",
         lane="android", env={"CARACOLE_ANDROID_E2E": "1"}),
    # The release's packaging, and the release variant's unit tests the everyday Gradle gate leaves out.
    Gate("release", ("bash", "-c", "android/scripts/release-check.sh && "
                                   "nix develop ./android#ml -c gradle -p android testReleaseUnitTest"),
         r"^(android/(.*\.gradle\.kts|gradle\.properties|flake\.(nix|lock)|[\w-]+/native/"
         r"|scripts/(release|native)-check\.sh|app/src/main/AndroidManifest\.xml|[\w-]+/(proguard|consumer)-rules\.pro)"
         r"|nix/onnxruntime)",
         lane="android"),
    Gate("autochords", ("nix", "develop", ".#autochords", "-c", "pytest", "-q", "-p", "no:cacheprovider",
                        "-m", "autochords"),
         r"^(src/caracole/(autochords/|transcribe_job\.py)|tests/(test_autochords|test_conformance_autochords"
         r"|test_transcribe)|tests/fixtures/autochords/|tests/helpers/(autochords_reference|synth_music)\.py"
         r"|nix/autochords|flake\.(nix|lock))"),
    # How the package is built (nix/package.nix), and Nix itself; the CLI, the config and the service's marker, with
    # which nix/module-check.nix parses the units' command lines and loads the module's caracole.toml; and a file
    # added to or removed from src/, which the wheel must hold file for file. Another edit to src/ or tests/ is the
    # pytest gate's: the package's check is that suite once more, and tests/test_nix_words.py holds the words its
    # installCheck greps and the units' command lines (``NIX_WORDS``).
    Gate("flake", ("nix", "flake", "check"),
         r"^(pyproject\.toml|LICENSE|nix/|flake\.(nix|lock)|src/caracole/(cli|config|service)\.py$)",
         added_or_removed=r"^src/"),
)

# A change whose every path is one of these is presentation: the ui gate alone. A .py file of src/ never is.
PRESENTATION = re.compile(
    rf"^({PAGE_ASSET}"
    r"|src/caracole/web/[^/]+\.(css|js|html)"
    r"|tests/test_(viewer|library|web_page|ui_smoke)\w*\.py|tests/helpers/shots\.py"
    r"|docs/.*|(.*/)?AGENTS\.md|README\.md)$")

# The ui gate's smoke set: what holds every page whatever its looks (its policy, its icon, its design's version, its
# assets, the corpus's pages) and opens each kind in Chromium (test_ui_smoke.py). Never a test of how a page looks:
# that is the screenshots', for the owner to see.
SMOKE = (
    "tests/test_inline.py", "tests/test_page_icon.py", "tests/test_pages_design.py",
    "tests/test_web_pages_design.py", "tests/test_library_assets.py", "tests/test_library_safety.py",
    "tests/test_page.py", "tests/test_conformance_viewer_pages.py", "tests/test_conformance_library_page.py",
    "tests/test_conformance_web.py", "tests/test_ui_smoke.py",
    # every script read as text (no markup from a text, nothing asked of the network), the words a person reads, and
    # no swap's words in a script or stylesheet the phone inlines (PhoneWords.SWAPS, test_phone_swaps.py)
    "tests/test_page_scripts.py", "tests/test_vocabulary.py", "tests/test_phone_swaps.py",
)
# Where a change's paths say the words nix/package.nix's installCheck greps or the units' command lines
# nix/module-check.nix parses could move: test_nix_words.py, which reads both, in the flake check's place.
NIX_WORDS = (r"^src/caracole/(commands/[^/]+|cli|config|service)\.py$|^nix/(package|module)\.nix$",
             "tests/test_nix_words.py")
# The pages the README's screenshots take are the demo library's, which test_ui_smoke.py builds too.
SCREENSHOTS = (r"^docs/screenshots/[^/]+\.py$", "tests/test_ui_smoke.py")
RELATED = 12  # test files the ui gate runs for what a diff touched, the likeliest first; a release runs the rest
COMMON = 30  # an identifier more test files than this name says nothing of which ones a change concerns
UI = Gate("ui", (), None)  # its command made by ``ui_gate`` for the change
SHOTS = Gate("shots", (), None)


def presentation_only(changed: list[str], status: dict[str, str] | None = None) -> bool:
    """Every path is presentation (``PRESENTATION``), and none was added or removed under src/: a new asset is a new
    name in page.py's lists and a file the wheel must hold, the full gates' to check."""
    status = status or {}
    return bool(changed) and all(PRESENTATION.match(path) for path in changed) and not any(
        status.get(path) in ("A", "D") for path in changed if path.startswith("src/"))


def not_presentation(changed: list[str], status: dict[str, str] | None = None) -> str | None:
    """The first path that makes the change more than presentation, said as --list says it; None when none does."""
    status = status or {}
    for path in changed:
        if not PRESENTATION.match(path):
            return path
        if path.startswith("src/") and status.get(path) in ("A", "D"):
            return f"{path} ({'added' if status[path] == 'A' else 'removed'})"
    return None


def needed(changed: list[str], status: dict[str, str] | None = None,
           gates: tuple[Gate, ...] = GATES) -> list[Gate]:
    """The gates a change of these paths needs, in GATES' order: the ui gate alone for a presentation-only change (and
    the screenshots where src/ changed), else every gate a path asks for. An AGENTS.md, in any folder, is notes for
    whoever changes the code beside it: no build reads one (the wheel leaves them out)."""
    if presentation_only(changed, status):
        return [UI, *([SHOTS] if any(_looked_at(path) and path.startswith("src/") for path in changed) else [])]
    changed = [path for path in changed if path.rsplit("/", 1)[-1] != "AGENTS.md"]
    wanted = [gate for gate in gates if gate.wanted(changed, status)]
    superseded = {name for gate in wanted for name in gate.supersedes}
    return [gate for gate in wanted if gate.name not in superseded]


def _looked_at(path: str) -> bool:
    """Whether a path is what the pages are made of or tested by (src/ or tests/), not a note beside it."""
    return path.startswith(("src/", "tests/")) and not path.endswith("AGENTS.md")


def every(gates: tuple[Gate, ...] = GATES) -> list[Gate]:
    """Every gate, as for a change that touched everything: those another supersedes left out."""
    superseded = {name for gate in gates for name in gate.supersedes}
    return [gate for gate in gates if gate.name not in superseded]


def _git(*args: str, cwd: Path | None = None) -> str:
    return subprocess.run(("git", *args), cwd=cwd, capture_output=True, text=True, check=True).stdout


def fork_point(base: str, cwd: Path | None = None) -> str:
    return _git("merge-base", base, "HEAD", cwd=cwd).strip()


# An untracked file counts only where a gate could want it: under these folders, or matching a gate's pattern or
# PRESENTATION. Any other (the owner's notes and scripts at the root) decides nothing.
UNTRACKED_COUNTED = re.compile(r"^(src|tests|android|nix)/")


def counted_untracked(path: str) -> bool:
    """Whether an untracked file is part of the change: under src/, tests/, android/ or nix/, or a path some gate's
    pattern or PRESENTATION matches."""
    return bool(UNTRACKED_COUNTED.match(path) or PRESENTATION.match(path) or any(
        gate.paths is not None and re.search(gate.paths, path) for gate in GATES))


def statuses(base: str, cwd: Path | None = None) -> dict[str, str]:
    """Each path the change touches, committed since the merge base with ``base``, uncommitted, or untracked where it
    counts (``counted_untracked``), and its status: A added (or untracked), D deleted, M modified (a rename is a path
    deleted and one added). Paths are read NUL-separated, never quoted, whatever their characters."""
    found: dict[str, str] = {}
    fields = _git("diff", "--name-status", "--no-renames", "-z", fork_point(base, cwd), cwd=cwd).split("\0")
    for letter, path in zip(fields[0::2], fields[1::2]):
        if path:
            found[path] = letter[:1]
    for path in _git("ls-files", "-z", "--others", "--exclude-standard", cwd=cwd).split("\0"):
        if path and counted_untracked(path):
            found[path] = "A"
    return dict(sorted(found.items()))


def changed(base: str, cwd: Path | None = None) -> list[str]:
    """The paths the change touches: committed since the merge base with ``base``, uncommitted, or untracked."""
    return list(statuses(base, cwd))


# --- what a change's tests are ------------------------------------------------------------------------------------

# The names a page asset's changed line holds that a test would say too: a stylesheet's classes and ids, a template's
# class, id and data- attributes, a script's functions and variables and the selectors and data- names it writes.
_CSS_NAMES = re.compile(r"[.#](-?[A-Za-z_][\w-]{3,})")
_MARKUP_NAMES = re.compile(r"""(?:class|id)\s*=\s*["']([^"']+)["']|data-([\w-]{4,})""")
_SCRIPT_NAMES = re.compile(
    r"(?:function\s*\*?\s*|(?:const|let|var)\s+|class\s+)([A-Za-z_$][\w$]{3,})"
    r"|data-([\w-]{4,})|dataset\.([A-Za-z]\w{3,})")
_STRINGS = re.compile(r"""(["'`])(.*?)\1""")


def identifiers(path: str, lines: list[str]) -> set[str]:
    """The names changed lines of a page asset hold, four characters or more."""
    text = "\n".join(lines)
    found: set[str] = set()
    if path.endswith(".css"):
        found |= {m for m in _CSS_NAMES.findall(re.sub(r"/\*.*?\*/|url\([^)]*\)", "", text, flags=re.S))}
    elif path.endswith(".html"):
        for classes, data in _MARKUP_NAMES.findall(text):
            found |= set(classes.split()) | ({data} if data else set())
    else:
        for groups in _SCRIPT_NAMES.findall(text):
            found |= {name for name in groups if name}
        for _, string in _STRINGS.findall(text):  # a selector the script asks for: '#credit .mark'
            found |= set(_CSS_NAMES.findall(string))
    return {name for name in found if len(name) >= 4 and not re.fullmatch(r"[\d-]+", name)}


def changed_lines(base: str, paths: list[str], status: dict[str, str], cwd: Path | None = None) -> dict[str, list[str]]:
    """Each path's lines the change added or removed (an untracked file's every line)."""
    root = cwd or Path.cwd()
    lines: dict[str, list[str]] = {path: [] for path in paths}
    if paths:
        current = None
        # The user's diff settings left out: an external diff tool, colour, mnemonic prefixes.
        diff = _git("-c", "core.quotepath=false", "diff", "--no-ext-diff", "--no-color", "--no-prefix", "-U0", fork_point(base, cwd), "--", *paths,
                    cwd=cwd)
        for line in diff.splitlines():
            if line.startswith("+++ ") or line.startswith("--- "):
                if line.startswith("+++ "):
                    current = line[4:]
                continue
            if current in lines and line[:1] in "+-" and line:
                lines[current].append(line[1:])
    for path in paths:
        if not lines[path] and (root / path).is_file() and status.get(path) == "A":
            lines[path] = (root / path).read_text(errors="replace").splitlines()
    return lines


def _test_files(root: Path) -> dict[str, str]:
    return {f"tests/{p.name}": p.read_text(errors="replace") for p in sorted((root / "tests").glob("test_*.py"))}


def related_tests(names: set[str], root: Path, *, cap: int = RELATED, leave: tuple[str, ...] = ()) -> list[str]:
    """The test files that say any of ``names`` as a word, the likeliest first (each name a file says weighs the less
    the more files say it; one more than ``COMMON`` say weighs nothing), at most ``cap``; ``leave`` left out."""
    tests = {path: text for path, text in _test_files(root).items() if path not in leave}
    saying = {name: [path for path, text in tests.items()
                     if re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", text)] for name in sorted(names)}
    score: dict[str, float] = {}
    for name, paths in saying.items():
        if 0 < len(paths) <= COMMON:
            for path in paths:
                score[path] = score.get(path, 0.0) + 1 / len(paths)
    return sorted(score, key=lambda path: (-score[path], path))[:cap]


def doc_readers(paths: list[str], root: Path) -> list[str]:
    """The test files that name a changed document (docs/, a README) by its file's name. An AGENTS.md is notes, which
    no test reads."""
    names = {path.rsplit("/", 1)[-1] for path in paths
             if (path.startswith("docs/") or path.endswith("README.md")) and not path.endswith("AGENTS.md")}
    return sorted(path for path, text in _test_files(root).items() if any(name in text for name in names))


def ui_tests(paths: list[str], status: dict[str, str], base: str, root: Path) -> list[str]:
    """The ui gate's test files for a change: the smoke set where src/ or tests/ changed, the test files it changed
    (those still there), those related to its page assets' changed lines (``related_tests``), the docs' readers, the
    corpus generators that import a test it changed, and the demo library's smoke test for the screenshots' maker."""
    src = any(_looked_at(path) for path in paths)
    files = [path for path in SMOKE if (root / path).is_file()] if src else []
    files += [path for path in paths if re.fullmatch(r"tests/test_\w+\.py", path) and (root / path).is_file()]
    assets = [path for path in paths if path.startswith("src/") and re.search(r"\.(css|js|html)$", path)
              and status.get(path) != "D"]
    names: set[str] = set()
    for path, lines in changed_lines(base, assets, status, root).items():
        names |= identifiers(path, lines)
    files += related_tests(names, root, leave=tuple(files))
    files += doc_readers(paths, root)
    files += [test for test in importers(paths, root) if _generator(test)]
    files += [test for pattern, test in (SCREENSHOTS,)
              if any(re.search(pattern, path) for path in paths) and (root / test).is_file()]
    return list(dict.fromkeys(files))


def module_tests(path: str, root: Path) -> list[str]:
    """The test files named after a module of src/caracole: test_<name>.py and test_<name>_*.py, its package's name
    before it or not (ug/fetch.py: test_fetch.py, test_ug_fetch*.py; commands/get.py: test_commands_get*.py)."""
    parts = Path(path).with_suffix("").parts[2:]  # src/caracole/...
    if not parts:
        return []
    stems = ["_".join(parts[:-1])] if parts[-1] == "__init__" else ["_".join(parts), parts[-1]]
    found = []
    for stem in dict.fromkeys(stem for stem in stems if stem):
        found += [f"tests/{p.name}" for p in sorted((root / "tests").glob(f"test_{stem}.py"))]
        found += [f"tests/{p.name}" for p in sorted((root / "tests").glob(f"test_{stem}_*.py"))]
    return list(dict.fromkeys(found))


def _imports(text: str, dotted: str) -> bool:
    """Whether a file's text imports the module ``dotted`` (caracole.viewer.page), by its name or from its package."""
    package, _, name = dotted.rpartition(".")
    if re.search(rf"\b{re.escape(dotted)}\b", text):
        return True
    return any(re.search(rf"\b{re.escape(name)}\b", block)
               for block in re.findall(rf"from {re.escape(package)} import (\([^)]*\)|[^\n]*)", text))


def _generator(test: str) -> bool:
    return bool(re.fullmatch(r"tests/(test_conformance_\w+|test_corpus_helpers|test_scenario_helper)\.py", test))


def _test_module(path: str) -> str | None:
    """The name a test file or a helper is imported by (test_search, helpers.corpus); None for any other path."""
    if match := re.fullmatch(r"tests/(test_\w+)\.py", path):
        return match[1]
    if match := re.fullmatch(r"tests/helpers/(\w+)\.py", path):
        return f"helpers.{match[1]}"
    return None


def _says_import(text: str, module: str) -> bool:
    if module.startswith("helpers."):
        return _imports(text, module)
    return bool(re.search(rf"^\s*(from {re.escape(module)} import|import {re.escape(module)}\b)", text, re.M))


def importers(paths: list[str], root: Path) -> list[str]:
    """The test files (tests/test_*.py) that import a changed test file or helper of tests/helpers/, by way of other
    test files and helpers too; those changed left out."""
    files = {f"tests/{p.name}": p.read_text(errors="replace") for p in sorted((root / "tests").glob("test_*.py"))}
    files |= {f"tests/helpers/{p.name}": p.read_text(errors="replace")
              for p in sorted((root / "tests/helpers").glob("*.py"))}
    reached = {path for path in paths if _test_module(path)}
    frontier = set(reached)
    while frontier:
        names = [_test_module(path) for path in frontier]
        frontier = {path for path, text in files.items()
                    if path not in reached and any(_says_import(text, name) for name in names if name)}
        reached |= frontier
    return sorted(path for path in reached - set(paths) if re.fullmatch(r"tests/test_\w+\.py", path))


def corpus_tests(paths: list[str], root: Path) -> list[str]:
    """The corpus's generators (tests/test_conformance_*.py and the helpers' two) a change concerns: those that import
    a module it touched (or a helper of tests/helpers/ that does), those that write an area it touched, those whose
    frozen inputs it touched (tests/conformance/inputs/<generator>.json), and those that import a test file or a
    helper it touched (``importers``)."""
    generators = sorted([*(root / "tests").glob("test_conformance_*.py"), root / "tests/test_corpus_helpers.py",
                         root / "tests/test_scenario_helper.py"])
    texts = {f"tests/{p.name}": p.read_text(errors="replace") for p in generators if p.is_file()}
    helpers = {p.stem: p.read_text(errors="replace") for p in sorted((root / "tests/helpers").glob("*.py"))}
    found: set[str] = set()
    for path in paths:
        if path.startswith("src/caracole/") and path.endswith(".py"):
            dotted = ".".join(Path(path).with_suffix("").parts[1:]).removesuffix(".__init__")
            via = [name for name, text in helpers.items() if _imports(text, dotted)]
            for test, text in texts.items():
                if _imports(text, dotted) or any(_imports(text, f"helpers.{name}") for name in via):
                    found.add(test)
        elif area := re.match(r"tests/conformance/(?:vectors|data/caracole)/([\w-]+)/", path):
            found |= {test for test, text in texts.items() if re.search(rf"""["'/]{re.escape(area[1])}["'/]""", text)}
        elif re.fullmatch(PAGE_ASSET, path):
            found.add("tests/test_conformance_viewer_pages.py" if "/viewer/" in path
                      else "tests/test_conformance_library_page.py")
        elif re.fullmatch(r"src/caracole/web/[^/]+\.(css|js|html)", path):
            found.add("tests/test_conformance_web.py")
        elif _generator(path):
            found.add(path)
        elif inputs := re.fullmatch(r"tests/conformance/inputs/(test_\w+)\.json", path):
            found.add(f"tests/{inputs[1]}.py")
    found |= {test for test in importers(paths, root) if _generator(test)}
    return sorted(test for test in found if (root / test).is_file())


def _kotlin_readers(name: str, root: Path) -> set[str]:
    """The android/ modules whose JVM tests name ``name`` as a corpus area or a fixtures' folder ("viewer/…")."""
    said = re.compile(rf""""{re.escape(name)}(/|")""")
    modules = set()
    for test_dir in (root / "android").glob("*/src/test*"):
        if any(said.search(p.read_text(errors="replace")) for p in test_dir.rglob("*.kt")):
            modules.add(test_dir.parts[-3])
    return modules


def gradle_modules(paths: list[str], root: Path) -> list[str] | None:
    """The Gradle modules whose tests a change concerns: an android/ module it changed, those that read a corpus area
    or a fixtures' folder it changed, and those that copy what it changed of src/ (viewer/ is :viewer's, library_assets/
    and web/ :server's); None for the whole test (the build itself changed). :e2e is the e2e gate's, :ml the ml
    shell's (gradle-ml)."""
    modules: set[str] = set()
    for path in paths:
        if module := re.match(r"android/([\w-]+)/", path):
            if (root / "android" / module[1] / "build.gradle.kts").is_file():
                modules.add(module[1])
        elif re.fullmatch(r"android/([^/]+\.gradle\.kts|gradle\.properties|flake\.(nix|lock))", path):
            return None
        elif area := re.match(r"tests/conformance/(vectors|data/caracole)/([\w-]+)/", path):
            modules |= _kotlin_readers(area[2], root) | ({"core"} if area[1] != "vectors" else set())
        elif folder := re.match(r"tests/fixtures/([\w-]+)/", path):
            modules |= _kotlin_readers(folder[1], root)
        elif path.endswith(".py"):
            continue
        elif re.fullmatch(PAGE_ASSET, path):
            # :server's tests read viewer/'s scripts and stylesheets too (PhoneWordsTest), and library_assets/'s
            modules |= {"server", "viewer"} if "/viewer/" in path else {"server"}
        elif path.startswith("src/caracole/viewer/"):
            modules.add("viewer")
        elif path.startswith(("src/caracole/library_assets/", "src/caracole/web/")):
            modules.add("server")
    return sorted(modules - {"e2e", "ml"})


def _pytest(name: str, files: list[str], *, workers: str, extra: tuple[str, ...] = ()) -> Gate:
    return Gate(name, ("nix", "develop", "-c", "pytest", "-q", "-n", workers, "-p", "no:cacheprovider", *extra,
                       *files), None)


def ui_gate(files: list[str]) -> Gate:
    """The ui gate for these test files, on four workers."""
    return dataclasses.replace(_pytest("ui", files, workers="4"), lane="ui")


def shots_gate(base: str, out: Path) -> Gate:
    return Gate("shots", ("nix", "develop", "-c", "python", "-m", "tests.helpers.shots", "--base", base,
                          "--out", str(out)), None)


def shots_dir(root: Path) -> Path:
    branch = _git("rev-parse", "--abbrev-ref", "HEAD", cwd=root).strip().replace("/", "-") or "HEAD"
    return root / ".superpowers" / "shots" / branch


def concrete(gates: list[Gate], paths: list[str], status: dict[str, str], base: str, root: Path) -> list[Gate]:
    """``needed``'s gates with the ui gate's and the screenshots' commands made for the change; a ui gate with no test
    to run left out."""
    made = []
    for gate in gates:
        if gate.name == "ui":
            files = ui_tests(paths, status, base, root)
            if files:
                made.append(ui_gate(files))
        elif gate.name == "shots":
            made.append(shots_gate(base, shots_dir(root)))
        else:
            made.append(gate)
    return made


def targeted(paths: list[str], status: dict[str, str], base: str, root: Path) -> list[Gate]:
    """What a change touched, in the full gates' place (``--targeted``): a presentation-only change's ui gate; else
    the test files of its modules (``module_tests``), the tests it changed and those that import a test or helper it
    changed (``importers``), ``NIX_WORDS``' and ``SCREENSHOTS``' where their paths say, the ui set where it changed a
    page asset, on -n auto (the whole suite where none of these is and src/ or tests/ changed); the corpus areas it concerns in check mode (``corpus_tests``); the Gradle modules that read them
    (``gradle_modules``; gradle-ml whole where its paths say); and the e2e, release, auto-chords and flake gates where
    theirs do."""
    if presentation_only(paths, status):
        return concrete(needed(paths, status), paths, status, base, root)
    corpus = corpus_tests(paths, root)
    files: list[str] = []
    for path in paths:
        if path.startswith("src/caracole/") and path.endswith(".py"):
            files += module_tests(path, root)
        elif re.fullmatch(r"tests/test_\w+\.py", path) and (root / path).is_file():
            files.append(path)
    files += importers(paths, root)
    files += [test for pattern, test in (NIX_WORDS, SCREENSHOTS)
              if any(re.search(pattern, path) for path in paths) and (root / test).is_file()]
    if any(PRESENTATION.match(path) and path.startswith("src/") for path in paths):
        files += ui_tests([path for path in paths if PRESENTATION.match(path)], status, base, root)
    files = [path for path in dict.fromkeys(files) if path not in corpus and path != "tests/test_android_e2e.py"]
    gates: list[Gate] = []
    if files:
        gates.append(_pytest("pytest", files, workers="auto"))
    elif not corpus and any(path.startswith(("src/", "tests/")) for path in paths):
        # nothing named after what changed (conftest.py, a data file of src/): the whole suite
        gates.append(next(gate for gate in GATES if gate.name == "pytest"))
    if corpus:
        gates.append(_pytest("corpus", corpus, workers="4"))
    wanted = {gate.name for gate in needed(paths, status)}
    if "gradle-ml" in wanted:
        gates.append(next(gate for gate in GATES if gate.name == "gradle-ml"))
    elif "gradle" in wanted:
        modules = gradle_modules(paths, root)
        tasks = ("test",) if modules is None else tuple(f":{module}:test" for module in modules)
        if tasks:
            gates.append(Gate("gradle", ("nix", "develop", "./android", "-c", "gradle", "-p", "android", *tasks,
                                         "-x", "testReleaseUnitTest"), None, lane="android"))
    gates += [gate for gate in GATES if gate.name in ("e2e", "release", "autochords", "flake") and gate.name in wanted]
    if any(path.startswith("src/") and PRESENTATION.match(path) for path in paths):
        gates.append(shots_gate(base, shots_dir(root)))
    return gates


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
    parser.add_argument("--ui-tests", action="store_true", help="print the ui gate's test files, and stop")
    which = parser.add_mutually_exclusive_group()
    which.add_argument("--only", action="append", metavar="NAME", choices=[gate.name for gate in GATES],
                       help="run this gate whatever the change (repeatable)")
    which.add_argument("--all", action="store_true",
                       help="run every gate whatever the change, a superseded one left out (a release's checks)")
    which.add_argument("--targeted", action="store_true",
                       help="run what the change touched in the full gates' place: its modules' tests, its corpus "
                            "areas, its Gradle modules")
    parser.add_argument("--out", type=Path, help="the folder for the gates' logs (default: a new one)")
    args = parser.parse_args(argv)

    root = Path.cwd()
    status = statuses(args.base)
    paths = list(status)
    if args.ui_tests:
        print("\n".join(ui_tests(paths, status, args.base, root)))
        return 0
    if args.all:
        gates = every()
    elif args.only:
        gates = [gate for gate in GATES if gate.name in args.only]
    elif args.targeted:
        gates = targeted(paths, status, args.base, root)
    else:
        gates = concrete(needed(paths, status), paths, status, args.base, root)
    print(f"{len(paths)} paths changed since {args.base}; gates: {', '.join(gate.name for gate in gates)}")
    if args.list:
        if paths and not (args.all or args.only):
            reason = not_presentation(paths, status)
            print(f"presentation: {'yes' if reason is None else f'no ({reason})'}")
        for gate in gates:
            env = "".join(f"{name}={value} " for name, value in gate.env.items())
            print(f"  {gate.name}: {env}{' '.join(gate.command)}")
        corpus = next((gate for gate in gates if gate.name == "corpus"), None)
        if corpus is not None:
            files = [part for part in corpus.command if part.startswith("tests/")]
            print(f"  a corpus area moved on purpose: CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 "
                  f"{' '.join(files)}")
        return 0
    if not gates:
        print("nothing to check")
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
