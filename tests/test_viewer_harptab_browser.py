"""harmonica-N.html in Chromium (viewer/harptab_page.py, harptab.js): each hole drawn over its syllable, wrapping
between words on a phone and never parting a hole from its syllable; a hole tapped heard at its note on the harp
chosen, a line's ▶ playing it hole by hole, lighting each, and stopping; the harp's −/+ and Notes; dark mode; a tab
caracole can't read, as its text; how a tab was read, what it couldn't read kept in place, its effects on their
holes, and a row read with low confidence as written. The sound is recorded as test_viewer_sound.py records it
(``SCHEDULE``)."""

from __future__ import annotations

import tempfile
from contextlib import contextmanager
from pathlib import Path

from helpers.browser import CHROMIUM_MARKS, Browser
from helpers.viewer_pages import sheet_for

from caracole.viewer.harptab_page import build_harmonica_viewer
from caracole.viewer.page import HERE

from test_viewer_sound import FADE, SCHEDULE, silent_after, strum_timers, strums, tapped

pytestmark = CHROMIUM_MARKS  # every test here opens the page in Chromium

TABS = Path(__file__).parent / "fixtures" / "harptabs" / "tabs"
PHONE = {"width": 390, "height": 844, "mobile": True}
# A D harp's hole 8 blown (F#6), drawn (E6), its 7 blown (D6), its -6 (B5); an Eb harp's 8 blown (G6).
F_SHARP_6, E_6, D_6, G_6 = "1479.98", "1318.51", "1174.66", "1567.98"


def tab(stem: str) -> str:
    return (TABS / f"{stem}.txt").read_text(encoding="utf-8")


def written(tmp_path: Path, text: str, **given) -> str:
    """The page of the tab ``text``, written where render.py writes it; its address."""
    html = build_harmonica_viewer(text, **({"title": "Synthetic Song", "artist": "Placeholder Band",
                                            "tab_file": "harmonica-1.txt", "page_key": "D"} | given))
    path = tmp_path / "Placeholder Band" / "Synthetic Song" / "harmonica-1.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    (path.parent / "harmonica-1.txt").write_text(text, encoding="utf-8")
    return path.as_uri()


@contextmanager
def opened(tmp_path: Path, address: str, *, schedule: bool = False, **size):
    with Browser(Path(tempfile.mkdtemp(prefix="profile-", dir=tmp_path)), **(PHONE | size)) as b:
        if schedule:
            b.send("Page.addScriptToEvaluateOnNewDocument", source=SCHEDULE)
        b.open(address)
        assert b.wait("document.documentElement.dataset.ready === '1'")
        html = Path(address.removeprefix("file://").split("#")[0].replace("%20", " ")).read_text("utf-8")
        strum = (HERE / "strum.js").read_text(encoding="utf-8")
        first = html[:html.index(strum)].count("\n") + 1
        b.strum_lines = range(first, first + strum.count("\n") + 1)
        yield b


def test_a_hole_tapped_sounds_its_note_on_the_harp_chosen_and_the_harps_plus_moves_it(tmp_path):
    with opened(tmp_path, written(tmp_path, tab("588_hotel-california"))) as b:
        assert b.js("document.getElementById('harp-name').textContent") == "D harp"
        # The harp's second line is its position alone, and a tab with no sheet has none: harptabs' key is the header's.
        assert b.js("document.getElementById('harp-why').textContent") == ""
        b.click('#sheet .h[data-i="0"]')  # 8 blown
        assert b.wait("document.documentElement.dataset.heard === '%s'" % F_SHARP_6)
        lit = b.js("document.querySelector('#sheet .h[data-i=\"0\"]').classList.contains('on')")
        b.click("#h-up")
        assert b.js("document.getElementById('harp-name').textContent") == "Eb harp"
        assert b.js("location.hash") == "#harp=Eb"
        b.click('#sheet .h[data-i="0"]')
        assert b.wait("document.documentElement.dataset.heard === '%s'" % G_6)
        b.click('#sheet .h[data-i="3"]')  # 8 drawn, on the Eb harp: F6
        assert b.wait("document.documentElement.dataset.heard === '1396.91'")
    assert lit is True


