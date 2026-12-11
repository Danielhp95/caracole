"""A review answered on the served library page: under the Status "Needs review", the song's line leaves the list
as its request ends done, every count agreeing; under any other Status it stays, its tag gone (the owner's decision
of 2026-12-10: "when needs review something is chosen, that the needs review mark disappears immediately")."""

from __future__ import annotations

import pytest
from helpers import browser, cards
from helpers.browser import CHROMIUM_MARKS

from caracole import db
from caracole.overrides import override_key
from caracole.songs import find_song, update_song
from conftest import add_song
from test_library_page import index_tabs, in_review
from test_web_page import COUNTS, QUICK, FakeCaracole, serve  # noqa: F401

pytestmark = CHROMIUM_MARKS


class Answers(FakeCaracole):
    """``caracole review`` faked for every answer (a pick, none of these, a drop): the song needs no review once the
    page has asked once; a song in ``refuse`` fails, its review as it was."""

    def __init__(self, cfg, refuse=()):
        super().__init__(cfg)
        self.refuse = set(refuse)

    def __call__(self, args, emit):
        if args[0] != "review":
            return super().__call__(args, emit)
        self.calls.append(list(args))
        display = args[1].removeprefix("--song=")
        self.polls.wait(1)
        if display in self.refuse:
            emit("error: refused")
            return 1
        conn = db.connect(self.cfg.db_path)
        try:
            song = find_song(conn, override_key(display))
            picked = next((a.removeprefix("--pick=") for a in args if a.startswith("--pick=")), None)
            if picked:
                artist_key, song_key = picked.split("/")
                update_song(conn, song.id, match_decision="accept", review=False, match_artist_key=artist_key,
                            match_song_key=song_key)
            else:
                update_song(conn, song.id, match_decision="not_found", review=False, status="wanted")
        finally:
            conn.close()
        emit("ran review")
        return 0


def library(conn):
    """Two songs in review (Crep with candidates, Nothing Close with none) and one that needs none."""
    index_tabs(conn, (1, "radiohead", "creep", "chords"))
    crep = in_review(conn)
    bare = add_song(conn, "Someone", "Nothing Close")
    update_song(conn, bare.id, match_decision="review", review=True)
    add_song(conn, "Oasis", "Wonderwall")
    return crep, bare


def line(song) -> str:
    return f'#list article.line[data-id="{song.id}"]'


def answer(page, song, how: str) -> None:
    """The song's review answered from its card: ``pick`` its first candidate, ``none`` None of these, ``drop`` the
    card's Drop the review (a review with no candidates) or the picker's."""
    card = cards.open_card(page, line(song))
    if how == "drop" and page.js(f"!!document.querySelector('{card} form.drop-review')"):
        page.click(f"{card} form.drop-review button")
        return
    value = {"pick": "radiohead/creep", "none": "none", "drop": "drop"}[how]
    page.js(f"""(() => {{ const c = document.querySelector('{card}');
        c.querySelector('details.picker').open = true;
        c.querySelector('input[name=pick][value="{value}"]').checked = true;
        c.querySelector('form.pick-form button[type=submit]').click(); }})()""")


SHOWN = """(() => ({
  titles: Array.from(document.querySelectorAll('#list article.line h3')).map((h) => h.textContent),
  showN: (document.getElementById('show-n') || { textContent: '' }).textContent,
  journal: (document.querySelector('#requests .reqs-counts') || { textContent: '' }).textContent,
  focus: (() => { const a = document.activeElement; const l = a && a.closest('article.line');
                  return l ? 'line:' + l.querySelector('h3').textContent
                    : a && a.matches('#list p.empty') ? 'empty' : a ? a.tagName : null; })(),
}))()"""


