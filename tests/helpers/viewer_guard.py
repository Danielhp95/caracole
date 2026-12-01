"""The guard on how the guitar, the ukuleles, the piano and the harmonica draw (the instruments plan's R3,
docs/superpowers/specs/2026-12-01-instruments-in-the-rail-design.md §5): what a part of a viewer page holds, read
back whole, and held against a fixture written from the tree before the instruments moved to the rail.

- ``capture(b, selector)``: the element's ``outerHTML`` cut into lines at each ``><``, and for it and every
  element under it, in document order, its box relative to the element's (``getBoundingClientRect``, to two
  decimals) and the index of its computed style among ``styles`` (``STYLE``'s properties, joined by ``|``).
- ``held(name, got)``: ``got`` equals tests/fixtures/viewer/guard/<name>.json, the first line or row that differs
  named; ``CARACOLE_VIEWER_GUARD=write`` writes the fixture instead. A missing fixture fails.

The fixtures are written again only in a commit that changes no file of ``src/caracole/viewer/``, or on purpose,
with the change named in the commit's message.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from helpers.browser import Browser

GUARD = Path(__file__).resolve().parent.parent / "fixtures" / "viewer" / "guard"

STYLE = ("font-family", "font-size", "font-weight", "font-style", "line-height", "color", "background-color", "fill",
         "stroke", "stroke-width", "opacity", "display", "visibility")

CAPTURE = """((selector, props) => {
  const root = document.querySelector(selector);
  if (!root) return null;
  const at = root.getBoundingClientRect(), styles = [], index = new Map(), rows = [];
  const r2 = (n) => Math.round(n * 100) / 100;
  for (const el of [root, ...root.querySelectorAll('*')]) {
    const css = getComputedStyle(el), style = props.map((p) => css.getPropertyValue(p)).join('|');
    if (!index.has(style)) { index.set(style, styles.length); styles.push(style); }
    const box = el.getBoundingClientRect();
    rows.push([r2(box.left - at.left), r2(box.top - at.top), r2(box.width), r2(box.height), index.get(style)]);
  }
  return { html: root.outerHTML.split('><').join('>\\n<').split('\\n'), styles, rows };
})"""


def settled(b: Browser) -> None:
    """Every animation and transition of the page over, so that what is read is where it rests."""
    assert b.wait("document.getAnimations().length === 0")


def capture(b: Browser, selector: str) -> dict[str, Any]:
    """What the element ``selector`` names holds: its HTML, its elements' boxes and their styles."""
    settled(b)
    got = b.js(f"{CAPTURE}({json.dumps(selector)}, {json.dumps(list(STYLE))})")
    assert got is not None, f"{selector} is not on the page"
    return got


def _first_difference(then: Any, now: Any, where: str = "") -> str:
    if isinstance(then, dict) and isinstance(now, dict):
        for key in sorted(set(then) | set(now)):
            if then.get(key) != now.get(key):
                return _first_difference(then.get(key), now.get(key), f"{where}/{key}")
    if isinstance(then, list) and isinstance(now, list):
        for i, (a, b) in enumerate(zip(then, now)):
            if a != b:
                return _first_difference(a, b, f"{where}[{i}]")
        if len(then) != len(now):
            return f"{where}: {len(then)} items before, {len(now)} now"
    return f"{where}: was {then!r}, is {now!r}"


def held(name: str, got: dict[str, Any]) -> None:
    """``got`` is what the fixture ``name`` holds (``CARACOLE_VIEWER_GUARD=write``: written as it is)."""
    path = GUARD / f"{name}.json"
    if os.environ.get("CARACOLE_VIEWER_GUARD") == "write":
        GUARD.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(got, indent=0, ensure_ascii=False) + "\n", encoding="utf-8")
        return
    assert path.is_file(), f"no fixture {path.name}: write it with CARACOLE_VIEWER_GUARD=write"
    then = json.loads(path.read_text(encoding="utf-8"))
    if then != got:
        raise AssertionError(f"{name} draws otherwise than before: {_first_difference(then, got)}")
