"""caracole.viewer: the key list, the twelve keys a tap away (page.py ``_KEY_LIST``, viewer.js ``drawKeyList``).

The key between − and + is a button: a tap opens the twelve keys in the song's mode, the key as written first (on an
instrument with no capo, the key the song sounds in), the one played pressed; choosing one transposes the song there,
the nearest way, as Easy keys does (the capo stays), and closes the list. It is a layer, as the settings are: docked on
the bar on a phone, a right-hand rail in the settings' place from 900 px, one step of the history while it is open;
Back, Escape and its × close it. A sheet with no key has none; nor has a harmonica tab's page, whose −/+ move its harp.
"""

from __future__ import annotations


from caracole.viewer import build_viewer, viewer_csp

from helpers.browser import in_chromium
from helpers.viewer_pages import viewer, written
from test_viewer_bar import MINOR, UG_CHO
from test_viewer_necks import reload, served

OPEN = "!document.querySelector('#key-list').hidden"
SHUT = "document.querySelector('#key-list').hidden"

# Each key in the list: what it says and whether it is pressed.
KEYS = "[...document.querySelectorAll('#key-items button')].map((b) => [b.textContent, b.getAttribute('aria-pressed')])"


# The bar's key, in short, and what it says changed under it.
SAID = ("[document.querySelector('#key-now .k').textContent, document.querySelector('#key-now .d').textContent,"
        " location.hash, document.activeElement.id]")


def chosen(b, k: int) -> None:
    """The key list opened from the bar's key, and key ``k`` (0, as written, to 11) chosen there: the list closed."""
    b.click("#key-now")
    assert b.wait(OPEN)
    b.click(f'#key-items button[data-k="{k}"]')
    assert b.wait(SHUT)


def settled(b) -> None:
    """Once the list's step of the history is off again (the page's own entry, the address carried down)."""
    assert b.wait("!(history.state && history.state.caracoleLayer)")


# --- the page as written ---------------------------------------------------------------------------


# --- what it shows -----------------------------------------------------------------------------------


# --- what it does ------------------------------------------------------------------------------------


@in_chromium
def test_a_key_chosen_moves_the_song_there_the_nearest_way_and_the_list_closes(tmp_path):
    with viewer(tmp_path, written(tmp_path, MINOR)) as b:
        chosen(b, 4)
        four = b.js(SAID)
        settled(b)
        b.click("#key-now")
        assert b.wait(OPEN)
        again = b.js(KEYS)
        b.click('#key-items button[data-k="0"]')  # as written again
        assert b.wait(SHUT)
        written_again = b.js(SAID)
        settled(b)
        chosen(b, 11)  # a semitone down, the nearest way, never eleven up
        eleven = b.js(SAID)
    assert four == ["Em (+4)", "minor", "#t=4", "key-now"]
    assert [p for _, p in again] == ["false"] * 4 + ["true"] + ["false"] * 7
    assert written_again[:3] == ["Cm", "minor", ""]
    assert eleven == ["Bm (−1)", "minor", "#t=-1", "key-now"]
    with viewer(tmp_path, written(tmp_path, UG_CHO, name="Capo")) as b:  # G shapes, capo 2
        chosen(b, 2)
        capo = b.js(SAID) + [b.js("document.querySelector('#capo-at').textContent")]
    assert capo == ["A (+2)", "major", "#t=2", "key-now", "2"]  # the capo stays where it was


@in_chromium
def test_served_in_its_sandbox_with_no_storage_a_key_chosen_is_kept_by_the_address(tmp_path):
    sheet = "/Artist/Title/sheet.html"
    with served({sheet: (build_viewer(MINOR), viewer_csp)}) as site, viewer(tmp_path, site + sheet) as b:
        storage = b.js("(() => { try { localStorage.getItem('x'); return true; } catch (err) { return false; } })()")
        chosen(b, 2)
        settled(b)
        reload(b)
        kept = b.js(SAID)
    assert storage is False
    assert kept[:3] == ["Dm (+2)", "minor", "#t=2"]
