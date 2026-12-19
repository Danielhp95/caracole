"""The README's screenshots, taken again: a demo library of public-domain songs, served, and photographed.

Run it from the repository's root, in the dev shell (chordpro, the PDF fonts, alphaTab and Python's packages), with
Chromium on PATH, and with poppler's ``pdftoppm`` (the PDF page) and ``oxipng`` (smaller files) from nixpkgs::

    nix shell nixpkgs#poppler-utils nixpkgs#oxipng -c nix develop -c python docs/screenshots/make.py

It writes the pictures here, in docs/screenshots/, over the ones there; ``--serve`` builds the library and serves it
until Ctrl-C instead, to look around in a browser of your own (``--port``, 8740 by default).

Nothing here goes on the network. The songs are traditional or long out of copyright, and their chord charts are
written by hand in Ultimate Guitar's markup (tests/helpers/demo_library.py); the library is built in a temporary
folder the way the nightly run leaves one, with caracole's own functions (the test suite's helpers where a test
builds the same thing): wanted.txt synced, each chart kept as a fetched sheet is (``sheet.txt``, ``sheet.json``),
Ultimate Guitar's index read from a sitemap written there (as ``caracole index build --from`` reads one), a Guitar
Pro file kept as a download from gtptabs.com is (Greensleeves' melody and chords in alphaTex, exported by alphaTab
itself), every sheet and the songbook rendered by the real chordpro, and the pages written. Then caracole serve's
own app answers on a free port of 127.0.0.1, its queue never started (no job runs, no command, no request), and the
LaCuerda search the pages send by themselves off (``WebApp(searches_lacuerda=False)``), its pages badged Demo
(``WebApp(badge="Demo")``, as ``caracole serve --label Demo`` badges them: library_name.py), and a headless Chromium,
which resolves no host name (tests/helpers/browser.py), takes each picture at twice its CSS size.
"""

from __future__ import annotations

import argparse
import base64
import json
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(REPO / "src"), str(REPO / "tests")]

SCALE = 2  # device pixels per CSS pixel

# The library: tests/helpers/demo_library.py, which the test suite's page checks and screenshots build too.
from helpers.demo_library import SONGBOOK, build, serve  # noqa: E402


# --- the pictures -----------------------------------------------------------------------------------------------

DESKTOP = (1280, 800, False)  # width, height in CSS pixels, a phone's screen
SHORTER = (1280, 790, False)  # the foot's PDF button under the bar, beside the rail on its Harmony tab
PHONE = (390, 844, True)
TALL = (1280, 960, False)  # the Sites tab's whole table, grouped by what each site gives
SETTLED = ("document.readyState === 'complete' && document.fonts.status === 'loaded'"
           " && document.getAnimations().every((a) => a.playState !== 'running')")


def named(selector: str, starts: str, as_id: str) -> str:
    """JavaScript that gives the first element ``selector`` finds whose text starts with ``starts`` the id
    ``as_id``, to click it by; true once it has."""
    return (f"(() => {{ const e = [...document.querySelectorAll({json.dumps(selector)})]"
            f".find((e) => e.textContent.trim().startsWith({json.dumps(starts)}));"
            f" if (e) e.id = {json.dumps(as_id)}; return Boolean(e); }})()")


def below(selector: str, margin: int = 24) -> str:
    """JavaScript for a clip of the page's whole width, from its top to ``margin`` below what ``selector`` finds."""
    return (f"(() => {{ const r = document.querySelector({json.dumps(selector)}).getBoundingClientRect();"
            f" return [0, 0, innerWidth, Math.ceil(r.bottom + scrollY) + {margin}]; }})()")


