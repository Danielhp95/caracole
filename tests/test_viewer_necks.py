"""The sheet viewer's rail of necks: from 1200 px wide, a guitar neck per chord of the song on the left,
every position of the chord drawn on it in its own colour, with a legend; picking one makes it the shape
the strip and the chord's card show (viewer.js ``drawNecks``, ``neck``; viewer.css).

The tests open a viewer in a Chromium of their own (helpers/viewer_pages.py) and read the rail back.
"""

from __future__ import annotations

import http.server
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


from caracole.viewer import build_viewer, viewer_csp
from caracole.viewer.book import BookSong, build_songbook
from caracole.viewer.voicings import load_voicings

from helpers.browser import CHROMIUM_MARKS, Browser
from helpers.viewer_pages import click_at, key, viewer as open_viewer, written

pytestmark = CHROMIUM_MARKS

LEGEND = (Path(__file__).parent / "fixtures" / "chordpro" / "legend_sheet.cho").read_text(encoding="utf-8")
LEGEND_CHORDS = ["Em7", "G", "A7sus4", "Cadd9", "Dsus4", "Dsus4/F#"]  # in the order they first come
DB = load_voicings()
G_POSITIONS = [["320033", "000000", 1, []], *DB[""][7]]  # the tab's own G, then chords-db's
# A# and Bb are one chord by two names: as written, two; transposed, both are B. N.C. is no chord to play.
TWINS = "{title: Twins}\n{artist: Synthetic}\n{key: Bb}\n{comment: Verse}\n[A#]Made up [Bb]words [F]here [N.C.]now\n"
MANY = ["G", "D", "Em", "C", "Am", "F", "Bm", "E", "A", "Dm", "B7", "G7", "Cmaj7", "Fmaj7"]
MANY_CHO = "{title: Many Chords}\n{artist: Synthetic}\n{key: G}\n" + "".join(
    f"{{comment: Verse {n}}}\n" + "".join(f"[{c}]made up " for c in MANY[:7]) + "\n"
    + "".join(f"[{c}]words " for c in MANY[7:]) + "\n\n" for n in range(1, 13))
DESKTOP = {"width": 1280, "height": 800, "mobile": False}

# What the page shows: the rail, the sheet, the bar, the settings and the card (None: not shown), each
# of the rail's chords (its name, its neck's label, its legend, the position checked, its dots as
# [position, fret, kind]), and the sheet's chords as it names them, each once, in order.
RAIL = """(() => {
  const box = (el) => {
    if (!el || !el.getClientRects().length) return null;
    const r = el.getBoundingClientRect();
    return {top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right),
            width: Math.round(r.width), height: Math.round(r.height)};
  };
  const q = (s) => document.querySelector(s);
  const rail = q('#necks');
  return {
    rail: box(rail), sheet: box(q('#sheet')), bar: box(q('#bar')), panel: box(q('#panel')), card: box(q('#card')),
    page: box(q('.page')),
    chords: rail ? [...rail.querySelectorAll('.nk')].map((g) => {
      const svg = g.querySelector('svg.neck');
      const radios = [...g.querySelectorAll('[role=radio]')];
      return {name: g.querySelector('.nk-name').textContent, label: svg ? svg.getAttribute('aria-label') : null,
              legend: radios.map((r) => r.getAttribute('aria-label')),
              line: g.querySelector('.nk-legend') ? radios.map((r) => r.textContent).join(' · ') : null,
              sw: radios.map((r) => [...r.querySelectorAll('.nk-sw')].map((d) => d.className)),
              swatch: radios.map((r) => { const d = r.querySelector('.nk-sw'); return d && getComputedStyle(d).backgroundColor; }),
              checked: radios.findIndex((r) => r.getAttribute('aria-checked') === 'true'),
              dots: svg ? [...svg.querySelectorAll('circle[data-p]')].map((c) => [Number(c.dataset.p),
                Number(c.dataset.fret), c.classList.contains('nk-open') ? 'open' : 'dot']) : []};
    }) : [],
    // each chord the song plays as the sheet shows it, once, in the order it first comes (a legend's, as written,
    // names the shape beside it)
    sheetChords: [...new Set([...document.querySelectorAll('#sheet .c')].filter((c) => !c.closest('.legend'))
      .sort((a, b) => a.dataset.c - b.dataset.c).map((c) => c.textContent))],
    at: new URLSearchParams(location.hash.slice(1)).get('at'),
    sideways: document.documentElement.scrollWidth > document.documentElement.clientWidth,
    client: document.documentElement.clientWidth, padding: getComputedStyle(document.body).paddingLeft,
  };
})()"""
# A diagram as the strip or the card draws it: its dots as [string, fret], its open strings, its first fret.
DIAGRAM = """((svg) => svg && {
  dots: [...svg.querySelectorAll('.dg-dot')].map((c) => [Math.round((c.getAttribute('cx') - 16) / 10),
    Math.round((c.getAttribute('cy') - 16) / 13 + 0.5)]),
  open: [...svg.querySelectorAll('.dg-open')].map((c) => Math.round((c.getAttribute('cx') - 16) / 10)),
  fret: svg.querySelector('.dg-fret') ? svg.querySelector('.dg-fret').textContent : null,
})(document.querySelector(%r))"""
# The middle of a dot of chord group ``g``'s position ``p`` at a note (a string and a fret) no other position plays.
LONE_DOT = """(() => {
  const svg = document.querySelectorAll('#necks .nk')[%d].querySelector('svg.neck');
  const all = [...svg.querySelectorAll('circle.nk-dot')];
  const at = (c) => c.getAttribute('cy') + ',' + c.dataset.fret;
  const lone = all.find((c) => Number(c.dataset.p) === %d && all.filter((o) => at(o) === at(c)).length === 1);
  const r = lone.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2];
})()"""


