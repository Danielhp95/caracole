"""What a sheet says of itself in its head's facts (page.py ``facts_html``, ``sheet_facts``), after its Key, Capo and
Tuning and on their row: the tempo its notes state ("Tempo 136 bpm"), for an auto sheet the model that heard its
chords ("Chords from BTC") and the YouTube video its audio came from (``#credit``, test_viewer_credit.py). The
owner's asks of 2026-12-18: these were three lines under the head (a notice's band, the video's credit, "Tempo: 136
bpm" as the sheet's first line), then "1 line, instead of 3", then no line of their own at all: "every pixel above
the song counts".

The tempo's line leaves the notes before the song for it (on the page alone: the ChordPro text, and so the PDF, keep
it), and nothing of the facts is in the sheet, so none of it counts in whether the window shows the song whole
(viewer.js ``layout()``).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from helpers.browser import in_chromium
from helpers.viewer_pages import viewer

from caracole.autochords.sheet import MODEL, MODEL_WORDS, chord_model
from caracole.chordpro import to_chordpro
from caracole.viewer import build_viewer
from caracole.viewer.book import BookSong, build_songbook
from caracole.viewer.sheet import parse_sheet, stated_tempo

FIXTURES = Path(__file__).parent / "fixtures" / "chordpro"
UG_CHO = (FIXTURES / "ug_sheet.cho").read_text(encoding="utf-8")  # a human sheet: no notes, no tempo
VIDEO = {"title": "Contravento", "href": "https://www.youtube.com/watch?v=_CJ0mZMYh_A", "channel": "Lontreira - Topic",
         "mark": {"name": "YouTube", "letters": "YT"}}
# An auto sheet as render.py hands it to its viewer: its head's last line the tempo heard (autochords/sheet.py).
AUTO = to_chordpro("Tempo: 136 bpm\n\n[Intro]\n| [ch]Am[/ch] | [ch]F[/ch] | [ch]G[/ch] | [ch]E[/ch] |\n\n[Verse]\n"
                   "[ch]Am[/ch]            [ch]F[/ch]\nLembrei o falso fulgor\n", title="Contravento",
                   artist="Lontreira", auto=True)
TEMPO = '<div class="fact tempo" data-fact="tempo"><dt>Tempo</dt><dd>136 bpm</dd></div>\n'
MODEL_FACT = '<div class="fact notice" data-fact="model"><dt>Chords from</dt><dd>BTC</dd></div>\n'
CREDIT = '<div class="fact credit" data-fact="video" id="credit" hidden><dt></dt><dd></dd></div>\n'


def facts(html: str) -> list[str]:
    """Each head's facts the page holds, as written."""
    return re.findall(r'<dl class="facts"[^>]*>\n.*?</dl>\n', html, re.S)


def named(html: str) -> list[str]:
    """The names of the first head's facts, in their order."""
    return re.findall(r'data-fact="(\w+)"', facts(html)[0])


def notes(html: str) -> list[str]:
    """The text of each line of the notes before the song, as the page writes them."""
    pre = re.search(r'<(div|details) class="pre">.*?</\1>', html, re.S)
    return re.findall(r'<p class="l[^"]*">(.*?)</p>', pre.group(0)) if pre else []


# --- the model's name -----------------------------------------------------------------------------------------------


def test_the_chord_model_is_named_as_the_sheets_record_names_it():
    # A sheet's raw names its chord model with its file's hash (autochords/run.py ``_maker``), and the model alone
    # in every raw (``raw_of``'s ``model``); the page says the published weights' short name.
    assert chord_model({"model": "btc_large_voca", "models": {"chords": "btc_large_voca@1673d23f8f9a55ae",
                                                              "beats": "beat_this final0@8c328b45f59d8dd3"}}) == "BTC"
    assert chord_model({"model": "btc_large_voca"}) == "BTC"
    assert chord_model({"models": {"chords": "btc@0123456789abcdef"}}) == "BTC"
    # A weights file of another name is said as recorded, less its hash.
    assert chord_model({"model": "btc_large_voca", "models": {"chords": "my_finetune@0123456789abcdef"}}) == "my_finetune"
    assert chord_model({"model": "another_model"}) == "another_model"


