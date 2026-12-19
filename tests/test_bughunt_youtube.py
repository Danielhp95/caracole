"""Bug hunt of 2026-12-18 (branch bughunt-library): the video found for a search, picked in the request form."""

from __future__ import annotations

from helpers.browser import CHROMIUM_MARKS
from test_web_page_youtube import FOUND, PICKED, VIKINGOS, able, browser, live, sheet  # noqa: F401  (fixtures)

pytestmark = CHROMIUM_MARKS


def test_names_typed_by_hand_for_another_song_are_not_sent_with_the_video_found_for_a_later_search(
        able, live, sheet, browser):  # noqa: F811
    """The form holds a song typed by hand (Radiohead - Creep), unsent. A later search that finds nothing on the
    sites has a video on YouTube: it is picked into that form by itself, and Request sends Creep with the video of
    another song (caracole youtube --sheet: its audio taken, an auto sheet of the wrong song made)."""
    from test_web_page_search import answer_to, search, sites

    base, posted = live
    sites(able, ug=[("radiohead", "creep", 4)])
    browser.open(base)
    search(browser, "radiohead")
    assert browser.wait(f"{answer_to('radiohead')} && document.getElementById('request-box').checkVisibility()")
    browser.click("#request-box > summary")
    for name, text in (("artist", "Radiohead"), ("title", "Creep")):
        browser.js(f"document.querySelector('form.request-form input[name={name}]').focus()")
        browser.js(f"document.querySelector('form.request-form input[name={name}]').select()")
        browser.type(text)
    search(browser, "Nick Cani - Vikingos veganos")
    assert browser.wait(f"{answer_to('Nick Cani - Vikingos veganos')} && {FOUND} !== null", timeout=20)
    names = browser.js("['artist', 'title'].map((n) => document.querySelector(`form.request-form [name=${n}]`).value)")
    assert names == ["Radiohead", "Creep"]  # left as typed
    browser.click("#found section.nothing .miss-request")
    assert browser.wait("document.getElementById('request-box').open")
    browser.click('form.request-form button[type="submit"]')
    path, fields = posted.next(1)
    assert path == "/request" and (fields["artist"], fields["title"]) == ("Radiohead", "Creep")
    assert "youtube" not in fields, fields
