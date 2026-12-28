"""The design a library's pages were last drawn in, and the question a newer one asks
(docs/superpowers/specs/2026-12-04-sheet-design-version.md).

kv ``pages:design`` (``DESIGN_KEY``) holds the design (viewer/page.py's ``PAGES_VERSION``) this caracole's pages were
last drawn in, an integer as text. A library with no page yet takes this caracole's design silently (``settle``: there
is nothing to ask about); one whose pages came before the tag is in design 1. While this caracole draws in a newer
design than that (``pending``), nothing redraws a page by itself: render.py keeps a page whose song hasn't changed as
it is (``render._held``), and songbook.py a songbook's page whose songbook hasn't (``_make_files``' ``hold``), so a
page changes only where what it shows did; and the library page caracole serve serves offers "Redraw N sheets" in a
card over its search box (``question``: library_page.py's ``server.redraw``, library_assets/after.js), until it is
answered:

- Redraw (``caracole render --redraw``, web/pages_routes.py) takes this design (``accept``) and draws every page in it;
- Not now (``caracole render --not-now``) notes the version declined, kv ``pages:design-declined`` (``DECLINED_KEY``),
  and the question isn't asked again for it; the pages stay as they are until a redraw.

The phone keeps its own (PagesDesign.kt), as it keeps every record of its own pages: nothing of it crosses at a sync.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from caracole.db import kv_delete, kv_get, kv_set
from caracole.viewer import page as viewer_page

DESIGN_KEY = "pages:design"
DECLINED_KEY = "pages:design-declined"
_FILES = "render:files:[0-9]*"  # render.FILES_KEY's records: a song's files caracole wrote, its pages among them


def _number(text: str | None) -> int | None:
    """A positive integer written as text (``str(n)``), else None."""
    if text is None or not text.isascii() or not text.isdigit() or text.startswith("0"):
        return None
    return int(text)


def has_pages(conn: sqlite3.Connection) -> bool:
    """Whether caracole wrote a song's page in this library (a record of render.py's ``render:files:``)."""
    return conn.execute("SELECT 1 FROM kv WHERE key GLOB ? LIMIT 1", (_FILES,)).fetchone() is not None


def sheets(conn: sqlite3.Connection) -> set[int]:
    """The songs caracole wrote pages of, by id: those the question counts, and a Redraw as it goes."""
    return {row[0] for row in conn.execute("SELECT CAST(substr(key, ?) AS INTEGER) FROM kv WHERE key GLOB ?",
                                           (_FILES.index("[") + 1, _FILES))}


def design(conn: sqlite3.Connection) -> int:
    """The design this library's pages were last drawn in: kv ``pages:design``; before it is noted, 1 for a library
    with pages (every page written before the tag is), else this caracole's; 1 for a record that isn't a number."""
    noted = kv_get(conn, DESIGN_KEY)
    if noted is None:
        return 1 if has_pages(conn) else viewer_page.PAGES_VERSION
    return _number(noted) or 1


def settle(conn: sqlite3.Connection) -> None:
    """kv ``pages:design`` noted where it isn't yet (``design``'s answer), before a pass writes any page: a library
    with no page takes this design silently, one with pages keeps theirs until it is redrawn."""
    if kv_get(conn, DESIGN_KEY) is None:
        kv_set(conn, DESIGN_KEY, str(design(conn)))


def pending(conn: sqlite3.Connection) -> bool:
    """Whether this caracole draws in a newer design than the library's pages are in: nothing redraws a page by
    itself then, but a page whose song changed."""
    return design(conn) < viewer_page.PAGES_VERSION


def declined(conn: sqlite3.Connection) -> bool:
    """Whether Not now was answered for this design (kv ``pages:design-declined``, the version declined)."""
    return (_number(kv_get(conn, DECLINED_KEY)) or 0) >= viewer_page.PAGES_VERSION


def question(conn: sqlite3.Connection) -> dict[str, Any] | None:
    """The library page's question, ``server.redraw``: ``{"sheets": the songs with pages, "version": this
    design, "here": "computer"}`` (the phone's says "phone": the page's words name where the redraw is done), while the pages are in an older design, there are any, and Not now wasn't answered for it; else
    None."""
    if not pending(conn) or declined(conn):
        return None
    count = len(sheets(conn))
    return {"sheets": count, "version": viewer_page.PAGES_VERSION, "here": "computer"} if count else None


def accept(conn: sqlite3.Connection) -> None:
    """Redraw: this design is the library's from now on, so every page is drawn in it (a pass writes each again)."""
    kv_set(conn, DESIGN_KEY, str(viewer_page.PAGES_VERSION))
    kv_delete(conn, DECLINED_KEY)


def decline(conn: sqlite3.Connection) -> None:
    """Not now: the question isn't asked again for this design; the pages stay as they are."""
    kv_set(conn, DECLINED_KEY, str(viewer_page.PAGES_VERSION))