@pytest.mark.parametrize("raw", [None, {}, {"model": None}, {"model": 7}, {"model": "  "}, {"models": "btc"},
                                 {"models": {"chords": 3}}, {"models": {"chords": "@1673d23f8f9a55ae"}},
                                 {"models": {"beats": "beat_this final0@8c328b45f59d8dd3"}}, []])
def test_a_record_that_names_no_chord_model_is_said_as_the_builds_own(raw):
    assert chord_model(raw) == MODEL_WORDS[MODEL] == "BTC"


# --- as written -----------------------------------------------------------------------------------------------------


def test_an_auto_sheet_from_youtube_says_its_tempo_its_model_and_its_video_after_how_it_is_played():
    html = build_viewer(AUTO, video=VIDEO)
    assert named(html) == ["key", "capo", "tuning", "tempo", "model", "video"]
    assert facts(html)[0].endswith(f"{TEMPO}{MODEL_FACT}{CREDIT}</dl>\n")
    # Nothing of it between the head and the song: no line of its own, no notice's band.
    assert '</dl>\n</header>\n<aside class="necks"' in html
    assert 'class="about"' not in html and '<p class="notice"' not in html and '<p class="credit"' not in html
    assert "We heard these chords" not in html and "Unchecked" not in html
    assert notes(html) == [] and '<div class="pre">' not in html  # the tempo's line was the notes' only one
    assert "Tempo: 136 bpm" not in html.split('<article class="sheet"', 1)[1].split("</article>", 1)[0]


def test_an_auto_sheet_with_no_video_has_no_place_for_one():
    html = build_viewer(AUTO)
    assert named(html) == ["key", "capo", "tuning", "tempo", "model"] and 'id="credit"' not in html


def test_the_page_says_the_model_it_is_given_escaped():
    html = build_viewer(AUTO, model="my <finetune>")
    assert '<div class="fact notice" data-fact="model"><dt>Chords from</dt><dd>my &lt;finetune&gt;</dd></div>\n' in html


def test_an_auto_sheet_with_no_tempo_says_its_model():
    cho = to_chordpro("[Verse]\n[ch]Am[/ch]\nla la\n", title="T", artist="A", auto=True)
    assert named(build_viewer(cho)) == ["key", "capo", "tuning", "model"]
    assert named(build_viewer(cho, video=VIDEO)) == ["key", "capo", "tuning", "model", "video"]


def test_a_human_sheet_with_none_of_them_has_its_key_capo_and_tuning_alone():
    html = build_viewer(UG_CHO, model="BTC")  # a model handed to a human sheet's page is not said
    assert named(html) == ["key", "capo", "tuning"]
    assert 'data-fact="tempo"' not in html and 'data-fact="model"' not in html and 'id="credit"' not in html


def test_a_human_sheets_tempo_leaves_its_notes_for_the_facts_and_the_other_notes_stay():
    cho = ("{title: T}\n{artist: A}\nTabbed by someone\nTempo: 96 bpm\nPlay it softly\nCapo on 2 if you like\n\n"
           "{comment: Verse}\n[Am]La [F]la\n")
    html = build_viewer(cho)
    assert named(html) == ["key", "capo", "tuning", "tempo"]
    assert '<div class="fact tempo" data-fact="tempo"><dt>Tempo</dt><dd>96 bpm</dd></div>\n</dl>\n' in html
    assert notes(html) == ["Tabbed by someone", "Play it softly", "Capo on 2 if you like"]
    # Folded after two lines, as notes of three are: their peek is their first two now.
    assert '<span class="peek">Tabbed by someone<br>Play it softly</span>' in html


def test_notes_of_two_lines_besides_the_tempo_are_not_folded():
    cho = "{title: T}\n{artist: A}\nTabbed by someone\nTempo: 96 bpm\nPlay it softly\n\n{comment: Verse}\n[Am]La [F]la\n"
    html = build_viewer(cho)
    assert notes(html) == ["Tabbed by someone", "Play it softly"] and '<div class="pre">' in html


