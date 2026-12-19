"""The conformance corpus's helpers: what the Python suite writes for the Kotlin port to read
(docs/superpowers/specs/2026-11-03-conformance-corpus.md).

- ``VECTORS`` and ``DATA``: tests/conformance/vectors/ and tests/conformance/data/caracole/.
- ``versions()``: the header's ``versions``, what the answers were computed with.
- ``plain(obj)``: a value as a corpus writes it (a tuple an array, a dataclass or NamedTuple an object of its fields,
  a ``Song`` its key; a set refused).
- ``jsonl(records, corpus=, made_by=)``: a ``.jsonl`` vector's text, its header first, a record a line;
  ``json_document(obj, corpus=, made_by=)``: a ``.json`` vector's.
- ``check(path, content)``: the committed file must be ``content``, byte for byte; with ``CARACOLE_CORPUS=write`` it
  is written instead.
- ``dump_fixture(conn, library_dir=None)`` and ``replay_fixture(conn, records, library_dir=None)``: a database's rows,
  kv and library files as fixture records, and those records into a freshly migrated database, as Kotlin's
  ``Fixtures.load`` replays them.
- ``CARACOLE_VERSION`` and ``fixed_version()``: the version a generator's records name for caracole's own, never a
  release's.
- ``frozen(generator, names)``: the inputs a generator once took from the string literals of other test files,
  frozen in tests/conformance/inputs/<generator>.json, so that editing or deleting a test never moves a vector.
- ``masked(page, assets)``: a page with each inlined asset's text, ``(name, text)``, as ``\\0asset:NAME\\0`` and each
  policy hash ``'sha256-…'`` as ``'sha256-\\0hash\\0'``; ``masked_digest`` its SHA-256. A page vector holds a page so
  masked, so that a stylesheet or script edited moves no vector (the phone copies those files byte for byte; Kotlin's
  ``core.testing.Masked`` masks its own pages alike).
- ``fixture_ref(path)``: a record's reference to a file of tests/fixtures/ in place of its bytes,
  ``{"fixture": "lacuerda/artist.html"}``, which Kotlin's ``Corpus.fixture(path)`` reads (the corpus spec's "Fixture
  references"); ``fixture_bytes(ref)`` reads one back.

A generator test builds its file in memory and calls ``check``:

    from helpers.corpus import VECTORS, check, jsonl

    check(VECTORS / "keys" / "identity.jsonl", jsonl(records, corpus="keys/identity",
                                                       made_by="tests/test_conformance_keys.py"))
"""

from __future__ import annotations

import ast
import base64
import contextlib
import dataclasses
import fnmatch
import hashlib
import json
import os
import random
import re
import sqlite3
from pathlib import Path
from typing import Any, Iterable

import pytest

CONFORMANCE = Path(__file__).resolve().parents[1] / "conformance"
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
VECTORS = CONFORMANCE / "vectors"
INPUTS = CONFORMANCE / "inputs"
DATA = CONFORMANCE / "data" / "caracole"
PHONE_SQL = DATA / "schema" / "phone.sql"

# Every test file that writes a file of the corpus (``writers``): the conformance generators, and the two that test
# this frame and the HTTP scenario helper, whose vectors' names (``made_by``, a record's ``fn``) the Kotlin side reads.
GENERATORS = ("tests/test_conformance_*.py", "tests/test_corpus_helpers.py", "tests/test_scenario_helper.py")
# Two generators read a file another writes (viewer_pages the page icon web writes, lookup_routes the search fixtures
# search writes): their writers go first, so one pass is enough (pytest runs a path given twice once, at its first).
WRITERS_FIRST = ("tests/test_conformance_search.py", "tests/test_conformance_web.py")
REGENERATE = "CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 " + " ".join(WRITERS_FIRST + GENERATORS)

# The base tables a fixture holds, parents first; then the phone's (when they exist) and kv.
FIXTURE_TABLES = (
    "songs", "versions", "files", "removed", "events", "ug_index", "ug_artist_tabs", "ug_directory", "lacuerda_index",
    "gtptabs_index", "harptabs_index", "harptabs_artists", "harptabs_artist_tabs",
    "gametabs_index", "gametabs_games", "gametabs_game_tabs", "ireal_index", "ireal_threads", "ireal_charts",
)
PHONE_TABLES = ("phone_overrides", "phone_songbooks")
# Filled by ug_index's and ug_keys' triggers as the rows go in: never dumped, so a replay numbers them alike.
TRIGGER_FILLED = ("ug_keys", "ug_artists", "ug_key_words")


