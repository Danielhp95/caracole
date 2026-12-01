"""The header of the pages caracole serve writes itself (pages.py's, lookup_page.py's; the Guitar Pro page's is the sheet
viewer's, guitar_page.py, its library's name on its file's line): one line, the logo and the name, which lead home,
the library's name and its server's badge (library_name.py), the page's title after them and its links at the end. The
library page's bar (library_page.py) is the same line with its tabs. On a phone the mark alone leads home, and the
badge alone stays of the library's name (base.css's ``.top``, ``.libname``).

The standard library alone, as page_icon.py, whose ``mark`` it draws.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from caracole.page_icon import mark

if TYPE_CHECKING:
    from caracole.library_name import LibraryName

LIBRARY = '<a class="navlink" href="/">Library</a>'


def top(title: str, links: str = LIBRARY, *, library_name: LibraryName | None = None) -> str:
    """The header: ``links``, the page's links as markup (``navlink`` anchors); ``library_name``, the library the
    server shows, after caracole's."""
    return (
        '<header class="top">\n'
        f'  <a class="app" href="/">{mark()}<span class="word">caracole</span></a>\n'
        + (f"  {library_name.markup()}\n" if library_name is not None else "")
        + '  <span class="sep" aria-hidden="true">›</span>\n'
        f"  <h1>{_escape(title)}</h1>\n"
        '  <nav class="links" aria-label="Pages">' + links + "</nav>\n</header>\n"
    )


def _escape(text: str) -> str:
    from html import escape

    return escape(text, quote=True)
