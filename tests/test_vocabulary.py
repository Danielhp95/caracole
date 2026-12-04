"""One name for each thing in every string a person reads (the clean design's section 6).

``said`` reads the strings a person may read: a Python module's string constants (an f-string's parts too) but its
docstrings and other bare strings, a JS or Kotlin file's literals outside its comments, an HTML file's text and its
``aria-label``, ``title``, ``placeholder`` and ``alt`` values, and strings.xml's texts. Each rule of ``RULES`` names an
old word that none of them may say. Code identifiers, routes, JSON keys, CLI names and comments keep their names: the
test reads none of them.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from html.parser import HTMLParser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

SAID = ("src/caracole/**/*.py", "src/caracole/**/*.js", "src/caracole/**/*.html",
        "android/*/src/main/kotlin/**/*.kt", "android/app/src/main/res/values/strings.xml")
PAGES = ("src/caracole/library_assets/*", "src/caracole/web/*", "src/caracole/library_page.py",
         "android/server/src/main/kotlin/**/*.kt", "android/app/src/main/kotlin/**/*.kt",
         "android/app/src/main/res/values/strings.xml")

# What a lookup, a search or a queued command says on a page (a request's line, a panel's refusal, a card's state).
LINES = PAGES + ("src/caracole/get.py", "src/caracole/versions_cmd.py", "src/caracole/youtube_sheet.py",
                 "src/caracole/youtube_fetch.py", "src/caracole/lyrics_search.py", "src/caracole/lacuerda_search.py",
                 "src/caracole/lyrics_pick.py", "src/caracole/ug/link.py", "src/caracole/sites.py",
                 "src/caracole/search.py", "src/caracole/todo.py",
                 "src/caracole/commands/youtube.py", "src/caracole/commands/ug.py", "src/caracole/commands/lyrics.py",
                 "android/core/src/main/kotlin/**/lookup/**/*.kt", "android/core/src/main/kotlin/**/core/search/*.kt",
                 "android/core/src/main/kotlin/**/core/lacuerda/*.kt", "android/core/src/main/kotlin/**/core/ug/*.kt",
                 "android/core/src/main/kotlin/**/core/sync/**/*.kt")
SYNC_SAYERS = LINES + ("src/caracole/peer_push.py", "src/caracole/peer_sync.py", "android/mirror/src/main/kotlin/**/*.kt")

RULES: dict[str, tuple[str, tuple[str, ...]]] = {
    "library": (r"(?i)\blogbook\b|\b(?:the|your|phone's|phone\\'s) book\b|\b(?:the|both|either) books?\b"
                r"|\bComparing books\b", SAID),
    "journal": (r"\bRequests tab\b|\bYour requests\b|\bSee requests\b|^Requests$",
                PAGES + ("src/caracole/commands/peer.py",)),
    "sync": (r"^Share$|\bShare with |\bSync with a server\b|\banother server\b|\ba server exported\b|^Shared$"
             r"|\bSharing logs\b|\bnext share\b", PAGES + ("android/core/src/main/kotlin/**/core/sync/**/*.kt",)),
    "catalogues": (r"\b(?:site|sites'|the|its|offline) indexes\b|\bIndex(?:es|ed)\b|(?:\bits|'s|s') index\b(?! export)"
                   r"|\b(?:in|to|the) index\b(?!\.html)|\bindex (?:empty|in part|pages|is)\b|\bno index is\b"
                   r"|Import indexes|\ban index from\b|^index is |'s indexes\b|\bof indexes\b",
                   PAGES + ("src/caracole/get.py", "src/caracole/sites.py", "src/caracole/search.py",
                            "src/caracole/ug/link.py", "src/caracole/peer_file.py", "src/caracole/peer_sync.py",
                            "src/caracole/commands/peer.py",
                            "android/core/src/main/kotlin/**/lookup/LookupWords.kt",
                            "android/core/src/main/kotlin/**/lookup/sites/*.kt",
                            "android/core/src/main/kotlin/**/core/sync/**/*.kt",
                            "android/core/src/main/kotlin/**/core/lacuerda/LaCuerda.kt",
                            "android/core/src/main/kotlin/**/core/ug/UgLinks.kt")),
    # "Read by your choice since 28/10/26.", "Asked as … on 03/11/26": one date form, "3 Nov" (stamps.said_day, Dates).
    "a day as dd/mm/yy": (r"\b\d{1,2}/\d{1,2}/\d{2}\b", SAID),
    # "Waiting out Ultimate Guitar until 2026-12-04 13:00 UTC": a page says "4 Dec, 13:00", in the machine's own time.
    "a time in UTC": (r"%H:%M UTC|HH:mm 'UTC'|\" UTC\"|^ UTC$", LINES),
    # A site's catalogue, not its index: "never an index", "Indexing", "the offline Ultimate Guitar index", "no newer
    # index there", "Another index copy".
    "index for a catalogue": (r"\b(?:an|Guitar|newer|offline) index\b|\bindex copy\b|^Indexing$", LINES),
    # A sync, never a share; a library, never a book or logs: "Share again", "Sharing our entries", "a caracole that
    # shares", "can't share its book now".
    "share for a sync": (r"\bShare again\b|\bSharing (?:already|our)\b|\bAlready sharing\b|\bcaracole that shares\b"
                         r"|\bshare (?:its book|logs)\b|\bits book\b|\bsince the last share\b|\bnever shared\b",
                         SYNC_SAYERS),
    # The file a merge refused, as a page says it: the computer's file of site catalogues, never its "index export"
    # (a terminal's own lines and CLI help keep the command's noun).
    "an index export on a page": (r"\b(?:computer's|side's|The) index export\b",
                                  PAGES + ("src/caracole/commands/peer.py", "src/caracole/commands/index.py",
                                           "android/core/src/main/kotlin/**/core/sync/**/*.kt")),
    "scribe": (r"(?i)\bscribe\b", SAID),
    "labels": (r"Open Library|Back to the library|^Keep them$", SAID),
}

# The strings.xml texts that may end in "…": each says work in progress, never a button's label.
IN_PROGRESS = {"opening_open", "opening_update", "opening_start", "opening_draw", "working", "backup_working",
               "backup_restoring", "backup_exporting"}

_ATTRIBUTES = ("aria-label", "title", "placeholder", "alt")


def _python(text: str) -> Iterator[tuple[int, str]]:
    tree = ast.parse(text)
    bare = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in bare:
            yield node.lineno, node.value


def _literals(text: str, quotes: str, raw: bool) -> Iterator[tuple[int, str]]:
    """The string literals of a JS (``quotes`` with ' and `) or Kotlin (with \"\"\", ``raw``) file, outside comments.

    A `"` or `'` literal ends at its line's end at the latest, so a quote in a regular expression costs that line
    alone; a line whose stripped start is `//`, `*` or `/*` holds no literal."""
    lines = text.split("\n")
    i = 0
    in_block = False
    open_quote: str | None = None  # a ` or \"\"\" literal that runs on from an earlier line
    start, parts = 0, []
    while i < len(lines):
        line, j = lines[i], 0
        if open_quote is None and not in_block and line.strip().startswith(("//", "*", "/*")):
            in_block = line.strip().startswith("/*") and "*/" not in line
            i += 1
            continue
        while j < len(line):
            if in_block:
                end = line.find("*/", j)
                if end < 0:
                    j = len(line)
                    continue
                in_block, j = False, end + 2
                continue
            if open_quote is not None:
                end = j
                while end < len(line):
                    if line.startswith(open_quote, end):
                        break
                    end += 2 if line[end] == "\\" and open_quote == "`" else 1
                if end >= len(line):
                    parts.append(line[j:])
                    j = len(line)
                    continue
                parts.append(line[j:end])
                yield start, "\n".join(parts)
                open_quote, parts, j = None, [], end + len(open_quote)
                continue
            if line.startswith("//", j):
                break
            if line.startswith("/*", j):
                in_block, j = True, j + 2
                continue
            if raw and line.startswith('"""', j):
                open_quote, start, parts, j = '"""', i + 1, [], j + 3
                continue
            c = line[j]
            if c == "`" and "`" in quotes:
                open_quote, start, parts, j = "`", i + 1, [], j + 1
                continue
            if c in quotes and c != "`":
                end = j + 1
                while end < len(line) and line[end] != c:
                    end += 2 if line[end] == "\\" else 1
                yield i + 1, line[j + 1:end]
                j = end + 1
                continue
            j += 1
        i += 1


class _Html(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.found: list[tuple[int, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            if name in _ATTRIBUTES and value:
                self.found.append((self.getpos()[0], value))

    handle_startendtag = handle_starttag

    def handle_data(self, data: str) -> None:
        if data.strip():
            self.found.append((self.getpos()[0], data))


def _html(text: str) -> Iterator[tuple[int, str]]:
    parser = _Html()
    parser.feed(text)
    parser.close()
    yield from parser.found


def _strings_xml(text: str) -> Iterator[tuple[int, str]]:
    text = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group().count("\n"), text, flags=re.S)
    for m in re.finditer(r"<(string|item)\b[^>]*>(.*?)</\1>", text, flags=re.S):
        yield text.count("\n", 0, m.start(2)) + 1, m.group(2)


def said(path: Path) -> Iterator[tuple[int, str]]:
    """Each string a person may read in ``path``, with the line it starts on."""
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".py":
        yield from _python(text)
    elif path.suffix == ".js":
        yield from _literals(text, "\"'`", raw=False)
    elif path.suffix == ".kt":
        yield from _literals(text, '"', raw=True)
    elif path.suffix == ".html":
        yield from _html(text)
    elif path.suffix == ".xml":
        yield from _strings_xml(text)


@pytest.mark.parametrize("rule", sorted(RULES))
def test_no_string_a_person_reads_says_an_old_word(rule: str) -> None:
    pattern, globs = RULES[rule]
    hits = [f"{path.relative_to(ROOT)}:{line}: {text}" for glob in globs for path in sorted(ROOT.glob(glob))
            if path.is_file() for line, text in said(path) if re.search(pattern, text)]
    assert hits == [], "\n".join(hits)


def test_said_reads_strings_not_comments_or_docstrings(tmp_path: Path) -> None:
    pattern = RULES["library"][0]

    def hits(name: str, text: str) -> list[int]:
        path = tmp_path / name
        path.write_text(text, encoding="utf-8")
        return [line for line, said_text in said(path) if re.search(pattern, said_text)]

    assert hits("a.py", '"""The logbook."""\n# logbook\nX = f"in the {where} logbook"\n') == [3]
    assert hits("a.kt", '// the book\nval s = "the book"\n') == [2]
    assert hits("a.html", '<!-- logbook -->\n<a title="logbook">x</a>\n') == [2]


def test_no_label_ends_in_an_ellipsis() -> None:
    strings = ROOT / "android/app/src/main/res/values/strings.xml"
    if not strings.is_file():
        pytest.skip("no android/ in this tree")
    text = re.sub(r"<!--.*?-->", "", strings.read_text(encoding="utf-8"), flags=re.S)
    ending = {m.group(1) for m in re.finditer(r'<string name="([^"]+)"[^>]*>(.*?)</string>', text, flags=re.S)
              if m.group(2).strip().endswith("…")}
    assert ending - IN_PROGRESS == set(), sorted(ending - IN_PROGRESS)
