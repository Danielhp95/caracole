"""caracole.viewer: the settings (⋯) and a chord's card leave the song in view (viewer.js, viewer.css).

Neither is modal: no scrim, and nothing behind it out of reach. On a phone each docks at the foot,
above the bar, the settings in at most 45 % of the screen and the card in about 200 px, and the song
scrolls under them; from 900 px wide the settings are a rail beside the song and the card a popover
by its chord. Another chord tapped fills the card that is open; Escape closes the one on top, and the
focus goes back to what opened it. The tests tap, drag and press keys in a Chromium of their own on
real time (helpers/browser.py's ``Browser``).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from helpers import looks, viewer_pages as pages
from helpers.browser import Browser, in_chromium
from helpers.viewer_pages import click_at, tap_at

from caracole.viewer import build_viewer

FIXTURES = Path(__file__).parent / "fixtures" / "chordpro"
UG_CHO = (FIXTURES / "ug_sheet.cho").read_text(encoding="utf-8")  # G shapes, capo 2
# Long enough to scroll on any screen: G, D, Em, C, G/B, Am and F (data-c 0 to 6), with a capo.
LONG = "{title: Long Song}\n{artist: Synthetic}\n{key: G}\n{capo: 2}\n" + "".join(
    f"{{comment: Verse {n}}}\n[G]Synthetic line [D]number {n} [Em]made up to [C]scroll by\n[G/B]and [Am]on it [F]goes\n\n"
    for n in range(40))
PHONE = {"width": 390, "height": 844, "mobile": True}
DESKTOP = {"width": 1280, "height": 800, "mobile": False}

# Where the settings, the card, the bar, the sheet and the pill are on the screen (None: not shown),
# and what the page says about them.
LOOK = """(() => {
  const q = (s) => document.querySelector(s);
  const box = (el) => {
    if (!el || el.hidden || !el.getClientRects().length) return null;
    const r = el.getBoundingClientRect();
    return {top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right),
            width: Math.round(r.width), height: Math.round(r.height)};
  };
  const seen = (el) => Boolean(box(el)) && getComputedStyle(el).visibility === "visible";
  const active = document.activeElement;
  return {panel: box(q("#panel")), card: box(q("#card")), bar: box(q("#bar")), sheet: box(q("#sheet")),
          pill: box(q("#pill")), panelSeen: seen(q("#panel")), cardSeen: seen(q("#card")),
          name: q("#card-name").textContent, more: q("#more").getAttribute("aria-expanded"),
          focus: active ? active.id || active.className : "", chord: active ? active.closest("#sheet .c") !== null : false,
          inert: q(".page").inert || q("#bar").inert || q("#pill").inert, scrim: q("#scrim") !== null,
          y: Math.round(scrollY), page: document.documentElement.scrollWidth, width: innerWidth,
          client: document.documentElement.clientWidth};  // innerWidth less a desktop's scroll bar
})()"""


def written(tmp_path: Path, cho: str = LONG, name: str = "Title") -> str:
    return pages.written(tmp_path, cho, name)


def viewer(tmp_path: Path, url: str | None = None, **options):
    """The viewer at ``url`` (the long sheet's, by default) in a Chromium of its own, once its script ran."""
    return pages.viewer(tmp_path, url or written(tmp_path), **options)


def look(b: Browser) -> dict:
    return b.js(LOOK)


def chord(b: Browser, name: str, *, below: int = 0, above: int | None = None) -> list[float]:
    """The middle of a chord ``name`` that a finger or the mouse reaches (on top, nothing over it), between
    ``below`` and ``above`` px down the screen; it is ``window.picked`` for the test to ask about."""
    found = b.js(f"""(() => {{
      const limit = {above if above is not None else "innerHeight"};
      const el = [...document.querySelectorAll('#sheet .c')].find((c) => {{
        const r = c.getBoundingClientRect();
        if (c.textContent !== {name!r} || r.top < {below} || r.bottom > limit) return false;
        const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        return hit === c || c.contains(hit);
      }});
      if (!el) return null;
      window.picked = el;
      const r = el.getBoundingClientRect();
      return [r.left + r.width / 2, r.top + r.height / 2, r.top, r.bottom, r.left, r.right];
    }})()""")
    assert found, f"no {name} in reach"
    return found


# --- the page as written ---------------------------------------------------------------------------


# --- the settings ------------------------------------------------------------------------------------


# --- what the settings hold, top to bottom ------------------------------------------------------------

IN_E = "{title: In E}\n{artist: Synthetic}\n{key: E}\n{comment: Verse}\n[E]la la [A]la la [B7]la la [E]la\n"
# The bar's word under its key ("capo 2 · +1", "key").
SHIFT = "(document.querySelector('#key-now .k').textContent.split(' (')[1] || '').replace(')', '')"  # the move the bar's key says in brackets ("+2"), "" for none


def mode(b: Browser, name: str) -> None:
    """The settings' mode ``name``, chosen in its menu as a hand chooses it."""
    b.js(f"""(() => {{ const m = document.getElementById('mode-pick');
      m.value = [...m.options].find((o) => o.textContent.split(' · ')[0] === {name!r}).value;
      m.dispatchEvent(new Event('change', {{bubbles: true}})); }})()""")


@in_chromium
def test_the_mode_menu_calls_the_songs_mode_original(tmp_path):
    # The owner's word (2026-12-28): "Major · original", where it said "the song's own".
    with viewer(tmp_path, written(tmp_path, IN_E)) as b:
        said = "[...document.querySelectorAll('#mode-pick option')].map((o) => o.textContent)"
        before = b.js(said)
        mode(b, "Dorian")
        after = b.js(said)
    assert [o for o in before if " · " in o] == ["Major · original"], before
    assert after == before  # another mode played: the original's name stays on the original


@in_chromium
def test_reset_all_and_the_key_list_bring_the_transposition_back(tmp_path):
    # The settings have no Transpose (the owner's pick of 2026-12-01): the bar's key list's key as written goes back to
    # the sheet as written, Reset all to the PDF's transposition.
    page = tmp_path / "Artist" / "Moved" / "sheet.html"
    page.parent.mkdir(parents=True)
    page.write_text(build_viewer(LONG, transpose=2), encoding="utf-8")
    with viewer(tmp_path, page.as_uri()) as b:
        pdf = b.js(SHIFT)
        b.click("#t-down")
        b.click("#key-now")
        b.click("#key-items .key-as")
        written_key = b.js(SHIFT)
        b.click("#more")
        assert b.js(looks.look("#reset-all")) == looks.EDGE
        b.click("#reset-all")
        back = b.js(SHIFT)
    # G shapes with the sheet's capo 2: how far the PDF moved them
    assert pdf == "+2" and written_key == "" and back == "+2"


@in_chromium
def test_the_capos_reset_is_a_button_to_be_seen(tmp_path):
    with viewer(tmp_path) as b:
        b.click("#more")
        b.click("#capo-up")
        assert b.wait("document.getElementById('reset-capo').checkVisibility()")
        assert b.js(looks.look("#reset-capo")) == {**looks.soft(""), "raised": False}  # in the capo's own row, 24 px high


# --- a chord's card ------------------------------------------------------------------------------------


@in_chromium
def test_an_open_card_follows_the_key_and_the_mode(tmp_path):
    with viewer(tmp_path, **DESKTOP) as b:
        click_at(b, *chord(b, "G", below=150)[:2])
        b.click("#t-up")
        up = b.js("[document.querySelector('#card-name').textContent,"
                  " document.querySelector('#diagram svg').getAttribute('aria-label')]")
        b.click("#more")
        mode(b, "Minor")
        minor = look(b)
        sheet = b.js("window.picked.textContent")
    assert up == ["Ab", "Ab"]
    assert minor["name"] == sheet and sheet.endswith("m")  # its minor chord, as the sheet now names it
    assert minor["card"] and minor["panel"]  # both open, side by side


# The card's notes, each with its interval (its title), and its scale for a solo: its name and its notes (its title);
# and the line they share, as it reads.
NOTES = """({notes: [...document.querySelectorAll('#card-tones .tn')].map((t) => [t.textContent, t.title]),
  scale: document.querySelector('#card-scale .sn') ? [document.querySelector('#card-scale .sn').textContent,
    document.getElementById('card-scale').title.split(': ')[1]] : null,
  line: document.getElementById('card-notes').textContent,
  name: document.getElementById('card-name').textContent,
  box: (() => { const r = document.getElementById('card').getBoundingClientRect(); return [Math.round(r.top), Math.round(r.height)]; })()})"""
IN_C = "{title: Notes}\n{artist: Synthetic}\n{key: C}\n{comment: Verse}\n[C]made [Dm7]up [G7]words [C]here\n"


@in_chromium
def test_a_chords_card_lists_its_notes_and_the_scale_for_a_solo_over_it(tmp_path):
    with viewer(tmp_path, written(tmp_path, IN_C)) as b:
        tap_at(b, *chord(b, "Dm7")[:2])
        assert b.wait("!document.getElementById('card').hidden")
        dm7 = b.js(NOTES)
        b.click("#t-up")
        b.click("#t-up")
        em7 = b.js(NOTES)
        b.js("document.querySelectorAll('#alts .alt')[1].click()")  # an alternative, tried
        tried = b.js(NOTES)
    assert dm7["notes"] == [["D", "R"], ["F", "♭3"], ["A", "5"], ["C", "♭7"]]
    assert dm7["scale"] == ["D Dorian", "D E F G A B C"]
    assert dm7["line"] == "D · F · A · C · D Dorian"  # one line (the owner's 6 G)
    assert em7["name"] == "Em7" and em7["notes"] == [["E", "R"], ["G", "♭3"], ["B", "5"], ["D", "♭7"]]
    assert em7["scale"] == ["E Dorian", "E F# G A B C# D"]
    assert tried["name"] != "Em7" and tried["notes"] and tried["notes"] != em7["notes"] and tried["scale"]
    assert dm7["box"] == em7["box"]  # the card holds still from chord to chord
    # An alternative tried brings Play … for every …: the card grows by its line alone, nothing kept for it before
    # (the owner's ask of 2026-12-04: no blank band above the notes).
    assert 0 < tried["box"][1] - dm7["box"][1] <= 60, (dm7["box"], tried["box"])


@in_chromium
def test_a_card_for_a_chord_caracole_cant_read_lists_no_notes(tmp_path):
    with viewer(tmp_path, written(tmp_path, "{title: T}\n{comment: V}\n[N.C.]made [Xq]up\n"), **DESKTOP) as b:
        b.js("document.querySelector('#sheet .c').click()")
        assert b.wait("!document.getElementById('card').hidden")
        seen = b.js(NOTES)
    assert seen["notes"] == [] and seen["scale"] is None and seen["name"] == "N.C." and seen["line"] == ""


# --- both open: Escape, and the focus ---------------------------------------------------------------------


@in_chromium
@pytest.mark.parametrize("size", [PHONE, DESKTOP], ids=["phone", "desktop"])
def test_escape_closes_the_one_on_top_and_the_focus_goes_back_to_its_opener(tmp_path, size):
    with viewer(tmp_path, **size) as b:
        b.js("document.querySelector('#more').focus()")
        b.press("Enter")
        settings = look(b)
        b.js("window.picked = document.querySelectorAll('#sheet .c')[2]; picked.focus()")
        b.press("Enter")  # a chord's card, over the settings
        both = look(b)
        b.press("Escape")
        card_closed = look(b)
        on_chord = b.js("document.activeElement === window.picked")
        b.press("Escape")  # the settings (a desktop's), from the chord: the focus stays where you are
        all_closed = look(b)
        stayed = b.js("document.activeElement === window.picked")
    assert settings["panel"] and settings["focus"] == "panel-title"
    assert both["card"] and both["focus"] == "card-name" and both["cardSeen"]
    # On a phone the card takes the settings' place, one layer at a time; side by side on a desktop.
    assert (both["panel"] is not None) is (size is DESKTOP) and both["panelSeen"] is (size is DESKTOP)
    assert card_closed["card"] is None and on_chord
    assert card_closed["panelSeen"] is (size is DESKTOP)  # on a phone nothing under it
    assert all_closed["panel"] is None and stayed


# --- in a songbook ---------------------------------------------------------------------------------------


# --- exporting the version -------------------------------------------------------------------------


# Served, a press on a link goes nowhere in these tests (no server answers /export.pdf here): a listener of the test's,
# after the page's own, notes where it would have gone and whether the page kept it from going, and stops it.
STOP_LINKS = """(() => { window.went = []; window.addEventListener('click', (e) => {
  const a = e.target instanceof Element ? e.target.closest('a[href]') : null;
  if (a) { window.went.push([a.getAttribute('href'), e.defaultPrevented]); e.preventDefault(); } }); })()"""
# Export PDF's question, while it is open: its words, its answers ([words, address, primary]), and whether it is
# modal with the focus in it.
ASKED = """(() => { const d = document.getElementById('export-ask'); if (!d || !d.open) return null;
  const q = (s) => d.querySelector(s);
  return {title: q('#ask-title').textContent, version: q('#ask-version').textContent, what: q('#ask-what').textContent,
    answers: [...d.querySelectorAll('.ask-acts > *')].map((b) => [b.textContent, b.getAttribute('href'),
      b.classList.contains('primary')]),
    modal: d.matches(':modal'), focus: d.contains(document.activeElement)}; })()"""
SHEET_PATH = "/Artist/Files/sheet.html"
EXPORTS = "/export.pdf?sheet=Artist%2FFiles%2Fsheet.html"


def press_export(b) -> None:
    """The settings opened, and Export PDF pressed."""
    b.js(STOP_LINKS)
    b.click("#more")
    b.click("#export")


@in_chromium
def test_export_downloads_the_own_version_at_once(tmp_path):
    # Served, Export PDF is a link to the download itself: pressed on the song's own version, where the page opens,
    # it goes there at once, and the page stays where it is (the sandbox allows downloads).
    from caracole.viewer import viewer_csp
    from test_viewer_necks import served

    pages_served = {SHEET_PATH: (build_viewer(IN_E), viewer_csp),
                    "/Artist/Mine/sheet.html": (build_viewer(IN_E, start="t=2&capo=0"), viewer_csp)}
    with served(pages_served) as site, viewer(tmp_path, site + SHEET_PATH + "#fs=20") as b:
        press_export(b)
        plain = [b.js("window.went"), b.js(ASKED)]
    with served(pages_served) as site, viewer(tmp_path, site + "/Artist/Mine/sheet.html") as b:
        press_export(b)  # the song's own version is its [version]: two up, where the page opens
        mine = [b.js("window.went"), b.js(ASKED)]
    assert plain == [[[EXPORTS + "&fs=20", False]], None]
    # its address names no version (nobody chose one there): /export.pdf reads none as the song's own
    assert mine == [[["/export.pdf?sheet=Artist%2FMine%2Fsheet.html", False]], None]


@in_chromium
def test_a_changed_version_asks_before_downloading(tmp_path):
    from caracole.viewer import viewer_csp
    from test_viewer_necks import served

    with served({SHEET_PATH: (build_viewer(IN_E), viewer_csp)}) as site, viewer(tmp_path, site + SHEET_PATH) as b:
        b.js(STOP_LINKS)
        b.click("#more")
        b.js("document.getElementById('capo-up').click(); document.getElementById('capo-up').click()")  # capo 2
        b.click("#export")
        assert b.wait("document.getElementById('export-ask').open")
        asked = b.js(ASKED)
        went = b.js("window.went")
        b.press("Escape")
        escaped = [b.js(ASKED), b.js("[document.activeElement.id, document.getElementById('panel').hidden]")]
        b.click("#export")
        assert b.wait("document.getElementById('export-ask').open")
        b.click("#ask-cancel")
        cancelled = [b.js(ASKED), b.js("window.went")]
        b.click("#export")
        b.click("#ask-x")
        closed = b.js(ASKED)
        b.click("#export")
        b.click("#ask-just")
        just = [b.js(ASKED), b.js("window.went.at(-1)")]
        b.click("#export")
        b.click("#ask-mine")
        mine = [b.js(ASKED), b.js("window.went.at(-1)")]
        b.click("#export")  # made yours on this page: the next one downloads at once
        again = [b.js(ASKED), b.js("window.went.at(-1)")]
        b.js("document.getElementById('capo-down').click()")
        b.click("#export")  # another version again: asked again
        other = b.js(ASKED)
    link = EXPORTS + "&capo=2"
    assert asked == {"title": "Make this your version of In E?", "version": "D Major, capo 2",  # D shapes, sounding E
                     "what": "Its PDF, sheet and songbooks start there.",
                     "answers": [["Make mine", link + "&mine=1", True], ["Download only", link, False],
                                 ["Cancel", None, False]],
                     "modal": True, "focus": True}
    assert went == [[link, True]]  # the press itself went nowhere
    assert escaped == [None, ["export", False]]  # Escape: the question alone, the focus back on Export PDF
    assert cancelled == [None, [[link, True]] * 2] and closed is None  # two presses, neither going anywhere
    assert just == [None, [link, False]] and mine == [None, [link + "&mine=1", False]]
    assert again == [None, [link, False]]
    assert other is not None and other["version"] == "Eb Major, capo 1"


@in_chromium
def test_reading_settings_are_no_change(tmp_path):
    # Text size, scroll speed, the rail of necks, the chord names, the strum's loudness: none moves the song, so the
    # song's own version still downloads at once
    from caracole.viewer import viewer_csp
    from test_viewer_necks import served

    with served({SHEET_PATH: (build_viewer(IN_E), viewer_csp)}) as site, \
            viewer(tmp_path, site + SHEET_PATH, **DESKTOP) as b:
        b.js(STOP_LINKS)
        b.click("#more")
        b.click("#bigger")
        b.js("[...document.querySelectorAll('#names > button')][1].click()")  # + Numerals
        b.js("document.querySelectorAll('#volumes > button')[0].click()")  # the strum Off
        b.click("#necks-toggle")  # the rail of necks hidden, by the bar's button
        b.js("document.getElementById('pill-faster').click()")
        address = b.js("location.hash")
        b.click("#export")
        went = [b.js("window.went"), b.js(ASKED)]
    assert "fs=" in address and "nm=both" in address and "vol=0" in address and "necks=0" in address
    assert went[1] is None and went[0] == [[EXPORTS + "&" + address[1:], False]]


@in_chromium
def test_mine_in_the_address_never_makes_an_export_mine(tmp_path):
    """An address that holds ``mine=1`` (a link sent, a bookmark edited by hand) is no Make mine: on the song's own
    version Export PDF downloads it alone, and on another, Download only does; Make mine alone asks for it."""
    from caracole.viewer import viewer_csp
    from test_viewer_necks import served

    with served({SHEET_PATH: (build_viewer(IN_E), viewer_csp)}) as site:
        with viewer(tmp_path, site + SHEET_PATH + "#mine=1", **DESKTOP) as b:
            press_export(b)  # the song's own version: the download at once, no question
            own = [b.js("window.went"), b.js(ASKED)]
        with viewer(tmp_path, site + SHEET_PATH + "#t=3&mine=1", **DESKTOP) as b:
            press_export(b)
            assert b.wait("document.getElementById('export-ask').open")
            answers = b.js(ASKED)["answers"]
    assert own == [[[EXPORTS, False]], None]
    assert answers[:2] == [["Make mine", EXPORTS + "&t=3&mine=1", True], ["Download only", EXPORTS + "&t=3", False]]


@in_chromium
def test_reset_all_goes_back_to_the_version_just_made_yours(tmp_path):
    """Served, a version made the song's own on the page (Export PDF, Make mine) is where Reset all goes back to, the
    song's own version now, and Export PDF there downloads at once, asking nothing."""
    from caracole.viewer import viewer_csp
    from test_viewer_necks import served

    with served({SHEET_PATH: (build_viewer(IN_E), viewer_csp)}) as site, \
            viewer(tmp_path, site + SHEET_PATH, **DESKTOP) as b:
        b.js(STOP_LINKS)
        b.click("#more")
        b.js("document.getElementById('t-up').click(); document.getElementById('t-up').click()")  # two up
        b.click("#export")
        assert b.wait("document.getElementById('export-ask').open")
        b.click("#ask-mine")  # the song's own version is two up now
        b.js("document.getElementById('t-up').click()")  # three up
        b.click("#reset-all")
        after = b.js(SHIFT)
        b.click("#more")
        b.click("#export")
        asked = b.js(ASKED)
    assert after == "+2"
    assert asked is None