def test_the_blank_lines_around_the_tempo_leave_one_gap_and_none_at_the_notes_ends():
    between = "{title: T}\n{artist: A}\nOne\n\nTempo: 96 bpm\n\nTwo\n\n{comment: Verse}\n[Am]La\n"
    html = build_viewer(between)
    pre = re.search(r'<div class="pre">\n(.*?)\n</div>', html, re.S).group(1)
    assert pre == '<p class="l">One</p>\n<div class="gap"></div>\n<p class="l">Two</p>'
    for one_side in ("One\nTempo: 96 bpm\n\nTwo", "One\n\nTempo: 96 bpm\nTwo"):
        html = build_viewer(between.replace("One\n\nTempo: 96 bpm\n\nTwo", one_side))
        assert re.search(r'<div class="pre">\n(.*?)\n</div>', html, re.S).group(1) == pre, one_side
    for at_an_end in ("One\n\nTempo: 96 bpm", "Tempo: 96 bpm\n\nOne"):
        html = build_viewer(between.replace("One\n\nTempo: 96 bpm\n\nTwo", at_an_end))
        assert re.search(r'<div class="pre">\n(.*?)\n</div>', html, re.S).group(1) == '<p class="l">One</p>', at_an_end


def test_only_the_line_that_gave_the_sheet_its_tempo_leaves_the_notes():
    # The sheet's tempo is the first stated within the page's range (sheet.py): a line past it, and a second one,
    # stay notes.
    cho = "{title: T}\n{artist: A}\nTempo: 300\nTempo: 96 bpm\nTempo: 120\n\n{comment: Verse}\n[Am]La\n"
    html = build_viewer(cho)
    assert "<dt>Tempo</dt><dd>96 bpm</dd>" in facts(html)[0]
    assert notes(html) == ["Tempo: 300", "Tempo: 120"]


def test_a_tempo_stated_in_the_song_stays_its_line_and_the_facts_say_none():
    # No notes before the song (one section, or chords played in its first): the line is the song's, where it is.
    for cho in ("{title: T}\n{artist: A}\nTempo: 96 bpm\n[C]Words\n",
                "{title: T}\n{artist: A}\n{comment: Verse}\n[C]Words\nTempo: 96 bpm\n\n{comment: Chorus}\n[G]More\n"):
        html = build_viewer(cho)
        assert parse_sheet(cho).tempo == 96
        assert "tempo" not in named(html) and '<p class="l">Tempo: 96 bpm</p>' in html


def test_a_sheet_with_no_chords_says_the_tempo_its_notes_state_alone():
    # Words alone: no Key, Capo or Tuning to say (no capo named), and the script leaves the facts as written.
    cho = "{title: T}\n{artist: A}\nTempo: 96 bpm\n\n{comment: Verse}\nJust words\nmore words\n"
    assert facts(build_viewer(cho)) == [
        '<dl class="facts" id="facts">\n<div class="fact tempo" data-fact="tempo"><dt>Tempo</dt><dd>96 bpm</dd></div>\n'
        "</dl>\n"]


def test_the_songs_sections_and_its_data_are_as_they_were_without_the_tempos_line():
    # The line's leaving the notes moves no section: the parts, each chord's section and the tempo Play starts at.
    def data(cho):
        html = build_viewer(cho)
        return json.loads(re.search(r'<script type="application/json" id="song">(.*?)</script>', html, re.S).group(1))

    with_notes = "{title: T}\n{artist: A}\nA note\nTempo: 96 bpm\n\n{comment: Verse}\n[Am]La [F]la\n\n{comment: Chorus}\n[C]Oh\n"
    alone = with_notes.replace("A note\n", "")
    for cho in (with_notes, alone):
        seen = data(cho)
        assert seen["parts"] == ["Verse", "Chorus"] and seen["tempoSheet"] == 96, seen["parts"]
    assert data(with_notes)["parts"] == data(alone.replace("Tempo: 96 bpm\n\n", ""))["parts"]


def test_a_line_states_a_tempo_as_the_sheet_reads_one():
    assert stated_tempo("Tempo: 136 bpm") == 136 and stated_tempo("  tempo = 40  ") == 40
    assert stated_tempo("Tempo: 39 bpm") is None and stated_tempo("Tempo: 120 bpm, swung") is None
    assert stated_tempo("") is None


def test_a_songbooks_song_says_its_own_too_with_no_place_for_a_video():
    html = build_songbook("Book", [BookSong("Contravento", "Lontreira", cho=AUTO, id="a"),
                                   BookSong("Placeholder Song", "The Placeholders", cho=UG_CHO, id="b")])
    first, second = facts(html)
    assert first.startswith('<dl class="facts" id="facts-1">\n') and first.endswith(f"{TEMPO}{MODEL_FACT}</dl>\n")
    assert re.findall(r'data-fact="(\w+)"', second) == ["key", "capo", "tuning"] and 'id="credit"' not in html
    assert "Tempo: 136 bpm" not in html


