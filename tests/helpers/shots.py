"""A change's pages before and after, photographed for the owner, and each one checked as it loads.

    nix develop -c python -m tests.helpers.shots [--base REF] [--out DIR] [--pages sheet,auto,...]
                                                 [--sizes phone,desktop]
    nix develop -c python -m tests.helpers.shots --serve [--port 8738] [--address 0.0.0.0] [--allow-host lenovo]

It builds the demo library (tests/helpers/demo_library.py: public-domain songs, no request, no chordpro: a stand-in
writes each PDF's place), Shenandoah with an auto sheet from a video (a tempo, bars, the video's credit), serves it
with caracole serve's own app on 127.0.0.1 (its queue never started), and opens each page of ``PAGES`` at each size of
``SIZES`` (a phone's 390 x 844 at twice its pixels, a desktop's 1920 x 1080) in headless Chromium, which resolves no
host name (helpers/browser.py). Each page is ``load``ed: once ready (``ready``), its picture, and what went wrong
(``Seen.errors``): an exception its scripts threw, an error on its console, a Content-Security-Policy violation, or a
page wider than its window (``overflow``). test_ui_smoke.py asks the same of every page.

- ``--base REF``: the pages of REF's src/ too (its merge base with HEAD, read with ``git archive``, nothing checked
  out), built by this very script (``--src``), side by side with this checkout's: DIR/before/, DIR/after/, and
  DIR/index.html, a contact sheet of each pair. Without it, DIR/after/ and the sheet alone.
- DIR: ``.superpowers/shots/<branch>/`` by default (git ignores .superpowers/).
- It exits 1 when a page of this checkout went wrong (its errors printed; the base's are said, never a failure), and
  leaves nothing running.
- ``--serve``: the demo library of this checkout's src/, served until Ctrl-C (or a kill), to look at a change live:
  ``--address 0.0.0.0 --allow-host lenovo`` for the owner's phone over the tailnet. 8737 is the service's port.
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import os
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _paths(src: Path) -> None:
    """caracole from ``src``, the helpers from this checkout's tests/: before anything imports either."""
    for path in (str(REPO / "tests"), str(src)):
        if path in sys.path:
            sys.path.remove(path)
        sys.path.insert(0, path)


@dataclass(frozen=True)
class Page:
    address: str  # on the server, from its root
    ready: str  # JavaScript true once the page has drawn itself


DRAWN = "document.documentElement.dataset.ready === '1'"  # viewer.js and harptab.js, once drawn
LISTED = "document.querySelectorAll('#list article.line').length > 0"
HEARS = "!['starting', 'asking', undefined].includes(document.documentElement.dataset.tuner)"  # tuner.js, once answered
PAGES: dict[str, Page] = {
    "sheet": Page("Traditional/Greensleeves/sheet.html", DRAWN),
    "auto": Page("Traditional/Shenandoah/sheet%20(auto).html", DRAWN),
    "chinese": Page("Traditional/%E8%8C%89%E8%8E%89%E8%8A%B1/sheet.html", DRAWN),
    "harmonica": Page("John%20Newton/Amazing%20Grace/harmonica-1.html", DRAWN),
    "songbook": Page("_songbooks/Campfire/songbook.html", "document.readyState === 'complete'"),
    "library": Page("offline/index.html", LISTED),  # the page caracole writes into the library
    "served": Page("", LISTED),  # the page caracole serve makes
    "tuner": Page("tuner#tuning=E%20A%20D%20G%20B%20E", HEARS),  # with no microphone: this Chromium gives it none
}
# name: (width, height, a phone's, device pixels a CSS pixel)
SIZES: dict[str, tuple[int, int, bool, int]] = {"phone": (390, 844, True, 2), "desktop": (1920, 1080, False, 1)}
SETTLED = ("document.fonts.status === 'loaded'"
           " && document.getAnimations().every((a) => a.playState !== 'running')")
# Every Content-Security-Policy violation the page meets, kept where load reads it: added before any of its scripts.
LISTEN = """window.__violations = [];
document.addEventListener("securitypolicyviolation",
  (e) => window.__violations.push(e.violatedDirective + " " + (e.blockedURI || "inline")), true);"""
# How far the page reaches past its layout's width (a phone zooms out to show what overflows, so never innerWidth's):
# [the overflow, the width], in CSS pixels.
OVERFLOW = ("[Math.max(document.documentElement.scrollWidth, document.body ? document.body.scrollWidth : 0)"
            " - document.documentElement.clientWidth, document.documentElement.clientWidth]")


@dataclass
class Seen:
    """What a page came to: its picture (PNG bytes) and what went wrong, in words."""

    png: bytes = b""
    errors: list[str] = field(default_factory=list)


