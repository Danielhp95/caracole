"""The Guitar Pro page caracole serve writes for a song's Guitar Pro file (guitar_routes.py): the file drawn and
played in the browser by alphaTab (alphatab.py).

At its top, a header as the sheet viewer's: a ‹ back to the song in the library (``/#song=<id>``), the song's title, its
artist and the file it shows on one line (the artist cut short where it is too long, never the file; no library's name,
which the tab's title and icon say), and at its right the sheet viewer as an icon (when the song has one). Then the
score, in the page's light or dark colours, which scrolls above one bar at the foot in the sheet viewer's form
(``#gp-foot``), six tools, an icon over a word each: Play (Pause while it plays: the viewer's own icons in the accent's
disc), Tempo (its value, "100%", over its word: the slider, 50 to 125 %, alphaTab's ``playbackSpeed``, with the word
"Tempo" beside it and what it comes to, "96 bpm · 100%": the bpm of the bar the cursor is in, the % alone for a text tab
whose tempo neither it nor its song's sheet states; under it Count-in and Metronome, which guitar.js adds), Tracks, Loop
(guitar.js adds it: Off, Song or Bars, from one bar to another, or a mouse's drag across the score), View (Tab only or
Score and tab: tab only from the start on a screen under 600 px wide, where the tab is drawn at 0.8 of its size, three
or four bars a line on a phone) and More, which opens Settings (``#gp-settings``, the chord sheet's: under 1200 px a
sheet at the foot, from 1200 px a panel 400 px wide over the bar's right end, opening over the tab, never growing the
bar): Text, the tab's size (A−, the size, A+: 75 to 200 % of the size the page draws it at) and the theme (Auto, Light,
Dark), and File, the file itself (a download or a text tab's "Text") and Back to the start. The choices are kept in the
page's address (``#size=125``, none at 100; ``#theme=light`` or ``dark``, none for Auto; ``countin=1`` and
``metronome=1`` while on), the sandbox having no storage; the theme is set before the body is drawn by the head's one
script (``THEME_HEAD``), and the Sheet icon carries it back to the sheet, with the screen's minutes (``awake``) the
sheet's link brought. The score's tracks (guitar.js: the one it opens on, and how to show several; none for a score of
one track, whose Tracks is hidden) are a chip each, a button that shows the track, pressed while it is shown, with a
speaker on it that mutes it, and its instrument ("6 strings"); from 1200 px wide (the viewer's wide break) the bar is
one row holding the chips (scrolling sideways in their own box) and the slider itself, and below it Tracks opens a sheet
of every track (a modal ``<dialog>`` at the bottom: a tick to show it, several at once, its name and kind, and its
speaker to mute it at once; the score is drawn once, when the sheet closes by Done, a tap outside, Escape or Back). Play
scrolls nothing: playing, the page moves only to bring the bar played back above the foot (guitar.js ``follow``). Every
target is 44 px each way at the least.

The page holds the file's bytes (base64, in a ``<script type="application/octet-stream">`` block, which nothing runs),
its stylesheet (base.css, theme.css, then guitar.css) and its scripts (``THEME_HEAD`` in its head, then textab.js and guitar.js),
and loads one thing: alphaTab's bundle, from caracole serve (``alphatab.ASSETS``), checked by its hash. Its policy
(``policy``) is that and nothing else: the bundle and the page's three scripts by their hashes, its stylesheet, the
empty one that keeps alphaTab from adding its shared rules (``SHARED_STUB``) and the one alphaTab adds for its font, by
theirs; fonts from ``data:`` URIs alone (the music font is one), a worker from a ``blob:`` alone (alphaTab's
synthesizer, guitar.js), an image from a ``data:`` URI alone (the page's icon, page_icon.py); no connection, no form, no
base. It is served in a sandbox (``sandbox allow-scripts``): an origin of its own, with no cookie and no way to ask
caracole serve for anything but the bundle, which caracole serve answers to any origin.

A text tab caracole keeps (``tab.txt``, ``gametab-N.txt``: ``build_page(kind="text")``) has the same page and
scripts: its bytes are marked ``data-kind="text"``, and guitar.js reads them with textab.js into alphaTex, which
alphaTab draws and plays, the tab as written beneath (guitar.js), at the song's tempo when a sheet of it states one
and the tab none (``data-tempo``). Settings' File is "Text", the file itself, which opens in the browser (a ``.txt``
is served inline), and its words where JavaScript is off say so.
"""

