"""caracole.viewer: the settings (⋯) and a chord's card leave the song in view (viewer.js, viewer.css).

Neither is modal: no scrim, and nothing behind it out of reach. On a phone each docks at the foot,
above the bar, the settings in at most 45 % of the screen and the card in about 200 px, and the song
scrolls under them; from 900 px wide the settings are a rail beside the song and the card a popover
by its chord. Another chord tapped fills the card that is open; Escape closes the one on top, and the
focus goes back to what opened it. The tests tap, drag and press keys in a Chromium of their own on
real time (helpers/browser.py's ``Browser``).
"""

from __future__ import annotations

import re
import time
from pathlib import Path

import pytest
from helpers import viewer_pages as pages
from helpers.browser import Browser, in_chromium
from helpers.targets import small_targets
from helpers.viewer_pages import click_at, drag, rest, sheet_for, tab, tap_at

from caracole.viewer import build_viewer, page as viewer_page
from caracole.viewer.book import BookSong, build_songbook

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


def test_the_settings_and_the_card_are_dialogs_that_leave_the_page_alone():
    html = build_viewer(UG_CHO)
    assert 'id="scrim"' not in html and 'class="scrim"' not in html  # nothing dims the song
    for name, label in (("panel", "panel-title"), ("card", "card-name")):
        tag = re.search(rf'<section class="sheet-ui[^"]*" id="{name}"[^>]*>', html)
        assert tag, name
        assert 'role="dialog"' in tag.group(0) and f'aria-labelledby="{label}"' in tag.group(0)
        assert "aria-modal" not in tag.group(0)  # the page behind it stays within reach


# --- the settings ------------------------------------------------------------------------------------


@in_chromium
def test_on_a_phone_the_settings_dock_above_the_bar_and_the_song_stays_in_view(tmp_path):
    with viewer(tmp_path) as b:
        b.click("#more")
        opened = look(b)
        # A chord above the settings is in view and within reach, and changes as you transpose.
        chord(b, "G", above=opened["panel"]["top"])
        b.click("#t-up")
        moved = b.js("window.picked.textContent")
        drag(b, 260, start=360)  # the song, not the settings, under the finger
        rest(b)
        scrolled = look(b)
        # Its end comes up above them, the footer too.
        clear = b.js("""(() => { scrollTo(0, document.documentElement.scrollHeight);
          const last = [...document.querySelectorAll('.foot > *')].pop().getBoundingClientRect();
          return last.bottom <= document.querySelector('#panel').getBoundingClientRect().top + 1; })()""")
    panel, bar = opened["panel"], opened["bar"]
    assert opened["more"] == "true" and opened["focus"] == "panel-title"
    assert not opened["scrim"] and not opened["inert"]
    assert panel["bottom"] == bar["top"] and panel["left"] == 0 and panel["right"] == 390  # docked on the bar
    assert panel["height"] <= round(0.45 * 844)
    assert moved == "Ab"
    assert scrolled["y"] >= opened["y"] + 150 and scrolled["panel"] == panel  # the song moved, not the settings
    assert clear and scrolled["page"] <= 390


@in_chromium
def test_just_below_900_px_the_settings_still_dock(tmp_path):
    with viewer(tmp_path, width=899, height=800, mobile=False) as b:
        b.click("#more")
        opened = look(b)
    assert opened["panel"]["bottom"] == opened["bar"]["top"] and opened["panel"]["top"] > 0


@in_chromium
@pytest.mark.parametrize("width", [1280, 900])
def test_from_900_px_wide_the_settings_are_a_rail_beside_the_song(tmp_path, width):
    with viewer(tmp_path, width=width, height=800, mobile=False) as b:
        before = look(b)
        b.click("#more")
        opened = look(b)
        b.click("#t-up")  # the bar's +: the settings' Transpose only reads it out
        moved = b.js("document.querySelector('#sheet .c').textContent")
        b.js("document.getElementById('panel-title').focus()")
        b.press("Escape")  # from the rail
        closed = look(b)
    rail = opened["panel"]
    assert rail["top"] == 0 and rail["bottom"] == 800 and rail["right"] == opened["client"]
    assert 300 <= rail["width"] <= 400
    assert opened["sheet"]["right"] <= rail["left"] and opened["bar"]["right"] <= rail["left"]  # beside it
    assert opened["page"] <= width and not opened["inert"] and not opened["scrim"]
    assert moved == "Ab"
    assert closed["panel"] is None and closed["focus"] == "more"
    assert [closed["sheet"][k] for k in ("left", "right")] == [before["sheet"][k] for k in ("left", "right")]


@in_chromium
@pytest.mark.parametrize("size", [PHONE, DESKTOP], ids=["phone", "desktop"])
def test_the_head_is_settings_then_hide_controls_export_and_close_as_icons(tmp_path, size):
    # The owner's pick of 2026-12-01 (5 A): no line of what is set (the bar says the key); the actions as icons.
    measure = """(() => { const q = (s) => document.querySelector(s), r = (s) => q(s).getBoundingClientRect();
      const shown = (e) => e.getClientRects().length > 0;
      const range = document.createRange(); range.selectNodeContents(q('#panel-title'));
      return {lines: new Set([...range.getClientRects()].map((x) => Math.round(x.top))).size,
              head: [...q('#panel .ui-head').querySelectorAll('button, a')].filter(shown).map((e) => [e.id || e.className,
                e.getAttribute('aria-label'), e.title, e.textContent.trim(), Math.round(e.getBoundingClientRect().width),
                Math.round(e.getBoundingClientRect().height), e.querySelector('svg') !== null]),
              level: Math.abs(r('#full-open').top - r('#panel .x').top) <= 1,
              below: r('#set-key-head').top >= r('#panel .ui-head').bottom,
              gone: ['panel-sum', 't-row', 'shift', 'reset-t', 'places', 'export-row'].filter((id) => q('#' + id))}; })()"""
    with viewer(tmp_path, with_files(tmp_path).as_uri() + "#t=1&mode=mixolydian&capo=11&inst=baritone", **size) as b:
        b.click("#more")
        seen = b.js(measure)
    assert seen["lines"] == 1 and seen["level"] and seen["below"] and seen["gone"] == []
    assert [h[:4] for h in seen["head"]] == [
        ["full-open", "Hide controls", "Hide controls", "", ], ["export-fold", "Export PDF",
         "Export PDF: F# Mixolydian, capo 11", ""], ["x", "Close", "", "×"]]
    assert all(h[4] >= 44 and h[5] >= 44 for h in seen["head"])
    assert all(h[6] for h in seen["head"][:2])  # drawn, not words


# --- what the settings hold, top to bottom ------------------------------------------------------------

