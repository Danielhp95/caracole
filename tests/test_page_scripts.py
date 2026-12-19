"""Every script of the pages caracole writes and serves (src/caracole/**/*.js), read as text: none puts markup in from a
text or runs a text as code, and those of the sheet's pages and the Guitar Pro page ask nothing of the network.

The pages build every element with ``createElement`` and ``textContent`` (AGENTS.md, "The pages caracole writes and
serves"); the library page's scripts ask caracole serve alone, whose paths test_sync_sheet.py and the served pages'
tests hold.
"""

import re
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "caracole"
SCRIPTS = sorted(SRC.rglob("*.js"))
UNSAFE = ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function",
          "createContextualFragment", "srcdoc", "DOMParser", "parseFromString")
# A timer given a text in place of a function runs it as code, whichever quote it is in.
TIMER_TEXT = re.compile(r"""set(?:Timeout|Interval)\(\s*["'`]""")
NETWORK = ("fetch(", "XMLHttpRequest", "import(", "WebSocket", "EventSource", "sendBeacon", "importScripts")
# The scripts of the library page, which caracole serve serves too, alone ask it for anything.
ASKS_CARACOLE_SERVE = SRC / "library_assets"


def test_there_are_scripts_to_read():
    assert {p.parent.name for p in SCRIPTS} >= {"library_assets", "viewer", "web"}, SCRIPTS


@pytest.mark.parametrize("path", SCRIPTS, ids=[str(p.relative_to(SRC)) for p in SCRIPTS])
def test_no_script_puts_markup_in_from_a_text_or_runs_a_text_as_code(path):
    script = path.read_text(encoding="utf-8")
    assert [word for word in UNSAFE if word in script] + TIMER_TEXT.findall(script) == []


@pytest.mark.parametrize("text", ["setTimeout('go()', 5)", 'setInterval( "tick()", 5)', "setTimeout(`x`)"])
def test_a_timer_given_a_text_is_found_whatever_its_quote(text):
    assert TIMER_TEXT.findall(text)


def test_a_timer_given_a_function_is_not():
    assert TIMER_TEXT.findall("setTimeout(() => go(), 5); setInterval(tick, 5)") == []


@pytest.mark.parametrize("path", [p for p in SCRIPTS if ASKS_CARACOLE_SERVE not in p.parents],
                         ids=[str(p.relative_to(SRC)) for p in SCRIPTS if ASKS_CARACOLE_SERVE not in p.parents])
def test_the_sheets_and_the_guitar_pages_scripts_ask_nothing_of_the_network(path):
    script = path.read_text(encoding="utf-8")
    assert [word for word in NETWORK if word in script] == []