from __future__ import annotations

import base64
from functools import lru_cache
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import quote

from caracole.inline import sha256_source
from caracole.library_assets import BASE_STYLE
from caracole.page_icon import LINK as PAGE_ICON
from caracole.web.alphatab import AlphaTab

if TYPE_CHECKING:
    from caracole.library_name import LibraryName

HERE = Path(__file__).resolve().parent
# The stylesheet named alphaTabStyle, whose being there keeps alphaTab from adding its own shared rules (they are in
# guitar.css).
SHARED_STUB = "/* alphaTab's shared rules are in the page's stylesheet */"
# The head's one script, before the body is drawn: the theme the address names (``#theme=light`` or ``dark``) on
# ``<html data-theme>``, none for Auto (the system's). A constant, not a file, so the phone copies nothing more.
THEME_HEAD = ('(()=>{try{const t=new URLSearchParams(location.hash.slice(1)).get("theme");'
              'if(t==="light"||t==="dark")document.documentElement.dataset.theme=t;}catch(e){}})();')


@lru_cache(maxsize=1)
def theme_style() -> str:
    """theme.css, base.css's two palettes for the theme ``THEME_HEAD`` sets (the tuner's page has them too)."""
    return (HERE / "theme.css").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def style() -> str:
    return BASE_STYLE + theme_style() + (HERE / "guitar.css").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def script() -> str:
    return (HERE / "guitar.js").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def textab() -> str:
    """textab.js, the converter that reads a text tab into alphaTex in the page (``window.caracoleTextab``)."""
    return (HERE / "textab.js").read_text(encoding="utf-8")


def policy(at: AlphaTab) -> str:
    """The page's Content-Security-Policy, without the sandbox and ``frame-ancestors``, which the route adds."""
    return (
        f"default-src 'none'; script-src {at.script_source} {sha256_source(THEME_HEAD)} {sha256_source(textab())} "
        f"{sha256_source(script())}; "
        f"style-src {sha256_source(style())} {sha256_source(SHARED_STUB)} {at.font_face}; "
        "img-src data:; font-src data:; worker-src blob:; base-uri 'none'; form-action 'none'"
    )