IN_E = "{title: In E}\n{artist: Synthetic}\n{key: E}\n{comment: Verse}\n[E]la la [A]la la [B7]la la [E]la\n"
NO_KEY = "{title: Riffs}\n{artist: Synthetic}\n{capo: 1}\n{comment: Verse}\n[N.C.]Made up [Xq]words\n"
# What is set, in words, as Export PDF's title says it (version.py's played_label), the settings having no line of it.
SAID = "document.querySelector('#export, #export-fold').title"
# Whether Capo's Reset shows, and whether its stepper's edge says the value differs.
RESETS = """(() => { const q = (s) => document.querySelector(s);
  const shown = (el) => !el.hidden && el.getClientRects().length > 0;
  return {capo: shown(q('#reset-capo')), capoMarked: q('#capo-up').closest('.stepper').classList.contains('changed')}; })()"""
# The bar's word under its key ("capo 2 · +1", "key").
SHIFT = "(document.querySelector('#key-now .k').textContent.split(' (')[1] || '').replace(')', '')"  # the move the bar's key says in brackets ("+2"), "" for none
# The settings' sections shown, each its heading and the ids of its rows shown.
SECTIONS = """[...document.querySelectorAll('#panel .set')].filter((s) => s.getClientRects().length > 0).map((s) =>
  [s.querySelector('.set-head').textContent, [...s.children].filter((r) => !r.classList.contains('set-head')
    && !r.classList.contains('vh') && r.getClientRects().length > 0 && r.id).map((r) => r.id)])"""


def mode(b: Browser, name: str) -> None:
    """The settings' mode ``name``, chosen in its menu as a hand chooses it."""
    b.js(f"""(() => {{ const m = document.getElementById('mode-pick');
      m.value = [...m.options].find((o) => o.textContent.split(' · ')[0] === {name!r}).value;
      m.dispatchEvent(new Event('change', {{bubbles: true}})); }})()""")


@in_chromium
def test_the_settings_are_text_key_show_and_screen_under_their_headings(tmp_path):
    with viewer(tmp_path, with_files(tmp_path, ZH).as_uri()) as b:  # Guitar Pro files, Chinese
        b.click("#more")
        guitar = b.js(SECTIONS)
    with viewer(tmp_path, written(tmp_path, NO_KEY, name="Riffs") + "#inst=piano") as b:
        b.click("#more")
        bare = b.js(SECTIONS)
    assert guitar == [["Text", ["text-line"]], ["Key", ["capo-row", "mode-row"]],
                      ["Show", ["names", "roles", "strip-toggle", "guitar-row", "hanzi-row", "pinyin-row", "sound-row"]],
                      ["Screen", ["awake-row"]]]
    # No key, no capo: no Key section; the names' hint says why there are no numerals. Strum volume is Show's last
    # row: no Sound section.
    assert bare == [["Text", ["text-line"]], ["Show", ["names", "names-hint", "strip-toggle", "sound-row"]],
                    ["Screen", ["awake-row"]]]
    assert all("set-sound" not in html for html in (viewer_page._CONTROLS, viewer_page._SHEET_CONTROLS))


# The settings' head and a heading where the panel is scrolled: their boxes, what the eye sees at the head's middle and
# 2 px inside each of its ends (on the head, or a row over it), and the heading shown right under the head.
STUCK = """(() => { const q = (s) => document.querySelector(s), panel = q('#panel'), head = q('#panel .ui-head');
  const p = panel.getBoundingClientRect(), h = head.getBoundingClientRect(), mid = (h.top + h.bottom) / 2;
  const points = [[(h.left + h.right) / 2, mid], [h.left + 2, mid], [h.right - 2, mid],
                  [(h.left + h.right) / 2, h.top + 2], [(h.left + h.right) / 2, h.bottom - 2]];
  const crossing = [...document.querySelectorAll('#panel .set')].filter((e) => e.getClientRects().length > 0)
    .find((e) => e.getBoundingClientRect().top <= h.bottom + 1 && e.getBoundingClientRect().bottom > h.bottom + 1);
  const under = [...document.querySelectorAll('#panel .set-head')].filter((e) => e.getClientRects().length > 0)
    .find((e) => Math.abs(e.getBoundingClientRect().top - h.bottom) <= 1);
  return {panel: p.top, top: h.top, bottom: h.bottom, onHead: points.map(([x, y]) => head.contains(document.elementFromPoint(x, y))),
          under: under ? under.textContent : null, crossing: crossing ? crossing.querySelector('.set-head').textContent : null,
          scrolled: panel.scrollTop, heads: [...document.querySelectorAll('#panel .set-head')]
            .map((e) => [e.textContent, Math.round(e.getBoundingClientRect().top)])}; })()"""


@in_chromium
@pytest.mark.parametrize("size", [PHONE, DESKTOP, {**DESKTOP, "height": 560}], ids=["phone", "desktop", "short"])
def test_the_settings_head_and_the_heading_in_view_stay(tmp_path, size):
    # The spec's 1.7: the panel's heading and its buttons stay as the rows scroll, no row over them or round them; the
    # small heading whose rows are in view stays under it. A rail 800 px tall scrolls this sheet's settings 53 px
    # alone, short of Show's rows: a window 560 px tall scrolls them there.
    with viewer(tmp_path, with_files(tmp_path, ZH).as_uri(), **size) as b:
        b.click("#more")
        assert b.wait("!document.getElementById('panel').hidden")
        b.js("(() => { const p = document.getElementById('panel'); p.scrollTop = p.scrollHeight; })()")
        end = b.js(STUCK)
        # Show's rows filling the panel: its first row right under the head, the panel scrolled past its heading.
        b.js("""(() => { const p = document.getElementById('panel'), h = p.querySelector('.ui-head');
          const row = document.getElementById('roles');
          p.scrollTop += row.getBoundingClientRect().top - h.getBoundingClientRect().bottom; })()""")
        show = b.js(STUCK)
    for seen in (end, show):
        assert abs(seen["top"] - seen["panel"]) <= 1 and all(seen["onHead"]), (size, seen)
    # Scrolled to its end: the heading under the head is the one whose rows are there (Screen's only where the
    # panel scrolls that far), never a heading out of place.
    assert end["under"] is not None and end["under"] == end["crossing"], (size, end)
    if size["height"] != 800:
        assert show["scrolled"] > 0 and show["under"] == "Show", (size, show)


@in_chromium
def test_the_headings_are_larger_and_darker(tmp_path):
    with viewer(tmp_path, written(tmp_path, IN_E)) as b:
        b.click("#more")
        seen = b.js("""[...document.querySelectorAll('#panel .set-head')].filter((e) => e.getClientRects().length > 0)
          .map((e) => [getComputedStyle(e).fontSize, getComputedStyle(e).color])
          .concat([[null, getComputedStyle(document.getElementById('panel-title')).color]])""")
    title = seen.pop()[1]
    assert seen and all(size == "12.5px" and colour == title for size, colour in seen), (seen, title)


@in_chromium
def test_strum_volume_is_a_row_of_show(tmp_path):
    with viewer(tmp_path, written(tmp_path, IN_E)) as b:
        b.click("#more")
        seen = b.js("""(() => { const r = (id) => document.getElementById(id).getBoundingClientRect();
          const lab = r('vol-lab'), vol = r('volumes');
          return [document.getElementById('vol-lab').textContent, (lab.top + lab.bottom) / 2, (vol.top + vol.bottom) / 2,
                  lab.right <= vol.left, document.getElementById('sound-row').closest('.set').id,
                  document.getElementById('volumes').getAttribute('aria-labelledby')]; })()""")
    assert seen[0] == "Strum volume" and abs(seen[1] - seen[2]) <= 2 and seen[3], seen  # on one line, the label first
    assert seen[4:] == ["names-row", "vol-lab"], seen