# --- drawn, in Chromium ---------------------------------------------------------------------------------------------

# The facts as drawn: each one shown (its name, its words, its box, its label's width), the rows they are on, the
# video's link and its channel (what of each shows), the mark's place; whether a point just inside the link's top and
# foot is the link's (a thumb's target, over and under the row); where the facts are among the page's parts.
DRAWN = """(() => {
  const facts = document.getElementById("facts"), head = document.querySelector(".head").getBoundingClientRect();
  const shown = [...facts.children].filter((f) => getComputedStyle(f).display !== "none");
  const each = shown.map((f) => { const r = f.getBoundingClientRect(), dt = f.querySelector("dt").getBoundingClientRect();
    const said = f.querySelector("dt").innerText + " " + f.querySelector("dd").innerText;
    return { name: f.dataset.fact, text: said.replace(/\\s+/g, " ").trim(), top: Math.round(r.top),
             left: r.left + parseFloat(getComputedStyle(f).paddingLeft) - head.left, right: r.right - head.right,
             tall: r.height, label: dt.width }; });
  const link = facts.querySelector(".credit a"), by = facts.querySelector(".credit .by");
  const mark = facts.querySelector(".credit .source"), sheet = document.getElementById("sheet");
  const at = (x, y) => document.elementFromPoint(x, y);
  const l = link && link.getBoundingClientRect();
  return {
    each, rows: [...new Set(each.map((f) => f.top))].length,
    hidden: [...facts.children].filter((f) => getComputedStyle(f).display === "none").map((f) => f.dataset.fact),
    link: link && { text: link.textContent, href: link.getAttribute("href"), title: link.title, tall: l.height,
                    cut: link.scrollWidth > link.clientWidth, wide: l.width,
                    colour: getComputedStyle(link).color, text_colour: getComputedStyle(document.body).color,
                    top: at(l.left + 4, l.top + 1) === link, foot: at(l.left + 4, l.bottom - 2) === link,
                    middle: at(l.left + 4, (l.top + l.bottom) / 2) === link },
    by: by && { shown: getComputedStyle(by).display !== "none", text: by.textContent,
                cut: by.scrollWidth > by.clientWidth, wide: by.getBoundingClientRect().width },
    markBeforeTitle: mark && link && mark.getBoundingClientRect().right <= l.left + 1
      && Math.abs((mark.getBoundingClientRect().top + mark.getBoundingClientRect().bottom) / 2 - (l.top + l.bottom) / 2) < 4,
    inSheet: sheet.contains(facts), aboveSheet: facts.getBoundingClientRect().bottom <= sheet.getBoundingClientRect().top,
    between: [...document.querySelectorAll(".head ~ *")].filter((e) => e.compareDocumentPosition(sheet) & 4
      && !e.hidden && !e.matches(".necks, .strip, [data-controls]")).map((e) => e.className),
    sideways: document.documentElement.scrollWidth > innerWidth,
  };
})()"""
WHOLE = "Contravento — Lontreira - Topic"


def page_of(tmp_path: Path, html: str, name: str = "sheet (auto).html") -> str:
    page = tmp_path / "Lontreira" / "Contravento" / name
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(html, encoding="utf-8")
    return page.as_uri()


def texts(seen: dict) -> list[str]:
    return [f["text"] for f in seen["each"]]


@in_chromium
def test_on_a_wide_window_every_fact_is_on_the_one_row(tmp_path):
    with viewer(tmp_path, page_of(tmp_path, build_viewer(AUTO, video=VIDEO)), width=1920, height=1080,
                mobile=False) as b:
        seen = b.js(DRAWN)
        plain = b.js("document.querySelector('#facts [data-fact=key]').getBoundingClientRect().height")
    assert texts(seen) == ["Key Am", "Capo none", "Tuning E A D G B E", "Tempo 136 bpm", "Chords from BTC",
                           "YT Contravento — Lontreira - Topic"], seen
    assert seen["rows"] == 1 and all(abs(f["tall"] - plain) < 0.5 for f in seen["each"]), seen  # no fact taller
    assert not seen["inSheet"] and seen["aboveSheet"] and not seen["sideways"] and seen["between"] == [], seen
    # The title is still a link to the video, in the text's colour, a thumb's target over and under its row, that
    # moves nothing; the whole of it and its channel shown, and said by its title.
    link = seen["link"]
    assert link["text"] == "Contravento" and link["href"] == VIDEO["href"] and link["title"] == WHOLE, seen
    assert link["colour"] == link["text_colour"] and link["tall"] >= 44, seen
    assert link["top"] and link["middle"] and link["foot"] and not link["cut"], seen
    assert seen["by"]["shown"] and not seen["by"]["cut"] and seen["by"]["text"] == " — Lontreira - Topic", seen
    assert seen["markBeforeTitle"], seen


