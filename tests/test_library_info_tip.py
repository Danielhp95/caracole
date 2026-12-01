"""An informational hint behind an ⓘ (rows.js ``infoTip``, the owner's pick 6.b of 2026-12-01): a small button whose
hover or tap shows the sentence in a popover, the words in the accessibility tree all along; here the iReal Pro
thread's "Named from the thread's name…", on the lookup page served by a real ``caracole serve``."""

from __future__ import annotations

import pytest
from helpers.browser import CHROMIUM_MARKS
from test_web_page_harptabs import browser, live  # noqa: F401  (its fixtures: caracole serve, a Chromium)
from test_web_page_ireal import IR_ROWS, sitemaps

pytestmark = CHROMIUM_MARKS

SAID = "Named from the thread's name: caracole hasn't read it yet."
TIP = f"{IR_ROWS}[1].querySelector('.info-tip')"
BUTTON = f"{TIP}.querySelector('.info-tip-btn')"
WORDS = f"{TIP}.querySelector('.info-tip-text')"


@pytest.mark.parametrize("dark", [False, True])
def test_a_threads_name_note_is_an_info_button(cfg, live, browser, dark):  # noqa: F811
    base, _, _ = live
    sitemaps(cfg)
    if dark:
        browser.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark"}])
    browser.open(base + "lookup?q=groove+merchant")
    assert browser.wait(f"{IR_ROWS}.length === 2")
    # Its row's ⋯ pressed, as a hand opens it, so the ⓘ shows.
    browser.js(f"{IR_ROWS}[1].querySelector('.row-more').click()")
    assert browser.js(f"{WORDS}.textContent") == SAID
    assert browser.js(f"{BUTTON}.getAttribute('aria-label')") == "About this"
    assert browser.js(f"document.getElementById({BUTTON}.getAttribute('aria-describedby')).textContent") == SAID
    assert browser.js(f"{BUTTON}.getAttribute('aria-expanded')") == "false"
    box = browser.js(f"(() => {{ const r = {BUTTON}.getBoundingClientRect(); return [r.width, r.height]; }})()")
    assert box[0] >= 44 and box[1] >= 44, box  # a thumb's target, its glyph small
    # Closed, the words are clipped, yet in the row's text and heard.
    assert browser.js(f"{WORDS}.getBoundingClientRect().width") <= 1
    assert SAID in browser.js(f"{IR_ROWS}[1].textContent")
    browser.js(f"{BUTTON}.id = 'tip'")
    browser.click("#tip")
    assert browser.js(f"{BUTTON}.getAttribute('aria-expanded')") == "true"
    assert browser.js(f"{WORDS}.getBoundingClientRect().width") > 100
    assert browser.js("document.documentElement.scrollWidth <= innerWidth") is True
    browser.click("#tip")
    assert browser.js(f"{BUTTON}.getAttribute('aria-expanded')") == "false"
    browser.click("#tip")
    browser.press("Escape")
    assert browser.js(f"{BUTTON}.getAttribute('aria-expanded')") == "false"
    browser.click("#tip")
    browser.click("h1")
    assert browser.js(f"{BUTTON}.getAttribute('aria-expanded')") == "false"