# Each picture: its file's name, its address on the server, the screen, then what is done before it is taken, in
# order ("wait" an expression, "click" a selector, "type" text into the focused field, "js" an expression), and
# its clip (JavaScript for [x, y, width, height] in CSS pixels, within the screen; None: the screen whole). The last
# "wait" must still hold once the picture is taken, or the script stops: a picture that missed it is never written.
SHOTS = (
    ("library", "#q=traditional&all=1", DESKTOP, (  # the sites' results for "traditional": your songs first
        ("wait", named("#found button", "+ ", "more")),
        ("click", "#more"),
        ("wait", "document.querySelectorAll('#found .groups section.artist .line').length >= 7"),
        ("js", "document.activeElement.blur()"),
    ), below("#found .groups", 12)),
    ("sheet", "Traditional/Greensleeves/sheet.html", DESKTOP, (
        ("wait", "document.querySelector('#sheet .c') !== null"),
        ("click", "#more"),
        ("wait", "!document.getElementById('panel').hidden"),
        ("js", "document.activeElement.blur()"),
    ), None),
    ("harmony", "Frederic%20Weatherly/Danny%20Boy/sheet.html#nm=both", SHORTER, (
        ("wait", "document.querySelector('#sheet .c') !== null"),
        ("js", "(() => { const s = document.getElementById('necks-showing'); s.value = 'harmony'; s.dispatchEvent(new Event('change', {bubbles: true})); })()"),
        ("wait", "document.querySelector('#harmony .prog') !== null"),
        ("js", "document.activeElement.blur()"),
    ), None),
    ("phone-chord", "Traditional/Scarborough%20Fair/sheet.html", PHONE, (
        ("wait", "document.querySelectorAll('#sheet .c').length > 1"),
        ("js", "document.querySelectorAll('#sheet .c')[1].id = 'tapped'"),  # the first line's G
        ("click", "#tapped"),
        ("wait", "!document.getElementById('card').hidden"),
        ("js", "scrollTo(0, 0)"),
    ), None),
    ("phone-pinyin", "Traditional/%E8%8C%89%E8%8E%89%E8%8A%B1/sheet.html#py=1", PHONE, (
        ("wait", "document.querySelector('#sheet ruby') !== null"),
    ), None),
    ("songbooks", "#tab=songbooks", DESKTOP, (
        ("wait", "document.querySelector('#songbooks .set-head:has(.plays.set) .set-open') !== null"),
        ("js", "document.querySelector('#songbooks .set-head:has(.plays.set) .set-open').id = 'song'"),  # Amazing Grace, set in A
        ("click", "#song"),  # its card: its key, capo and instrument
        ("js", "document.activeElement.blur()"),  # no focus ring on its row
        ("wait", "document.querySelector('#songbooks .set-card select') !== null"),
    ), below("#songbooks article.book")),
    ("guitar-pro", "guitar?file=Traditional%2FGreensleeves%2Fguitar-1.gp", DESKTOP, (
        ("wait", "document.documentElement.dataset.player === 'ready'"),
    ), None),  # the whole window, its bar at the foot
    ("card", "", DESKTOP, (  # Greensleeves' card, beside the list
        ("wait", named("#list article.line h3", "Greensleeves", "named")),
        ("click", "#named"),
        ("wait", "document.querySelector('#card-pane .song-card .tiles') !== null"),
        ("js", "document.activeElement.blur()"),
    ), below("#card-pane")),
    ("harmonica", "John%20Newton/Amazing%20Grace/harmonica-1.html", DESKTOP, (
        ("wait", "document.querySelector('#sheet b.h[data-i]') !== null"),
    ), None),
    ("phone-library", "", PHONE, (
        ("wait", "document.querySelectorAll('#list article.line').length > 4"),
    ), None),
    ("sites", "#tab=sites", TALL, (
        ("wait", "!document.getElementById('sites').hidden && document.querySelector('#sites h2, #sites h3') !== null"),
    ), below("#sites", 12)),
    ("share", "#tab=sync", DESKTOP, (
        ("wait", "!document.getElementById('sync').hidden"),
    ), below("#sync")),
)
PDF_PAGE = 3  # the songbook's first song, after its cover and its contents
PDF_DPI = 144
PDF_CROP = (0.72, 0.58)  # of the page's width and height: the song, without the blank beside and below it


