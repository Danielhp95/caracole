"""Where "14 wanted" lives (docs/superpowers/specs/2026-12-10-wanted-count-design.md, the owner's picks of
2026-12-10): the count leaves the header; a line at the list's foot, right above "Updated by caracole …", counts the
library's songs, "145 songs · 14 wanted · 11 need review · 3 ignored", its wanted and review counts links that set
the Filter's Status as the panel does and bring the list's top into view. A count of zero is left out; a library with
no song has no line. The numbers are library-wide: a query, a Key or Matches never shrinks them.
"""

from __future__ import annotations

import html as html_module
import json
import re
from datetime import UTC, datetime

import pytest
from helpers import browser as browsers
from helpers.browser import CHROMIUM_MARKS

from caracole.library_page import build_library_page, write_library_page
from caracole.overrides import Overrides, override_key
from caracole.songs import update_song

from conftest import add_song
from test_web_page import QUICK, FakeCaracole, press_remove, serve  # noqa: F401  (serve: a fixture)

pytestmark = CHROMIUM_MARKS

NOW = datetime(2026, 10, 27, 3, 0, tzinfo=UTC)
FOOT = "document.getElementById('lib-foot')"
LINKS = "[...document.querySelectorAll('#lib-foot a.status-link')].map((a) => [a.textContent, a.getAttribute('href')])"
TITLES = "[...document.querySelectorAll('#list article h3')].map((h) => h.textContent)"
TAGS = "[...document.querySelectorAll('#tags .tag')].filter((t) => !t.hidden).map((t) => t.textContent.trim())"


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


def test_the_foot_counts_the_songs_and_the_header_has_no_count(counted, laptop):
    laptop.open(counted.as_uri())
    assert laptop.js("document.getElementById('summary')") is None
    assert laptop.js(f"{FOOT}.textContent") == "5 songs · 2 wanted · 1 needs review · 1 ignored"
    assert laptop.js(f"{FOOT}.querySelector('b').textContent") == "5"
    assert laptop.js(LINKS) == [["2 wanted", "#show=wanted"], ["1 needs review", "#show=review"]]
    assert laptop.js("[...document.querySelectorAll('#lib-foot a.status-link')].map((a) => a.title)") == [
        "Show the wanted songs", "Show the songs that need review"]
    # right above "Updated by caracole …", in the Library tab's panel
    assert laptop.js(f"{FOOT}.getBoundingClientRect().bottom <= "
                     "document.getElementById('updated').getBoundingClientRect().top")
    assert laptop.js(f"document.getElementById('library-view').contains({FOOT})")
    footer_gap = "getComputedStyle(document.querySelector('footer.footer')).marginTop"
    assert laptop.js(footer_gap) == "0px"  # the line sits right above it
    laptop.js("document.body.classList.add('searching-all')")  # the sites' results take the list's place
    assert laptop.js(f"getComputedStyle({FOOT}).display") == "none"
    assert laptop.js(footer_gap) == "40px"  # the footer keeps its gap under the sites' results


FOOT_TAG = re.compile(r'<p class="lib-foot" id="lib-foot"([^>]*)>(.*?)</p>', re.S)


@pytest.mark.parametrize(("songs", "said"), [
    (["wanted"], "1 song · 1 wanted"),
    (["review", "review"], "2 songs · 2 need review"),
    (["found"], "1 song"),
    ([], None),  # no line
])
def test_the_words_for_one_and_for_many(conn, cfg, tmp_path, songs, said):
    for n, kind in enumerate(songs):
        song = add_song(conn, "Artist", f"Song {n}")
        if kind != "wanted":
            update_song(conn, song.id, status="found", review=kind == "review")
    path = write_library_page(cfg.library_dir, build_library_page(conn, cfg, Overrides(), NOW))
    dom = browsers.dump_dom(path.as_uri(), (1280, 900), hide_scrollbars=True)
    found = FOOT_TAG.search(dom)
    assert found, dom[-2000:]
    foot_hidden = "hidden" in found.group(1)
    foot_text = html_module.unescape(re.sub(r"<[^>]+>", "", found.group(2)))
    assert (None if foot_hidden else foot_text) == said


