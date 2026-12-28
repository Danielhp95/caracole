"""The parts of the pages caracole serve writes itself (pages.py), as markup: the library page's tiles, rows and
buttons, drawn from the stylesheet and the glyphs a song's card is (library_assets/tiles.css, page.css; rows.js's
``GLYPHS``), for a page with no script. Every text and address given is escaped here; what is markup already says so.

The phone's are its Parts.kt, which writes the same bytes (tests/test_conformance_choices.py and _review.py hold both to
it) and reads the glyphs from message.json.
"""

from __future__ import annotations

from collections.abc import Iterable
from html import escape

# The glyphs these pages draw, each the paths of a stroke on a 24-unit grid. The library page's own are rows.js's
# GLYPHS, path for path (tests/test_web_parts.py); the last five are drawn on these pages alone.
GLYPHS: dict[str, tuple[str, ...]] = {
    "sheet": ("M14 2.5H6.5A1.5 1.5 0 0 0 5 4v16a1.5 1.5 0 0 0 1.5 1.5h11A1.5 1.5 0 0 0 19 20V7.5z", "M14 2.5v5h5",
              "M8.7 17a1.8 1.8 0 1 0 3.6 0a1.8 1.8 0 1 0-3.6 0", "M12.3 17v-6.2l2.7.9"),
    "guitarpro": ("M14 2.5H6.5A1.5 1.5 0 0 0 5 4v16a1.5 1.5 0 0 0 1.5 1.5h11A1.5 1.5 0 0 0 19 20V7.5z", "M14 2.5v5h5",
                  "M9.8 9.5v7l5.5-3.5z"),
    "tab": ("M4 4v16", "M7 5h1.6M11 5h1.6M15 5h1.6M19 5h1.6", "M7 9.67h1.6M18.4 9.67h1.6",
            "M13.2 7.8a1.2 1.9 0 1 0 0 3.8a1.2 1.9 0 1 0 0-3.8", "M7 14.33h1.6M11 14.33h1.6M15 14.33h1.6M19 14.33h1.6",
            "M7 19h1.6M11 19h1.6M15 19h1.6M19 19h1.6"),
    "gametab": ("M7.5 7h9a4.5 4.5 0 0 1 4.4 3.6l1 5.1a2.6 2.6 0 0 1-4.5 2.2L15.5 16h-7l-1.9 1.9a2.6 2.6 0 0 1-4.5-2.2"
                "l1-5.1A4.5 4.5 0 0 1 7.5 7z", "M8 10v4M6 12h4", "M15.5 11v.01M17.5 13v.01"),
    "ukulele": ("M3.8 15a5.2 5.2 0 1 0 10.4 0a5.2 5.2 0 1 0-10.4 0", "M7.7 15a1.3 1.3 0 1 0 2.6 0a1.3 1.3 0 1 0-2.6 0",
                "M13 11l7-7", "M18.5 2.5l3 3"),
    "harmonica": ("M4 7h16a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2z", "M2 10h20M2 14h20",
                  "M6 10v4M10 10v4M14 10v4M18 10v4"),
    "download": ("M12 3.5v11", "M7.5 10l4.5 4.5 4.5-4.5", "M4.5 20h15"),
    "away": ("M8 16l8.5-8.5", "M9.5 7.5h7v7"),
    "search": ("M4 10.5a6.5 6.5 0 1 0 13 0a6.5 6.5 0 1 0-13 0", "M15.5 15.5l5 5"),
    "undo": ("M9 7L4.5 11.5 9 16", "M5 11.5h9a5 5 0 0 1 0 10h-3"),
    "trash": ("M4 6.5h16", "M9.5 6.5v-2a1 1 0 0 1 1-1h3a1 1 0 0 1 1 1v2",
              "M6 6.5l1 13a1.5 1.5 0 0 0 1.5 1.5h7a1.5 1.5 0 0 0 1.5-1.5l1-13", "M10 10.5v6.5M14 10.5v6.5"),
    "info": ("M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0", "M12 11v5.5", "M12 7.5v.01"),
    "check": ("M5 12.5l4.5 4.5L19 7.5",),
    "close": ("M6 6l12 12M18 6L6 18",),
    "play": ("M8 5.5v13l10.5-6.5z",),
    "clock": ("M3.5 12a8.5 8.5 0 1 0 17 0a8.5 8.5 0 1 0-17 0", "M12 7.5V12l3 2"),
    "right": ("M9 6l6 6-6 6",),  # a tile or a row that leads somewhere
    "pencil": ("M4 20h4L19 9l-4-4L4 16z", "M13 7l4 4"),
    "stop": ("M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0", "M5.7 5.7l12.6 12.6"),
    "person": ("M7.8 8.3a4.2 4.2 0 1 0 8.4 0a4.2 4.2 0 1 0-8.4 0", "M4 21c.6-4 3.8-6 8-6s7.4 2 8 6"),
    "note": ("M9 18V6l10-2v12", "M3.8 18a2.6 2.2 0 1 0 5.2 0a2.6 2.2 0 1 0-5.2 0",
             "M13.8 16a2.6 2.2 0 1 0 5.2 0a2.6 2.2 0 1 0-5.2 0"),
}


def glyph(name: str) -> str:
    """A glyph as inline SVG, a text's height unless the stylesheet sizes it, unheard: the words beside it say it."""
    return (f'<svg class="glyph glyph-{name}" viewBox="0 0 24 24" width="1em" height="1em" fill="none" '
            'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" focusable="false" '
            'aria-hidden="true">' + "".join(f'<path d="{d}"></path>' for d in GLYPHS[name]) + "</svg>")


