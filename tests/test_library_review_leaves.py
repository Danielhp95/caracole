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