def build_page(*, title: str, artist: str, song_id: int, path: str, label: str, data: bytes, at: AlphaTab,
               sheet: str | None = None, library_name: LibraryName | None = None, kind: str = "gp",
               tempo: int | None = None) -> str:
    """The page for the Guitar Pro file at ``path`` (its library path, ``label`` naming it: "Guitar Pro 1"), of the
    song ``song_id`` (``title`` by ``artist``), its bytes ``data``; ``sheet``, the library path of the song's sheet
    viewer, when it has one; ``library_name``, the library the server shows (library_name.py), in its tab's title
    and icon alone.
    ``kind`` "text": a text tab's page (``data-kind="text"`` on the bytes, which guitar.js converts with textab.js;
    Settings' File "Text", which opens the text, and its own words where JavaScript is off). ``tempo``, the song's tempo
    its sheets state (guitar_routes.py ``song_tempo``), as ``data-tempo="N"`` on the bytes, which guitar.js hands
    textab.js for a tab that states none; the page is the same without it."""
    text = kind == "text"
    href = "/" + quote(path)
    # The head's one action, the sheet viewer as an icon, where the song has one (More is in the bar).
    acts = ""
    if sheet:
        acts = ('<nav class="gp-acts" aria-label="This song">\n'
                f'<a class="gp-icon gp-sheet" href="/{escape(quote(sheet))}" aria-label="Sheet" title="Sheet">'
                f"{SHEET_GLYPH}</a>\n</nav>\n")
    file_link = (f'<a class="gp-menu-item" id="gp-file" href="{escape(href)}">Text</a>' if text else
                 f'<a class="gp-menu-item" id="gp-file" href="{escape(href)}" download>Download</a>')
    noscript = ("Turn on JavaScript to hear the tab, or open it as text." if text else
                "Turn on JavaScript to see and hear the tab, or download the file.")
    name = path.rsplit("/", 1)[-1]
    # The artist and the file, one "·" between them (none without an artist), on one line: no library's name, which
    # the tab's title and icon say.
    sub_line = (f'<span class="by">{escape(artist)}</span><span class="sep" aria-hidden="true">·</span>'
                if artist else "") + f'<span class="file" title="{escape(name, quote=True)}">{escape(label)}</span>'
    return "".join((
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<meta name="color-scheme" content="light dark">\n<meta name="referrer" content="same-origin">\n',
        library_name.icon() if library_name is not None else PAGE_ICON,
        f"<title>{escape(library_name.title(f'{title} · {label}') if library_name else f'{title} · {label} · caracole')}"
        "</title>\n",
        f"<style>{style()}</style>\n",
        f'<style id="alphaTabStyle">{SHARED_STUB}</style>\n',
        f"<script>{THEME_HEAD}</script>\n",
        '</head>\n<body>\n<div class="page gp">\n',
        '<header class="gp-head">\n',
        f'<a class="gp-back" href="/#song={song_id}" aria-label="Back to the song" title="Back to the song">‹</a>\n',
        f'<div class="gp-titles"><h1>{escape(title)}</h1>\n<p class="gp-sub">{sub_line}</p></div>\n',
        acts,
        "</header>\n",
        '<p class="gp-status" id="gp-status" role="status">Loading alphaTab</p>\n',
        '<div class="score" id="score"></div>\n',
        f'<noscript><p class="gp-status">{noscript}</p></noscript>\n',
        _FOOT_HEAD, file_link, _FOOT_TAIL,
        "</div>\n",
        f'<script type="application/octet-stream" id="gp"{' data-kind="text"' if text else ""}'
        f'{f' data-tempo="{tempo}"' if tempo is not None else ""}>'
        f'{base64.b64encode(data).decode("ascii")}</script>\n',
        f'<script src="{escape(at.href)}" integrity="{escape(at.integrity)}" crossorigin="anonymous"></script>\n',
        f"<script>{textab()}</script>\n<script>{script()}</script>\n</body>\n</html>\n",
    ))


# The header's icon, drawn in the text's colour (guitar.css .gp-icon svg): the sheet, a page with its corner folded
# and a note on it (the library's sheet glyph, rows.js).
SHEET_GLYPH = ('<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M14 2.5H6.5A1.5 1.5 0 0 0 5 4v16'
               'a1.5 1.5 0 0 0 1.5 1.5h11A1.5 1.5 0 0 0 19 20V7.5z"/><path d="M14 2.5v5h5"/><path d="M8.7 17a1.8 1.8 0 1 0 '
               '3.6 0a1.8 1.8 0 1 0-3.6 0"/><path d="M12.3 17v-6.2l2.7.9"/></svg>')


# Tab only or Score and tab, in View (the one place it is).
_VIEW = """<fieldset class="view" id="view"><legend class="gp-menu-head">Show</legend>
<label><input type="radio" name="view" value="tab"><span>Tab only</span></label>
<label><input type="radio" name="view" value="score"><span>Score and tab</span></label></fieldset>
"""