@in_chromium
def test_a_section_shows_by_any_row_a_later_pass_adds_and_never_by_a_hint(tmp_path):
    # The rule names no row (the review of 2026-12-01, M3): what a later pass adds (the instruments plan's rows) counts
    # with no list to change; a heading, a hint or a screen reader's words (data-hint) never do.
    add = """(() => { const key = document.getElementById('set-key'), row = document.createElement('%s');
      row.id = 'added'; %s key.appendChild(row); document.getElementById('t-up').click(); })()"""
    shown = "!document.getElementById('set-key').hidden"
    with viewer(tmp_path, written(tmp_path, NO_KEY, name="Riffs") + "#inst=piano") as b:
        b.click("#more")
        before = b.js(shown)
        b.js(add % ("p", "row.dataset.hint = ''; row.textContent = 'a hint';"))
        hint = b.js(shown)
        b.js("document.getElementById('added').remove()")
        b.js(add % ("div", "const part = row.appendChild(document.createElement('span')); part.hidden = true;"))
        parts_hidden = b.js(shown)
        b.js("document.getElementById('added').remove()")
        b.js(add % ("div", "row.textContent = 'a new row';"))
        added = b.js(shown)
    assert [before, hint, parts_hidden, added] == [False, False, False, True]


@in_chromium
def test_export_pdfs_title_says_key_mode_and_capo(tmp_path):
    with viewer(tmp_path, with_files(tmp_path).as_uri()) as b:
        b.click("#more")
        first = b.js(SAID)
        mode(b, "Dorian")
        b.click("#capo-up")
        b.click("#capo-up")
        chosen = b.js(SAID)
    with viewer(tmp_path, with_files(tmp_path, name="Piano").as_uri() + "#inst=piano") as b:
        b.click("#more")
        piano = b.js(SAID)
    with viewer(tmp_path, with_files(tmp_path, NO_KEY, name="Riffs").as_uri() + "#t=2") as b:
        b.click("#more")
        moved = b.js(SAID)
        b.click("#t-down")
        b.click("#t-down")
        unknown = b.js(SAID)
    assert first == "Export PDF: E Major"
    assert chosen == "Export PDF: D Dorian, capo 2"  # the shapes played, and the capo
    assert piano == "Export PDF: E Major"
    assert moved == "Export PDF: Transposed +2, capo 1"
    assert unknown == "Export PDF: As written, capo 1"


@in_chromium
def test_a_reset_shows_only_while_a_value_differs(tmp_path):
    with viewer(tmp_path) as b:  # G shapes, capo 2
        b.click("#more")
        sheet = b.js(RESETS)
        b.click("#capo-up")
        capo = b.js(RESETS)
        b.js("document.getElementById('reset-capo').focus()")
        b.press("Enter")
        back = [b.js(RESETS), b.js("document.getElementById('capo-at').textContent"),
                b.js("document.activeElement.closest('.stepper') === document.getElementById('capo-up').parentElement")]
    assert sheet == {"capo": False, "capoMarked": False}
    assert capo == {"capo": True, "capoMarked": True}
    assert back == [sheet, "2", True]  # the focus on the stepper it put back, not lost with the Reset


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
        b.click("#reset-all")
        back = b.js(SHIFT)
    # G shapes with the sheet's capo 2: how far the PDF moved them
    assert pdf == "+2" and written_key == "" and back == "+2"


@in_chromium
def test_capo_is_a_line_its_stepper_at_the_right_at_390px(tmp_path):
    seen = """(() => { const r = (s) => document.querySelector(s).getBoundingClientRect();
      return {level: Math.abs((r('#capo-lab').top + r('#capo-lab').bottom) - (r('#capo-down').top + r('#capo-down').bottom)) <= 2,
              right: Math.round(r('#panel').right - r('#capo-up').right), page: document.documentElement.scrollWidth,
              stepper: Math.round(r('#capo-up').right - r('#capo-down').left)}; })()"""
    with viewer(tmp_path) as b:
        b.click("#more")
        b.click("#capo-up")  # its Reset shown: nothing moves
        shown = b.js(seen)
        b.click("#reset-capo")
        hidden = b.js(seen)
    assert shown["level"] and shown["right"] <= 24 and shown["page"] <= 390
    assert hidden == shown


@in_chromium
def test_an_instrument_without_a_capo_has_no_capo_row(tmp_path):
    with viewer(tmp_path, written(tmp_path) + "#inst=piano") as b:
        b.click("#more")
        seen = b.js(SECTIONS)
    assert seen[1] == ["Key", ["mode-row"]]  # after Text


# Mode's menu: its tag, its options (value, words), the one chosen, its title and the description it is read with.
MODES = """(() => { const m = document.getElementById('mode-pick');
  return {tag: m.tagName, options: [...m.options].map((o) => [o.value, o.textContent]), value: m.value, title: m.title,
          said: document.getElementById(m.getAttribute('aria-describedby')).textContent,
          label: document.querySelector('label[for="mode-pick"]').textContent,
          level: Math.abs(m.getBoundingClientRect().top + m.getBoundingClientRect().bottom
            - document.getElementById('mode-lab').getBoundingClientRect().top
            - document.getElementById('mode-lab').getBoundingClientRect().bottom) <= 2,
          written: /as written/i.test(document.getElementById('panel').textContent)}; })()"""


@in_chromium
def test_mode_is_a_menu_the_songs_own_said_in_it(tmp_path):
    with viewer(tmp_path, written(tmp_path, IN_E)) as b:
        b.click("#more")
        major = b.js(MODES)
        mode(b, "Dorian")
        dorian = [b.js(MODES), b.js("location.hash"), b.js(SHIFT)]
        mode(b, "Major")
        back = b.js("location.hash")
    assert major["tag"] == "SELECT" and major["label"] == "Mode" and major["level"]
    assert major["options"] == [["ionian", "Major · the song's own"], ["dorian", "Dorian"], ["phrygian", "Phrygian"],
                                ["lydian", "Lydian"], ["mixolydian", "Mixolydian"], ["aeolian", "Minor"],
                                ["locrian", "Locrian"]]
    assert major["value"] == "ionian" and major["title"] == major["said"] == "bright, settled"
    assert dorian[0]["value"] == "dorian" and dorian[0]["title"] == dorian[0]["said"] == "minor, brighter 6th"
    assert "mode=dorian" in dorian[1] and dorian[2] == ""  # transposes nothing: no move in brackets
    assert "mode=" not in back and not major["written"]


# The chord names' segments: the words shown, the words a screen reader hears, pressed, offered (not disabled).
NAMES = """[...document.querySelectorAll('#names > button')].map((c) => [c.textContent, c.getAttribute('aria-label'),
  c.getAttribute('aria-pressed'), !c.disabled])"""