def absolute(position) -> set[tuple[int, str]]:
    """The (fret, kind) a position draws: absolute frets of its fingered strings, 0 for an open one."""
    frets, base = position[0], position[2]
    out = set()
    for f in frets:
        if f == "x":
            continue
        n = int(f)
        out.add((0, "open") if n == 0 else (n + base - 1, "dot"))
    return out


def diagram(position) -> dict:
    """What a diagram of ``position`` draws (``DIAGRAM``)."""
    frets, base = position[0], position[2]
    return {"dots": [[s, int(f)] for s, f in enumerate(frets) if f not in "x0"],
            "open": [s for s, f in enumerate(frets) if f == "0"], "fret": f"{base}fr" if base > 1 else None}


def positions_label(name: str, n: int) -> str:
    return f"{name}: {n} position{'' if n == 1 else 's'}"


def reload(b: Browser) -> None:
    b.js("window.before = true")
    b.send("Page.reload")
    assert b.wait("!window.before && document.documentElement.dataset.ready === '1'")


def reopen(b: Browser, url: str) -> None:
    """The page opened again at ``url``, as from the library: a new load, in the same browser."""
    b.send("Page.navigate", url="about:blank")
    assert b.wait("location.href === 'about:blank'")
    b.open(url)
    assert b.wait("document.documentElement.dataset.ready === '1'")