def _said(event: dict) -> str | None:
    """What a page's event says went wrong, or None: an exception thrown, a console error, a log entry's error (a
    policy's refusal, a load that failed)."""
    method, params = event.get("method"), event.get("params", {})
    if method == "Runtime.exceptionThrown":
        details = params.get("exceptionDetails", {})
        return "exception: " + (details.get("exception", {}).get("description") or details.get("text", ""))[:300]
    if method == "Runtime.consoleAPICalled" and params.get("type") == "error":
        return "console: " + " ".join(str(a.get("value", a.get("description", ""))) for a in params.get("args", []))
    if method == "Log.entryAdded" and params.get("entry", {}).get("level") == "error":
        entry = params["entry"]
        return f"{entry.get('source', 'log')}: {entry.get('text', '')[:300]}"
    return None


def load(url: str, size: str, *, ready: str = DRAWN, picture: bool = True, profile: Path | None = None) -> Seen:
    """The page at ``url`` in a window of ``SIZES[size]``, once ``ready`` and settled: its picture (``picture``) and
    what went wrong. A page that never got ready says so among its errors."""
    from helpers import browser

    width, height, mobile, scale = SIZES[size]
    seen = Seen()
    with browser.Browser(profile or Path(tempfile.gettempdir()), width=width, height=height, mobile=mobile,
                         timeout=60) as b:
        b.send("Log.enable")
        b.send("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=scale,
               mobile=mobile)
        b.send("Emulation.setScrollbarsHidden", hidden=True)
        b.send("Page.addScriptToEvaluateOnNewDocument", source=LISTEN)
        b.events.clear()
        b.open(url)
        try:
            if not b.wait(ready, timeout=30):
                seen.errors.append(f"never ready: {ready}")
            elif not b.wait(SETTLED, timeout=15):
                seen.errors.append("never settled (fonts, animations)")
        except browser.PageError as e:
            seen.errors.append(f"ready threw: {e}")
        overflow, laid = b.js(OVERFLOW)
        if overflow > 0:
            seen.errors.append(f"overflow: the page is {overflow} px wider than its {laid} px layout")
        seen.errors += [f"csp: {v}" for v in b.js("window.__violations || []")]
        if picture:
            seen.png = base64.b64decode(b.send("Page.captureScreenshot", format="png",
                                               captureBeyondViewport=False)["data"])
        b.send("Browser.getVersion")  # what the page sent meanwhile comes in with the answer
        seen.errors += [said for said in map(_said, b.events) if said]
    return seen


def demo(root: Path):
    """The demo library under ``root``, with its auto sheet and no PDF made: its config."""
    from helpers.demo_library import build

    return build(root, pdfs=False, auto=True)


def side(out: Path, pages: list[str], sizes: list[str]) -> dict[str, list[str]]:
    """Every page at every size, from the demo library this process's caracole builds, into ``out``: each one's
    errors, by its picture's name (also written as out/seen.json)."""
    from helpers import browser
    from helpers.demo_library import serve

    browser.marked = True  # the test suite's guard: this is no test
    out.mkdir(parents=True, exist_ok=True)
    errors: dict[str, list[str]] = {}
    with tempfile.TemporaryDirectory(prefix="caracole-shots-") as tmp:
        browser.profiles = Path(tmp)
        cfg = demo(Path(tmp) / "demo")
        server, url = serve(cfg, badge="Preview")
        try:
            for name in pages:
                for size in sizes:
                    seen = load(url + PAGES[name].address, size, ready=PAGES[name].ready, profile=Path(tmp))
                    (out / f"{name}-{size}.png").write_bytes(seen.png)
                    errors[f"{name}-{size}"] = seen.errors
        finally:
            server.shutdown()
            server.server_close()
            browser.close()
    (out / "seen.json").write_text(json.dumps(errors, indent=1, ensure_ascii=False))
    return errors


def base_src(ref: str, into: Path) -> Path:
    """REF's src/ as of its merge base with HEAD, unpacked under ``into`` (``git archive``: nothing checked out)."""
    fork = subprocess.run(["git", "merge-base", ref, "HEAD"], cwd=REPO, capture_output=True, text=True,
                          check=True).stdout.strip()
    archive = subprocess.run(["git", "archive", "--format=tar", fork, "src"], cwd=REPO, capture_output=True,
                             check=True).stdout
    tar = into / "src.tar"
    tar.write_bytes(archive)
    with tarfile.open(tar) as unpacked:
        unpacked.extractall(into, filter="data")
    return into / "src"


