"""The guard (the instruments plan's R3): the guitar, the ukuleles, the piano and the harmonica draw exactly as they
did before the instruments moved to the rail. Each scene opens a page, takes its steps and reads back the HTML, the
boxes and the computed styles of its roots (helpers/viewer_guard.py), held against tests/fixtures/viewer/guard/;
viewer.css keeps every rule it had; and the instruments of before keep every member of their entry, in order.

The fixtures are written again (``CARACOLE_VIEWER_GUARD=write``) only in a commit that changes no file of
``src/caracole/viewer/``, or on purpose, with the change named in the commit's message.
"""

from __future__ import annotations

import json
import re
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterator

import pytest

from caracole.viewer import instruments, page
from caracole.viewer.book import BookSong, build_songbook

from helpers.browser import Browser, in_chromium
from helpers.viewer_guard import GUARD, capture, held, settled
from helpers.viewer_pages import viewer as open_viewer, written

from test_viewer_harmony_tab import NO_KEY
from test_viewer_instruments_page import SONG

LAPTOP = {"width": 1280, "height": 800, "mobile": False}
WIDE = {"width": 1400, "height": 1000, "mobile": False}
PHONE = {"width": 390, "height": 844, "mobile": True}


def _sheet(cho: str) -> Callable[[Path], str]:
    return lambda tmp_path: written(tmp_path, cho)


def _songbook(tmp_path: Path) -> str:
    path = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(build_songbook("Campfire", [BookSong("One", "Synthetic", cho=SONG, id="aaaa"),
                                                BookSong("Two", "Synthetic", cho=SONG, id="bbbb")]), encoding="utf-8")
    return path.as_uri()


def _harptab(tmp_path: Path) -> str:
    from test_viewer_harptab_browser import with_sheet

    return with_sheet(tmp_path)


def _strip(b: Browser) -> None:
    if b.js("document.getElementById('strip').hidden"):
        b.js("document.getElementById('strip-toggle').click()")
    assert b.wait("!document.getElementById('strip').hidden")


def _card(i: int) -> Callable[[Browser], None]:
    def step(b: Browser) -> None:
        b.click(f'#sheet .c[data-c="{i}"]')
        assert b.wait("!document.getElementById('card').hidden")
    return step


def _tab(name: str) -> Callable[[Browser], None]:
    def step(b: Browser) -> None:
        b.js(f"document.querySelector('#necks [role=tab][data-tab={name}]').click()")
        assert b.wait(f"document.querySelector('#necks .ov-pane').dataset.tab === '{name}'")
    return step


def _shape(b: Browser) -> None:
    b.js("document.querySelector('#necks .nk [role=radio][data-p=\"1\"]').click()")


def _harp(b: Browser) -> None:
    b.js("document.querySelector('#necks .hw-harp[data-i=\"1\"]').dispatchEvent(new MouseEvent('click', {bubbles: true}))")
    assert b.wait("document.querySelector('#necks .hw-harp[data-i=\"1\"]').getAttribute('aria-checked') === 'true'")


def _sheet_open(b: Browser) -> None:
    b.click("#necks-open")
    assert b.wait("document.querySelector('#necks[data-sheet]') !== null")


@dataclass(frozen=True)
class Scene:
    name: str
    build: Callable[[Path], str]
    address: str = ""
    size: dict = field(default_factory=lambda: LAPTOP)
    steps: tuple[Callable[[Browser], None], ...] = ()
    roots: tuple[str, ...] = ("#necks",)

    @contextmanager
    def opened(self, tmp_path: Path) -> Iterator[Browser]:
        with open_viewer(tmp_path, self.build(tmp_path) + self.address, **self.size) as b:
            for step in self.steps:
                step(b)
            settled(b)
            yield b


THREE = ("#necks", "#strip", "#diagram")
SCENES = [
    Scene("guitar", _sheet(SONG), steps=(_strip, _card(3)), roots=THREE),
    Scene("guitar-harmonica", _sheet(SONG), steps=(_tab("harmonica"),)),
    Scene("guitar-harmony", _sheet(SONG), steps=(_tab("harmony"),)),
    Scene("guitar-picked", _sheet(SONG), steps=(_strip, _shape, _card(0)), roots=THREE),
    Scene("guitar-harp-picked", _sheet(SONG), steps=(_tab("harmonica"), _harp)),
    *[Scene(inst, _sheet(SONG), f"#inst={inst}", steps=(_strip, _card(3)), roots=THREE)
      for inst in ("ukulele", "ukulele-low-g", "baritone")],
    Scene("piano", _sheet(SONG), "#inst=piano", steps=(_strip, _card(3)), roots=THREE),
    Scene("piano-harmony", _sheet(SONG), "#inst=piano", steps=(_strip, _card(3), _tab("harmony")), roots=THREE),
    Scene("harmonica", _sheet(SONG), "#inst=harmonica", steps=(_strip, _card(3)),
          roots=("#necks", "#facts", "#strip", "#diagram")),
    Scene("harmonica-harps", _sheet(SONG), "#inst=harmonica", steps=(_strip, _card(3), _tab("harmonica")),
          roots=("#necks", "#facts", "#strip", "#diagram")),
    Scene("no-key", _sheet(NO_KEY)),
    Scene("no-key-harps", _sheet(NO_KEY), steps=(_tab("harmonica"),)),
    Scene("songbook", _songbook, "#song-1", steps=(_strip,), roots=("#necks", "#strip")),
    Scene("harptab", _harptab, size=WIDE),
    Scene("harptab-guitar", _harptab, size=WIDE, steps=(_tab("guitar"),)),
    Scene("phone", _sheet(SONG), size=PHONE, steps=(_sheet_open,)),
    Scene("phone-harmonica", _sheet(SONG), size=PHONE, steps=(_sheet_open, _tab("harmonica"))),
]


@in_chromium
@pytest.mark.parametrize("scene", SCENES, ids=lambda s: s.name)
def test_the_guitar_the_ukuleles_the_piano_and_the_harmonica_draw_as_before(tmp_path, scene):
    with scene.opened(tmp_path) as b:
        got = {root: capture(b, root) for root in scene.roots}
    held(scene.name, got)


def rule_lines(path: Path) -> list[str]:
    """The lines of a stylesheet, comments and blank lines aside, each stripped."""
    text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
    return [line.strip() for line in text.splitlines() if line.strip()]


def test_viewer_css_keeps_every_rule_it_had():
    # Comments and blank lines aside, the lines of the file as it was are, in order, lines of the file now.
    then, now = rule_lines(GUARD / "viewer.css"), iter(rule_lines(page.HERE / "viewer.css"))
    for line in then:
        assert any(line == other for other in now), line  # `any` consumes: a subsequence


def test_the_instruments_of_before_keep_every_member_of_their_entry():
    now = {e["id"]: e for e in instruments.entries(set())}
    for then in json.loads((GUARD / "entries.json").read_text(encoding="utf-8")):
        assert list(now[then["id"]].items())[:len(then)] == list(then.items()), then["id"]