@in_chromium
def test_the_sheets_own_facts_stay_as_the_song_is_played_otherwise(tmp_path):
    # The script draws the Key, Capo and Tuning again at every change (drawFacts): what the sheet says of itself is
    # kept, the same elements after them, the video's link among them.
    with viewer(tmp_path, page_of(tmp_path, build_viewer(AUTO, video=VIDEO)), width=1920, height=1080,
                mobile=False) as b:
        b.js("window.kept = document.querySelector('#credit a')")
        b.js("document.getElementById('t-up').click()")
        seen = b.js(DRAWN)
        same = b.js("window.kept === document.querySelector('#credit a') && window.kept.isConnected")
    assert texts(seen)[1:] == ["Capo none", "Tuning E A D G B E", "Tempo 136 bpm", "Chords from BTC",
                               "YT Contravento — Lontreira - Topic"], seen
    assert texts(seen)[0].startswith("Key A#m") or texts(seen)[0].startswith("Key Bbm"), seen
    assert same and seen["rows"] == 1, seen


@in_chromium
def test_on_a_phone_the_facts_are_two_rows_the_tempo_without_its_label_and_the_video_without_its_channel(tmp_path):
    with viewer(tmp_path, page_of(tmp_path, build_viewer(AUTO, video=VIDEO))) as b:
        seen = b.js(DRAWN)
    assert seen["rows"] == 2 and not seen["sideways"], seen
    first, second = ([f for f in seen["each"] if f["top"] == top] for top in sorted({f["top"] for f in seen["each"]}))
    assert [f["name"] for f in first] == ["key", "capo", "tuning"], seen
    assert [f["name"] for f in second] == ["tempo", "model", "video"], seen
    assert abs(first[0]["left"]) < 1 and abs(second[0]["left"]) < 1, seen  # each row's words at the head's edge
    # "136 bpm" reads alone; its label takes no room, and stays for a screen reader.
    tempo = second[0]
    assert tempo["text"] == "Tempo 136 bpm" and tempo["label"] <= 1, seen
    assert not seen["by"]["shown"] and seen["link"]["text"] == "Contravento" and seen["link"]["title"] == WHOLE, seen
    assert seen["link"]["tall"] >= 44 and seen["link"]["top"] and seen["link"]["foot"], seen
    assert seen["markBeforeTitle"] and second[-1]["right"] <= 0.5, seen


@in_chromium
def test_a_long_title_is_cut_short_on_its_row_never_a_row_more(tmp_path):
    long = {**VIDEO, "title": "Somos vikingos veganos - Hyperfanes (Official Video) [Remastered in 4K] and then some",
            "channel": "kintanedu"}
    with viewer(tmp_path, page_of(tmp_path, build_viewer(AUTO, video=long))) as b:
        phone = b.js(DRAWN)
    assert phone["rows"] == 2 and not phone["sideways"], phone
    assert phone["link"]["cut"] and phone["link"]["wide"] >= 60, phone  # an ellipsis, and still a title to read
    assert phone["link"]["title"] == long["title"] + " — kintanedu" and phone["markBeforeTitle"], phone
    # A narrow desktop window: the channel is cut before the title is.
    with viewer(tmp_path, page_of(tmp_path, build_viewer(AUTO, video=long)), width=1280, height=800,
                mobile=False) as b:
        desk = b.js(DRAWN)
    assert desk["rows"] == 1 and not desk["sideways"], desk
    assert not desk["link"]["cut"] or desk["by"]["wide"] < 2, desk