def esc(text: str) -> str:
    return escape(text, quote=True)


def who(artist: str, title: str) -> str:
    """Whose song the page is about: its artist in small capitals over its title."""
    return f'<div class="who"><p class="who-by">{esc(artist)}</p><h2>{esc(title)}</h2></div>'


def lead(text: str) -> str:
    """A sentence of the page's own, muted."""
    return f'<p class="lead">{esc(text)}</p>'


def section(heading: str, *body: str, held: str = "") -> str:
    """A heading over what is in it (markup), ``held`` at the heading's end: "2 on Ultimate Guitar"."""
    held = f'<span class="versions-held">{esc(held)}</span>' if held else ""
    return (f'<section class="card-sect"><div class="versions-head"><p class="card-label">{esc(heading)}</p>{held}'
            "</div>" + "".join(body) + "</section>")


def tiles(*each: str) -> str:
    return '<div class="tiles">' + "".join(each) + "</div>"


def tile(ico: str, name: str, said: str = "", end: str = "", *, href: str = "", submit: tuple[str, str] | None = None,
         cls: str = "") -> str:
    """A thing the song has, as its card draws it: a glyph in a square, its name over a muted line, and ``end``
    (markup) after them. It is a link to ``href``, or a button of the form it is in that sends ``submit``, a name and
    its value; else it opens nothing."""
    words = (f'<span class="tile-ico">{glyph(ico)}</span><span class="tile-words"><span class="tile-name">{esc(name)}'
             "</span>" + (f'<span class="tile-from">{esc(said)}</span>' if said else "") + "</span>")
    if href:
        opens = f'<a class="tile-open" href="{esc(href)}">{words}</a>'
    elif submit is not None:
        opens = (f'<button class="tile-open" type="submit" name="{esc(submit[0])}" value="{esc(submit[1])}">{words}'
                 "</button>")
    else:
        opens = f'<div class="tile-open">{words}</div>'
    return f'<div class="tile{" " + cls if cls else ""}">{opens}{end}</div>'


def mark(letters: str, href: str = "", label: str = "") -> str:
    """The site a tile's thing is from, its letters in a square: with ``href``, a link to its page there in a new tab,
    named ``label``."""
    badge = f'<span class="source letters">{esc(letters)}</span>'
    if href.startswith(("https://", "http://")):
        return (f'<a class="tile-source" href="{esc(href)}" target="_blank" rel="noopener noreferrer" '
                f'aria-label="{esc(label)}" title="{esc(label)}">{badge}</a>')
    return f'<span class="tile-source">{badge}</span>'


def to() -> str:
    """The › at the end of a tile that opens a page."""
    return f'<span class="tile-to">{glyph("right")}</span>'


def state(words: str) -> str:
    """What a tile is now, at its end, ticked: "✓ Now", "✓ Default"."""
    return f'<span class="tile-state">{glyph("check")}{esc(words)}</span>'


def bar() -> str:
    """The bar along a tile's foot while its request runs: how far is not known, so it only moves."""
    return '<span class="bar" aria-hidden="true"></span>'


def rows(*each: str) -> str:
    return '<div class="card-rows">' + "".join(each) + "</div>"


def row(ico: str, name: str, said: str = "", *, href: str = "", submit: tuple[str, str] | None = None,
        cls: str = "") -> str:
    """A row of a box: a glyph, its name over a muted line, › at its end where it leads somewhere (a link to ``href``,
    or a button of its form that sends ``submit``)."""
    words = (f'<span class="row-ico">{glyph(ico)}</span><span class="row-name">{esc(name)}'
             + (f"<small>{esc(said)}</small>" if said else "") + "</span>")
    cls = f"card-row{' ' + cls if cls else ''}"
    if href:
        return f'<a class="{cls}" href="{esc(href)}">{words}{to()}</a>'
    if submit is not None:
        return (f'<button class="{cls}" type="submit" name="{esc(submit[0])}" value="{esc(submit[1])}">{words}{to()}'
                "</button>")
    return f'<div class="{cls} still">{words}</div>'


def wide(words: str, ico: str = "", *, href: str = "", cls: str = "") -> str:
    """A button as wide as the page, filled with the accent, or raised with ``cls`` "second", red with "danger": a link
    to ``href``, else its form's."""
    inner = (glyph(ico) if ico else "") + esc(words)
    cls = f"wide{' ' + cls if cls else ''}"
    if href:
        return f'<a class="{cls}" href="{esc(href)}">{inner}</a>'
    return f'<button class="{cls}" type="submit">{inner}</button>'


def form(action: str, fields: Iterable[tuple[str, str]], *body: str) -> str:
    """A form posted to ``action`` with ``fields``, hidden, and its ``body`` (markup)."""
    hidden = "".join(f'<input type="hidden" name="{esc(name)}" value="{esc(value)}">' for name, value in fields)
    return f'<form method="post" action="{esc(action)}">{hidden}' + "".join(body) + "</form>"


def stopped(state: str, last: str, output: str) -> str:
    """The box of a request that never came to its end: failed, with the last thing it said (``last``), taken out of the
    queue, or stopped by the server's own restart (jobs.py's states); it leads to ``output``, what it printed. "" for
    any other state."""
    if state == "failed":
        return rows(row("info", "It didn't work", last or "See what it did", href=output, cls="failed"))
    if state == "cancelled":
        return rows(row("info", "Cancelled", "It never ran"))
    if state == "interrupted":
        return rows(row("info", "Interrupted", "caracole stopped part-way", href=output))
    return ""
