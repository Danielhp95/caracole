"""No script or stylesheet the pages inline holds a swap's words: the computer's sentences the phone says otherwise
in a JSON answer (android/server's PhoneWords.SWAPS), listed in tests/fixtures/phone/swaps.json, which PhoneWordsTest
holds to SWAPS. The phone's App swaps those words in what it serves; one inside an inlined script or stylesheet would
change the bytes its policy hashes. Kotlin's PhoneWordsTest says the same; this is its quick half, for the ui gate.

And all the words that promise the computer's nightly run ("tonight", "the next run", "each night") and that can reach a
phone's page, in the Kotlin source, the data it reads or a page's script, have a swap, or their reason here."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SWAPS = json.loads((ROOT / "tests/fixtures/phone/swaps.json").read_text("utf-8"))["words"]
ASSETS = sorted(path for folder in ("library_assets", "viewer") for path in (ROOT / "src/caracole" / folder).rglob("*")
                if path.suffix in (".js", ".css"))
KOTLIN = sorted(ROOT.glob("android/*/src/main/kotlin/**/*.kt"))
DATA = sorted((ROOT / "tests/conformance/data/caracole").rglob("*.json"))

# As a sentence says it: not a constant's name in a template (UNTIL_TONIGHT), nor a swap's own ("until-tonight")
NIGHTLY = re.compile(r"(?<![-\w])[Tt]onight|[Nn]ightly|[Nn]ext run|(?:[Ee]very|[Ee]ach) night")

# Words of a nightly run with no swap of their own in swaps.json: a part of them, and why the phone never says them
UNSWAPPED = {
    "fetches it now, or the nightly run does.": "PhoneWords' review-fetch-now, whose words name a song between them",
    "the computer's nightly run does it after a sync": "PhoneWords' own note of what chooses its words, never said",
    "the nightly run looks for its tabs on that page": "the search's hint, PhoneWords.search's own in its place",
    "The nightly run then looks there for their songs.": "rows.js, drawn only where the answer has no `unseen.said`, "
                                                         "which the phone's always has",
    ". The next run lists it here.": "library.js, in the page opened as a file alone, never a served one",
    "caracole keeps looking each night": "LibraryPage.KEEPS, for which the app's own page has KEEPS_PHONE",
}

_KOTLIN_TOKENS = re.compile(r'/\*.*?\*/|//[^\n]*|"""(.*?)"""|"((?:\\.|[^"\\\n])*)"', re.DOTALL)


def _literals(text: str) -> list[str]:
    """The strings of a Kotlin source, its comments left out."""
    return [next(g for g in m.groups() if g is not None) for m in _KOTLIN_TOKENS.finditer(text) if any(m.groups())]


def _code(text: str) -> list[str]:
    """A script's lines, its comments left out (its strings aren't told apart: a regex may hold a quote)."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    return [re.sub(r"(^|\s)//.*", "", line) for line in text.splitlines()]


def _strings(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    inner = value.values() if isinstance(value, dict) else value if isinstance(value, list) else []
    return [text for v in inner for text in _strings(v)]


def _unsaid(texts: list[str]) -> list[str]:
    """Those that promise a nightly run once the swaps' words and those with a reason are taken out."""
    left = []
    for text in texts:
        for words in sorted([*SWAPS, *UNSWAPPED], key=len, reverse=True):
            text = text.replace(words, "")
        if NIGHTLY.search(text):
            left.append(text)
    return left


def test_the_swaps_and_the_assets_are_there():
    assert len(SWAPS) > 10 and len(ASSETS) > 10


@pytest.mark.parametrize("path", ASSETS, ids=[str(p.relative_to(ROOT / "src/caracole")) for p in ASSETS])
def test_no_script_or_stylesheet_the_pages_inline_holds_a_swaps_words(path):
    text = path.read_text("utf-8")
    assert [words for words in SWAPS for said in {words, html.escape(words)} if said in text] == []


@pytest.mark.skipif(not KOTLIN, reason="no android/ here (the package's checks)")
def test_every_promise_of_a_nightly_run_the_phone_can_say_has_its_own_words():
    said = {str(path.relative_to(ROOT)): _literals(path.read_text("utf-8")) for path in KOTLIN}
    assert any(NIGHTLY.search(text) for texts in said.values() for text in texts)  # the scan reads them
    assert {path: left for path, texts in said.items() if (left := _unsaid(texts))} == {}


def test_every_promise_of_a_nightly_run_in_the_phones_data_has_its_own_words():
    assert len(DATA) > 5
    said = {str(path.relative_to(ROOT)): _strings(json.loads(path.read_text("utf-8"))) for path in DATA}
    assert {path: left for path, texts in said.items() if (left := _unsaid(texts))} == {}


def test_every_promise_of_a_nightly_run_in_a_pages_script_is_never_the_phones():
    said = {path.name: _code(path.read_text("utf-8")) for path in ASSETS if path.suffix == ".js"}
    assert {name: left for name, texts in said.items() if (left := _unsaid(texts))} == {}


def test_each_reason_is_for_words_still_said():
    everything = "".join(path.read_text("utf-8") for path in [*KOTLIN, *ASSETS])
    assert not KOTLIN or [words for words in UNSWAPPED if words not in everything] == []