@pytest.mark.parametrize("how", ["pick", "none", "drop"])
def test_under_needs_review_an_answered_songs_line_leaves_at_once_and_every_count_agrees(
        serve, cfg, conn, tmp_path, how):  # noqa: F811
    crep, bare = library(conn)
    song = bare if how == "drop" else crep
    other = crep if song is bare else bare
    url = serve(Answers(cfg), "(() => {})();\n", timers=QUICK)
    with browser.Browser(tmp_path / "chrome", width=1024, height=900) as page:  # the card under its line
        page.open(url + "#show=review")
        assert page.js(SHOWN)["titles"] == ["Crep", "Nothing Close"]
        answer(page, song, how)
        assert page.wait(f"!document.querySelector('{line(song)}')", timeout=20), page.js(SHOWN)
        shown, counts = page.js(SHOWN), page.js(COUNTS)
        tagged = page.js(f"document.querySelector('{line(other)}').innerText.includes('Needs review')")
    assert shown["titles"] == [other.title]
    assert shown["showN"] == "Show 1 song"
    assert counts["chips"]["review"] == "1", counts
    assert "1 needs review" in counts["foot"] and shown["journal"] == " · ".join(counts["foot"]), (counts, shown)
    assert counts["count"].startswith("1 of "), counts
    assert shown["focus"] == "line:" + other.title, shown  # the next line (or the one before), never <body>
    assert tagged


@pytest.mark.parametrize("how", ["pick", "none", "drop"])
def test_under_all_an_answered_songs_line_stays_and_only_loses_its_tag(serve, cfg, conn, tmp_path, how):  # noqa: F811
    crep, bare = library(conn)
    song = bare if how == "drop" else crep
    url = serve(Answers(cfg), "(() => {})();\n", timers=QUICK)
    with browser.Browser(tmp_path / "chrome", width=1024, height=900) as page:
        page.open(url)
        before = page.js(SHOWN)["titles"]
        answer(page, song, how)
        assert page.wait(f"document.querySelector('{line(song)}') && "
                         f"!document.querySelector('{line(song)}').innerText.includes('Needs review')", timeout=20)
        page.js("new Promise((d) => setTimeout(d, 600))")  # past a pointer's let-go: nothing more moves
        shown, counts = page.js(SHOWN), page.js(COUNTS)
    assert shown["titles"] == before
    assert counts["chips"]["review"] == "1" and "1 needs review" in counts["foot"], counts


@pytest.mark.parametrize("size", ["390,844", "1280,800"])
def test_the_last_one_answered_leaves_the_empty_words_its_card_closed_and_the_focus_on_them(
        serve, cfg, conn, tmp_path, size):  # noqa: F811
    index_tabs(conn, (1, "radiohead", "creep", "chords"))
    crep = in_review(conn)
    add_song(conn, "Oasis", "Wonderwall")
    url = serve(Answers(cfg), "(() => {})();\n", timers=QUICK)
    width, height = (int(n) for n in size.split(","))
    with browser.Browser(tmp_path / "chrome", width=width, height=height, mobile=width < 500) as page:
        page.open(url + "#show=review")
        answer(page, crep, "pick")
        assert page.wait(f"!document.querySelector('{line(crep)}')", timeout=20), page.js(SHOWN)
        shown, counts = page.js(SHOWN), page.js(COUNTS)
        state = page.js("""(() => ({
          empty: Array.from(document.querySelectorAll('#list .empty, #list button')).map((n) => n.textContent),
          cards: Array.from(document.querySelectorAll('.card, [id^=card-]')).filter((c) => c.checkVisibility &&
            c.checkVisibility() && !c.closest('#card-pane')).length,
          paneEmpty: !document.querySelector('#card-pane .pane-empty, #card-pane-empty') ||
            !document.querySelector('#card-pane .pane-empty, #card-pane-empty').hidden,
          paneCard: document.querySelectorAll('#card-pane > [id]:not([hidden]):not(.pane-empty)').length,
          hash: location.hash }))()""")
    assert state["empty"][:2] == ["No songs needing review.", "Show all"], state
    assert shown["titles"] == [] and shown["focus"] == "empty", shown
    assert counts["chips"]["review"] == "0" and counts["foot"] == ["1 wanted"], counts
    assert state["paneEmpty"], state


@pytest.mark.parametrize("size", ["390,844", "1280,800"])
def test_an_open_cards_song_answered_leaves_its_card_closed_and_the_focus_on_the_next_line(
        serve, cfg, conn, tmp_path, size):  # noqa: F811
    crep, bare = library(conn)
    url = serve(Answers(cfg), "(() => {})();\n", timers=QUICK)
    width, height = (int(n) for n in size.split(","))
    with browser.Browser(tmp_path / "chrome", width=width, height=height, mobile=width < 500) as page:
        page.open(url + "#show=review")
        answer(page, crep, "none")
        page.js(f"window.cardId = document.querySelector('{line(crep)} .line-more').getAttribute('aria-controls')")
        assert page.wait(f"!document.querySelector('{line(crep)}')", timeout=20), page.js(SHOWN)
        page.js("new Promise((d) => setTimeout(d, 300))")
        shown = page.js(SHOWN)
        card = page.js("""(() => { const c = document.getElementById(window.cardId);
          return { there: Boolean(c && c.isConnected && c.checkVisibility()),
                   paneShows: document.getElementById('card-pane') ?
                     document.getElementById('card-pane').querySelectorAll(':scope > article:not([hidden])').length : 0,
                   expanded: document.querySelectorAll('#list .line-more[aria-expanded=true]').length,
                   back: history.state }; })()""")
    assert shown["titles"] == ["Nothing Close"]
    assert shown["focus"] == "line:Nothing Close", shown
    assert card["there"] is False and card["expanded"] == 0, card