def versions() -> dict[str, str]:
    """What a corpus's answers were computed with: a bump of any makes every file stale. caracole's own version is
    none of them, so that a release rewrites no vector."""
    import platform
    import unicodedata

    import pypinyin
    import rapidfuzz

    return {
        "pypinyin": pypinyin.__version__,
        "python": platform.python_version(),
        "rapidfuzz": rapidfuzz.__version__,
        "sqlite": sqlite3.sqlite_version,
        "unicodedata": unicodedata.unidata_version,
    }


# The caracole a generator's records name where caracole says its own version (a sync's state, an export's manifest,
# the library page's data): a fixed one, never a release's, so a release moves no vector. The Kotlin replays give it
# the phone's side in place of SyncEngine.CARACOLE.
CARACOLE_VERSION = "1.1.0"


@contextlib.contextmanager
def fixed_version():
    """caracole's ``__version__`` as ``CARACOLE_VERSION`` while the records are made (each module reads it from the
    package as it runs: ``from caracole import __version__`` inside its function)."""
    import caracole
    from caracole import index_transfer

    with pytest.MonkeyPatch.context() as patched:
        patched.setattr(caracole, "__version__", CARACOLE_VERSION)
        patched.setattr(index_transfer, "__version__", CARACOLE_VERSION)
        yield CARACOLE_VERSION


def frozen(generator: str, names: Iterable[str]) -> list[str]:
    """The texts ``generator`` (a test file's stem) reads as the literals of the test files ``names``: frozen in
    tests/conformance/inputs/<generator>.json, harvested once from those files (2026-12-18). A case a generator
    should ask about is added to that list by hand, at its end, so the vectors only grow by it."""
    key = "+".join(names)
    table = json.loads((INPUTS / f"{generator}.json").read_text("utf-8"))
    if key not in table:
        raise KeyError(f"tests/conformance/inputs/{generator}.json has no list {key!r}")
    return list(table[key])


ASSET_MARK = "\x00asset:{}\x00"
HASH_MARK = "'sha256-\x00hash\x00'"
_HASH = re.compile(r"'sha256-[A-Za-z0-9+/]+={0,2}'")


def masked(page: str, assets: Iterable[tuple[str, str]], *, any_of: bool = False) -> str:
    """``page`` with the first occurrence of each asset's text replaced by its mark, then every policy hash by
    ``HASH_MARK``. An asset the page doesn't inline is an error (the list is the page's), unless ``any_of``: then the
    assets are those it may inline, and one it doesn't is passed over."""
    for name, text in assets:
        at = page.find(text) if text else -1
        if at < 0:
            if any_of:
                continue
            raise ValueError(f"the page inlines no {name}")
        page = page[:at] + ASSET_MARK.format(name) + page[at + len(text):]
    return _HASH.sub(HASH_MARK, page)


def masked_digest(page: str, assets: Iterable[tuple[str, str]], *, any_of: bool = False) -> str:
    """The SHA-256 (hex) of ``masked(page, assets, any_of=any_of)``'s UTF-8."""
    return hashlib.sha256(masked(page, assets, any_of=any_of).encode("utf-8")).hexdigest()


def plain(obj: Any) -> Any:
    """``obj`` as a corpus writes it: JSON's values, recursively."""
    from caracole.songs import Song

    if obj is None or isinstance(obj, (bool, int, float, str)):
        return obj
    if isinstance(obj, Song):
        return obj.key
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {f.name: plain(getattr(obj, f.name)) for f in dataclasses.fields(obj)}
    if isinstance(obj, tuple) and hasattr(obj, "_fields"):  # a NamedTuple
        return {name: plain(getattr(obj, name)) for name in obj._fields}
    if isinstance(obj, (list, tuple)):
        return [plain(x) for x in obj]
    if isinstance(obj, dict):
        out = {}
        for key, value in obj.items():
            if not isinstance(key, str):
                raise TypeError(f"a corpus object's keys are strings, not {key!r}")
            out[key] = plain(value)
        return out
    if isinstance(obj, (set, frozenset)):
        raise TypeError("a set has no order: sort it before it goes in a corpus")
    raise TypeError(f"no corpus form for {type(obj).__name__}: {obj!r}")