@in_chromium
def test_a_video_that_is_no_youtube_address_takes_no_room(tmp_path):
    # The video's place stays hidden (an address that is no YouTube video's): no fact, no dot of its own.
    bad = {**VIDEO, "href": "https://example.com/watch?v=_CJ0mZMYh_A"}
    with viewer(tmp_path, page_of(tmp_path, build_viewer(AUTO, video=bad)), width=1920, height=1080,
                mobile=False) as b:
        seen = b.js(DRAWN)
    assert texts(seen)[-2:] == ["Tempo 136 bpm", "Chords from BTC"] and seen["hidden"] == ["video"], seen
    assert seen["rows"] == 1 and seen["link"] is None, seen


@in_chromium
def test_a_human_sheets_tempo_follows_its_tuning(tmp_path):
    cho = "{title: T}\n{artist: A}\nTempo: 96 bpm\n\n{comment: Verse}\n[Am]La [F]la\n"
    with viewer(tmp_path, page_of(tmp_path, build_viewer(cho), "sheet.html"), width=1280, height=800,
                mobile=False) as b:
        seen = b.js(DRAWN)
    assert texts(seen) == ["Key Am", "Capo none", "Tuning E A D G B E", "Tempo 96 bpm"] and seen["rows"] == 1, seen


# --- the facts take none of the song's room -------------------------------------------------------------------------

BARS = (FIXTURES / "bars_song.cho").read_text(encoding="utf-8")  # an auto sheet, its notes the tempo's line alone
# The same song with nothing of its own to say: no model to name, no video, no tempo stated.
BARE = BARS.replace("{comment: auto-generated, unverified}\nTempo: 136 bpm\n\n", "")
# How the song is laid out: its columns, the sheet's height and the window's room for it (viewer.js songRoom()).
FIT = """(() => { const root = document.documentElement, sheet = document.getElementById("sheet");
  const page = document.querySelector(".page");
  return { columns: root.dataset.columns, height: sheet.getBoundingClientRect().height,
    room: innerHeight - parseFloat(getComputedStyle(page).paddingBottom)
      - (parseFloat(getComputedStyle(root).getPropertyValue("--toolbar")) || 0),
    said: [...document.querySelectorAll("#facts .fact")].map((f) => f.dataset.fact),
    notes: !!document.querySelector("#sheet .pre") }; })()"""


@in_chromium
def test_a_song_that_just_fits_in_three_columns_keeps_them_with_its_own_facts_said(tmp_path):
    assert BARE != BARS and "Tempo" not in BARE
    pages = {"bare": page_of(tmp_path, build_viewer(BARE), "bare.html"),
             "said": page_of(tmp_path, build_viewer(BARS, video=VIDEO), "said.html")}
    fragment = "#necks=0&fs=20"
    with viewer(tmp_path, pages["bare"] + fragment, width=1920, height=1080, mobile=False) as b:
        roomy = b.js(FIT)
    assert roomy["columns"] == "3" and roomy["said"] == ["key", "capo", "tuning"], roomy
    # A window just tall enough for the song in three columns: 2 px to spare, far less than a line of notes.
    height = 1080 - int(roomy["room"]) + int(roomy["height"]) + 2
    seen = {}
    for name, url in pages.items():
        with viewer(tmp_path, url + fragment, width=1920, height=height, mobile=False) as b:
            seen[name] = b.js(FIT)
    assert seen["bare"]["columns"] == "3" and seen["bare"]["room"] - seen["bare"]["height"] < 4, seen
    assert seen["said"]["said"] == ["key", "capo", "tuning", "tempo", "model", "video"], seen
    assert seen["said"]["columns"] == "3" and not seen["said"]["notes"], seen
    assert seen["said"]["height"] == seen["bare"]["height"], seen  # the sheet measured is the song's alone


# --- from 1200 px, on the toolbar's row -----------------------------------------------------------------------------