def test_a_link_sets_the_status_as_the_filter_panel_does_and_brings_the_list_to_the_top(counted, laptop):
    laptop.open(counted.as_uri())
    laptop.js("window.scrollTo(0, document.body.scrollHeight)")
    laptop.click("#lib-foot a[data-status=wanted]")
    assert laptop.js("document.querySelector('#filter-panel [data-show=wanted]').getAttribute('aria-checked')") == "true"
    assert laptop.js("location.hash") == "#show=wanted"
    assert laptop.js(TITLES) == ["Hysteria", "Wonderwall"]
    assert laptop.js("window.scrollY") == 0
    assert laptop.js("document.getElementById('list').contains(document.activeElement)")
    assert laptop.js(f"{FOOT}.textContent") == "5 songs · 2 wanted · 1 needs review · 1 ignored"  # library-wide
    laptop.click("#lib-foot a[data-status=review]")
    assert laptop.js(TITLES) == ["De Música Ligera"] and laptop.js("location.hash") == "#show=review"


def test_a_link_keeps_the_query_and_replaces_the_status_by_click_or_enter(counted, laptop):
    laptop.open(counted.as_uri() + "#q=muse&show=found")
    assert laptop.js(f"{FOOT}.textContent") == "5 songs · 2 wanted · 1 needs review · 1 ignored"  # never narrowed
    laptop.js("document.querySelector('#lib-foot a[data-status=wanted]').focus()")
    laptop.press("Enter")
    assert laptop.wait("location.hash === '#q=muse&show=wanted'")
    assert laptop.js(TITLES) == ["Hysteria"]
    assert "Wanted" in laptop.js(TAGS) and "Found" not in laptop.js(TAGS)
    assert laptop.js("document.getElementById('list').contains(document.activeElement)")


def test_on_a_phone_the_header_is_one_row_and_each_link_a_thumbs_target(counted, tmp_path):
    with browsers.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as phone:
        phone.open(counted.as_uri())
        assert phone.js("Math.max(...[...document.querySelector('.masthead.lib').children]"
                        ".filter((c) => c.checkVisibility()).map((c) => c.getBoundingClientRect().bottom))"
                        " - document.querySelector('.masthead.lib .tabs').getBoundingClientRect().bottom") <= 1
        heights = phone.js("[...document.querySelectorAll('#lib-foot a.status-link')]"
                           ".map((a) => a.getBoundingClientRect().height)")
        assert len(heights) == 2 and all(h >= 44 for h in heights), heights
        assert phone.js("document.scrollingElement.scrollWidth") <= 390


def test_the_numbers_stay_library_wide_under_a_key_and_a_matches_filter(counted, laptop):
    laptop.open(counted.as_uri() + "#mode=minor&inst=harmonica")
    assert laptop.js(TITLES) == []  # the filters narrow the list (no song has a key or a harmonica tab)
    assert laptop.js(f"{FOOT}.textContent") == "5 songs · 2 wanted · 1 needs review · 1 ignored"


# A click with Ctrl, Meta, Shift or Alt held, or one of another button, is a link's to open elsewhere (or to save, Alt):
# left to the browser, as tabs.js leaves a tab's link.
OTHER_CLICK = """((init) => {
  const link = document.querySelector('#lib-foot a[data-status=wanted]');
  let prevented = null;
  const look = (e) => { prevented = e.defaultPrevented; e.preventDefault(); };  // and no tab opened by the test
  document.addEventListener('click', look);
  link.dispatchEvent(new MouseEvent('click', Object.assign({ bubbles: true, cancelable: true }, init)));
  document.removeEventListener('click', look);
  return prevented;
})(INIT)"""


@pytest.mark.parametrize("init", [{"ctrlKey": True}, {"metaKey": True}, {"shiftKey": True}, {"altKey": True},
                                  {"button": 1}],
                         ids=["ctrl", "meta", "shift", "alt", "middle"])
