"""The pages caracole serve writes itself: a song's match to pick, Remove's question, and what a request came to when it
is no page (an error, a refusal); versions_routes.py and harmonica_routes.py write theirs in the same frame (``page``).

One column on every screen, an × and the page's own name over it, drawn from the library page's parts (parts.py;
library_assets/base.css, tiles.css and page.css). They carry no script, and every text in them is escaped. The requests
are no page of their own: the library page's Requests tab draws them (feed.py, library_assets/requests.js).

The match (``review_page``) is a song in review's candidates, a tile each, on a page of its own, which a request that
ended in a review links to (its Pick the match); the library page's card has a picker of its own.

A request the server turns down is ``Refused``, which a route raises and app.py answers with ``message_page``, or, to a
page's script, as data.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from caracole import library_assets
from caracole.inline import sha256_source
from caracole.page_icon import LINK as PAGE_ICON
from caracole.web import parts
from caracole.web.parts import esc

if TYPE_CHECKING:
    from caracole.library_name import LibraryName

STYLESHEETS = ("base.css", "tiles.css", "page.css")  # library_assets/' files these pages inline, in this order
PAGE_STYLE = "".join(library_assets.read(name) for name in STYLESHEETS)

# No script; forms post only to the server; nothing else loads. The one image is the page's icon, inline
# (page_icon.py).
PAGE_CSP = (f"default-src 'none'; style-src {sha256_source(PAGE_STYLE)}; img-src data:; form-action 'self'; "
            "frame-ancestors 'none'; base-uri 'none'")


def page(title: str, body: str, *, heading: str | None = None, close: str = "/", head: str = "", main: str = "in",
         library_name: LibraryName | None = None) -> str:
    """A page of the server's own: ``title`` its tab's, ``heading`` what its head says ("" for nothing; ``title``
    unless given), ``close`` where its × leads. With ``library_name``, the library the server shows (library_name.py)
    is in the tab's title and its icon, and its badge, one that isn't the phone's own, at the head's end."""
    shown = library_name.title(title) if library_name is not None else f"{title} · caracole"
    icon = library_name.icon() if library_name is not None else PAGE_ICON
    named = title if heading is None else heading
    return (
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<meta name="color-scheme" content="light dark">\n<meta name="referrer" content="same-origin">\n'
        f"{head}{icon}<title>{esc(shown)}</title>\n<style>{PAGE_STYLE}</style>\n</head>\n<body>\n"
        '<div class="own">\n<header class="head">'
        f'<a class="close" href="{esc(close)}" aria-label="Close" title="Close">{parts.glyph("close")}</a>'
        + (f"<h1>{esc(named)}</h1>" if named else "")
        + (library_name.pill() if library_name is not None else "")
        + f'</header>\n<main class="{main}">\n{body}\n</main>\n</div>\n</body>\n</html>\n'
    )


REFRESH = 10  # seconds between reloads of a page that follows a request while it waits or runs (versions, harmonica)


# --- a song in review's match ---------------------------------------------------------------


@dataclass(frozen=True)
class Pick:
    """A song in review and its candidates (``library_page.review_choices``), for the page they are picked on; with
    ``search``, a song not found and what ``caracole search`` finds for it (none yet for the Requests tab,
    which links to them)."""

    song_id: int
    display: str
    title: str  # as the card shows it (normalize.clean_title)
    artist: str
    choices: Sequence[Mapping[str, Any]] = field(default_factory=tuple)
    search: bool = False
    identity: str = ""  # its key, sent beside its id, which another song may have once this one is removed


def review_page(pick: Pick, csrf: str, *, library_name: LibraryName | None = None) -> str:
    """Which of Ultimate Guitar's songs a song in review is, on a page of its own: a tile a candidate, whose press picks
    it and fetches its sheet, then "None of these" and "Stop asking", each posted to ``/review``. Or a song not found's,
    with what ``caracole search`` finds for it: nothing proposed those, so there is nothing to turn down. Its × leads to
    the song's card."""
    tiles = []
    for c in pick.choices:
        name, ref = f"{c.get('artist')} – {c.get('title')}", str(c.get("ref"))
        said = " · ".join(part for part in (str(c.get("artist")), _counted(str(c.get("tabs") or ""))) if part)
        get = (f'<button class="tile-get" type="submit" name="pick" value="{esc(ref)}" tabindex="-1" aria-hidden="true">'
               f'{parts.glyph("download")}</button>')
        tiles.append(parts.tile("sheet", str(c.get("title")), said,
                                parts.mark("UG", str(c.get("href") or ""), f"{name} on Ultimate Guitar, new tab") + get,
                                submit=("pick", ref)))
    held = f"{len(tiles)} on Ultimate Guitar"
    if pick.search:
        body = [parts.section("What comes closest", parts.tiles(*tiles), held=held),
                parts.lead("None matched closely. Tap one only if it's the song, and its sheet is fetched.")]
    else:
        body = [parts.section("Which one is it?", parts.tiles(*tiles), held=held),
                parts.lead("Tap the right one and its sheet is fetched."),
                parts.rows(parts.row("search", "None of these", "Keep looking for it each night", submit=("pick", "none")),
                           parts.row("stop", "Stop asking", "No sheet for this song", submit=("pick", "drop")))]
    shown = " ".join(str(c.get("ref")) for c in pick.choices)
    form = parts.form("/review", (("csrf", csrf), ("song", str(pick.song_id)), ("identity", pick.identity),
                                  ("shown", shown), ("fetch", "1")), *body)
    return page("Pick the match", parts.who(pick.artist, pick.title) + "\n" + form, close=f"/#song={pick.song_id}",
                library_name=library_name)


