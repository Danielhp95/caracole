"""The library list's letter slider (library.js ``letterTab``), in Chromium: on a list long enough, sorted by artist,
the slider at its edge takes the list to a letter's first artist, dragged with a finger or stepped with the keyboard.
The letters are those of the list's own order (each artist's sort key, ``section.artist``'s ``data-artist``), each
once. tests/helpers/big_library.py's library of 400 songs, opened as a file."""

from __future__ import annotations

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError

pytestmark = CHROMIUM_MARKS

PHONE = {"width": 390, "height": 844, "mobile": True}
FRAMES = "new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))"
SLIDER = "document.querySelector('#library-view [role=slider]')"
# The list's letters in its order, each once: a sort key's first letter upper-cased, "#" for anything but a to z.
LETTERS = r"""(() => {
  const out = [];
  for (const s of document.querySelectorAll('#list section.artist')) {
    const c = s.dataset.artist.charAt(0);
    const letter = c >= 'a' && c <= 'z' ? c.toUpperCase() : '#';
    if (!out.includes(letter)) out.push(letter);
  }
  return out;
})()"""
# How far the first artist of the letter LETTER is below the bar kept at the top, in px.
BELOW_BAR = r"""(() => {
  const first = [...document.querySelectorAll('#list section.artist')].find((s) => {
    const c = s.dataset.artist.charAt(0);
    return (c >= 'a' && c <= 'z' ? c.toUpperCase() : '#') === LETTER;
  });
  return first.getBoundingClientRect().top - document.querySelector('.searchbar').getBoundingClientRect().bottom;
})()"""


@pytest.fixture(scope="module")
def big(tmp_path_factory):
    from helpers.big_library import build

    return build(tmp_path_factory.mktemp("letters") / "lib", 400).resolve().as_uri()


def _open(tmp_path, url):
    try:
        b = Browser(tmp_path / "chrome", **PHONE)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    try:
        b.open(url)
        assert b.wait("document.body.dataset.filled === '1'", 60)
        b.js(FRAMES)
    except BaseException:
        b.close()
        raise
    return b


def _below_bar(b, letter):
    b.js(FRAMES)
    b.js(FRAMES)
    b.scroll_settled()
    return b.js(BELOW_BAR.replace("LETTER", repr(letter)))


def test_dragging_the_slider_takes_the_list_to_a_letters_first_artist(big, tmp_path):
    b = _open(tmp_path, big)
    try:
        letters = b.js(LETTERS)
        assert len(letters) > 10, letters
        assert b.wait(f"{SLIDER} !== null && !{SLIDER}.closest('[hidden]')")
        x, top, height = b.js(f"(() => {{ const r = {SLIDER}.getBoundingClientRect(); "
                              "return [r.left + r.width / 2, r.top, r.height]; })()")
        target = letters[len(letters) // 2]
        b.send("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": x, "y": top + 2}])
        y, said = top + 2, None
        while y < top + height - 2:
            y += 3
            b.send("Input.dispatchTouchEvent", type="touchMove", touchPoints=[{"x": x, "y": y}])
            said = b.js(f"{SLIDER}.getAttribute('aria-valuetext')")
            if said == target:
                break
        b.send("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])
        assert said == target, (said, target, letters)
        assert abs(_below_bar(b, target) - 8) <= 2  # its first artist just under the bar (scroll-margin-top)
    finally:
        b.close()


def test_the_keyboard_steps_the_slider_to_the_next_letter(big, tmp_path):
    b = _open(tmp_path, big)
    try:
        letters = b.js(LETTERS)
        b.js("scrollTo(0, document.scrollingElement.scrollHeight / 3)")
        b.scroll_settled()
        b.js(FRAMES)
        b.js(f"{SLIDER}.focus()")
        now = b.js(f"{SLIDER}.getAttribute('aria-valuetext')")
        assert now in letters, (now, letters)
        b.press("ArrowDown")
        nxt = letters[letters.index(now) + 1]
        assert b.wait(f"{SLIDER}.getAttribute('aria-valuetext') === {nxt!r}")
        assert abs(_below_bar(b, nxt) - 8) <= 2
        b.press("ArrowUp")
        assert b.wait(f"{SLIDER}.getAttribute('aria-valuetext') === {now!r}")
        assert abs(_below_bar(b, now) - 8) <= 2
    finally:
        b.close()


def test_the_slider_shows_once_the_library_is_shown_after_the_page_opened_on_another_tab(big, tmp_path):
    b = _open(tmp_path, big + "#tab=songbooks")
    try:
        assert b.js("document.body.dataset.tab") == "songbooks"
        b.js(FRAMES)
        b.click("#tab-library")
        assert b.wait(f"{SLIDER} !== null && !{SLIDER}.closest('[hidden]')")
    finally:
        b.close()


def test_sorted_by_title_a_jump_to_the_end_says_its_letter_at_once(big, tmp_path):
    b = _open(tmp_path, big + "#sort=title")
    try:
        assert b.wait(f"{SLIDER} !== null && !{SLIDER}.closest('[hidden]')")
        b.js("scrollTo(0, document.scrollingElement.scrollHeight)")
        b.js(FRAMES)
        b.js(FRAMES)
        soon = b.js(f"{SLIDER}.getAttribute('aria-valuenow')")
        b.js("new Promise((done) => setTimeout(done, 1500))")
        later = b.js(f"{SLIDER}.getAttribute('aria-valuenow')")
        assert later != "0"
        assert soon == later
    finally:
        b.close()


def test_the_slider_ends_where_the_panel_of_the_songs_picked_begins(big, tmp_path):
    # Under the panel its tab showed no letter and took no finger: the list's end was out of its reach.
    b = _open(tmp_path, big)
    try:
        b.click("#tab-songbooks")
        b.click("#songbooks .new-book")
        assert b.wait("document.body.classList.contains('selecting')")
        b.js("scrollTo(0, document.scrollingElement.scrollHeight)")
        b.scroll_settled()
        b.js(FRAMES)
        tab, panel = b.js(f"[{SLIDER}.querySelector('.lt-tab').getBoundingClientRect().bottom, "
                          "document.querySelector('.pickbar').getBoundingClientRect().top]")
        assert tab <= panel + 1, (tab, panel)
    finally:
        b.close()
