"""Every script of the pages caracole writes and serves (src/caracole/**/*.js), read as text: none puts markup in from a
text or runs a text as code, and those of the sheet's pages and the Guitar Pro page ask nothing of the network.

The pages build every element with ``createElement`` and ``textContent`` (AGENTS.md, "The pages caracole writes and
serves"); the library page's scripts ask caracole serve alone, whose paths test_sync_sheet.py and the served pages'
tests hold.
"""

from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "caracole"
SCRIPTS = sorted(SRC.rglob("*.js"))
UNSAFE = ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", "setTimeout(\"",
          "setInterval(\"")
NETWORK = ("fetch(", "XMLHttpRequest", "import(", "WebSocket", "EventSource", "sendBeacon", "importScripts")
# The scripts of the library page, which caracole serve serves too, alone ask it for anything.
ASKS_CARACOLE_SERVE = SRC / "library_assets"


def test_there_are_scripts_to_read():
    assert {p.parent.name for p in SCRIPTS} >= {"library_assets", "viewer", "web"}, SCRIPTS


@pytest.mark.parametrize("path", SCRIPTS, ids=[str(p.relative_to(SRC)) for p in SCRIPTS])
def test_no_script_puts_markup_in_from_a_text_or_runs_a_text_as_code(path):
    script = path.read_text(encoding="utf-8")
    assert [word for word in UNSAFE if word in script] == []


@pytest.mark.parametrize("path", [p for p in SCRIPTS if ASKS_CARACOLE_SERVE not in p.parents],
                         ids=[str(p.relative_to(SRC)) for p in SCRIPTS if ASKS_CARACOLE_SERVE not in p.parents])
def test_the_sheets_and_the_guitar_pages_scripts_ask_nothing_of_the_network(path):
    script = path.read_text(encoding="utf-8")
    assert [word for word in NETWORK if word in script] == []
