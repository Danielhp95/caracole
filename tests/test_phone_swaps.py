"""No script or stylesheet the pages inline holds a swap's words: the computer's sentences the phone says otherwise
in a JSON answer (android/server's PhoneWords.SWAPS), listed in tests/fixtures/phone/swaps.json, which PhoneWordsTest
holds to SWAPS. The phone's App swaps those words in what it serves; one inside an inlined script or stylesheet would
change the bytes its policy hashes. Kotlin's PhoneWordsTest says the same; this is its quick half, for the ui gate."""

from __future__ import annotations

import html
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SWAPS = json.loads((ROOT / "tests/fixtures/phone/swaps.json").read_text("utf-8"))["words"]
ASSETS = sorted(path for folder in ("library_assets", "viewer") for path in (ROOT / "src/caracole" / folder).rglob("*")
                if path.suffix in (".js", ".css"))


def test_the_swaps_and_the_assets_are_there():
    assert len(SWAPS) > 10 and len(ASSETS) > 10


@pytest.mark.parametrize("path", ASSETS, ids=[str(p.relative_to(ROOT / "src/caracole")) for p in ASSETS])
def test_no_script_or_stylesheet_the_pages_inline_holds_a_swaps_words(path):
    text = path.read_text("utf-8")
    assert [words for words in SWAPS for said in {words, html.escape(words)} if said in text] == []