def test_a_link_clicked_to_open_elsewhere_is_left_to_the_browser(counted, laptop, init):
    laptop.open(counted.as_uri())
    before = laptop.js(TITLES)
    assert laptop.js(OTHER_CLICK.replace("INIT", json.dumps(init))) is False
    assert laptop.js("document.querySelector('#filter-panel [data-show=all]').getAttribute('aria-checked')") == "true"
    assert laptop.js("location.hash") == ""
    assert laptop.js(TITLES) == before and len(before) == 5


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


def test_the_journals_first_line_is_the_foots_two_links(serve, cfg, conn, tmp_path, journal):  # noqa: F811
    url = serve(FakeCaracole(cfg), "(() => {})();\n", timers=QUICK)
    with browsers.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        page.open(url)
        page.click("#tab-requests")  # the step out of the library, which a link's press takes back
        assert page.wait("history.state && history.state.tab")
        line = JOURNAL_LINE
        assert page.wait(f"{line} !== null && !{line}.hidden")
        assert page.js(f"{line} === document.getElementById('requests').firstElementChild")
        assert page.js(f"{line}.nextElementSibling.classList.contains('reqs-export')")
        assert page.js(f"{line}.textContent") == "2 wanted · 1 needs review"
        assert page.js(f"[...{line}.querySelectorAll('a.status-link')].map((a) => a.getAttribute('href'))") == [
            "#show=wanted", "#show=review"]
        heights = page.js(f"[...{line}.querySelectorAll('a')].map((a) => a.getBoundingClientRect().height)")
        assert len(heights) == 2 and all(h >= 44 for h in heights), heights
        page.click("#requests .reqs-counts a[data-status=review]")
        # the step out of the library taken back, and the Status kept after Back lands
        assert page.wait("window.caracoleTabs.current() === 'library' && !(history.state && history.state.tab) "
                         "&& location.hash === '#show=review'")
        assert page.js("document.querySelector('#filter-panel [data-show=review]').getAttribute('aria-checked')") == "true"
        assert page.js(TITLES) == ["Creep"] and page.js("document.getElementById('requests').hidden") is True
        # the focus a frame after Back lands, past the scroll a browser may restore
        assert page.wait("document.getElementById('list').contains(document.activeElement)")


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


def test_a_journal_opened_by_its_address_shows_the_status_at_once(serve, cfg, conn, tmp_path, journal):  # noqa: F811
    # No step out of the library to take back (the page opened at the Journal): the Status is set there and then.
    url = serve(FakeCaracole(cfg), "(() => {})();\n", timers=QUICK)
    with browsers.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        page.open(url + "#tab=requests")
        assert page.wait(f"{JOURNAL_LINE} !== null && !{JOURNAL_LINE}.hidden")
        page.click("#requests .reqs-counts a[data-status=wanted]")
        assert page.wait("window.caracoleTabs.current() === 'library' && location.hash === '#show=wanted'")
        assert page.js(TITLES) == ["Hysteria", "Wonderwall"]


def test_the_journals_line_follows_a_change_and_goes_when_nothing_is_wanted(serve, cfg, conn, tmp_path, journal):  # noqa: F811
    url = serve(FakeCaracole(cfg), "(() => {})();\n", timers=QUICK)
    item = f'#list [data-id="{journal["hysteria"].id}"]'
    with browsers.Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as page:
        page.open(url)
        press_remove(page, item)
        assert page.wait(f"{FOOT}.textContent === '2 songs · 1 wanted · 1 needs review'", timeout=20), \
            page.js(f"{FOOT}.textContent")
        page.click("#tab-requests")
        assert page.wait(f"{JOURNAL_LINE} !== null && !{JOURNAL_LINE}.hidden")
        assert page.js(f"{JOURNAL_LINE}.textContent") == "1 wanted · 1 needs review"
        # A library whose one song is found, needing no review: no line.
        conn.execute("DELETE FROM songs WHERE id != ?", (journal["creep"].id,))
        update_song(conn, journal["creep"].id, review=False)
        page.js("window.caracoleLeft = true; location.reload()")
        assert page.wait("window.caracoleLeft === undefined && document.readyState === 'complete'")
        assert page.wait(f"{JOURNAL_LINE} !== null && window.caracoleTabs.current() === 'requests'")
        assert page.js(f"{JOURNAL_LINE}.hidden") is True
        assert page.js(f"{JOURNAL_LINE}.childNodes.length") == 0