@contextmanager
def served(pages: dict[str, tuple[str, object]]) -> Iterator[str]:
    """Each of ``pages`` (its path: its HTML and the function that makes its policy) served with its own policy
    in its sandbox, as caracole serve serves it: an origin of its own, and no storage. The server's address."""
    bodies = {path: (html.encode("utf-8"), csp) for path, (html, csp) in pages.items()}

    class Server(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body, csp = bodies[self.path.split("#")[0]]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Security-Policy", csp(body))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()


# Whether the page has storage: in its sandbox, localStorage throws.
STORAGE = "(() => { try { localStorage.getItem('x'); return true; } catch (err) { return false; } })()"


def to_song(b: Browser, n: int) -> None:
    """A songbook's next song, as its arrows and swipes go there: its address, which loads the page again."""
    b.js(f"window.before = true; location.hash = 'song-{n}'")
    assert b.wait("!window.before && document.documentElement?.dataset.ready === '1'")


# --- the rail ----------------------------------------------------------------------------------------


# --- showing and hiding the rail -----------------------------------------------------------------------

# The rail's two toggles: the bar's (shown from 1200 px) and the rail's own Hide at its top.
TOGGLES = """(() => { const q = (s) => document.querySelector(s), shown = (el) => Boolean(el && el.getClientRects().length);
  const button = q('#necks-toggle');
  return {button: shown(button), pressed: button.getAttribute('aria-pressed'), named: button.title,
          word: button.querySelector('.bw') && button.querySelector('.bw').textContent,
          hide: shown(q('#necks .nk-hide')),
          necks: new URLSearchParams(location.hash.slice(1)).get('necks'), focus: document.activeElement.id,
          railNamed: q('#necks') && q('#necks').getAttribute('aria-label')}; })()"""


def toggles(b: Browser) -> dict:
    return b.js(TOGGLES)


def test_the_choice_is_kept_across_a_reload_and_for_every_other_sheet(tmp_path):
    # One choice for the screen, not a song's: hidden here, it is hidden on the next sheet opened too.
    url, other = written(tmp_path, LEGEND), written(tmp_path, IN_C, name="Other")
    with open_viewer(tmp_path, url, **DESKTOP) as b:
        b.click("#necks-toggle")
        reload(b)
        reloaded = [b.js(RAIL), toggles(b)]
        reopen(b, other)
        elsewhere = [b.js(RAIL), toggles(b)]
        b.click("#necks-toggle")
        reopen(b, url)
        shown = [b.js(RAIL), toggles(b)]
    assert reloaded[0]["rail"] is None and reloaded[1]["pressed"] == "false" and reloaded[0]["padding"] == "0px"
    assert elsewhere[0]["rail"] is None and elsewhere[1]["pressed"] == "false"
    assert shown[0]["rail"]["width"] == 345 and shown[1]["pressed"] == "true"


def test_served_in_its_sandbox_with_no_storage_a_reload_keeps_the_rail_hidden_by_its_address(tmp_path):
    # Served, in its sandbox, the page keeps nothing: necks=0 in the address hides the rail, as fs= keeps the size.
    sheet = "/Artist/Title/sheet.html"
    with served({sheet: (build_viewer(LEGEND), viewer_csp)}) as site, \
            open_viewer(tmp_path, site + sheet, **DESKTOP) as b:
        sandboxed = [b.js("origin"), b.js(STORAGE)]
        b.click("#necks-toggle")
        hidden = toggles(b)
        reload(b)
        reloaded = [b.js(RAIL), toggles(b)]
        b.click("#necks-toggle")
        reload(b)
        shown = [b.js(RAIL), toggles(b)]
    assert sandboxed == ["null", False]  # an origin of its own, with no storage
    assert hidden["pressed"] == "false" and hidden["necks"] == "0"
    assert reloaded[0]["rail"] is None and reloaded[1]["pressed"] == "false" and reloaded[0]["padding"] == "0px"
    assert shown[0]["rail"]["width"] == 345 and shown[1]["pressed"] == "true" and shown[1]["necks"] is None


# --- the necks ---------------------------------------------------------------------------------------


def test_a_neck_draws_every_position_at_its_frets(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, LEGEND), **DESKTOP) as b:
        circles = b.js("""Array.from(document.querySelectorAll('#necks svg[aria-label^="G:"] circle'),
          (c) => [Number(c.dataset.p), Number(c.dataset.fret), c.getAttribute('class')])""")
    for p, position in enumerate(G_POSITIONS):
        drawn = {(fret, "open" if "open" in cls else "dot") for q, fret, cls in circles if q == p}
        assert drawn == absolute(position), position
    # the tab's own 320033 is the open D and G strings, a 2 and three 3s
    assert {f for q, f, c in circles if q == 0} == {0, 2, 3}
    assert not any(cls is None for *_, cls in circles)