# Each switch of the settings shown: its id, its words, whether it is on, and whether it looks it (its track in the
# accent); and the strip, the pinyin and the role colours, which they show or hide.
SWITCHES = """(() => { const accent = getComputedStyle(document.querySelector('#sheet .c')).color;
  const shown = (el) => Boolean(el) && el.getClientRects().length > 0;
  return {switches: [...document.querySelectorAll('#panel .switch')].filter(shown).map((s) => [s.id,
            s.textContent.trim(), s.getAttribute('aria-pressed'),
            getComputedStyle(s, '::after').backgroundColor === accent]),
          strip: !document.getElementById('strip').hidden, pinyin: document.querySelectorAll('#sheet ruby').length > 0,
          roles: document.documentElement.dataset.roles || 'on',
          legend: [document.getElementById('roles').title,
                   document.getElementById(document.getElementById('roles').getAttribute('aria-describedby')).textContent]}; })()"""
ZH = "{title: 合成}\n{artist: 示例}\n{key: C}\n{comment: Verse}\n[C]你好 [G]世界\n"


@in_chromium
def test_chord_names_is_one_segmented_control(tmp_path):
    with viewer(tmp_path, written(tmp_path, IN_E)) as b:
        b.click("#more")
        first = b.js(NAMES)
        b.click("#names > button:nth-child(2)")
        both = [b.js(NAMES), b.js("location.hash"), b.js("document.querySelectorAll('#sheet .nm').length")]
    assert first == [["Chords", "Chords", "true", True], ["+ Numerals", "Chords + numerals", "false", True],
                     ["Numerals", "Numerals only", "false", True]]
    assert [p for _, _, p, _ in both[0]] == ["false", "true", "false"] and "nm=both" in both[1] and both[2] > 0


@in_chromium
def test_role_colours_all_shapes_and_pinyin_are_switches(tmp_path):
    # The rail of necks has no switch here: its Hide and the bar's button are its two controls (test_viewer_necks.py).
    with viewer(tmp_path, written(tmp_path, ZH), **DESKTOP) as b:
        b.click("#more")
        first = b.js(SWITCHES)
        for switch in ("#roles", "#strip-toggle", "#pinyin-chip"):
            b.click(switch)
        flipped = b.js(SWITCHES)
    assert first["switches"] == [["roles", "Role colours", "true", True], ["strip-toggle", "All chord shapes", "false", False],
                                 ["pinyin-chip", "Pinyin", "false", False]]
    assert [first[k] for k in ("strip", "pinyin", "roles")] == [False, False, "on"]
    assert [s[2] for s in flipped["switches"]] == ["false", "true", "true"]
    assert [s[3] for s in flipped["switches"]] == [False, True, True]
    assert [flipped[k] for k in ("strip", "pinyin", "roles")] == [True, True, "off"]
    assert first["legend"] == ["Role colours: home, away and pull, each in its colour",
                               "Home, away and pull, each in its colour."]  # in its tooltip and description


@in_chromium
def test_no_numerals_glossary(tmp_path):
    with viewer(tmp_path, written(tmp_path, IN_E) + "#nm=both") as b:
        b.click("#more")
        seen = b.js("[document.getElementById('gloss'), /numerals mean/i.test(document.getElementById('panel').textContent)]")
    assert seen == [None, False]


@in_chromium
def test_the_names_hint_shows_only_without_a_key(tmp_path):
    hint = "(() => { const h = document.getElementById('names-hint'); return h.getClientRects().length ? h.textContent : null; })()"
    with viewer(tmp_path, written(tmp_path, IN_E)) as b:
        b.click("#more")
        keyed = b.js(hint)
    with viewer(tmp_path, written(tmp_path, NO_KEY, name="Riffs")) as b:
        b.click("#more")
        unknown = [b.js(hint), b.js(NAMES)]
    assert keyed is None
    assert unknown[0] == "No key found, so no numerals."
    assert [offered for *_, offered in unknown[1]] == [True, False, False]  # the chords alone, the others greyed


# The strum's loudness: each button's name and title, whether it is pressed, its picture and its words (none).
VOLUME = """[...document.querySelectorAll('#volumes > button')].map((v) => [v.getAttribute('aria-label'), v.title,
  v.getAttribute('aria-pressed'), v.querySelectorAll('svg path').length, v.textContent])"""


def test_the_settings_have_no_instrument_menu():
    # Sheet for, the rail's and the phone's sheet's (test_viewer_overlay.py), is where the instrument is chosen.
    assert all(f'id="{name}"' not in viewer_page._CONTROLS for name in ("insts", "inst-row", "inst-line"))


@in_chromium
def test_loudness_is_four_named_icon_buttons(tmp_path):
    with viewer(tmp_path, written(tmp_path, IN_E)) as b:
        b.click("#more")
        first = b.js(VOLUME)
        b.click("#volumes > button:nth-child(4)")
        loud = [b.js(VOLUME), b.js("location.hash")]
        b.click("#volumes > button:nth-child(1)")
        off = [b.js(VOLUME), b.js("location.hash")]
    assert [v[:2] for v in first] == [["Off", "Strum: off"], ["Soft", "Strum: soft"], ["Medium", "Strum: medium"],
                                      ["Loud", "Strum: loud"]]
    assert [v[2] for v in first] == ["false", "false", "true", "false"]
    assert [v[3] for v in first] == [2, 2, 3, 4] and all(v[4] == "" for v in first)  # a speaker, crossed out or waves
    assert [v[2] for v in loud[0]] == ["false", "false", "false", "true"] and "vol=3" in loud[1]
    assert [v[2] for v in off[0]] == ["true", "false", "false", "false"] and "vol=0" in off[1]


@in_chromium
@pytest.mark.parametrize("size", [PHONE, DESKTOP], ids=["phone", "desktop"])
def test_no_instrument_adds_rows_to_the_settings(tmp_path, size):
    line = """(() => ({strum: document.getElementById('volumes').getClientRects().length > 0,
      panel: document.getElementById('inst-panel') === null, page: document.documentElement.scrollWidth}))()"""
    with viewer(tmp_path, written(tmp_path, IN_E) + "#inst=baritone", **size) as b:
        b.click("#more")
        uke = b.js(line)
        b.press("Escape")
        sheet_for(b, "harmonica")
        b.click("#more")
        assert b.wait("!document.getElementById('panel').hidden")
        harp = b.js(line)
    for seen in (uke, harp):
        assert seen["strum"] and seen["page"] <= size["width"]
    assert uke["panel"] is True and harp["panel"] is True  # the harmonica's harp is the rail's: no row of its own