def test_the_address_keeps_the_harp_notes_and_text_size(tmp_path):
    with opened(tmp_path, written(tmp_path, tab("588_hotel-california")) + "#harp=A&notes=1&fs=22") as b:
        found = b.js("[document.getElementById('harp-name').textContent, document.querySelector('#sheet .h').textContent,"
                     " getComputedStyle(document.documentElement).getPropertyValue('--fs')]")
        b.click("#more")
        b.click("#bigger")
        address = b.js("location.hash")
    assert found == ["A harp", "C#6", "22px"]
    assert address == "#harp=A&notes=1&fs=24"


# Each hole lit, in the order it lights (a MutationObserver on the holes' class).
LIGHTS = """window.lit = [];
new MutationObserver((changes) => changes.forEach((c) => {
  if (c.target.classList.contains('on')) window.lit.push(Number(c.target.dataset.i));
})).observe(document.getElementById('sheet'), { subtree: true, attributes: true, attributeFilter: ['class'] });"""


def test_a_lines_play_sounds_it_hole_by_hole_lighting_each_then_ends(tmp_path):
    text = "8 -8 7 -6\nla la la la\n"
    with opened(tmp_path, written(tmp_path, text), schedule=True) as b:
        b.js(LIGHTS)
        b.click('#sheet .rp[data-row="0"]')
        assert b.js("document.querySelector('.rp').getAttribute('aria-pressed')") == "true"
        assert b.wait("document.querySelector('.rp').getAttribute('aria-pressed') === 'false'", 10)
        found = strums(b)
        lit, on = b.js("window.lit"), b.js("document.querySelectorAll('#sheet .h.on').length")
        assert b.wait("log.context.state === 'suspended'", 8)  # silent, it lets the device's audio sleep
        timers = strum_timers(b)
    assert [s["heard"] for s in found] == [F_SHARP_6, E_6, D_6, "987.77"]
    beat = 60 / 132
    assert all(abs((b2["when"] - a["when"]) - beat) < 1e-6 or b2["when"] - a["when"] > beat
               for a, b2 in zip(found, found[1:]))
    assert lit == [0, 1, 2, 3] and on == 0 and timers == []


def test_a_line_playing_stops_when_its_play_is_pressed_again_and_nothing_of_it_sounds_after(tmp_path):
    with opened(tmp_path, written(tmp_path, tab("588_hotel-california")), schedule=True) as b:
        b.js(LIGHTS)
        b.click('#sheet .rp[data-row="0"]')
        assert b.wait("window.lit.length >= 3", 10)
        at = tapped(b, "(() => { const t = log.context.currentTime; document.querySelector('.rp').click(); return t; })()")
        state = b.js("[document.querySelector('.rp').getAttribute('aria-pressed'), "
                     "document.querySelectorAll('#sheet .h.on').length]")
        assert b.wait("log.context.currentTime > %f" % (at + FADE + 0.1), 5)
        lit = b.js("window.lit")
        silent_after(b, at)
        assert b.wait("log.context.state === 'suspended'", 8)
        timers = strum_timers(b)
    assert state == ["false", 0]
    assert lit == list(range(len(lit))) and 3 <= len(lit) < 12  # in its order, and no further once stopped
    assert timers == []