def test_the_necks_follow_transposition_and_mode(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, LEGEND), **DESKTOP) as b:
        b.click('#necks .nk:nth-of-type(2) [role=radio][data-p="2"]')  # a shape of G's...
        picked = b.js(RAIL)["at"]
        b.click("#t-up")
        up = b.js(RAIL)
        b.click("#more")
        b.js("(() => { const m = document.getElementById('mode-pick'); "
             "m.value = [...m.options].find((o) => o.value !== m.value).value; "
             "m.dispatchEvent(new Event('change', {bubbles: true})); })()")  # the first mode not played
        moded = b.js(RAIL)
    names = [c["name"] for c in up["chords"]]
    assert names == up["sheetChords"] and names[1] == "Ab"  # G, a semitone up
    ab = up["chords"][1]
    assert ab["label"] == positions_label("Ab", len(DB[""][8]))
    assert ab["legend"] == ["1 · fret 1", "2 · fret 4", "3 · fret 6", "4 · fret 8"]
    for p, position in enumerate(DB[""][8]):  # chords-db's Ab: the tab's own G is G's alone
        assert {(fret, kind) for q, fret, kind in ab["dots"] if q == p} == absolute(position), position
    assert picked == "1.2" and up["at"] is None and ab["checked"] == 0  # ...is G's: Ab starts at its first
    assert [c["name"] for c in moded["chords"]] == moded["sheetChords"] != names


# --- notes several positions share ------------------------------------------------------------------------


# --- picking a position --------------------------------------------------------------------------------


def test_picking_a_position_on_the_neck_makes_it_the_chords_shape_in_the_strip_and_card(tmp_path):
    strip_g = "#strip button:nth-of-type(2) svg"  # the strip has a button per chord, G the second
    with open_viewer(tmp_path, written(tmp_path, LEGEND), **DESKTOP) as b:
        b.click("#more")
        b.click("#strip-toggle")  # every chord's shape at a glance
        b.press("Escape")
        click_at(b, *b.js(LONE_DOT % (1, 2)))  # a dot of G's third shape
        on_neck = b.js(RAIL)
        strip = b.js(DIAGRAM % strip_g)
        b.click("#strip button:nth-of-type(2)")  # its card
        card = [b.js("document.querySelector('#alts .count').textContent"), b.js(DIAGRAM % "#diagram svg")]
        b.click('#necks .nk:nth-of-type(2) [role=radio][data-p="3"]')  # its fourth, in the legend
        in_legend = [b.js(RAIL), b.js("document.querySelector('#alts .count').textContent"),
                     b.js(DIAGRAM % "#diagram svg"), b.js(DIAGRAM % strip_g)]
        for _ in range(4):  # the card's diagram tapped round to its third shape: the rail follows it
            b.click("#alts .alt[aria-pressed='true']")
        back = b.js(RAIL)
        reload(b)
        reloaded = [b.js(RAIL), b.js(DIAGRAM % strip_g)]
    assert on_neck["at"] == "1.2" and on_neck["chords"][1]["checked"] == 2
    assert strip == diagram(G_POSITIONS[2])
    assert card == ["3 of 5", diagram(G_POSITIONS[2])]
    rail, count, shown, strip = in_legend
    assert rail["at"] == "1.3" and rail["chords"][1]["checked"] == 3 and count == "4 of 5"
    assert shown == strip == diagram(G_POSITIONS[3])
    assert back["at"] == "1.2" and back["chords"][1]["checked"] == 2
    assert reloaded[0]["at"] == "1.2" and reloaded[0]["chords"][1]["checked"] == 2  # kept in the address
    assert reloaded[1] == diagram(G_POSITIONS[2])


def test_opened_again_the_page_keeps_the_shapes_chosen_for_the_chords_they_were_chosen_for(tmp_path):
    # From the folder the browser keeps them, as it keeps the key: opened again with no address, each
    # chord plays the shape chosen for it. An address naming another key renames the chords: theirs start
    # at their first shape, never one chosen for another chord.
    url = written(tmp_path, LEGEND)
    with open_viewer(tmp_path, url, **DESKTOP) as b:
        b.click("#t-up")  # Em7 and G are Fm7 and Ab
        b.click('#necks .nk:nth-of-type(1) [role=radio][data-p="1"]')  # Fm7's second shape
        b.click('#necks .nk:nth-of-type(2) [role=radio][data-p="2"]')  # Ab's third
        picked = b.js(RAIL)
        reopen(b, url)
        again = [b.js(RAIL), b.js("location.hash")]
        b.click("#more")
        b.click("#strip-toggle")
        b.press("Escape")
        strip = b.js(DIAGRAM % "#strip button:nth-of-type(2) svg")
        reopen(b, url + "#t=2")
        other = b.js(RAIL)
    assert picked["at"] == "0.1,1.2" and [c["name"] for c in picked["chords"]][:2] == ["Fm7", "Ab"]
    rail, hash_ = again
    assert [c["name"] for c in rail["chords"]] == [c["name"] for c in picked["chords"]]
    assert hash_ == "#t=1&at=0.1%2C1.2" and [c["checked"] for c in rail["chords"]][:3] == [1, 2, 0]
    assert strip == diagram(DB[""][8][2])  # the strip plays it too
    assert [c["name"] for c in other["chords"]][:2] == ["F#m7", "A"]
    assert other["at"] is None and all(c["checked"] == 0 for c in other["chords"])