# The Guitar Pro rows, in Show, as each says itself: its words, the words at its right, its address and its download's
# name; and Export PDF in the head: its tag, title and address, and the command's box under the head.
FILES = """(() => { const shown = (el) => el.getClientRects().length > 0, q = (s) => document.querySelector(s);
  const rows = [...document.querySelectorAll('#guitar-row .goto')].filter(shown).map((g) => [
    g.querySelector('.goto-lab').textContent, g.querySelector('.goto-v').textContent, g.getAttribute('href'),
    g.getAttribute('download')]);
  const r = (s) => q(s).getBoundingClientRect();
  const exp = [q('#export'), q('#export-fold')].find(shown);
  return {rows, inShow: q('#guitar-row').parentElement.id === 'names-row' && r('#guitar-row').top >= r('#strip-toggle').bottom,
          export: exp ? [exp.id, exp.tagName, exp.title, exp.getAttribute('href'), exp.closest('.ui-head') !== null] : null,
          file: shown(q('#export-file')) ? [q('#export-cmd').textContent, shown(q('#export-copy')),
            r('#export-file').top >= r('#panel .ui-head').bottom] : null,
          expanded: (q('#export-fold') || {getAttribute() { return null; }}).getAttribute('aria-expanded'),
          page: document.documentElement.scrollWidth}; })()"""


def with_files(tmp_path: Path, cho: str = IN_E, name: str = "Files", **options) -> Path:
    """The viewer of ``cho`` with the song's two Guitar Pro files beside it, as Artist/<name>/sheet.html."""
    page = tmp_path / "Artist" / name / "sheet.html"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(build_viewer(cho, guitar=("guitar-1.gp5", "guitar-2.gpx"), **options), encoding="utf-8")
    return page


@in_chromium
def test_guitar_pro_files_are_rows_of_show_and_export_is_an_icon_in_the_head(tmp_path):
    # The Guitar Pro rows: these pages have no version list (no ``kinds``, as an auto sheet beside a human one), so the
    # settings are their one way, under Show (the builder's call, ledgered).
    from caracole.viewer import viewer_csp
    from test_viewer_necks import served

    with viewer(tmp_path, with_files(tmp_path).as_uri() + "#mode=dorian&capo=2") as b:
        b.click("#more")
        folded = b.js(FILES)
        b.click("#export-fold")
        unfolded = b.js(FILES)
    sheet = "/Artist/Files/sheet.html"
    with served({sheet: (build_viewer(IN_E, guitar=("guitar-1.gp5",)), viewer_csp)}) as site, \
            viewer(tmp_path, site + sheet + "#t=-2") as b:
        b.click("#more")
        served_rows = b.js(FILES)
        b.js("document.getElementById('theme-dark').click()")
        dark_rows = b.js(FILES)
    assert folded["rows"] == [
        ["Guitar Pro tab 1", "download", "guitar-1.gp5", "Synthetic - In E.gp5"],
        ["Guitar Pro tab 2", "download", "guitar-2.gpx", "Synthetic - In E (2).gpx"]] and folded["inShow"]
    assert folded["export"] == ["export-fold", "BUTTON", "Export PDF: D Dorian, capo 2", None, True]  # the version
    assert folded["file"] is None and folded["expanded"] == "false" and folded["page"] <= 390
    assert unfolded["expanded"] == "true" and unfolded["file"][1:] == [True, True]  # Copy, under the head
    assert unfolded["file"][0] == "caracole render --song 'Synthetic - In E' --version 'mode=dorian&capo=2'"
    assert [row[:2] for row in served_rows["rows"]] == [["Guitar Pro tab", "in the browser"]]
    assert served_rows["rows"][0][2] == "/guitar?file=" + "Artist%2FFiles%2Fguitar-1.gp5"
    assert dark_rows["rows"][0][2] == "/guitar?file=" + "Artist%2FFiles%2Fguitar-1.gp5#theme=dark"  # the theme chosen
    assert served_rows["export"][:3] == ["export", "A", "Export PDF: D Major"]
    assert served_rows["export"][3].startswith("/export.pdf?sheet=Artist%2FFiles%2Fsheet.html&t=-2")


@in_chromium
def test_reset_everything_is_last_and_quiet(tmp_path):
    with viewer(tmp_path, with_files(tmp_path).as_uri() + "#t=3&mode=lydian") as b:
        b.click("#more")
        seen = b.js("""(() => { const q = (s) => document.querySelector(s), reset = q('#reset-all');
          const shown = [...q('#panel').querySelectorAll('a[href], button, select')].filter((e) => e.getClientRects().length);
          const r = reset.getBoundingClientRect(), panel = q('#panel').getBoundingClientRect();
          return {last: shown[shown.length - 1] === reset, centred: Math.abs((r.left + r.right) - (panel.left + panel.right)) <= 2,
                  quiet: getComputedStyle(reset).color === getComputedStyle(q('#pinyin-hint')).color,
                  ruled: getComputedStyle(reset.parentElement).borderTopStyle === 'solid'}; })()""")
        b.click("#reset-all")
        after = [b.js(SHIFT), b.js("location.hash"), b.js(SAID)]
    assert seen == {"last": True, "centred": True, "quiet": True, "ruled": True}
    assert after == ["", "", "Export PDF: E Major"]


@in_chromium
def test_the_songbook_has_the_same_panel_without_export(tmp_path):
    from test_viewer_necks import to_song

    songs = [BookSong("Long Song", "Synthetic", cho=LONG, id="aaaa"), BookSong("In E", "Synthetic", cho=IN_E, id="bbbb")]
    path = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
    path.parent.mkdir(parents=True)
    path.write_text(build_songbook("Campfire", songs), encoding="utf-8")
    parts = """(() => { const shown = (id) => { const e = document.getElementById(id); return Boolean(e) && e.getClientRects().length > 0; };
      return ['capo-row', 'mode-row', 'names', 'roles', 'strip-toggle', 'volumes', 'full-open',
              'export', 'export-fold', 'reset-all'].filter(shown); })()"""
    with viewer(tmp_path, path.as_uri() + "#song-1") as b:
        b.click("#more")
        first = [b.js(parts), b.js("document.querySelector('#key-now .k').textContent")]
        to_song(b, 2)
        b.click("#more")
        second = [b.js(parts), b.js("document.querySelector('#key-now .k').textContent")]
    every = ["capo-row", "mode-row", "names", "roles", "strip-toggle", "volumes", "full-open", "reset-all"]
    assert first == [every, "G"]
    assert second == [every, "E"]  # the key follows the song shown


@in_chromium
def test_on_a_phone_every_control_of_the_settings_is_a_thumbs_target(tmp_path):
    cho = ZH.replace("{key: C}", "{key: C}\n{capo: 1}")
    with viewer(tmp_path, with_files(tmp_path, cho).as_uri() + "#t=1&capo=3") as b:  # both Resets, capo pills
        b.click("#more")
        b.click("#export-fold")
        small = b.js(small_targets(":not(#panel *)"))
        shown = b.js("[...document.querySelectorAll('#panel button, #panel a[href], #panel select')]"
                     ".filter((e) => e.checkVisibility()).length")
        sideways = b.js("document.documentElement.scrollWidth > innerWidth")
    assert small == [] and shown > 20 and not sideways


# --- a chord's card ------------------------------------------------------------------------------------