# Where the facts are: in the toolbar's row or at the end of their head, the toolbar's height and its row's width,
# the facts' box against the tools' (More's), and where the sheet starts.
PLACED = """(() => {
  const facts = document.getElementById("facts"), bar = document.getElementById("bar");
  const row = bar.querySelector(".bar-in"), more = document.getElementById("more").getBoundingClientRect();
  const f = facts.getBoundingClientRect(), head = document.querySelector("header.head");
  const tops = [...new Set([...facts.children].filter((c) => getComputedStyle(c).display !== "none")
    .map((c) => Math.round(c.getBoundingClientRect().top)))];
  return { inRow: facts.parentElement === row && row.lastElementChild === facts,
           inHead: facts.parentElement === head && head.lastElementChild === facts,
           bar: bar.getBoundingClientRect().height, row: row.clientWidth, rows: tops.length,
           rightOfMore: f.left >= more.right - 20, centred: Math.abs((f.top + f.bottom) / 2 - (more.top + more.bottom) / 2),
           within: f.top >= more.top - 0.5 && f.bottom <= more.bottom + 0.5,
           shown: getComputedStyle(facts).display !== "none" && f.height > 0,
           rule: getComputedStyle(facts).borderTopWidth,
           sheet: document.getElementById("sheet").getBoundingClientRect().top,
           room: caracoleLayers.FACTS_ROOM, sideways: document.documentElement.scrollWidth > innerWidth };
})()"""


@in_chromium
def test_from_1200_px_the_facts_are_on_the_toolbars_row_right_of_the_tools(tmp_path):
    page = page_of(tmp_path, build_viewer(AUTO, video=VIDEO))
    with viewer(tmp_path, page, width=1920, height=1080, mobile=False) as b:
        seen, drawn = b.js(PLACED), b.js(DRAWN)
        b.js("document.getElementById('t-up').click()")  # drawn again as the song is played otherwise: still there
        moved = b.js(PLACED)
    for at in (seen, moved):
        assert at["inRow"] and not at["inHead"] and at["shown"] and at["row"] >= at["room"] == 1000, at
        assert at["bar"] == 56 and at["rows"] == 1 and at["rightOfMore"] and at["centred"] < 1.5 and at["within"], at
        assert at["rule"] == "0px" and not at["sideways"], at
    assert texts(drawn)[-3:] == ["Tempo 136 bpm", "Chords from BTC", "YT Contravento — Lontreira - Topic"], drawn
    assert drawn["link"]["tall"] >= 44 and drawn["link"]["top"] and drawn["link"]["foot"], drawn
    # The head is a row shorter: the sheet starts higher than with the facts under the title.
    with viewer(tmp_path, page + "#necks=0", width=1920, height=1080, mobile=False) as b:
        high = b.js(PLACED)["sheet"]
    with viewer(tmp_path, page, width=1199, height=1080, mobile=False) as b:
        under = b.js(PLACED)
    assert under["inHead"] and not under["inRow"], under
    assert high < 175, (high, under)


@in_chromium
def test_a_toolbar_row_too_narrow_for_them_leaves_the_facts_under_the_title(tmp_path):
    # 1280 px with the rail of necks open beside the song: the row is under FACTS_ROOM, the facts stay in the head,
    # whole; with the rail closed the row has the room and takes them.
    page = page_of(tmp_path, build_viewer(AUTO, video=VIDEO))
    with viewer(tmp_path, page, width=1280, height=800, mobile=False) as b:
        narrow = b.js(PLACED)
    assert narrow["row"] < narrow["room"] and narrow["inHead"] and not narrow["inRow"] and narrow["bar"] == 56, narrow
    assert narrow["rows"] == 1 and not narrow["sideways"], narrow
    with viewer(tmp_path, page + "#necks=0", width=1280, height=800, mobile=False) as b:
        roomy = b.js(PLACED)
    assert roomy["row"] >= roomy["room"] and roomy["inRow"] and roomy["bar"] == 56 and roomy["within"], roomy
    assert roomy["rows"] <= 2 and not roomy["sideways"], roomy


@in_chromium
def test_on_a_phone_and_on_paper_the_facts_are_under_the_title(tmp_path):
    page = page_of(tmp_path, build_viewer(AUTO, video=VIDEO))
    with viewer(tmp_path, page) as b:
        phone = b.js(PLACED)
    assert phone["inHead"] and not phone["inRow"] and phone["shown"], phone
    # Print hides the bar: the facts go back to the head for it, and are printed.
    with viewer(tmp_path, page, width=1920, height=1080, mobile=False) as b:
        assert b.js(PLACED)["inRow"]
        b.send("Emulation.setEmulatedMedia", media="print")
        assert b.wait("document.getElementById('facts').parentElement.matches('header.head')")
        printed = b.js(PLACED)
        b.send("Emulation.setEmulatedMedia", media="screen")
        assert b.wait("document.getElementById('facts').parentElement.matches('.bar-in')")
    assert printed["inHead"] and printed["shown"], printed
