"""The page's foot, About this library (the owner's ask of 2026-12-28: "a visual separation and a more kind of row by
row structured information", as a song's card has its About): a rule, then a row a fact, Songs, Wanted, Need review,
Ignored, Updated and Version. Its wanted and review counts are links that set the Filter's Status as the panel does
and bring the list's top into view (the owner's picks of 2026-12-10, which took the count out of the header). A count
of zero is left out. The numbers are library-wide: a query, a Key or Matches never shrinks them.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime

import pytest
from helpers import browser as browsers
from helpers.browser import CHROMIUM_MARKS

from caracole import __version__
from caracole.library_page import build_library_page, write_library_page
from caracole.overrides import Overrides, override_key
from caracole.songs import update_song

from conftest import add_song
from test_web_page import QUICK, FakeCaracole, serve  # noqa: F401  (serve: a fixture)

pytestmark = CHROMIUM_MARKS

NOW = datetime(2026, 10, 27, 3, 0, tzinfo=UTC)
ROWS = "[...document.querySelectorAll('#about dt')].map((name) => [name.textContent, name.nextElementSibling.textContent])"
TITLES = "[...document.querySelectorAll('#list article h3')].map((h) => h.textContent)"


@pytest.fixture
def counted(conn, cfg):
    """Five songs: Creep found; Wonderwall and Hysteria wanted; De Música Ligera found and in review; Lithium found
    and ignored."""
    creep = add_song(conn, "Radiohead", "Creep")
    update_song(conn, creep.id, status="found")
    add_song(conn, "Oasis", "Wonderwall")
    add_song(conn, "Muse", "Hysteria")
    soda = add_song(conn, "Soda Stereo", "De Música Ligera")
    update_song(conn, soda.id, status="found", review=True)
    lithium = add_song(conn, "Nirvana", "Lithium")
    update_song(conn, lithium.id, status="found")
    overrides = Overrides(ignore=frozenset({override_key("Nirvana - Lithium")}))
    return write_library_page(cfg.library_dir, build_library_page(conn, cfg, overrides, NOW))


@pytest.fixture
def laptop(tmp_path):
    with browsers.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        yield page


COUNTED = [["Songs", "5"], ["Wanted", "2"], ["Need review", "1"], ["Ignored", "1"]]


@pytest.mark.parametrize("width", [390, 1280])
def test_the_foot_is_the_librarys_about_set_apart_from_the_list(counted, tmp_path, width):
    with browsers.Browser(tmp_path / "chrome", width=width, height=900, mobile=width < 700) as page:
        page.open(counted.as_uri())
        said = page.js(ROWS)
        assert said[:4] == COUNTED and [name for name, _ in said[4:]] == ["Updated", "Version"], said
        # the page names a year that isn't this one: the library's is 2026
        assert re.fullmatch(r"\d+ Oct( 2026)?, \d\d:\d\d", said[4][1]) and said[5][1] == __version__
        seen = page.js("""(() => { const foot = document.getElementById('lib-about'), rule = getComputedStyle(foot);
          const lines = [...document.querySelectorAll('#list article')], top = foot.getBoundingClientRect().top;
          return { head: foot.querySelector('.card-label').textContent, rule: rule.borderTopWidth,
            gap: top - Math.max(...lines.map((l) => l.getBoundingClientRect().bottom)),
            names: new Set([...foot.querySelectorAll('dt')].map((n) => n.getBoundingClientRect().left)).size,
            ends: new Set([...foot.querySelectorAll('dd')].map((v) => v.getBoundingClientRect().right)).size,
            wide: foot.querySelector('dl').getBoundingClientRect().width }; })()""")
        assert seen["head"] == "About this library" and seen["rule"] == "1px" and seen["gap"] >= 40, seen
        assert seen["names"] == seen["ends"] == 1 and seen["wide"] <= 420, seen  # two columns, near each other


def test_a_link_sets_the_status_as_the_filter_panel_does_and_brings_the_list_to_the_top(counted, laptop):
    laptop.open(counted.as_uri())
    laptop.js("window.scrollTo(0, document.body.scrollHeight)")
    laptop.click("#about a[data-status=wanted]")
    assert laptop.js("document.querySelector('#filter-panel [data-show=wanted]').getAttribute('aria-checked')") == "true"
    assert laptop.js("location.hash") == "#show=wanted"
    assert laptop.js(TITLES) == ["Hysteria", "Wonderwall"]
    assert laptop.js("window.scrollY") == 0
    assert laptop.js("document.getElementById('list').contains(document.activeElement)")
    assert laptop.js(ROWS)[:4] == COUNTED  # library-wide
    laptop.click("#about a[data-status=review]")
    assert laptop.js(TITLES) == ["De Música Ligera"] and laptop.js("location.hash") == "#show=review"


def test_the_numbers_stay_library_wide_under_a_key_and_a_matches_filter(counted, laptop):
    laptop.open(counted.as_uri() + "#mode=minor&inst=harmonica")
    assert laptop.js(TITLES) == []  # the filters narrow the list (no song has a key or a harmonica tab)
    assert laptop.js(ROWS)[:4] == COUNTED


# The Journal's first line (requests.js `drawCounts`): the foot's two links alone, "2 wanted · 1 needs review",
# first in the tab, above its Export; a press opens the Library with that Status, after tabs.js's step back lands.
JOURNAL_LINE = "document.querySelector('#requests .reqs-counts')"


@pytest.fixture
def journal(conn):
    """Creep found and in review; Wonderwall and Hysteria wanted."""
    creep = add_song(conn, "Radiohead", "Creep")
    update_song(conn, creep.id, status="found", review=True)
    add_song(conn, "Oasis", "Wonderwall")
    return {"creep": creep, "hysteria": add_song(conn, "Muse", "Hysteria")}


def test_two_quick_presses_in_the_journal_the_last_one_wins(serve, cfg, conn, tmp_path, journal):  # noqa: F811
    # The first press takes the step out of the library back; the second comes before that Back lands. The Status
    # shown is the second's, never the first's applied after it.
    url = serve(FakeCaracole(cfg), "(() => {})();\n", timers=QUICK)
    with browsers.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        page.open(url)
        page.click("#tab-requests")
        assert page.wait("history.state && history.state.tab")
        assert page.wait(f"{JOURNAL_LINE} !== null && !{JOURNAL_LINE}.hidden")
        page.js(f"(() => {{ const line = {JOURNAL_LINE};"
                " line.querySelector('a[data-status=wanted]').click();"
                " line.querySelector('a[data-status=review]').click(); })()")
        assert page.wait("window.caracoleTabs.current() === 'library' && !(history.state && history.state.tab)")
        page.js("new Promise((done) => setTimeout(done, 300))")  # anything still to land, landed
        assert page.js("location.hash") == "#show=review"
        assert page.js("document.querySelector('#filter-panel [data-show=review]').getAttribute('aria-checked')") == "true"
        assert page.js(TITLES) == ["Creep"]