@in_chromium
def test_on_a_phone_a_chords_card_docks_and_the_next_chord_tapped_fills_it(tmp_path):
    with viewer(tmp_path) as b:
        tap_at(b, *chord(b, "G")[:2])
        first = look(b)
        sizes = b.js("""[...document.querySelectorAll('#card button')].filter((e) => e.getClientRects().length)
          .map((e) => { const r = e.getBoundingClientRect(); return Math.min(r.width, r.height); })""")
        tap_at(b, *chord(b, "D", above=first["card"]["top"])[:2])  # one in view above the card
        second = look(b)
        drag(b, 300, start=420)
        rest(b)
        scrolled = look(b)
        b.click("#card .x")
        closed = look(b)
    card, bar = first["card"], first["bar"]
    assert first["name"] == "G" and not first["inert"] and not first["scrim"]
    assert card["bottom"] == bar["top"] and card["left"] == 0 and card["right"] == 390  # docked on the bar
    assert 150 <= card["height"] <= 330  # under two fifths of the screen: most of the song stays in view
    assert min(sizes) >= 44
    assert second["name"] == "D" and second["card"] == card  # filled in place, holding still
    assert scrolled["y"] >= second["y"] + 150 and scrolled["card"] == card  # the song scrolls under it
    assert closed["card"] is None and scrolled["page"] <= 390


@in_chromium
@pytest.mark.parametrize("reduced", [False, True], ids=["motion", "reduced-motion"])
def test_on_a_phone_a_chord_tapped_low_on_the_screen_comes_up_above_its_card(tmp_path, reduced):
    with viewer(tmp_path) as b:
        b.send("Emulation.setEmulatedMedia", features=[
            {"name": "prefers-reduced-motion", "value": "reduce" if reduced else "no-preference"}])
        b.js("scrollTo(0, 900)")
        time.sleep(0.2)
        low = chord(b, "C", below=844 - 63 - 200, above=844 - 63)  # where the card will be
        tap_at(b, *low[:2])
        assert b.wait("(() => { const y = scrollY; return new Promise((r) => setTimeout(() => r(scrollY === y), 150)); })()")
        shown = look(b)
        where = b.js("window.picked.closest('.l').getBoundingClientRect().bottom")  # its line, words and all
        high = chord(b, "G", below=100, above=shown["card"]["top"] - 60)  # one in view already...
        y = look(b)["y"]
        tap_at(b, *high[:2])
        time.sleep(0.4)
        still = look(b)["y"]
    assert shown["name"] == "C" and shown["y"] > 900
    assert where <= shown["card"]["top"]  # in sight, lit, with its words, and its card under it
    assert still == y  # ...and the page stays where it is


@in_chromium
def test_on_a_desktop_a_chords_card_is_a_popover_by_the_chord(tmp_path):
    with viewer(tmp_path, **DESKTOP) as b:
        g = chord(b, "G", below=150, above=400)
        click_at(b, *g[:2])
        first = look(b)
        d = chord(b, "Em", below=g[2] - 4, above=g[3] + 4)  # further along the same line
        click_at(b, *d[:2])
        second = look(b)
        b.js("window.scrollBy(0, 120)")
        scrolled = look(b)
        b.press("Escape")
        closed = look(b)
        back = b.js("document.activeElement === window.picked")
        low = chord(b, "Am", below=800 - 200, above=800)  # near the window's foot: no room below it
        click_at(b, *low[:2])
        above = look(b)
    for found, at in ((first, g), (second, d)):
        card = found["card"]
        assert card["top"] >= at[3] and card["top"] <= at[3] + 16  # just under its chord...
        assert card["left"] <= at[4] and card["right"] >= at[5]  # ...and across it
        # From 1200 px the bar is a toolbar at the top (test_viewer_toolbar.py): the card's floor is the window's foot
        assert card["width"] <= 380 and card["bottom"] <= 800 and card["top"] >= found["bar"]["bottom"]
    assert first["name"] == "G" and second["name"] == "Em" and not first["inert"] and not first["scrim"]
    assert second["card"]["left"] > first["card"]["left"]  # over to the chord tapped
    assert scrolled["card"]["top"] == second["card"]["top"] - 120  # it goes with its chord as the page scrolls
    assert closed["card"] is None and back  # the focus back on the chord that opened it
    assert above["card"]["bottom"] <= low[2] and above["card"]["bottom"] >= low[2] - 16
    # in the window, and clear of the toolbar where it is stuck to the window's top (test_viewer_toolbar.py)
    assert above["card"]["top"] >= (above["bar"]["bottom"] if above["bar"]["top"] <= 0 else 0)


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


@in_chromium
def test_while_the_song_scrolls_by_itself_a_card_docks_on_the_bar_under_the_pill(tmp_path):
    with viewer(tmp_path) as b:
        b.click("#scroll")
        b.click("#go")  # at once
        time.sleep(0.4)
        alone = look(b)
        tap_at(b, *chord(b, "C", above=600)[:2])  # pauses it, and opens the card
        docked = look(b)
        paused = b.js("document.querySelector('#go').getAttribute('aria-label')")
        b.click("#go")  # ▶, beside the card
        again = b.js("document.querySelector('#go').getAttribute('aria-label')")
        resumed = look(b)
        b.click("#card .x")
        closed = look(b)
    card, pill = docked["card"], docked["pill"]
    assert alone["bar"] is None and alone["pill"]["bottom"] == 844 - 63 - 12  # above where the bar was
    assert docked["name"] == "C" and paused == "Resume" and not docked["inert"]
    assert card["bottom"] == docked["bar"]["top"] and pill["bottom"] <= card["top"]  # on the bar, the pill above
    # Counting down again with the card open, nothing moves under the thumb: the bar stays under the card.
    assert again == "Start"
    assert [resumed[k] for k in ("card", "pill", "bar")] == [docked[k] for k in ("card", "pill", "bar")]
    assert closed["card"] is None and closed["bar"] is None and closed["pill"] == alone["pill"]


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
        targets = b.js(small_targets(".foot *"))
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
    assert targets == []


# A card's pictures: how many chords its row has, whether each lies inside the row's box and the card's (the whole of
# what the card scrolls), whether the row has more than it shows, whether the card does, its height and kind.
PICTURES = """(() => { const card = document.getElementById('card'), alts = document.getElementById('alts');
  const inside = (r, o) => r.top >= o.top - 1 && r.bottom <= o.bottom + 1 && r.left >= o.left - 1 && r.right <= o.right + 1;
  const all = [...alts.querySelectorAll('.alt')], c = card.getBoundingClientRect(), a = alts.getBoundingClientRect();
  const whole = {top: c.top - card.scrollTop, bottom: c.top - card.scrollTop + card.scrollHeight, left: c.left, right: c.right};
  return {alts: all.length, inside: all.every((b) => inside(b.getBoundingClientRect(), a) && inside(b.getBoundingClientRect(), whole)),
          rowCut: alts.scrollHeight > alts.clientHeight + 1, cardCut: card.scrollHeight > card.clientHeight + 1,
          height: Math.round(c.height), kind: card.dataset.kind}; })()"""