def test_a_failed_answer_changes_nothing(serve, cfg, conn, tmp_path):  # noqa: F811
    crep, bare = library(conn)
    url = serve(Answers(cfg, refuse={crep.display}), "(() => {})();\n", timers=QUICK)
    with browser.Browser(tmp_path / "chrome", width=1024, height=900) as page:
        page.open(url + "#show=review")
        answer(page, crep, "pick")
        assert page.wait(f"!!document.querySelector('{line(crep)} .progress[data-tone=review]')", timeout=20), \
            page.js(f"document.querySelector('{line(crep)} .progress')?.outerHTML")
        page.js("new Promise((d) => setTimeout(d, 600))")
        shown, counts = page.js(SHOWN), page.js(COUNTS)
    assert shown["titles"] == ["Crep", "Nothing Close"]
    assert counts["chips"]["review"] == "2" and "2 need review" in counts["foot"], counts


def test_in_a_long_list_the_line_leaves_with_no_gap_no_stale_line_and_no_jump(serve, cfg, conn, tmp_path):  # noqa: F811
    # 300 songs in review: the list is drawn in runs (content-visibility). One far down answered: the lines under
    # it move up into its place, the scroll stays where it was, and every line left is drawn, its own.
    many = []
    for n in range(300):
        s = add_song(conn, f"Artist {n:03d}", f"Song {n:03d}")
        update_song(conn, s.id, match_decision="review", review=True)
        many.append(s)
    before, song, after = many[149], many[150], many[151]
    url = serve(Answers(cfg), "(() => {})();\n", timers=QUICK)
    with browser.Browser(tmp_path / "chrome", width=1024, height=900) as page:
        page.open(url + "#show=review")
        page.js(f"document.querySelector('{line(song)}').scrollIntoView({{ block: 'center' }})")
        page.js("new Promise((d) => setTimeout(d, 300))")
        answer(page, song, "drop")
        # Where its line and the one before it were on the screen at the last frame it was in the page.
        page.js(f"""(() => {{ const n = document.querySelector('{line(song)}');
          const b = document.querySelector('{line(before)}'); window.was = {{}};
          const f = () => {{ if (!n.isConnected) return;
            window.was = {{ top: n.getBoundingClientRect().top, before: b.getBoundingClientRect().top }};
            requestAnimationFrame(f); }};
          f(); }})()""")
        assert page.wait(f"!document.querySelector('{line(song)}')", timeout=20)
        page.js("new Promise((d) => setTimeout(d, 400))")
        now = page.js(f"""(() => {{
          const lines = Array.from(document.querySelectorAll('#list article.line'));
          const next = document.querySelector('{line(after)}');
          return {{ n: lines.length, ids: new Set(lines.map((l) => l.dataset.id)).size,
                    stale: lines.filter((l) => l.classList.contains('gone')).length,
                    nextTop: next.getBoundingClientRect().top, y: scrollY,
                    before: document.querySelector('{line(before)}').getBoundingClientRect().top,
                    beforeEnd: document.querySelector('{line(before)}').getBoundingClientRect().bottom,
                    count: document.querySelector('#count .visually-hidden').textContent }}; }})()""")
        focus, was = page.js(SHOWN)["focus"], page.js("window.was")
    assert now["n"] == 299 and now["ids"] == 299 and now["stale"] == 0, now
    assert now["y"] > 0 and abs(now["before"] - was["before"]) < 2, (now, was)  # nothing above it moved
    assert now["beforeEnd"] - 1 <= now["nextTop"] <= was["top"] + 1, (now, was)  # the next line in its place
    assert now["count"].startswith("299 of "), now
    assert focus == "line:" + after.title