def test_the_keyboard_picks_a_position_with_the_arrows(tmp_path):
    with open_viewer(tmp_path, written(tmp_path, LEGEND), **DESKTOP) as b:
        stops = b.js("[...document.querySelectorAll('#necks .nk')].map((g) => "
                     "[...g.querySelectorAll('[role=radio]')].filter((r) => r.tabIndex === 0).length)")
        b.js("document.querySelectorAll('#necks .nk')[1].querySelector('[aria-checked=true]').focus()")
        key(b, "ArrowRight", 39)
        right = [b.js(RAIL), b.js("document.activeElement.dataset.p")]
        key(b, "ArrowLeft", 37)
        key(b, "ArrowLeft", 37)  # round to the last
        left = [b.js(RAIL), b.js("document.activeElement.dataset.p")]
    assert stops == [1] * len(LEGEND_CHORDS)  # one Tab stop a chord, on the shape it plays
    assert right[0]["at"] == "1.1" and right[0]["chords"][1]["checked"] == 1 and right[1] == "1"
    assert left[0]["at"] == "1.4" and left[0]["chords"][1]["checked"] == 4 and left[1] == "4"


# --- beside the song ------------------------------------------------------------------------------------


# --- the key's neck ------------------------------------------------------------------------------------

IN_C = ("{title: In C}\n{artist: Synthetic}\n{key: C}\n{comment: Verse}\n"
        "[C]Made up [G]words to [Am]sing a[F]long\n")
MAJOR, DORIAN, MAJOR_BOX = (0, 2, 4, 5, 7, 9, 11), (0, 2, 3, 5, 7, 9, 10), (0, 2, 4, 7, 9)


# --- the piano's pane ---------------------------------------------------------------------------------


# --- in a songbook --------------------------------------------------------------------------------------


def test_in_a_songbook_each_song_keeps_its_shapes_from_song_to_song(tmp_path):
    # A set list played song to song: each song comes back in the key and with the shapes you left it in.
    songs = [BookSong("Legend Song", "The Placeholders", cho=LEGEND, id="aaaa"),
             BookSong("Twins", "Synthetic", cho=TWINS, id="bbbb")]
    path = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
    path.parent.mkdir(parents=True)
    path.write_text(build_songbook("Campfire", songs), encoding="utf-8")
    with open_viewer(tmp_path, path.as_uri() + "#song-1", **DESKTOP) as b:
        b.click("#t-up")
        b.click('#necks .nk:nth-of-type(2) [role=radio][data-p="2"]')  # song 1's G, now Ab: its third shape
        one = [b.js(RAIL), b.js("location.hash")]
        to_song(b, 2)
        two = [b.js(RAIL), b.js("location.hash")]
        to_song(b, 1)
        back = [b.js(RAIL), b.js("location.hash")]
    assert one[1] == "#song-1=&t=1&at=1.2" and one[0]["chords"][1]["name"] == "Ab"
    assert [c["name"] for c in two[0]["chords"]] == ["A#", "Bb", "F"] and two[1] == "#song-2="  # its own, as left
    assert back[1] == "#song-1=&t=1&at=1.2"
    assert back[0]["chords"][1]["name"] == "Ab" and back[0]["chords"][1]["checked"] == 2


def follow(b: Browser, script: str, ready: str = "document.documentElement?.dataset.ready === '1'") -> None:
    """``script`` run in the page, which takes it to another address of the songbook: the page loaded again."""
    b.js(f"window.before = true; {script}")
    assert b.wait(f"!window.before && {ready}")