def test_a_tab_caracole_cant_read_is_its_text_with_aa_and_scrolling_alone(tmp_path):
    arrows = "ARMONICA C\n↑3 ↓3 ↑4 ↓4 ↑5\n↓5 ↑6 ↓6 ↑6\n"  # a notation no tabber's key here gives
    with opened(tmp_path, written(tmp_path, arrows)) as b:
        found = b.js("""[document.querySelector('#sheet pre.tab').textContent.split('\\n')[0],
          document.querySelectorAll('#sheet .h').length, document.getElementById('bar').hidden,
          Boolean(document.getElementById('h-up')), Boolean(document.getElementById('notes')),
          getComputedStyle(document.getElementById('scroll')).display !== 'none',
          document.documentElement.scrollWidth]""")
        b.click("#more")
        b.click("#bigger")
        size = b.js("getComputedStyle(document.documentElement).getPropertyValue('--fs')")
    assert found == ["ARMONICA C", 0, False, False, False, True, 390]
    assert size == "20px"


# --- the overlay, from 1200 px: Harmonica first, its harp the page's, then Guitar (overlay.js) ------------------

WIDE_SCREEN = {"width": 1400, "height": 1000, "mobile": False}


def test_served_with_no_storage_the_screens_choices_go_to_the_tabs_page_and_back(tmp_path):
    # In caracole serve's sandbox the address alone keeps them: the versions list's Harmonica row, to the tab's page, takes on the
    # rail hidden, the pinyin, the Chinese characters and the instrument, as a version's link in the list does, and
    # its ‹ back to the chord sheet brings them back.
    from caracole.viewer import build_viewer, viewer_csp
    from test_viewer_harptab_page import TAB_D, a_song
    from test_viewer_necks import served

    sheet = build_viewer(a_song(), key="Am", key_source="tab", harmonica=[
        {"name": "harmonica-1.txt", "href": "harmonica-1.txt", "page": "harmonica-1.html", "harp": 2}],
        kinds={"sheet": "sheet", "page": "sheet.html", "groups": [{"kind": "harmonica", "items": [
            {"name": "harmonica-1.txt", "label": "Harmonica tab 1 · harptabs", "page": "harmonica-1.html"}]}]})
    harp = build_harmonica_viewer(TAB_D, title="Synthetic Song", artist="Placeholder Band",
                                  tab_file="harmonica-1.txt", cho=a_song(), key="Am", key_source="tab",
                                  back="sheet.html")
    folder = "/Placeholder%20Band/Synthetic%20Song/"
    ready = "!window.before && document.documentElement.dataset.ready === '1'"
    with served({folder + "sheet.html": (sheet, viewer_csp), folder + "harmonica-1.html": (harp, viewer_csp)}) as site, \
            Browser(Path(tempfile.mkdtemp(prefix="profile-", dir=tmp_path)), **WIDE_SCREEN) as b:
        b.open(site + folder + "sheet.html#py=1&trad=1")
        assert b.wait("document.documentElement.dataset.ready === '1'")
        sheet_for(b, "harmonica")
        b.click("#necks .nk-hide")
        b.click("#ver-now")
        assert b.wait("!document.querySelector('#version-list').hidden")
        row = "#version-list .kind-group[data-kind=harmonica] a"
        link = b.js(f"document.querySelector('{row}').getAttribute('href')")
        b.js(f"window.before = true; document.querySelector('{row}').click()")
        assert b.wait(ready)
        there = [b.js("location.pathname.endsWith('harmonica-1.html')"), b.js("document.getElementById('necks').hidden")]
        back = b.js("document.querySelector('a.back').getAttribute('href')")
        b.js("window.before = true; document.querySelector('a.back').click()")
        assert b.wait(ready)
        home = [b.js("location.pathname.endsWith('sheet.html')"), b.js("document.getElementById('necks').hidden"),
                b.js("location.hash")]
    assert link == "harmonica-1.html#necks=0&py=1&trad=1&inst=harmonica"
    assert there == [True, True]
    assert back == "sheet.html#necks=0&py=1&trad=1&inst=harmonica"
    assert home[:2] == [True, True]
    assert all(part in home[2] for part in ("necks=0", "py=1", "trad=1", "inst=harmonica"))


# --- how a tab was read: Spokey Dokey, in its tabber's own notation ------------------------------------------------