def _line(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    if any(0xD800 <= ord(c) <= 0xDFFF for c in text):
        raise ValueError("a corpus holds no lone surrogate")
    return text


def _header(corpus: str, made_by: str) -> dict[str, Any]:
    return {"header": True, "corpus": corpus, "made_by": made_by, "versions": versions()}


def jsonl(records: Iterable[Any], *, corpus: str, made_by: str) -> str:
    """A ``.jsonl`` vector: the header, then each record (made ``plain``) a line, each line ending in ``\\n``."""
    lines = [_line(_header(corpus, made_by))]
    lines += [_line(plain(record)) for record in records]
    return "".join(line + "\n" for line in lines)


def json_document(obj: dict[str, Any], *, corpus: str, made_by: str) -> str:
    """A ``.json`` vector: ``obj`` (made ``plain``) with the header's fields as its ``header`` member."""
    body = plain(obj)
    if "header" in body:
        raise ValueError("a .json vector's header is its own")
    body["header"] = _header(corpus, made_by)
    text = json.dumps(body, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    _line(body)  # the surrogate check
    return text


def check(path: Path | str, content: str | bytes) -> None:
    """The committed file at ``path`` (absolute, or relative to tests/conformance/) must hold ``content`` exactly.

    With ``CARACOLE_CORPUS=write`` it is written instead (only when it differs). A mismatch fails, naming the first
    line that differs and the command that regenerates every file.
    """
    path = Path(path)
    if not path.is_absolute():
        path = CONFORMANCE / path
    data = content.encode("utf-8") if isinstance(content, str) else content
    if os.environ.get("CARACOLE_CORPUS") == "write":
        if not path.is_file() or path.read_bytes() != data:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        return
    shown = path.relative_to(CONFORMANCE.parent.parent) if path.is_relative_to(CONFORMANCE.parent.parent) else path
    if not path.is_file():
        pytest.fail(f"{shown} is missing: regenerate it with {REGENERATE}", pytrace=False)
    old = path.read_bytes()
    if old == data:
        return
    old_lines, new_lines = old.split(b"\n"), data.split(b"\n")
    n = next((i for i, (a, b) in enumerate(zip(old_lines, new_lines)) if a != b), min(len(old_lines), len(new_lines)))
    pytest.fail(f"{shown} is stale from line {n + 1} on: regenerate it with {REGENERATE}", pytrace=False)


def regenerated(path: Path) -> bool:
    """Whether ``REGENERATE`` runs the test file at ``path`` (a file of tests/, by its name)."""
    return any(fnmatch.fnmatchcase(f"tests/{path.name}", pattern) for pattern in GENERATORS)


def _calls_check(tree: ast.AST, writer_helpers: set[str]) -> bool:
    """Whether a module imports ``check`` from helpers.corpus, calls ``corpus.check``, or imports a helper that does."""
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module in ("helpers.corpus", "corpus") and any(alias.name == "check" for alias in node.names):
                return True
            if module.startswith("helpers.") and module.split(".", 1)[1] in writer_helpers:
                return True
            if module == "helpers" and any(alias.name in writer_helpers for alias in node.names):
                return True
        elif (isinstance(node, ast.Attribute) and node.attr == "check" and isinstance(node.value, ast.Name)
              and node.value.id == "corpus"):
            return True
    return False


def writers(tests: Path) -> list[Path]:
    """The test files of ``tests`` that write the corpus: they call ``check``, directly or through a helper of
    ``tests/helpers/`` that does."""
    def tree(path: Path) -> ast.AST:
        return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    helpers = sorted(path for path in (tests / "helpers").glob("*.py") if path.name != "corpus.py")
    writer_helpers: set[str] = set()
    while True:  # a helper that imports a writing helper writes too
        found = {path.stem for path in helpers if path.stem not in writer_helpers
                 and _calls_check(tree(path), writer_helpers)}
        if not found:
            break
        writer_helpers |= found
    return [path for path in sorted(tests.glob("test_*.py")) if _calls_check(tree(path), writer_helpers)]


def fixture_ref(path: str | Path) -> dict[str, str]:
    """A record's reference to the file at ``path`` under tests/fixtures/ (relative to it, or absolute within it), in
    place of its bytes: ``{"fixture": "<path relative to tests/fixtures, with />"}``. The file must exist: a vector
    names only what the Kotlin side can read, and a fixture edited changes every vector that names it."""
    p = Path(path)
    full = p if p.is_absolute() else FIXTURES / p
    full = full.resolve()
    if not full.is_relative_to(FIXTURES.resolve()):
        raise ValueError(f"{path} is not under tests/fixtures/")
    if not full.is_file():
        raise FileNotFoundError(f"tests/fixtures/{p} is no file")
    return {"fixture": full.relative_to(FIXTURES.resolve()).as_posix()}


def fixture_bytes(ref: dict[str, str]) -> bytes:
    """The bytes a ``fixture_ref`` names."""
    return (FIXTURES / ref["fixture"]).read_bytes()


# --- fixtures ------------------------------------------------------------------------------------------------


def _base_tables(conn: sqlite3.Connection) -> list[str]:
    """Every base table of the database: no virtual table, FTS shadow table or SQLite's own."""
    rows = conn.execute("SELECT name, sql FROM sqlite_master WHERE type = 'table' ORDER BY name").fetchall()
    virtual = [name for name, sql in rows if sql and sql.upper().startswith("CREATE VIRTUAL TABLE")]
    return [name for name, sql in rows
            if name not in virtual and not name.startswith("sqlite_")
            and not any(name.startswith(v + "_") for v in virtual)]


def unlisted_tables(conn: sqlite3.Connection) -> list[str]:
    """The base tables a fixture's list neither names nor excludes: a migration added one, and the list must say."""
    known = set(FIXTURE_TABLES) | set(PHONE_TABLES) | set(TRIGGER_FILLED) | {"kv"}
    return [name for name in _base_tables(conn) if name not in known]


def _rows(conn: sqlite3.Connection, table: str) -> list[dict[str, Any]]:
    cursor = conn.execute(f"SELECT * FROM {_quoted(table)} ORDER BY rowid")
    names = [d[0] for d in cursor.description]
    out = []
    for row in cursor.fetchall():
        values = dict(zip(names, tuple(row)))
        if any(isinstance(v, bytes) for v in values.values()):
            raise TypeError(f"{table} holds a blob, which a fixture can't carry")
        out.append(values)
    return out


def _files(library_dir: Path | None) -> list[dict[str, str]]:
    if library_dir is None:
        return []
    out = []
    for path in sorted(p for p in Path(library_dir).rglob("*") if p.is_file() and not p.is_symlink()):
        name = path.relative_to(library_dir).as_posix()
        out.append({"file": name, "base64": base64.b64encode(path.read_bytes()).decode("ascii")})
    return out


def dump_fixture(conn: sqlite3.Connection, library_dir: Path | None = None, *, sync_id: bool = False,
                 raw: bool = False) -> list[dict[str, Any]]:
    """The fixture records of a migrated caracole database: the base tables of ``FIXTURE_TABLES`` (then the phone's,
    when they exist) row by row in rowid order, then kv by key, without ``sync:id`` unless ``sync_id``, then every
    regular file under ``library_dir`` by path.

    With ``raw``, a database that isn't caracole's (an index export): its ``CREATE`` statements first (tables, then
    indexes, as ``sqlite_master`` holds them), then every table's rows in that order.
    """
    if raw:
        base = set(_base_tables(conn))
        objects = conn.execute(
            "SELECT type, name, sql FROM sqlite_master WHERE type IN ('table', 'index') AND sql IS NOT NULL "
            "ORDER BY CASE type WHEN 'table' THEN 0 ELSE 1 END, rowid").fetchall()
        if any(kind == "table" and name not in base for kind, name, _ in objects):
            raise ValueError("a raw fixture holds plain tables alone, no virtual table")
        records: list[dict[str, Any]] = [{"sql": sql} for _, _, sql in objects]
        tables = [name for kind, name, _ in objects if kind == "table"]
        records += [{"table": t, "row": row} for t in tables for row in _rows(conn, t)]
        return records + _files(library_dir)
    unlisted = unlisted_tables(conn)
    if unlisted:
        raise ValueError(f"tables a fixture's list doesn't name: {', '.join(unlisted)} (helpers/corpus.py)")
    present = set(_base_tables(conn))
    records = []
    for table in FIXTURE_TABLES + tuple(t for t in PHONE_TABLES if t in present):
        records += [{"table": table, "row": row} for row in _rows(conn, table)]
    for key, value in conn.execute("SELECT key, value FROM kv ORDER BY key").fetchall():
        if key == "sync:id" and not sync_id:
            continue
        records.append({"kv": key, "value": value})
    return records + _files(library_dir)


def read_fixture(text: str) -> list[dict[str, Any]]:
    """The records of a fixture's text, its header left out."""
    records = [json.loads(line) for line in text.splitlines() if line]
    return [r for r in records if not r.get("header")]


def phone_schema(conn: sqlite3.Connection) -> None:
    """The phone's own tables, from phone.sql, and kv ``phone:schema``, as core.db.PhoneSchema makes them."""
    statements = [s.strip() for s in _without_comments(PHONE_SQL.read_text("utf-8")).split(";")]
    conn.execute("SAVEPOINT phone_schema")
    try:
        for statement in statements:
            if statement:
                conn.execute(statement)
        conn.execute("INSERT INTO kv (key, value) VALUES ('phone:schema', '1') "
                     "ON CONFLICT(key) DO UPDATE SET value = excluded.value")
    except BaseException:
        conn.execute("ROLLBACK TO phone_schema")
        conn.execute("RELEASE phone_schema")
        raise
    conn.execute("RELEASE phone_schema")


def _quoted(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _without_comments(sql: str) -> str:
    return "\n".join(line.split("--", 1)[0] for line in sql.splitlines())


def replay_fixture(conn: sqlite3.Connection, records: Iterable[dict[str, Any]],
                   library_dir: Path | None = None) -> None:
    """``records`` into ``conn``, as Kotlin's ``Fixtures.load`` replays them: into a freshly migrated database, the
    phone's tables made first (phone.sql, unless they are there), one plain INSERT per row in order, kv lines as
    upserts, each file written under ``library_dir``. A fixture with ``sql`` lines goes into an empty database
    instead (``Fixtures.loadRaw``): its statements, then its rows."""
    records = [r for r in records if not r.get("header")]
    raw = any("sql" in r for r in records)
    if not raw:
        present = set(_base_tables(conn))
        if not set(PHONE_TABLES) <= present:
            phone_schema(conn)
    conn.execute("SAVEPOINT replay_fixture")
    try:
        for record in records:
            if "sql" in record:
                conn.execute(record["sql"])
            elif "table" in record:
                row = record["row"]
                names = list(row)
                columns = ", ".join(_quoted(n) for n in names)
                conn.execute(f"INSERT INTO {_quoted(record['table'])} ({columns}) "
                             f"VALUES ({', '.join('?' for _ in names)})", [row[n] for n in names])
            elif "kv" in record:
                conn.execute("INSERT INTO kv (key, value) VALUES (?, ?) "
                             "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (record["kv"], record["value"]))
            elif "file" in record:
                if library_dir is None:
                    raise ValueError("a fixture with files replays into a library folder")
                path = Path(library_dir) / record["file"]
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(base64.b64decode(record["base64"]))
            else:
                raise ValueError(f"not a fixture record: {record!r}")
    except BaseException:
        conn.execute("ROLLBACK TO replay_fixture")
        conn.execute("RELEASE replay_fixture")
        raise
    conn.execute("RELEASE replay_fixture")


# --- draws that stay put -----------------------------------------------------------------------------------------
# A generator that draws from one random stream down a list, slices a list into consecutive batches, or samples it,
# rewrites every record after a case added to that list. These draw by each case's own name instead, so that a case
# added (a sheet, a chord name, a literal) adds its records and changes at most the one batch it joins.


def _number(text: str) -> int:
    return int.from_bytes(hashlib.sha256(text.encode("utf-8", "surrogatepass")).digest()[:8], "big")


def _name(item: Any) -> str:
    return item if isinstance(item, str) else json.dumps(item, ensure_ascii=False, sort_keys=True, default=str)


def draws(*names: Any) -> random.Random:
    """A random stream of its own for what ``names`` name (a seed, an area, a case's name): no other case's draws
    move it."""
    return random.Random(_number(json.dumps([_name(n) for n in names], ensure_ascii=False)))


def batched(items: Iterable[Any], size: int, *, key: Any = _name) -> list[list[Any]]:
    """``items`` in batches of about ``size``, each item's batch chosen by its own hash, in their order within it.
    The number of batches is a power of two (one at least), so it changes only when the list doubles or halves;
    a case added lands in one batch."""
    items = list(items)
    count = 1
    while count * size < len(items):
        count *= 2
    out: list[list[Any]] = [[] for _ in range(count)]
    for item in items:
        out[_number(key(item)) % count].append(item)
    return [batch for batch in out if batch]


def chosen(items: Iterable[Any], share: float, *salt: Any, key: Any = _name) -> list[Any]:
    """The items whose own hash (salted by ``salt``) falls in the first ``share`` of its range, in their order: a
    sample that a case added joins or not by itself, every other choice as it was."""
    bound = int(share * 2**64)
    prefix = json.dumps([_name(s) for s in salt], ensure_ascii=False)
    return [item for item in items if _number(prefix + "\x00" + key(item)) < bound]


def bucket_of(item: Any, count: int) -> int:
    """Which of ``count`` files or batches ``item`` (a case's name) goes to, by its own hash: the same whatever else
    the list holds."""
    return _number(_name(item)) % count
