"""Which lines of src/caracole the corpus's generators run (tests/test_corpus_coverage.py).

- As a pytest plugin (``-p helpers.corpus_lines``, in the child that test starts): every line of caracole's source
  that runs is noted once (``sys.monitoring``, then ``DISABLE``, so the generators run at their own speed), and the
  set is written as JSON to the file ``CORPUS_LINES`` names: ``{"lines": {path under the package: [line, ...]},
  "skipped": [test id, ...]}``, the package's folder being ``CORPUS_LINES_ROOT``.
- ``functions(path, name)``: each function of a module, by its qualified name, with the lines that are its own (its
  code object's ``co_lines()`` less the def line and the functions nested in it, whose names are their own; a lambda's
  or a generator expression's lines count as their function's). Python 3.14's ``__annotate__`` is no function of the
  source and is left out.
- ``unrun(functions, ran)``: of those, each function's lines not in ``ran``.
"""

from __future__ import annotations

import inspect
import json
import os
import sys
from pathlib import Path

ROOT_ENV = "CORPUS_LINES_ROOT"
OUT_ENV = "CORPUS_LINES"

_SEEN: dict[str, set[int]] = {}
_SKIPPED: list[str] = []
_ROOT = ""
_TOOL = None


def _line(code, line):
    name = code.co_filename
    if name.startswith(_ROOT):
        _SEEN.setdefault(name[len(_ROOT):], set()).add(line)
    return sys.monitoring.DISABLE


def pytest_configure(config):
    global _ROOT, _TOOL
    _ROOT = os.environ[ROOT_ENV].rstrip(os.sep) + os.sep
    for tool in (sys.monitoring.COVERAGE_ID, 4, 3, 1):
        if sys.monitoring.get_tool(tool) is None:
            _TOOL = tool
            break
    sys.monitoring.use_tool_id(_TOOL, "corpus-lines")
    sys.monitoring.register_callback(_TOOL, sys.monitoring.events.LINE, _line)
    sys.monitoring.set_events(_TOOL, sys.monitoring.events.LINE)


def pytest_runtest_logreport(report):
    if report.skipped:
        _SKIPPED.append(report.nodeid)


def pytest_unconfigure(config):
    sys.monitoring.set_events(_TOOL, 0)
    sys.monitoring.free_tool_id(_TOOL)
    lines = {k: sorted(v) for k, v in sorted(_SEEN.items())}
    Path(os.environ[OUT_ENV]).write_text(json.dumps({"lines": lines, "skipped": _SKIPPED}), encoding="utf-8")


def _codes(code):
    for const in code.co_consts:
        if hasattr(const, "co_code"):
            yield const
            yield from _codes(const)


def _lines(code) -> set[int]:
    return {line for _, _, line in code.co_lines() if line is not None}


def _named(code) -> bool:
    return not code.co_name.startswith("<")


def _function(code) -> bool:
    """A function of the source: neither a class's body nor Python 3.14's ``__annotate__``."""
    return bool(code.co_flags & inspect.CO_OPTIMIZED) and code.co_name != "__annotate__"


def _own(code) -> set[int]:
    """A code object's lines and those of the lambdas and generator expressions in it, never a named function's."""
    lines = _lines(code)
    for inner in code.co_consts:
        if hasattr(inner, "co_code") and not _named(inner) and _function(inner):
            lines |= _own(inner)
    return lines


def functions(path: Path, name: str) -> dict[str, set[int]]:
    """Each named function of the module at ``path`` (shown as ``name``) and its own executable lines."""
    top = compile(path.read_text(encoding="utf-8"), name, "exec")
    found: dict[str, set[int]] = {}
    for code in _codes(top):
        if _named(code) and _function(code):
            own = {line for line in _own(code) if line > code.co_firstlineno}
            if own:
                found.setdefault(code.co_qualname, set()).update(own)
    return found


def unrun(funcs: dict[str, set[int]], ran: set[int]) -> dict[str, list[int]]:
    return {qual: sorted(lines - ran) for qual, lines in funcs.items() if lines - ran}