@in_chromium
@pytest.mark.parametrize("size", [PHONE, DESKTOP], ids=["phone", "desktop"])
@pytest.mark.parametrize("inst", ["guitar", "piano", "flute", "whistle", "handpan", "harmonica"])
def test_a_cards_pictures_show_whole_on_every_instrument(tmp_path, inst, size):
    # The spec's 1.4: on any instrument but a fretted one the card grows to fit its pictures, the chord and all eight
    # alternatives, never a row scrolling in it; on a phone up to 75 % of the screen, past which the card scrolls whole
    # (the plan's ruling). A guitar's too on a phone since the owner's ask of 2026-12-04 (no blank band above its notes);
    # from 900 px its popover is as it was.
    with viewer(tmp_path, written(tmp_path) + "#inst=" + inst, **size) as b:
        b.js("document.querySelector('#sheet .c[data-c=\"5\"]').click()")  # Am's shapes (Bm as it sounds)
        assert b.wait("!document.getElementById('card').hidden && document.querySelectorAll('#alts .alt').length > 0")
        seen = b.js(PICTURES)
    assert seen["alts"] == 9, seen
    if inst == "guitar":
        assert seen["kind"] == "strings"
        if size is not PHONE:
            return
    assert seen["inside"] and not seen["rowCut"], seen
    if seen["cardCut"]:  # taller than 75 % of a phone's screen: the card scrolls, whole
        assert size is PHONE and seen["height"] == round(0.75 * size["height"]), seen


# The card's row: each chord's button [its name, pressed, written, its picture drawn, its count, its name for a screen
# reader, its Tab stop]; the card's edges; what is gone.
ROW = """(() => { const card = document.getElementById('card').getBoundingClientRect();
  const all = [...document.querySelectorAll('#alts .alt')];
  return {row: all.map((b) => [b.querySelector('.alt-name').textContent, b.getAttribute('aria-pressed'),
            b.classList.contains('written'), b.querySelector('svg') !== null,
            b.querySelector('.count') ? b.querySelector('.count').textContent : null, b.getAttribute('aria-label'),
            b.tabIndex]),
          inside: all.every((b) => { const r = b.getBoundingClientRect(); return r.left >= card.left - 1
            && r.right <= card.right + 1; }),
          rows: new Set(all.map((b) => Math.round(b.getBoundingClientRect().top))).size,
          big: all.every((b) => b.getBoundingClientRect().width >= 44 && b.getBoundingClientRect().height >= 44),
          shown: document.querySelector('#alts .alt[aria-pressed="true"] #diagram') !== null,
          ringed: getComputedStyle(document.querySelector('#alts .alt[aria-pressed="true"]')).outlineStyle,
          gone: ['prev', 'next', 'alts-title'].filter((id) => document.getElementById(id)),
          tip: (() => { const t = document.getElementById('card-tip');
            return [t.getAttribute('aria-label'), t.title, t.textContent.trim(), t.querySelector('svg') !== null]; })(),
          name: document.getElementById('card-name').textContent,
          focus: document.activeElement && document.activeElement.querySelector
            ? (document.activeElement.querySelector('.alt-name') || {}).textContent || document.activeElement.id : null}; })()"""


@in_chromium
@pytest.mark.parametrize("size", [PHONE, DESKTOP], ids=["phone", "desktop"])
def test_the_cards_chords_are_one_row_of_diagrams_a_tap_uses_one_or_shows_its_next_shape(tmp_path, size):
    # The owner's pick of 2026-12-01 (6 G): the chord as written first, ringed; every alternative drawn beside it.
    with viewer(tmp_path, written(tmp_path, IN_C), **size) as b:
        b.js("document.querySelector('#sheet .c').click()")  # C
        assert b.wait("!document.getElementById('card').hidden")
        first = b.js(ROW)
        b.click("#alts .alt[aria-pressed='true']")  # the one shown again: its next shape
        second = b.js(ROW)
        count = int(first["row"][0][4].split(" of ")[1])
        for _ in range(count - 1):
            b.click("#alts .alt[aria-pressed='true']")
        round_ = b.js(ROW)
        b.click("#alts .alt:nth-child(2)")  # another: used
        other = b.js(ROW)
        b.js("document.querySelector('#alts .alt[aria-pressed=\"true\"]').focus()")
        b.press("ArrowRight")
        right = b.js(ROW)
        b.press("ArrowLeft")
        b.press("ArrowLeft")
        left = b.js(ROW)
    names = [r[0] for r in first["row"]]
    assert names[0] == "C" and len(names) > 3 and first["row"][0][1:4] == ["true", True, True]
    assert all(r[1] == "false" and not r[2] and r[3] and r[4] is None and r[6] == -1 for r in first["row"][1:])
    assert first["row"][0][4] == f"1 of {count}" and first["row"][0][5] == f"C, shape 1 of {count}" and count > 1
    assert first["row"][0][6] == 0  # the row one Tab stop, on the one shown
    assert first["inside"] and first["big"] and first["shown"] and first["ringed"] == "solid" and first["gone"] == []
    assert first["tip"] == ["Circle & keyboard", "Circle & keyboard", "", True]
    assert second["row"][0][4] == f"2 of {count}" and round_["row"][0][4] == f"1 of {count}"  # round to the first
    assert other["name"] == names[1] and other["row"][1][1] == "true" and other["row"][0][1] == "false"
    assert other["row"][0][4] is None  # the written one now a diagram of its first shape, no count
    assert right["focus"] == names[2] and left["focus"] == names[0]  # the arrows go along the row


@in_chromium
def test_on_a_phone_a_long_rows_diagram_the_arrows_reach_comes_into_view_and_a_tap_keeps_the_rows_scroll(tmp_path):
    # The review of 2026-12-01's nit: the row scrolls in the 320 px card; a diagram the arrows reach is brought into
    # view in it, and a tap on one low in it leaves the row where it was.
    look = """(() => { const row = document.getElementById('alts'), r = row.getBoundingClientRect();
      const a = document.activeElement, b = a.getBoundingClientRect();
      return {n: row.children.length, top: row.scrollTop, seen: b.top >= r.top - 1 && b.bottom <= r.bottom + 1,
              focus: a.classList.contains('alt')}; })()"""
    with viewer(tmp_path, written(tmp_path, UG_CHO)) as b:  # 390 × 844
        tap_at(b, *chord(b, "G")[:2])
        assert b.wait("!document.getElementById('card').hidden")
        b.js("document.getElementById('alts').style.maxHeight = '72px'")  # a row longer than its room
        b.js("document.querySelector('#alts .alt[aria-pressed=\"true\"]').focus()")
        b.press("ArrowLeft")  # round to the last
        last = b.js(look)
        b.js("document.getElementById('alts').scrollTop = 1e6")
        bottom = b.js("document.getElementById('alts').scrollTop")
        target = b.js("""(() => { const row = document.getElementById('alts'), all = [...row.children];
          const r = row.getBoundingClientRect(), b = all[all.length - 1].getBoundingClientRect();
          return [b.left + b.width / 2, Math.min(b.top + b.height / 2, r.bottom - 8)]; })()""")
        tap_at(b, *target)
        after = b.js(look)
    assert last["n"] >= 9 and last["seen"] and last["focus"] and last["top"] > 0  # 8 alternatives at least
    assert bottom > 0 and after["top"] == bottom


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