_COUNTED = {"Chords": ("chords", "{} chords"), "Tabs": ("1 tab", "{} tabs"),
            "Ukulele Chords": ("ukulele", "{} ukulele")}


def _counted(tabs: str) -> str:
    """A candidate's tabs per type ("Chords ×2 · Tabs ×1", library_page.py's), as its tile says them: "2 chords,
    1 tab"."""
    said = []
    for part in filter(None, tabs.split(" · ")):
        kind, _, n = part.rpartition(" ×")
        one, more = _COUNTED.get(kind, (f"1 {kind.lower()}", f"{{}} {kind.lower()}"))
        said.append(one if n == "1" else more.format(n))
    return ", ".join(said)


# --- a removal's question -------------------------------------------------------------------


def remove_page(display: str, artist: str, title: str, song_id: int, key: str, csrf: str, goes: list[str],
                stays: list[str], notes: list[str], *, waiting: int = 0, back: str = "", library: str = "/",
                library_name: LibraryName | None = None) -> str:
    """Whether to remove a song, with what goes and what stays (``removal.describe``); the form confirms it.
    Both answers go back to ``library``, the library page as it was left: ``back``, its address after #,
    goes along with the form."""
    said = [parts.who(artist, title)]
    if goes:
        said.append(parts.section("What goes", parts.rows(*(parts.row("trash", line, cls="plain") for line in goes))))
    if stays:
        said.append(parts.section("What stays", parts.rows(*(parts.row("check", line, cls="plain") for line in stays))))
    said += [parts.lead(note) for note in notes]
    if waiting:
        said.append(parts.lead(f"{waiting} request{'s' if waiting != 1 else ''} go{'es' if waiting == 1 else ''} first."))
    fields = (("csrf", csrf), ("song", str(song_id)), ("key", key), ("confirm", "1"), *((("back", back),) if back else ()))
    said.append(parts.form("/remove", fields, '<div class="wides">' + parts.wide("Remove it", "trash", cls="danger")
                           + parts.wide("Keep it", href=library, cls="second") + "</div>"))
    return page(f"Remove {display}?", "\n".join(said), heading="Remove this song?", close=library,
                library_name=library_name)


# --- a message ----------------------------------------------------------------------------


class Refused(Exception):
    """A request the server turns down: its status, a title and a sentence or two, said on ``message_page``; ``link``, an
    address and its words, a better place to go than the library."""

    def __init__(self, status: int, title: str, message: str, link: tuple[str, str] | None = None):
        super().__init__(message)
        self.status, self.title, self.message, self.link = status, title, message, link


def message_page(title: str, message: str, *, link: tuple[str, str] | None = None,
                 library_name: LibraryName | None = None) -> str:
    """What a request came to, said plainly in the middle of the page, and where to go: ``link``, a sheet it leads to
    (its address and its words), then back to the library."""
    home = parts.wide("Back to your library", href="/", cls="second" if link else "")
    goes = (parts.wide(link[1], "sheet", href=link[0]) if link else "") + home
    body = (f'<span class="msg-ico">{parts.glyph("sheet" if link else "info")}</span>\n<h1>{esc(title)}</h1>\n'
            f'<p>{esc(message)}</p>\n<div class="wides">{goes}</div>')
    return page(title, body, heading="", main="in msg", library_name=library_name)