def take(url: str, out: Path, profile: Path, cfg) -> list[Path]:
    """Every picture of SHOTS, from the server at ``url``, and the songbook's page; their paths."""
    from helpers import browser

    browser.marked = True
    written = []
    for n, (name, address, (width, height, mobile), steps, clip) in enumerate(SHOTS):
        with browser.Browser(profile / f"shot-{n}", width=width, height=height, mobile=mobile, timeout=60) as b:
            b.send("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=SCALE,
                   mobile=mobile)
            b.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark"}])
            b.send("Emulation.setScrollbarsHidden", hidden=True)
            b.open(url + address)
            for do, what in steps:
                if do == "wait" and not b.wait(what, timeout=60):
                    sys.exit(f"{name}: the page never came to {what}")
                elif do == "click":
                    b.click(what)
                elif do == "type":
                    b.type(what)
                elif do == "js":
                    b.js(what)
            b.send("Input.dispatchMouseEvent", type="mouseMoved", x=0, y=0)  # no hover left where it clicked
            if not b.wait(SETTLED, timeout=30):
                sys.exit(f"{name}: the page never settled")
            x, y, w, h = b.js(clip) if clip else (0, 0, width, height)
            if x < 0 or y < 0 or x + w > width or y + h > height:
                sys.exit(f"{name}: the clip {[x, y, w, h]} goes past the screen, {width} × {height}")
            # Never beyond the screen: Chromium would resize it for the picture, and a page that redraws for its
            # width (the Songbooks tab, closing the key editor) would come out in another state.
            shot = b.send("Page.captureScreenshot", format="png", captureBeyondViewport=False,
                          clip={"x": x, "y": y, "width": w, "height": h, "scale": 1})
            last = [what for do, what in steps if do == "wait"][-1]
            if not b.js(last):
                sys.exit(f"{name}: the page left {last} while its picture was taken")
        path = out / f"{name}.png"
        path.write_bytes(base64.b64decode(shot["data"]))
        written.append(path)

    pdf = cfg.library_dir / "_songbooks" / SONGBOOK / "songbook.pdf"
    side = round(PDF_DPI / 72 * 595 * PDF_CROP[0]), round(PDF_DPI / 72 * 842 * PDF_CROP[1])  # A4: 595 × 842 pt
    subprocess.run(["pdftoppm", "-f", str(PDF_PAGE), "-l", str(PDF_PAGE), "-r", str(PDF_DPI), "-png", "-singlefile",
                    "-W", str(side[0]), "-H", str(side[1]), str(pdf), str(out / "songbook-pdf")], check=True)
    written.append(out / "songbook-pdf.png")
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--serve", action="store_true", help="build the library and serve it until Ctrl-C")
    parser.add_argument("--port", type=int, default=8740)
    parser.add_argument("--out", type=Path, default=HERE, help="where the pictures go (this folder)")
    args = parser.parse_args()
    from helpers.browser import CHROMIUM

    missing = [tool for tool in ("chordpro", *(() if args.serve else ("pdftoppm", "oxipng")))
               if shutil.which(tool) is None] + (["chromium"] if CHROMIUM is None else [])
    if missing:
        sys.exit(f"not on PATH: {', '.join(missing)} (see this script's docstring)")
    with tempfile.TemporaryDirectory(prefix="caracole-demo-") as tmp:
        root = Path(tmp)
        cfg = build(root, root / "chromium")
        if args.serve:
            server, url = serve(cfg, args.port)
            print(f"the demo library: {url} (Ctrl-C stops it)", flush=True)
            signal.signal(signal.SIGTERM, signal.default_int_handler)  # a kill stops it as Ctrl-C does
            signal.signal(signal.SIGINT, signal.default_int_handler)  # even started in the background
            try:
                while True:
                    time.sleep(3600)
            except KeyboardInterrupt:
                pass
            finally:
                server.shutdown()
                server.server_close()
            return
        server, url = serve(cfg)
        try:
            written = take(url, args.out, root / "chromium", cfg)
        finally:
            server.shutdown()
            server.server_close()
    subprocess.run(["oxipng", "-q", "-o", "max", "--strip", "safe", *map(str, written)], check=True)
    for path in written:
        print(f"{path.relative_to(REPO) if path.is_relative_to(REPO) else path}: {path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