@in_chromium
def test_the_card_comes_after_its_chord_in_the_focus_order(tmp_path):
    with viewer(tmp_path, **DESKTOP) as b:
        b.js("window.chords = [...document.querySelectorAll('#sheet .c')]; chords[1].focus()")
        b.press("Enter")
        inside, landed = [], -1
        for _ in range(15):
            tab(b)
            landed = b.js("chords.indexOf(document.activeElement)")
            if landed >= 0 or not b.js("document.querySelector('#card').contains(document.activeElement)"):
                break
            inside.append(b.js("document.activeElement.id || document.activeElement.className"))
        b.press("Enter")  # on the next chord: the card fills with it, the focus in it again
        refilled = look(b)
        tab(b, back=True)
        back = b.js("chords.indexOf(document.activeElement)")
    assert "alt written" in inside and len(inside) >= 3  # its own buttons first (its row one stop)...
    assert landed == 2  # ...then the chord after the one that opened it, not the end of the page
    assert refilled["focus"] == "card-name" and refilled["name"] == "Em"
    assert back == 2  # and back out to its chord


@in_chromium
@pytest.mark.parametrize("size", [PHONE, DESKTOP], ids=["phone", "desktop"])
def test_a_chip_pressed_keeps_the_focus_though_its_row_is_drawn_anew(tmp_path, size):
    # The capo's frets and the card's chords are drawn anew as one is pressed: the focus stays
    # on the one pressed, in the settings or the card, not on the page behind them.
    focused = """(() => { const a = document.activeElement, row = a && a.closest('.chips, .alt-row');
      return row ? [row.id, a.querySelector('.alt-name') ? a.querySelector('.alt-name').textContent : a.firstChild.textContent,
                    a.getAttribute('aria-pressed')] : [a ? a.tagName : null]; })()"""
    with viewer(tmp_path, written(tmp_path) + "#t=1", **size) as b:  # in Ab: frets to suggest
        b.js("document.querySelector('#more').focus()")
        b.press("Enter")
        b.js("document.querySelector('#capo .chip').focus()")
        b.press("Enter")
        capo = b.js(focused)
        b.js("document.querySelectorAll('#sheet .c')[0].focus()")
        b.press("Enter")  # its card
        name = b.js("document.querySelectorAll('#alts .alt')[1].querySelector('.alt-name').textContent")
        b.js("document.querySelectorAll('#alts .alt')[1].focus()")
        b.press("Enter")
        alt = b.js(focused)
        b.js("document.querySelector('#use').focus()")  # Play it for every one
        b.press("Enter")
        used = b.js(focused)
    assert capo == ["capo", "Capo 1", "true"]
    assert alt == ["alts", name, "true"]
    assert used == ["alts", name, "true"]  # Play … hides once played: the focus on the chord played


# --- in a songbook ---------------------------------------------------------------------------------------


@in_chromium
def test_a_songbook_song_has_the_rail_and_the_docked_card_too(tmp_path):
    songs = [BookSong("Long Song", "Synthetic", cho=LONG, id="aaaa"),
             BookSong("Other", "Synthetic", cho=UG_CHO, id="bbbb")]
    path = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
    path.parent.mkdir(parents=True)
    path.write_text(build_songbook("Campfire", songs), encoding="utf-8")
    with viewer(tmp_path, path.as_uri() + "#song-1", **DESKTOP) as b:
        b.click("#more")
        rail = look(b)
        pager = b.js("[...document.querySelectorAll('#song-1 .pager')][0].getBoundingClientRect().right")
    with viewer(tmp_path, path.as_uri() + "#song-1") as b:
        tap_at(b, *chord(b, "G")[:2])
        docked = look(b)
        b.press("Escape")
        stayed = b.js("location.hash")
    assert rail["panel"]["right"] == rail["client"] and rail["sheet"]["right"] <= rail["panel"]["left"]
    assert pager <= rail["panel"]["left"]  # Next, beside the rail too
    assert docked["card"]["bottom"] == docked["bar"]["top"] and docked["name"] == "G"
    assert stayed.startswith("#song-1")  # Escape changed no song


# --- exporting the version -------------------------------------------------------------------------


@in_chromium
def test_the_file_viewer_shows_the_command_to_export(tmp_path):
    # A page opened from the disk has no server to ask: the settings say what to run, with Copy.
    with viewer(tmp_path, written(tmp_path) + "#t=2&capo=1&fs=20") as b:
        b.js("document.querySelector('#more').click()")
        folded = b.js("[document.getElementById('export-file').hidden, document.getElementById('export-fold').title]")
        b.click("#export-fold")  # Export PDF's icon unfolds it
        shown = b.js("""(() => {
          const q = (s) => document.querySelector(s);
          const box = (el) => { const r = el.getBoundingClientRect(); return [r.width, r.height]; };
          return {cmd: q('#export-cmd').textContent, link: q('#export').hidden, copy: box(q('#export-copy')),
                  hint: q('#export-hint').textContent,
                  cmdSeen: !q('#export-cmd').closest('[hidden]'), sideways: document.documentElement.scrollWidth > innerWidth};
        })()""")
        b.js("document.querySelector('#t-up').click()")
        moved = b.js("document.querySelector('#export-cmd').textContent")
    assert folded == [True, "Export PDF: Bb Major, capo 1"]  # G shapes with capo 2, up two, on capo 1: Bb shapes
    assert shown["cmd"] == "caracole render --song 'Synthetic - Long Song' --version 't=2&capo=1'"
    assert shown["link"] is True and shown["cmdSeen"] and not shown["sideways"]
    assert "--mine" in shown["hint"]  # and how to make it the song's own version
    assert min(shown["copy"]) >= 44
    assert moved.endswith("--version 't=3&capo=1'")  # it follows the song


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
def test_the_question_keeps_the_focus_and_fits_a_phone(tmp_path):
    from caracole.viewer import viewer_csp
    from test_viewer_necks import served

    with served({SHEET_PATH: (build_viewer(IN_E), viewer_csp)}) as site, \
            viewer(tmp_path, site + SHEET_PATH + "#t=3", **PHONE) as b:
        press_export(b)
        assert b.wait("document.getElementById('export-ask').open")
        seen = []
        for _ in range(5):
            tab(b)
            seen.append(b.js("document.activeElement.id"))
        tab(b, back=True)
        back = b.js("document.activeElement.id")
        fits = b.js("""(() => { const r = document.getElementById('export-ask').getBoundingClientRect();
          return [r.left >= 16, r.right <= innerWidth - 16, r.top >= 0, r.bottom <= innerHeight,
                  document.documentElement.scrollWidth <= innerWidth]; })()""")
        small = [t for t in b.js(small_targets()) if "licence" not in t["what"]]  # the page's own, under it
    assert seen == ["ask-x", "ask-mine", "ask-just", "ask-cancel", "ask-x"]  # round within it
    assert back == "ask-cancel" and all(fits) and small == []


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
