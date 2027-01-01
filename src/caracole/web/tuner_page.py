"""The tuner caracole serve serves at /tuner (tuner_routes.py): a chromatic tuner that hears the device's microphone in
the browser.

One page with nothing of the library in it but its name, in its tab's title: a ‹ back to the sheet it was opened from, the
sheet's tuning as words beside it, and the note heard with which way it is off, in words, and how far, on a chart the
sound goes up and down in (the owner's ask of 2027-01-01, as F-Droid's Tuner draws it; none of its code is here). A is
440 Hz, always: the owner's word of 2026-12-31 ("don't even allow for other frequencies"). tuner.html is its markup,
tuner.css its look (after the style caracole serve's own pages share, pages.PAGE_STYLE, and theme.css), tuner_pitch.js
what it hears (numbers alone) and tuner.js the rest: the microphone, asked for as the page opens, closed as it is hidden
or left and after 2 minutes with no note, and each way it can't be had said as those pages say a message. Nothing is
recorded, kept or sent.

It is no part of a sheet because a sheet is served in a sandbox, an origin of its own, which no browser gives the
microphone: this page is at caracole's own origin, in none. So it holds nothing another site wrote, and what the sheet
hands it comes in its address's fragment, which reaches no server and which tuner.js takes as text: ``from``, the
sheet's address with its choices (followed only within caracole's own origin), ``tuning``, and ``theme`` (``light`` or
``dark``: guitar_page.THEME_HEAD).

Its policy runs its three scripts and its stylesheet by their hashes, shows a ``data:`` image (the icon) and loads
nothing. The phone's server answers the same page (TunerPage.kt; vectors/web/tuner.jsonl).
"""

from __future__ import annotations

from functools import lru_cache
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING

from caracole.inline import sha256_source
from caracole.web.guitar_page import THEME_HEAD, theme_style
from caracole.web.pages import PAGE_STYLE

if TYPE_CHECKING:
    from caracole.library_name import LibraryName

HERE = Path(__file__).resolve().parent


@lru_cache(maxsize=4)
def _read(name: str) -> str:
    return (HERE / name).read_text(encoding="utf-8")


def style() -> str:
    return PAGE_STYLE + theme_style() + _read("tuner.css")


def scripts() -> tuple[str, str]:
    """tuner_pitch.js, what it hears, and tuner.js, the page."""
    return _read("tuner_pitch.js"), _read("tuner.js")


def policy() -> str:
    """The page's Content-Security-Policy, without ``frame-ancestors``, which the route adds."""
    allowed = " ".join(sha256_source(script) for script in (THEME_HEAD, *scripts()))
    return (f"default-src 'none'; script-src {allowed}; style-src {sha256_source(style())}; img-src data:; "
            "base-uri 'none'; form-action 'none'")


def build_page(library_name: LibraryName) -> str:
    """The page, for the library ``library_name`` names. Its title goes in last: a library may be called anything."""
    pitch, script = scripts()
    return (_read("tuner.html").replace("__ICON__", library_name.icon()).replace("__STYLE__", style())
            .replace("__THEME__", THEME_HEAD).replace("__PITCH__", pitch).replace("__SCRIPT__", script)
            .replace("__TITLE__", escape(library_name.title("Tuner"))))