# The bar at the foot, in the sheet viewer's form (viewer.css .bar): five tools, an icon over a word each. Play (Pause
# while it plays: the viewer's own icons in the accent's disc); Tempo, its value over its word, which opens the
# slider, its word "Tempo" (which names it) and what it comes to, "96 bpm · 100%" (from 1200 px the slider is in the
# bar itself); the tracks' chips (guitar.js fills them; shown from 1200 px) and Tracks, the tool that opens their
# sheet below it; View, Tab only or Score and tab; More, which opens Settings: Text, the tab's size (``#smaller``,
# ``#size-now``, ``#bigger``) and the theme (``#theme``), then File, the file (``file_link``, written between the two
# halves) and Back to the start.
_FOOT_HEAD = """<div class="gp-foot" id="gp-foot" role="region" aria-label="Player">
<div class="gp-foot-in">
<button type="button" class="gp-tool gp-play" id="play" title="Play" disabled><span class="gp-disc"><svg class="i-play" viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 2.4v11.2c0 .6.7 1 1.2.6l8.8-5.6a.7.7 0 0 0 0-1.2L5.7 1.8c-.5-.4-1.2 0-1.2.6z"/></svg><svg class="i-pause" viewBox="0 0 16 16" aria-hidden="true"><rect x="3" y="2" width="3.6" height="12" rx="1"/><rect x="9.4" y="2" width="3.6" height="12" rx="1"/></svg></span><span class="gp-w">Play</span></button>
<div class="gp-tempo" id="tempo-box">
<button type="button" class="gp-tool" id="tempo-open" title="Tempo: 100%" aria-expanded="false" aria-controls="tempo-panel"><span class="gp-val" id="tempo-val" aria-hidden="true">100%</span><span class="gp-w">Tempo</span></button>
<div class="gp-panel" id="tempo-panel"><label class="tempo" for="tempo"><span class="gp-tempo-w" id="tempo-w">Tempo</span><input type="range" id="tempo" min="50" max="125" step="5" value="100" title="Tempo" aria-labelledby="tempo-w">
<output id="tempo-now" for="tempo"><span id="tempo-bpm"></span><span id="tempo-pct">100%</span></output></label></div>
</div>
<div class="gp-tracks" id="tracks" role="group" aria-label="Tracks" hidden></div>
<button type="button" class="gp-tool" id="tracks-open" aria-haspopup="dialog" aria-expanded="false" aria-controls="tracks-sheet" hidden><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 3.25h12v1.5H2zM2 7.25h12v1.5H2zM2 11.25h12v1.5H2z"/></svg><span class="gp-w">Tracks</span></button>
<details class="gp-pop" id="gp-view"><summary class="gp-tool"><svg viewBox="0 0 16 16" aria-hidden="true"><path fill-rule="evenodd" d="M3 1.5h10A1.5 1.5 0 0 1 14.5 3v10a1.5 1.5 0 0 1-1.5 1.5H3A1.5 1.5 0 0 1 1.5 13V3A1.5 1.5 0 0 1 3 1.5zM3 3v10h10V3zM4.5 5h7v1h-7zm0 2.5h7v1h-7zm0 2.5h7v1h-7z"/></svg><span class="gp-w">View</span></summary>
<div class="gp-menu">
""" + _VIEW + """</div></details>
<details class="gp-pop gp-more" id="gp-more"><summary class="gp-tool"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="2.5" cy="8" r="1.6"/><circle cx="8" cy="8" r="1.6"/><circle cx="13.5" cy="8" r="1.6"/></svg><span class="gp-w">More</span></summary>
<section class="gp-settings" id="gp-settings" aria-labelledby="gp-settings-title">
<header class="gp-settings-head"><h2 id="gp-settings-title">Settings</h2><button type="button" class="gp-x" id="gp-settings-x" aria-label="Close" title="Close">×</button></header>
<div class="gp-set" role="group" aria-labelledby="gp-set-text"><h3 class="gp-set-head" id="gp-set-text">Text</h3><div class="gp-text-line">
<span class="gp-size" role="group" aria-label="Tab size"><button type="button" id="smaller" aria-label="Smaller tab" aria-disabled="false">A−</button><output id="size-now">100%</output><button type="button" id="bigger" aria-label="Bigger tab" aria-disabled="false">A+</button></span>
<span class="gp-seg" id="theme" role="group" aria-label="Theme"><button type="button" id="theme-auto" aria-pressed="true">Auto</button><button type="button" id="theme-light" aria-pressed="false">Light</button><button type="button" id="theme-dark" aria-pressed="false">Dark</button></span>
</div></div>
<div class="gp-set" role="group" aria-labelledby="gp-set-file"><h3 class="gp-set-head" id="gp-set-file">File</h3>
"""
_FOOT_TAIL = """
<button type="button" class="gp-menu-item" id="stop" disabled>Back to the start</button>
</div>
</section></details>
</div>
</div>
"""
