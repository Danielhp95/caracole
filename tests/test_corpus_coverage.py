"""The corpus runs what the phone ports (docs/superpowers/specs/2026-12-05-nothing-asked-is-no-miss.md, Check 1).

The phone's lookup is a hand port of the Python, held to it by the records the lookup-side generators write. A line
no record runs is held by nothing but its porter's reading: a branch Python gains there (as ug/directory.py's
``artist_page_for`` did, a call below the fetch) can be missing from the phone with no test to say so. So:

- one child process runs ``GENERATORS`` in check mode (never writing the corpus) under ``sys.monitoring``
  (helpers/corpus_lines.py), about 30 s;
- every function of ``MODULES`` (the modules the phone's lookup ports, and those they call that it ports too) has
  every line run, or is named in tests/conformance/unported.toml:
  - ``[[computer_only]]`` (``module``, ``functions``, ``why``): whole functions the phone has no port of, and why;
  - ``[unreachable."<module>"]``: a ported function with lines no record can reach, or that the phone has no port
    of (the computer's alone: its lock, its sitemaps, iReal Pro), ``{ unrun = N, why = "..." }``;
  - ``[not_yet_swept."<module>"]``: a ported function whose unrun lines nobody has given a record yet, ``N``: a debt;
- and the list stays true: a function it names exists, and a number is exactly what is unrun (it only goes down).

A failure prints the entries as they should read now. A line a new record can run gets the record (and the phone
replays it); only a line none can reach is listed.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

import caracole
from conftest import subprocess_pythonpath
from helpers import corpus_lines
from helpers.corpus import CONFORMANCE

UNPORTED = CONFORMANCE / "unported.toml"
PACKAGE = Path(caracole.__file__).resolve().parent
TESTS = Path(__file__).resolve().parent
KINDS = ("computer_only", "unreachable", "not_yet_swept")

# The generators whose records the phone's lookup replays, and those that run more of ``MODULES`` for the phone's
# other ports (the cards', the to-do's and the review's ``fetch_due``, the versions' and the index's), in a few
# seconds each, and search's (about 15 s: search.py's rows, iReal Pro's among them); the songbooks' and YouTube's
# (15 s and more each) add nothing they don't but for computer-only work.
GENERATORS = tuple(f"tests/test_conformance_{name}.py" for name in (
    "ug_fetch", "ug_link", "ug_pages", "lookup", "lookup_scenarios", "lookup_routes", "lacuerda_lookups", "tab_files",
    "harptabs", "gametabs", "lyrics", "lyrics_search", "lyrics_pick", "lyrics_routes", "match", "requests", "web",
    "cards", "review", "rank", "index", "overrides", "library_writes", "library_page", "choices", "viewer_render",
    "youtube_sheet", "audio_sheet", "sync", "sync_routes", "search_fetch", "ireal", "ireal_lookup", "search",
    "sites_tab", "harmony_read", "follow", "recording"))

# The modules the phone's lookup ports, and those they call that the phone ports beside them (android/AGENTS.md); and
# ireal_index.py and search.py, whose iReal Pro parts the phone's index and search port.
MODULES = (
    "ug/fetch.py", "ug/directory.py", "ug/link.py", "ug/lookup.py", "ug/artist.py", "ug/artist_tabs.py", "ug/page.py",
    "ug/key_search.py", "ug_urls.py", "rank.py", "coverage.py", "versions.py", "sheet_versions.py",
    "get.py", "match.py",
    "provider_pass.py", "lacuerda.py", "lacuerda_fetch.py", "lacuerda_search.py", "gtptabs.py", "gtptabs_fetch.py",
    "harptabs.py", "harptabs_fetch.py", "gametabs.py", "gametabs_fetch.py", "ireal.py", "ireal_fetch.py",
    "lyrics.py", "lyrics_search.py", "lyrics_pick.py", "megalobiz.py", "megalobiz_fetch.py", "azlyrics.py",
    "azlyrics_fetch.py",
    "web/outcome.py", "web/status.py", "ireal_index.py", "search.py", "sites.py", "viewer/keyread.py",
    "viewer/sections.py", "viewer/colours.py", "web/follow.py", "web/recording.py",
    "web/mp3.py",
)


def listed() -> dict:
    """The list, each kind as ``{module: {function: entry}}`` (a computer-only function's entry its group's why)."""
    data = tomllib.loads(UNPORTED.read_text(encoding="utf-8"))
    assert set(data) <= set(KINDS), f"{UNPORTED.name}: tables other than {KINDS}: {sorted(set(data) - set(KINDS))}"
    computer: dict[str, dict[str, str]] = {}
    for group in data.get("computer_only", []):
        assert set(group) == {"module", "functions", "why"} and group["why"].strip(), (
            f"[[computer_only]] {group.get('module')}: module, functions and why")
        for name in group["functions"]:
            assert name not in computer.get(group["module"], {}), f"{group['module']} {name}: listed twice"
            computer.setdefault(group["module"], {})[name] = group["why"]
    return {"computer_only": computer, **{kind: data.get(kind, {}) for kind in KINDS[1:]}}


def test_the_list_names_the_measured_modules_alone_each_entry_in_its_form():
    for kind, modules in listed().items():
        assert set(modules) <= set(MODULES), f"[{kind}] names modules not measured: {sorted(set(modules) - set(MODULES))}"
        for module, entries in modules.items():
            for name, entry in entries.items():
                where = f'[{kind}."{module}"] {name}'
                if kind == "unreachable":
                    assert isinstance(entry, dict) and set(entry) == {"unrun", "why"} and entry["why"].strip(), (
                        f"{where}: {{ unrun = N, why = \"...\" }}")
                elif kind == "not_yet_swept":
                    assert isinstance(entry, int), f"{where}: the number of its lines unrun"


def _lines_run(tmp_path: Path) -> dict[str, set[int]]:
    out = tmp_path / "lines.json"
    env = {k: v for k, v in os.environ.items()
           if k != "CARACOLE_CORPUS" and not k.startswith(("PYTEST_XDIST", "PYTEST_CURRENT_TEST"))}
    env["PYTHONPATH"] = os.pathsep.join((str(TESTS), subprocess_pythonpath(PACKAGE.parent)))
    env[corpus_lines.OUT_ENV] = str(out)
    env[corpus_lines.ROOT_ENV] = str(PACKAGE)
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "no:xdist",
               "-p", "helpers.corpus_lines", f"--basetemp={tmp_path / 'child'}", "-o", "addopts=", *GENERATORS]
    done = subprocess.run(command, cwd=TESTS.parent, env=env, capture_output=True, text=True, timeout=600)
    if done.returncode != 0:
        pytest.fail("the generators failed, so what they run can't be measured:\n" + done.stdout[-4000:]
                    + done.stderr[-2000:], pytrace=False)
    seen = json.loads(out.read_text(encoding="utf-8"))
    if seen["skipped"]:
        pytest.skip(f"{len(seen['skipped'])} generator tests skipped here, so their lines aren't measured: "
                    + ", ".join(seen["skipped"][:5]))
    return {path: set(lines) for path, lines in seen["lines"].items()}


def _source(module: str, line: int) -> str:
    return (PACKAGE / module).read_text(encoding="utf-8").splitlines()[line - 1].strip()


def _entry(kind: str, name: str, entry, unrun: int) -> str:
    key = json.dumps(name) if not name.replace("_", "").isalnum() else name
    if kind == "unreachable":
        return f"{key} = {{ unrun = {unrun}, why = {json.dumps(entry['why'], ensure_ascii=False)} }}"
    return f"{key} = {unrun}"


def problems(ran: dict[str, set[int]], lists: dict) -> list[str]:
    """What is wrong between the lines run and the list, each said with the entry as it should read now."""
    said = []
    for module in MODULES:
        funcs = corpus_lines.functions(PACKAGE / module, module)
        missed = corpus_lines.unrun(funcs, ran.get(module, set()))
        entries = {kind: lists[kind].get(module, {}) for kind in KINDS}
        for kind, names in entries.items():
            for name, entry in names.items():
                table = f'[[computer_only]] of {module}' if kind == "computer_only" else f'[{kind}."{module}"]'
                if name not in funcs:
                    said.append(f"{table} {name}: no such function now: delete its entry")
                elif kind != "computer_only" and name not in missed:
                    said.append(f"{table} {name}: every line now runs: delete its entry")
                elif kind != "computer_only":
                    number = entry["unrun"] if kind == "unreachable" else entry
                    if number != len(missed[name]):
                        more = "" if number > len(missed[name]) else (
                            " (more than listed: a new line no record runs: "
                            + "; ".join(f"{n}: {_source(module, n)}" for n in missed[name]) + ")")
                        said.append(f"{table} should read: {_entry(kind, name, entry, len(missed[name]))}{more}")
        named = {name for names in entries.values() for name in names}
        for name, lines in sorted(missed.items()):
            if name not in named:
                said.append(
                    f'{module} {name}: {len(lines)} line(s) no corpus record runs: add the record that runs each '
                    f"(the phone then replays it), or list it in {UNPORTED.name}, "
                    f'a [[computer_only]] group of {module} if the phone has no port of it, or [unreachable."{module}"] '
                    f'{_entry("unreachable", name, {"why": "..."}, len(lines))}:\n'
                    + "\n".join(f"    {n}: {_source(module, n)}" for n in lines))
    return said


@pytest.mark.slow
def test_every_line_of_what_the_phone_ports_is_run_by_a_record_or_listed(tmp_path):
    said = problems(_lines_run(tmp_path), listed())
    assert not said, f"{len(said)} to put right (tests/conformance/unported.toml):\n" + "\n".join(said)


def test_a_function_the_list_does_not_name_with_lines_unrun_fails_and_a_number_too_high_too():
    module = "rank.py"
    funcs = corpus_lines.functions(PACKAGE / module, module)
    name, lines = next(iter(sorted(funcs.items())))
    ran = {module: set().union(*funcs.values()) - {min(lines)}}
    empty = {kind: {} for kind in KINDS}
    assert any(f"{module} {name}: 1 line(s)" in p for p in problems(ran, empty))
    high = dict(empty, not_yet_swept={module: {name: 2}})
    assert f'[not_yet_swept."{module}"] should read: {_entry("not_yet_swept", name, 2, 1)}' in problems(ran, high)
    gone = dict(empty, computer_only={module: {"no_such_function": "gone"}})
    assert any("no such function now" in p for p in problems(ran, gone))