def test_the_journals_line_is_drawn_again_while_it_shows_and_goes_with_the_last_count(serve, cfg, conn, tmp_path):  # noqa: F811
    # Each removal is pressed on the Library tab and the Journal opened before it is over: the line follows the count
    # while it shows ("caracole:counts"), and hides once nothing is wanted or to review, with no reload.
    creep = add_song(conn, "Radiohead", "Creep")
    update_song(conn, creep.id, status="found")
    hysteria = add_song(conn, "Muse", "Hysteria")
    wonderwall = add_song(conn, "Oasis", "Wonderwall")
    url = serve(FakeCaracole(cfg), "(() => {})();\n", timers=QUICK)
    with browsers.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        page.open(url)
        page.js("window.caracoleFirst = true")  # gone with a reload
        assert page.js(f"{FOOT}.textContent") == "3 songs · 2 wanted"
        for song, before, after in ((hysteria, "2 wanted", "1 wanted"), (wonderwall, "1 wanted", None)):
            press_remove(page, f'#list [data-id="{song.id}"]')
            page.click("#tab-requests")
            assert page.wait(f"{JOURNAL_LINE} !== null && !document.getElementById('requests').hidden")
            assert page.js(f"{JOURNAL_LINE}.textContent") == before  # the removal not over yet
            if after:
                assert page.wait(f"{JOURNAL_LINE}.textContent === {json.dumps(after)}", timeout=20), \
                    page.js(f"{JOURNAL_LINE}.textContent")
                assert page.js(f"{JOURNAL_LINE}.hidden") is False
            else:
                assert page.wait(f"{JOURNAL_LINE}.hidden", timeout=20), page.js(f"{JOURNAL_LINE}.textContent")
                assert page.js(f"{JOURNAL_LINE}.childNodes.length") == 0
            assert page.js("document.getElementById('requests').hidden") is False  # it showed all along
            page.click("#tab-library")
        assert page.js("window.caracoleFirst") is True
        assert page.wait(f"{FOOT}.textContent === '1 song'")


def test_a_press_in_the_journal_brings_the_lists_top_into_view_after_the_library_was_scrolled(
        serve, cfg, conn, tmp_path):  # noqa: F811
    # The library scrolled to its foot, then the Journal, then a count: Back restores the library's entry, its scroll
    # among it, and the list's top must still come into view, its first line focused and seen.
    for n in range(60):
        add_song(conn, "Artist", f"Song {n:02}")
    url = serve(FakeCaracole(cfg), "(() => {})();\n", timers=QUICK)
    with browsers.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        page.open(url)
        page.js("window.scrollTo(0, document.scrollingElement.scrollHeight)")
        assert page.wait("window.scrollY > 1000")
        page.click("#tab-requests")
        assert page.wait("history.state && history.state.tab")
        assert page.wait(f"{JOURNAL_LINE} !== null && !{JOURNAL_LINE}.hidden")
        page.click("#requests .reqs-counts a[data-status=wanted]")
        assert page.wait("window.caracoleTabs.current() === 'library' && location.hash === '#show=wanted'")
        page.js("new Promise((done) => setTimeout(done, 600))")  # what the browser restores, restored
        assert page.js("window.scrollY") == 0
        assert page.js("document.getElementById('list').contains(document.activeElement)")
        assert page.js("(() => { const r = document.activeElement.getBoundingClientRect();"
                       " return r.top >= 0 && r.bottom <= window.innerHeight; })()")