def contact_sheet(out: Path, pages: list[str], sizes: list[str], sides: list[str],
                  errors: dict[str, dict[str, list[str]]]) -> Path:
    """DIR/index.html: each page at each size, a row of its pictures side by side (before | after), its errors
    under them."""
    rows = []
    for name in pages:
        for size in sizes:
            shot = f"{name}-{size}"
            cells = "".join(
                f'<td><a href="{s}/{shot}.png"><img src="{s}/{shot}.png" alt="{s}"></a>'
                + "".join(f'<p class="err">{html.escape(e)}</p>' for e in errors.get(s, {}).get(shot, []))
                + "</td>" for s in sides)
            rows.append(f'<tr><th>{html.escape(shot)}</th>{cells}</tr>')
    head = "".join(f"<th>{s}</th>" for s in sides)
    sheet = out / "index.html"
    sheet.write_text(
        "<!DOCTYPE html><meta charset=utf-8><title>caracole: before and after</title>"
        "<style>body{font:14px system-ui;margin:1em}td,th{vertical-align:top;padding:.5em}"
        "img{max-width:46vw;max-height:80vh;border:1px solid #888}.err{color:#c00;max-width:46vw}</style>"
        f"<table><tr><th></th>{head}</tr>{''.join(rows)}</table>\n", encoding="utf-8")
    return sheet


def branch_dir() -> Path:
    branch = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=REPO, capture_output=True, text=True,
                            check=False).stdout.strip() or "HEAD"
    return REPO / ".superpowers" / "shots" / branch.replace("/", "-")


def serve_live(port: int, address: str, hosts: tuple[str, ...]) -> None:
    """The demo library of this checkout, served until Ctrl-C or a kill."""
    from helpers.demo_library import serve

    with tempfile.TemporaryDirectory(prefix="caracole-shots-") as tmp:
        cfg = demo(Path(tmp) / "demo")
        server, url = serve(cfg, port, address=address, hosts=hosts, badge="Preview")
        shown = url if address in ("127.0.0.1", "localhost") else f"{url} (and {address}:{port})"
        print(f"the demo library: {shown}; Ctrl-C stops it", flush=True)
        signal.signal(signal.SIGTERM, signal.default_int_handler)
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()
            server.server_close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tests.helpers.shots", description=__doc__.split("\n\n")[0])
    parser.add_argument("--base", metavar="REF", help="photograph REF's pages too, before this checkout's")
    parser.add_argument("--out", type=Path, help="where the pictures go (default: .superpowers/shots/<branch>/)")
    parser.add_argument("--pages", default=",".join(PAGES), help=f"which pages (default: {','.join(PAGES)})")
    parser.add_argument("--sizes", default=",".join(SIZES), help=f"which sizes (default: {','.join(SIZES)})")
    parser.add_argument("--serve", action="store_true", help="serve the demo library until Ctrl-C instead")
    parser.add_argument("--port", type=int, default=8738)
    parser.add_argument("--address", default="127.0.0.1")
    parser.add_argument("--allow-host", action="append", default=[], metavar="NAME",
                        help="a host name the server answers to besides its address (repeatable)")
    parser.add_argument("--src", type=Path, help=argparse.SUPPRESS)  # one side's caracole: --base's child
    parser.add_argument("--side", type=Path, help=argparse.SUPPRESS)  # where that side's pictures go
    args = parser.parse_args(argv)
    _paths(args.src or REPO / "src")
    pages = [p for p in args.pages.split(",") if p]
    sizes = [s for s in args.sizes.split(",") if s]
    unknown = [p for p in pages if p not in PAGES] + [s for s in sizes if s not in SIZES]
    if unknown:
        parser.error(f"no such page or size: {', '.join(unknown)}")

    if args.serve:
        serve_live(args.port, args.address, tuple(args.allow_host))
        return 0
    if args.side:
        side(args.side, pages, sizes)
        return 0

    out = (args.out or branch_dir()).resolve()
    out.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    sides = ["before", "after"] if args.base else ["after"]
    with tempfile.TemporaryDirectory(prefix="caracole-shots-base-") as tmp:
        srcs = {"after": REPO / "src"}
        if args.base:
            srcs["before"] = base_src(args.base, Path(tmp))
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}

        def shoot(name: str) -> int:
            command = [sys.executable, "-m", "tests.helpers.shots", "--src", str(srcs[name]), "--side",
                       str(out / name), "--pages", ",".join(pages), "--sizes", ",".join(sizes)]
            done = subprocess.run(command, cwd=REPO, env=env, capture_output=True, text=True)
            if done.returncode:
                print(f"{name}: exit {done.returncode}\n{done.stdout}{done.stderr}", file=sys.stderr)
            return done.returncode

        with ThreadPoolExecutor(len(sides)) as pool:
            exits = dict(zip(sides, pool.map(shoot, sides)))
    errors = {s: json.loads((out / s / "seen.json").read_text()) if (out / s / "seen.json").is_file() else {}
              for s in sides}
    sheet = contact_sheet(out, pages, sizes, sides, errors)
    for s in sides:
        for shot, said in errors[s].items():
            for line in said:
                print(f"{s} {shot}: {line}")
    wrong = exits["after"] != 0 or any(errors["after"].values())
    print(f"{len(pages) * len(sizes)} pages a side in {time.monotonic() - started:.0f} s: {sheet}"
          + ("; this checkout's pages went wrong (above)" if wrong else ""))
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