def test_a_wanted_count_names_only_the_lines_its_status_shows(serve, cfg, conn, tmp_path):  # noqa: F811
    # A song just asked for is drawn under the bar while its lookup runs, never in the list: it counts among the
    # songs, not among the wanted a press shows.
    add_song(conn, "Oasis", "Wonderwall")
    runner = FakeCaracole(cfg, fail={"Radiohead - Creep": "UG answered 503 for Radiohead's page. It waits."})
    url = serve(runner, "(() => {})();\n", timers=QUICK)
    with browsers.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        page.open(url)
        page.js("""(() => {
          const form = document.querySelector("form.request-form");
          form.elements.namedItem("artist").value = "Radiohead";
          form.elements.namedItem("title").value = "Creep";
          form.querySelector('button[type="submit"]').click();
        })()""")
        assert page.wait(f"{FOOT}.textContent.startsWith('2 songs')", timeout=20), page.js(f"{FOOT}.textContent")
        assert page.js(f"{FOOT}.textContent") == "2 songs · 1 wanted"
        page.click("#lib-foot a[data-status=wanted]")
        assert page.js(TITLES) == ["Wonderwall"]


# A count's link a keyboard rests on stays focused when a request ends and its numbers are as they were.
FETCH_AND_REST = """(() => {
  document.querySelector('#list article.line form.fetch button').click();
  document.querySelector('LINK').focus();
})()"""


def test_a_count_resting_under_the_focus_keeps_it_when_its_numbers_are_unchanged(serve, cfg, conn, tmp_path):  # noqa: F811
    add_song(conn, "Radiohead", "Creep")
    add_song(conn, "Oasis", "Wonderwall")  # the first line: its Fetch now fails, and it stays wanted
    runner = FakeCaracole(cfg, fail={"Oasis - Wonderwall": "UG answered 503 for Oasis's page. It waits."})
    url = serve(runner, "(() => {})();\n", timers=QUICK)
    with browsers.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        page.open(url)
        page.js("document.addEventListener('caracole:counts', () => { window.drawn = (window.drawn || 0) + 1; })")
        link = "#lib-foot a[data-status=wanted]"
        page.js(FETCH_AND_REST.replace("LINK", link))
        assert page.wait("window.drawn >= 1", timeout=20)  # the request over: the counts drawn again
        assert page.js(f"{FOOT}.textContent") == "2 songs · 2 wanted", runner.calls
        assert page.js(f"document.activeElement === document.querySelector('{link}')")
        page.click("#tab-requests")
        assert page.wait(f"{JOURNAL_LINE} !== null && !{JOURNAL_LINE}.hidden")
        page.js("window.drawn = 0")
        link = "#requests .reqs-counts a[data-status=wanted]"
        page.js(FETCH_AND_REST.replace("LINK", link))
        assert page.wait("window.drawn >= 1", timeout=20)
        assert page.js(f"{JOURNAL_LINE}.textContent") == "2 wanted"
        assert page.js(f"document.activeElement === document.querySelector('{link}')")


def test_a_press_in_the_journal_leaves_the_sites_search_for_the_lines(serve, cfg, conn, tmp_path, journal):  # noqa: F811
    # The library left with the sites' results in the list's place: a count shows its lines, not those results.
    url = serve(FakeCaracole(cfg), "(() => {})();\n", timers=QUICK)
    with browsers.Browser(tmp_path / "chrome", width=1280, height=900) as page:
        page.open(url + "#q=hysteria&all=1")
        assert page.wait("document.body.classList.contains('searching-all')")
        page.click("#tab-requests")
        assert page.wait("history.state && history.state.tab")
        assert page.wait(f"{JOURNAL_LINE} !== null && !{JOURNAL_LINE}.hidden")
        page.click("#requests .reqs-counts a[data-status=wanted]")
        assert page.wait("window.caracoleTabs.current() === 'library' && !(history.state && history.state.tab)")
        assert page.wait("!document.body.classList.contains('searching-all')")
        assert page.js("location.hash") == "#q=hysteria&show=wanted"
        assert page.js(TITLES) == ["Hysteria"]
        assert page.wait("document.getElementById('list').contains(document.activeElement)")
