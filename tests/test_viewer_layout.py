"""The sheet viewer on a wide screen: one column, centred, unless the whole song fits the window in columns.

A song in columns runs down the first and back up the next; only a song the window shows whole can do that
without breaking the reading order and the autoscroll. It takes the fewest columns that show it whole, from two
up to as many as fit side by side (five at most: the owner's ask of 2026-11-18, "so much empty space between the
two columns"), each at least as wide as the song's widest line, kept between 16 em (no slivers) and 18 em of the
reader's own text (24 em until 2026-12-18): a song of long lines takes two columns of 18 em (the owner's narrower columns, D8).
The window's room for them is less the page's at its foot (from 1200 px the toolbar is an overlay that keeps none:
test_viewer_toolbar.py).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from caracole.viewer import build_viewer
from caracole.viewer.book import BookSong, build_songbook
from caracole.viewer.harptab_page import build_harmonica_viewer

from helpers.browser import CHROMIUM_MARKS, Browser
from helpers.chromium import Chromium

FIXTURES = Path(__file__).parent / "fixtures" / "chordpro"
SHORT = (FIXTURES / "ug_sheet.cho").read_text(encoding="utf-8")  # five short sections: a window holds them
LONG = "{title: Long Song}\n{artist: The Placeholders}\n" + "".join(
    f"{{comment: Verse {n}}}\n[G]Made up words [D]for verse {n},\n[Em]a line that [C]goes on\n"
    f"[G]and another [D]one after it,\n[Em]until the [C]verse ends\n\n"
    for n in range(1, 21)
)
TINY = "{title: Tiny Song}\n{artist: The Placeholders}\n{comment: Verse}\n[G]Tiny [D]words\n\n{comment: Chorus}\n[C]Sing it [G]out\n"
# A short song of long lines, each past 24 em: two columns of it are each 24 em at least, as before the owner's ask
# of 2026-11-18 (a song of short lines takes narrower columns, 16 em at least).
BROAD = "{title: Broad Song}\n{artist: The Placeholders}\n" + "".join(
    f"{{comment: {name}}}\n[G]Made up words that run along the line for [D]a while, and then [Em]some more of them "
    f"[C]to end it\n[C]Sing it out and sing it [G]long, a line that goes on [Am]past the room of a [F]narrow one\n\n"
    for name in ("Verse", "Chorus", "Bridge", "Outro")
)
# A wide laptop's: beside the rail of necks (345 px, from 1200 px wide), as much room as 1280 px without it.
DESKTOP = "1600,800"

pytestmark = CHROMIUM_MARKS  # every test here opens the page in Chromium

# What the page shows: how many of the sheet's lines sit in its right half (a second column), and so on; its
# margins are those of the room beside the rail of necks, when there is one.
LAYOUT = """(() => {
  const sheet = document.getElementById("sheet");
  const box = sheet.getBoundingClientRect();
  const middle = box.left + box.width / 2;
  const page = document.querySelector(".page").getBoundingClientRect();
  const rail = document.getElementById("necks");
  const from = rail && !rail.hidden ? rail.getBoundingClientRect().right : 0;
  return {
    right: [...sheet.querySelectorAll(".l, .tab")].filter((l) => l.getBoundingClientRect().left > middle).length,
    height: box.height, window: innerHeight,
    font: parseFloat(getComputedStyle(sheet).fontSize),
    margins: [Math.round(page.left - from), Math.round(document.documentElement.clientWidth - page.right)],
    rail: Math.round(from),
    width: page.width, sideways: document.documentElement.scrollWidth > document.documentElement.clientWidth,
  };
})()"""


def opened(browser: Chromium, html: str, tmp_path: Path, name: str = "sheet.html", fragment: str = ""):
    page = tmp_path / "Library" / "Artist" / "Title" / name
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(html, encoding="utf-8")
    tab = browser.open(page.as_uri() + fragment)
    tab.wait_for("document.documentElement.dataset.ready === '1'")
    return tab


def resize(browser: Chromium, width: int, height: int) -> None:
    """Make the browser's one window ``width`` by ``height``, as a person dragging its corner would."""
    page = next(t for t in browser.send("Target.getTargets")["targetInfos"]
                if t["type"] == "page" and t["url"].startswith("file:"))
    window = browser.send("Browser.getWindowForTarget", targetId=page["targetId"])["windowId"]
    browser.send("Browser.setWindowBounds", windowId=window, bounds={"width": width, "height": height})


def test_a_song_that_fits_the_window_reads_in_two_columns_side_by_side(tmp_path):
    with Chromium(tmp_path / "profile", size=DESKTOP) as browser:
        seen = opened(browser, build_viewer(SHORT), tmp_path).eval(LAYOUT)
    assert seen["right"] > 0, seen  # a second column
    assert seen["height"] <= seen["window"], seen  # and the whole song in sight
    assert seen["width"] > 1000 and not seen["sideways"], seen


def test_a_longer_song_reads_down_one_column_centred_in_larger_text(tmp_path):
    with Chromium(tmp_path / "profile", size=DESKTOP) as browser:
        seen = opened(browser, build_viewer(LONG), tmp_path).eval(LAYOUT)
    assert seen["right"] == 0, seen  # one column, top to bottom
    assert seen["height"] > seen["window"], seen
    assert abs(seen["margins"][0] - seen["margins"][1]) <= 1 and seen["width"] < 900, seen  # centred
    assert seen["font"] > 18, seen  # larger than a phone's 18 px
    assert not seen["sideways"], seen


def test_the_columns_follow_the_window(tmp_path):
    with Chromium(tmp_path / "profile", size=DESKTOP) as browser:
        tab = opened(browser, build_viewer(BROAD), tmp_path)
        columns = lambda: tab.eval(LAYOUT)["right"] > 0  # noqa: E731
        seen = [columns()]
        resize(browser, 1600, 260)  # too low for the song in any count
        tab.wait_for(f"({LAYOUT}).right === 0")
        resize(browser, 1600, 800)
        tab.wait_for(f"({LAYOUT}).right > 0")
        seen.append(columns())
    assert seen == [True, True]


# Each column of a song of long lines is at least this many em of the sheet's text (the owner's D8), and each of a
# song of short lines this many (viewer.js layout()).
COLUMN_EM = 18
SHORT_COLUMN_EM = 16
# The room two columns of the sheet have at its text size, and their gap, as layout() measures them: in the
# two-column layout, whatever the page shows now.
TWO = """(() => {
  const root = document.documentElement;
  const sheet = document.getElementById("sheet");
  const shown = root.dataset.columns;
  root.dataset.columns = "2";
  const style = getComputedStyle(sheet);
  const seen = { width: sheet.getBoundingClientRect().width, gap: parseFloat(style.columnGap),
                 em: parseFloat(style.fontSize) };
  root.dataset.columns = shown;
  return seen;
})()"""


def fit_side_by_side(room: dict, em: float = COLUMN_EM) -> bool:
    """Whether two columns of ``em`` em of the room's text, and their gap, fit its width."""
    return 2 * em * room["em"] + room["gap"] <= room["width"]


@pytest.mark.parametrize("size, fragment", [("1199,800", ""), ("1280,800", "#necks=0&"), (DESKTOP, "")],
                         ids=["1199-no-rail", "1280-rail-hidden", "1600-beside-the-rail"])
def test_two_columns_hold_at_larger_text_sizes(tmp_path, size, fragment):
    # A song of long lines the window shows whole reads in two columns at every text size two columns of 18 em and
    # their gap fit the room at, in the reader's own size; at the next size, in one, 3 px larger.
    seen = {}
    with Chromium(tmp_path / "profile", size=size) as browser:
        for fs in range(18, 27):
            tab = opened(browser, build_viewer(BROAD), tmp_path / str(fs), fragment=f"{fragment or '#'}fs={fs}")
            seen[fs] = tab.eval(LAYOUT) | {"room": tab.eval(TWO)}
    for fs, at in seen.items():
        assert at["room"]["em"] == fs, at
        if fit_side_by_side(at["room"]):  # two where they show it whole (its lines wrap more in narrower ones)
            assert at["right"] == 0 or (at["font"] == fs and at["height"] <= at["window"]), (fs, at)
        else:
            assert at["right"] == 0 and at["font"] == fs + 3, (fs, at)
    assert seen[18]["right"] > 0, seen


def test_at_the_default_size_nothing_changes(tmp_path):
    with Chromium(tmp_path / "profile", size=DESKTOP) as browser:
        long = opened(browser, build_viewer(LONG), tmp_path / "long").eval(LAYOUT)
        short = opened(browser, build_viewer(SHORT), tmp_path / "short").eval(LAYOUT)
    assert long["right"] == 0 and long["font"] == 21, long  # too tall to show whole: one column, larger
    assert short["right"] > 0 and short["font"] == 18, short


def test_measuring_the_columns_never_moves_the_page(tmp_path):
    # Each change measures the song in two columns, shorter than one: the place you were reading stays put.
    with Chromium(tmp_path / "profile", size=DESKTOP) as browser:
        tab = opened(browser, build_viewer(LONG), tmp_path)
        before, after = tab.eval("""(() => {
          window.scrollTo(0, document.documentElement.scrollHeight);
          const before = window.scrollY;
          document.getElementById("t-up").click();  // a semitone up: every chord renamed, and measured again
          return [before, window.scrollY];
        })()""")
        seen = tab.eval(LAYOUT)
    assert before > 1000 and after == before
    assert seen["right"] == 0, seen


def test_a_songbooks_song_takes_two_columns_only_when_it_fits(tmp_path):
    book = build_songbook("Campfire", [BookSong("Synthetic Test Song", "The Placeholders", cho=SHORT, id="aaaa"),
                                       BookSong("Long Song", "The Placeholders", cho=LONG, id="bbbb")])
    with Chromium(tmp_path / "profile", size=DESKTOP) as browser:
        short = opened(browser, book, tmp_path, "songbook.html", "#song-1").eval(LAYOUT)
        long = opened(browser, book, tmp_path, "songbook.html", "#song-2").eval(LAYOUT)
    assert short["right"] > 0 and short["height"] <= short["window"], short
    assert long["right"] == 0 and long["font"] > 18, long


def test_the_settings_rail_beside_the_song_measures_its_columns_again(tmp_path):
    # From 900 px wide the settings are a rail the song moves over for: two columns of its long lines no longer
    # fit beside it, so the song reads in one, in the larger text, and in two again once the rail closes.
    with Chromium(tmp_path / "profile", size=DESKTOP) as browser:
        tab = opened(browser, build_viewer(BROAD), tmp_path, fragment="#fs=24")
        seen = [tab.eval(LAYOUT)]
        tab.eval("document.getElementById('more').click()")
        seen.append(tab.eval(LAYOUT) | {"columns": tab.eval("document.documentElement.dataset.columns")})
        tab.eval("document.getElementById('more').click()")
        seen.append(tab.eval(LAYOUT))
    assert seen[0]["right"] > 0, seen
    assert seen[1]["right"] == 0 and seen[1]["columns"] == "1" and seen[1]["font"] > 24, seen[1]
    assert not seen[1]["sideways"], seen[1]
    assert seen[2]["right"] > 0 and seen[2]["font"] == seen[0]["font"], seen


def test_the_rail_of_necks_takes_its_width_off_the_room_for_two_columns(tmp_path):
    # From 1200 px wide the rail is on the left, and the song moves over for it: at 1280 px two columns of
    # this short song's long lines, at 24 px, no longer fit beside it, at 1600 px they do; the song is measured beside
    # the rail.
    seen = {}
    for width in (1199, 1280, 1600):
        with Chromium(tmp_path / f"profile-{width}", size=f"{width},800") as browser:
            seen[width] = opened(browser, build_viewer(BROAD), tmp_path, fragment="#fs=24").eval(LAYOUT)
    assert seen[1199]["rail"] == 0 and seen[1199]["right"] > 0, seen[1199]  # no rail: two columns
    assert seen[1280]["rail"] == 345 and seen[1280]["right"] == 0 and seen[1280]["font"] > 24, seen[1280]
    assert abs(seen[1280]["margins"][0] - seen[1280]["margins"][1]) <= 1, seen[1280]  # centred beside it
    assert seen[1600]["rail"] == 345 and seen[1600]["right"] > 0, seen[1600]


# Where the sheet sits in the room beside the rail of necks (the rail is open from 1200 px wide).
SPAN = """(() => {
  const sheet = document.getElementById("sheet");
  const box = sheet.getBoundingClientRect();
  const w = document.documentElement.clientWidth;
  const rail = document.getElementById("necks");
  const from = rail && !rail.hidden ? rail.getBoundingClientRect().right : 0;
  return { columns: document.documentElement.dataset.columns, left: box.left, right: box.right, w, from,
           height: box.height, window: innerHeight };
})()"""


def margins_ok(seen: dict) -> None:
    # Across the room beside the rail, never under it, as far from either side.
    assert seen["left"] >= seen["from"], seen  # never under the rail
    assert abs((seen["left"] - seen["from"]) - (seen["w"] - seen["right"])) <= 2, seen


def test_two_columns_span_the_window_less_two_percent_each_side(tmp_path):
    for width, height in ((1920, 1080), (2560, 1440)):
        with Chromium(tmp_path / f"profile{width}", size=f"{width},{height}") as browser:
            seen = opened(browser, build_viewer(SHORT), tmp_path / str(width)).eval(SPAN)
        assert seen["columns"] == "2", seen
        margins_ok(seen)


# Twenty more verses: a song no count shows whole on a big window.
LONG_MORE = "".join(f"{{comment: Verse {n}}}\n[G]Made up words [D]for verse {n},\n[Em]a line that [C]goes on\n\n"
                    for n in range(21, 41))


def test_a_song_too_tall_to_show_whole_stays_in_one_centred_column_on_a_big_window(tmp_path):
    with Chromium(tmp_path / "profile", size="1920,1080") as browser:
        seen = opened(browser, build_viewer(LONG + LONG_MORE), tmp_path).eval(LAYOUT)
    assert seen["right"] == 0 and seen["width"] <= 860 and seen["font"] > 18, seen
    assert abs(seen["margins"][0] - seen["margins"][1]) <= 1, seen


def test_below_1100px_the_song_is_one_column(tmp_path):
    with Chromium(tmp_path / "profile", size="1000,800") as browser:
        seen = opened(browser, build_viewer(SHORT), tmp_path).eval(SPAN)
    assert seen["columns"] == "1", seen


def test_beside_the_rail_of_necks_the_columns_keep_two_percent_of_the_room_left(tmp_path):
    with Chromium(tmp_path / "profile", size="1600,900") as browser:
        seen = opened(browser, build_viewer(SHORT), tmp_path).eval(SPAN)
    assert seen["from"] > 300 and seen["columns"] == "2", seen
    margins_ok(seen)


# --- As many columns as the song's lines leave room for (the owner's ask of 2026-11-18) -----------------------------

# A song of short lines (none past 16 em), too tall to show whole in two columns at 1920 × 1080 and short enough for
# three: nine verses of four lines.
SHORT_LINES = "{title: Short Lines}\n{artist: The Placeholders}\n" + "".join(
    f"{{comment: Verse {n}}}\n[G]Made up words [D]for verse {n},\n[Em]a line that [C]goes on\n"
    f"[G]and another [D]one after it,\n[Em]until the [C]verse ends\n\n"
    for n in range(1, 10)
)
# Made-up lines in Chinese, sung in the owner's kind of song: a dozen characters or so, in two or three words.
ZH_LINES = ("河边的小路 通向远方的家", "我在窗前 数着天上的星星", "秋天的风 吹过山岗和田野", "旧信封里 有一个夏天的歌",
            "火车开往 没有名字的城", "灯光照亮 回家的那座桥", "黄昏的站台 空无一人啊", "她把吉他 放在窗边的椅子上",
            "风里还有 昨天的歌声", "我们在沙漠里 等一场雨", "谁也没有 说一声再见", "月亮照着 安静的小镇",
            "你说过的话 我还都记得", "遥远的地方 有一盏灯", "我们一起唱歌 直到天亮", "山的那一边 是蓝色的大海")
ZH_RIFF = "[Cadd9] [D6add9] [Bm7] [Em] [Cmaj7] [D6add9] [Em]\n"


def zh_song() -> str:
    """A made-up song in Chinese like the owner's screenshot (宋冬野's 斑马斑马 on UG, at 2000 × 1050 with pinyin): an
    intro, two verses and a bridge of sung lines, each with four chords, two choruses, a line of chords between them
    and one at the end; with the readings over the characters, two columns run past the bar."""
    sung = iter(ZH_LINES * 2)

    def lines(count: int) -> str:
        out = ""
        for _ in range(count):
            first, second = next(sung).split(" ")
            out += f"[Cmaj7]{first[:2]}[D]{first[2:]} [Bm]{second[:3]}[Em]{second[3:]}\n"
        return out

    return ("{title: 河边的小路}\n{artist: 虚构乐队}\n{key: G}\n"
            f"{{comment: Intro}}\n{ZH_RIFF}\n{{comment: Verse 1}}\n{lines(4)}\n"
            f"{{start_of_chorus: Chorus}}\n{lines(4)}{{end_of_chorus}}\n\n{{comment: Instrumental}}\n{ZH_RIFF}\n"
            f"{{comment: Verse 2}}\n{lines(4)}\n{{comment: Bridge}}\n{lines(8)}\n"
            f"{{start_of_chorus: Chorus}}\n{lines(4)}{{end_of_chorus}}\n\n{{comment: Outro}}\n{ZH_RIFF}")


# How the page lays the song out in columns: their count (data-columns) and the distinct lefts of the song's rows;
# the gap and each column's width; the sheet's height against the room above the bar; whether its end is in the
# last column; the sung lines that wrap (their columns' bottoms apart); the widest row as it would run unwrapped
# (each as wide as its content, a chord past its text counted), in px and in em of the sheet's text; sideways scroll.
COLUMNS = """(() => {
  const root = document.documentElement;
  const sheet = document.getElementById("sheet");
  const box = sheet.getBoundingClientRect();
  const style = getComputedStyle(sheet);
  const n = Number(root.dataset.columns);
  const gap = parseFloat(style.columnGap) || 0;
  const rows = [...sheet.querySelectorAll(".sec > .l, .sec > .tab")];
  const lefts = new Set(rows.map((r) => Math.round(r.getBoundingClientRect().left)));
  const end = rows[rows.length - 1].getBoundingClientRect();
  const wrapped = rows.filter((r) => r.querySelector(".s")).filter((r) => {
    const bottoms = [...r.querySelectorAll(".s, .w")].map((c) => c.getBoundingClientRect().bottom);
    return Math.max(...bottoms) - Math.min(...bottoms) > 2;
  }).length;
  for (const r of rows) r.style.width = "max-content";
  const widest = Math.max(...rows.map((r) => {
    const own = r.getBoundingClientRect();
    let right = own.right;
    for (const c of r.querySelectorAll(".s > .c")) right = Math.max(right, c.getBoundingClientRect().right);
    return right - own.left;
  }));
  for (const r of rows) r.style.width = "";
  const page = document.querySelector(".page");
  const em = parseFloat(style.fontSize);
  return {
    columns: root.dataset.columns, lefts: lefts.size, gap, em, column: (box.width - (n - 1) * gap) / n,
    // the window less the page's room at its foot (viewer.js layout(); from 1200 px the toolbar is an overlay)
    height: box.height, room: innerHeight - parseFloat(getComputedStyle(page).paddingBottom),
    last: end.left >= box.left + (n - 1) * (box.width + gap) / n - 1, wrapped, widest, widestEm: widest / em,
    sideways: root.scrollWidth > root.clientWidth,
  };
})()"""


def in_columns(count: int) -> str:
    """The sheet's height and its gap laid out in ``count`` columns, whatever the page shows now (given back after)."""
    return f"""(() => {{
      const root = document.documentElement;
      const sheet = document.getElementById("sheet");
      const shown = root.dataset.columns;
      root.dataset.columns = "{count}";
      const seen = {{ height: sheet.getBoundingClientRect().height, gap: parseFloat(getComputedStyle(sheet).columnGap) }};
      root.dataset.columns = shown;
      return seen;
    }})()"""


def shows_whole(seen: dict) -> None:
    assert seen["lefts"] == int(seen["columns"]), seen  # every column holds some of the song
    assert seen["height"] <= seen["room"] and seen["last"], seen  # the whole song in the room, its end in the last
    assert not seen["sideways"], seen


def test_from_1200_px_the_toolbar_is_an_overlay_that_keeps_the_columns_no_room(tmp_path):
    # From 1200 px the toolbar over the song rests out of sight as it is read (test_viewer_toolbar.py): the room for
    # columns is the window less the page's room at its foot alone. A window that holds the song in two columns with
    # room for no toolbar takes two.
    MIDDLING = "{title: Middling Song}\n{artist: The Placeholders}\n" + "".join(
        f"{{comment: Verse {n}}}\n[G]Tiny [D]words\n[C]Sing it [G]out\n\n" for n in range(1, 8))
    with Chromium(tmp_path / "profile", size=DESKTOP) as browser:
        tab = opened(browser, build_viewer(MIDDLING), tmp_path)
        first = tab.eval(COLUMNS)
        two = tab.eval(in_columns(2))["height"]
        foot = tab.eval("parseFloat(getComputedStyle(document.querySelector('.page')).paddingBottom)")
        chrome = tab.eval("outerHeight - innerHeight")
        resize(browser, 1600, round(two + foot + 8 + chrome))  # room for two columns, none for a toolbar's 56 px
        tab.wait_for(f"innerHeight === {round(two + foot + 8)} && document.documentElement.dataset.columns === '2'")
        tight = tab.eval(COLUMNS)
    assert first["columns"] == "2", first
    shows_whole(first)
    shows_whole(tight)


def test_from_1200_px_the_pill_keeps_no_room_at_the_foot_so_the_columns_stay_while_it_shows(tmp_path):
    # From 1200 px the autoscroll pill sits under the toolbar at the top (its room the toolbar's, layers.js room()),
    # never over the song's end: the page keeps no room for it at its foot, so a song laid out again while it shows (a
    # text size changed while paused) keeps the columns it had, with less slack than the pill's 64 px.
    MIDDLING = "{title: Middling Song}\n{artist: The Placeholders}\n" + "".join(
        f"{{comment: Verse {n}}}\n[G]Tiny [D]words\n[C]Sing it [G]out\n\n" for n in range(1, 8))
    foot = "parseFloat(getComputedStyle(document.querySelector('.page')).paddingBottom)"
    with Chromium(tmp_path / "profile", size=DESKTOP) as browser:
        tab = opened(browser, build_viewer(MIDDLING), tmp_path)
        two = tab.eval(in_columns(2))["height"]
        bare = tab.eval(foot)
        chrome = tab.eval("outerHeight - innerHeight")
        resize(browser, 1600, round(two + bare + 56 + 30 + chrome))  # 30 px to spare under the toolbar
        tab.wait_for(f"innerHeight === {round(two + bare + 56 + 30)} && document.documentElement.dataset.columns === '2'")
        for button in ("scroll", "go", "go"):  # counting, running, paused: the pill shows, under the toolbar
            tab.eval(f"document.getElementById('{button}').click()")
        paused = tab.eval("[document.getElementById('pill').dataset.state, document.documentElement.dataset.pill]")
        for button in ("bigger", "smaller"):  # laid out again at 19 px, then at 18 px again
            tab.eval(f"document.getElementById('{button}').click()")
        tab.wait_for("document.getElementById('fs-now').textContent === '18 px'")
        seen = tab.eval(COLUMNS)
        with_pill = tab.eval(foot)
    assert paused == ["paused", "paused"]
    assert seen["columns"] == "2", seen
    shows_whole(seen)
    assert with_pill == bare, (bare, with_pill)


def test_a_song_of_short_lines_too_tall_for_two_columns_reads_in_three_and_shows_whole(tmp_path):
    with Chromium(tmp_path / "profile", size="1920,1080") as browser:
        tab = opened(browser, build_viewer(SHORT_LINES), tmp_path)
        seen, two, span = tab.eval(COLUMNS), tab.eval(in_columns(2)), tab.eval(SPAN)
    assert two["height"] > seen["room"], two  # two columns don't show it whole
    assert seen["columns"] == "3", seen
    shows_whole(seen)
    assert seen["widestEm"] < SHORT_COLUMN_EM and seen["column"] >= SHORT_COLUMN_EM * seen["em"], seen
    assert not seen["wrapped"], seen
    # The columns spread across the page as two do; the room over widens them, and three stand closer together than
    # two.
    margins_ok(span)
    assert seen["gap"] < two["gap"], (seen, two)


def test_the_count_follows_the_window_fewest_first(tmp_path):
    # A taller window shows the song whole in two; a lower one in three, then in none: one column.
    with Chromium(tmp_path / "profile", size="1920,1080") as browser:
        tab = opened(browser, build_viewer(SHORT_LINES), tmp_path)
        seen = [tab.eval("document.documentElement.dataset.columns")]
        for width, height, columns in ((1920, 1440, "2"), (1920, 1080, "3"), (1920, 360, "1"), (1920, 1080, "3")):
            resize(browser, width, height)
            tab.wait_for(f"document.documentElement.dataset.columns === '{columns}'")
            seen.append(tab.eval(COLUMNS))
    assert seen[0] == "3"
    for at in (seen[1], seen[2], seen[4]):
        shows_whole(at)
    assert seen[3]["lefts"] == 1 and seen[3]["em"] > 18, seen[3]


@pytest.mark.parametrize("fragment", ["#py=1&nm=both", "#py=1&nm=both&necks=0"], ids=["beside-the-rail", "rail-hidden"])
def test_the_owners_song_in_chinese_with_pinyin_shows_whole_in_as_many_columns_as_it_takes(tmp_path, fragment):
    # The owner's screenshot: a song in Chinese with its readings and the chords' numerals, at about 2000 × 1050,
    # whose two columns ran past the bar with a wide empty gap between them.
    with Chromium(tmp_path / "profile", size="2000,1050") as browser:
        tab = opened(browser, build_viewer(zh_song()), tmp_path, fragment=fragment)
        seen, two = tab.eval(COLUMNS), tab.eval(in_columns(2))
        readings = tab.eval("document.querySelectorAll('#sheet ruby.py').length")
    assert readings > 100, readings
    assert two["height"] > seen["room"], two  # two columns don't show it whole
    assert int(seen["columns"]) >= 3, seen
    shows_whole(seen)
    # Each column at least as wide as its widest row, up to 24 em (its rows of chords with their numerals are
    # longer, and wrap between their chords): no sung line wraps.
    assert seen["column"] >= min(seen["widest"], COLUMN_EM * seen["em"]) - 1, seen
    assert not seen["wrapped"], seen


def test_no_count_shows_a_long_song_whole_so_it_reads_in_one_even_where_five_fit(tmp_path):
    # On 2560 × 1440 five columns of a song of short lines fit side by side, the most the page takes.
    long = LONG + "".join(f"{{comment: Verse {n}}}\n[G]Made up words [D]for verse {n},\n[Em]a line that [C]goes on\n\n"
                          for n in range(21, 41))
    with Chromium(tmp_path / "profile", size="2560,1440") as browser:
        tab = opened(browser, build_viewer(long), tmp_path)
        seen, five = tab.eval(LAYOUT), tab.eval(in_columns(5))
    assert five["height"] > seen["window"], five
    assert seen["right"] == 0 and seen["width"] <= 860 and seen["font"] > 18, seen


# Each state the page passed through while it was drawn again, in order: [html's data-columns, the sheet's own
# column-count ("1" while the script holds it in one column, else "")], rebuilt from a MutationObserver's records of
# the two attributes (each record's new value is the next one's old value, or what the attribute holds now).
WATCH = """(() => {
  const doc = document.documentElement, sheet = document.getElementById("sheet");
  const records = [];
  const seen = new MutationObserver((list) => records.push(...list));
  seen.observe(doc, {attributes: true, attributeFilter: ["data-columns"], attributeOldValue: true});
  seen.observe(sheet, {attributes: true, attributeFilter: ["style"], attributeOldValue: true});
  window.caracoleStates = () => {
    records.push(...seen.takeRecords());
    const now = {"data-columns": doc.getAttribute("data-columns"), style: sheet.getAttribute("style") || ""};
    const after = [], next = {};
    for (let i = records.length - 1; i >= 0; i--) {
      const name = records[i].attributeName;
      after[i] = name in next ? next[name] : now[name];
      next[name] = records[i].oldValue;
    }
    const state = {"data-columns": "data-columns" in next ? next["data-columns"] : now["data-columns"],
                   style: "style" in next ? next.style : now.style};
    return records.map((r, i) => {
      state[r.attributeName] = after[i];
      return [state["data-columns"], /column-count:\\s*1\\b/.test(state.style || "") ? "1" : ""];
    });
  };
})()"""
# Drawn again three ways: the rail of necks hidden, shown, and the key a semitone up.
AGAIN = ("necks-toggle", "necks-toggle", "t-up")


def test_a_song_too_long_for_any_count_is_drawn_again_without_leaving_one_column(tmp_path):
    # Laying a song out in columns is what a browser does slowest (Firefox: 60 to 80 ms a count for 150 lines), and
    # every render asked for it, count after count, to learn that a song ten windows tall fits none. Its lines, each
    # on one row at the columns' smaller size, are taller than five windows: no count is asked for at all.
    long = "{title: Long Song}\n{artist: The Placeholders}\n" + "".join(
        f"{{comment: Verse {n}}}\n[G]Made up words [D]for verse {n},\n[Em]a line that [C]goes on\n"
        f"[G]and another [D]one after it,\n[Em]until the [C]verse ends\n\n" for n in range(1, 61))
    with Chromium(tmp_path / "profile", size="1920,1080") as browser:
        tab = opened(browser, build_viewer(long), tmp_path)
        before = tab.eval(LAYOUT) | {"columns": tab.eval("document.documentElement.dataset.columns")}
        tab.eval(WATCH)
        for control in AGAIN:
            tab.eval(f"document.getElementById('{control}').click()")
        states = tab.eval("window.caracoleStates()")
    assert before["columns"] == "1" and before["font"] == 18 + 3, before  # one column's text, 3 px over the columns'
    assert states and all(columns == "1" for columns, _ in states), states


def test_a_count_the_songs_height_rules_out_is_never_laid_out(tmp_path):
    # A song of few lines, each so long it wraps many times: its lines on one row each would fit five windows, so
    # it is measured in one column at the columns' size (data-columns 2, the sheet held in one), and there it is
    # taller than five windows: no count is laid out, and the page is never in columns the sheet isn't held out of.
    words = " ".join(["made up words that run along the line for a while"] * 18)
    wrapping = "{title: Wrapping Song}\n{artist: The Placeholders}\n" + "".join(
        f"{{comment: Verse {n}}}\n" + "".join(f"[G]{words} [D]{words}\n" for _ in range(4)) + "\n" for n in range(1, 9))
    with Chromium(tmp_path / "profile", size="1920,1080") as browser:
        tab = opened(browser, build_viewer(wrapping), tmp_path)
        before = tab.eval("document.documentElement.dataset.columns")
        tab.eval(WATCH)
        for control in AGAIN:
            tab.eval(f"document.getElementById('{control}').click()")
        states = tab.eval("window.caracoleStates()")
    assert before == "1", before
    assert ["2", "1"] in states, states  # measured at the columns' size, in one column
    assert not [s for s in states if s[0] != "1" and s[1] != "1"], states


def test_a_songbooks_song_takes_as_many_columns_as_it_takes(tmp_path):
    book = build_songbook("Campfire", [BookSong("Short Lines", "The Placeholders", cho=SHORT_LINES, id="aaaa"),
                                       BookSong("Synthetic Test Song", "The Placeholders", cho=SHORT, id="bbbb")])
    with Chromium(tmp_path / "profile", size="1920,1080") as browser:
        three = opened(browser, book, tmp_path, "songbook.html", "#song-1").eval(COLUMNS)
        two = opened(browser, book, tmp_path, "songbook.html", "#song-2").eval(COLUMNS)
    assert three["columns"] == "3", three
    shows_whole(three)
    assert two["columns"] == "2", two
    shows_whole(two)


def test_a_harmonica_tabs_page_reads_in_one_column_as_before(tmp_path):
    tab_text = (Path(__file__).parent / "fixtures" / "harptabs" / "tabs" / "124_heart-of-gold.txt").read_text(
        encoding="utf-8")
    html = build_harmonica_viewer(tab_text, title="Heart of Gold", artist="The Placeholders",
                                  tab_file="harmonica-1.txt", page_key="G")
    with Chromium(tmp_path / "profile", size="1920,1080") as browser:
        page = tmp_path / "Library" / "Artist" / "Title" / "harmonica-1.html"
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(html, encoding="utf-8")
        (page.parent / "harmonica-1.txt").write_text(tab_text, encoding="utf-8")
        tab = browser.open(page.as_uri())
        tab.wait_for("document.documentElement.dataset.ready === '1'")
        seen = tab.eval("""(() => { const s = getComputedStyle(document.getElementById("sheet"));
          return { columns: document.documentElement.dataset.columns || null, count: s.columnCount,
                   font: parseFloat(s.fontSize), page: document.querySelector(".page").getBoundingClientRect().width }; })()""")
    assert seen["columns"] is None and seen["count"] == "auto", seen
    assert seen["font"] == 21 and seen["page"] <= 860, seen


# --- A song with rows of bars (the owner's pick of 2026-12-18, option D) ----------------------------------------------

# A made-up song in the shape of the owner's example (an auto sheet: an intro, two instrumentals and an outro written
# in bars, short sung lines between them), which a 1920 px window showed in three columns at 18 px and in one at
# 20 px: at 20 px its three columns were taller than the window by a few lines.
BARS = (FIXTURES / "bars_song.cho").read_text(encoding="utf-8")
# Each row of bars: how many rows of the page its cells are on, their widths, and whether the row ends within its
# line; the widths --bar-w says, a section each.
BAR_ROWS = """(() => { const sheet = document.getElementById("sheet");
  return { rows: [...sheet.querySelectorAll(".l.bars")].map((line) => {
      const cells = [...line.querySelectorAll(":scope > .barcell")].map((c) => c.getBoundingClientRect());
      return { on: new Set(cells.map((r) => Math.round(r.top))).size, widths: cells.map((r) => r.width),
               within: Math.max(...[...line.children].map((c) => c.getBoundingClientRect().right))
                 <= line.getBoundingClientRect().right + 0.5 }; }),
    said: [...sheet.querySelectorAll(".sec")].map((sec) => sec.style.getPropertyValue("--bar-w")) }; })()"""


def test_a_song_with_rows_of_bars_keeps_its_three_columns_one_text_size_up(tmp_path):
    seen = {}
    with Chromium(tmp_path / "profile", size="1920,1100") as browser:  # 20 px lower, and 20 px would just fit
        for fs in (18, 20):
            tab = opened(browser, build_viewer(BARS), tmp_path / str(fs), fragment=f"#necks=0&fs={fs}")
            seen[fs] = tab.eval(COLUMNS) | tab.eval(BAR_ROWS)
    for fs, at in seen.items():
        assert at["columns"] == "3" and at["em"] == fs, (fs, at)
        shows_whole(at)
        assert all(row["on"] == 1 and row["within"] for row in at["rows"]), (fs, at)  # each line's bars on one row
        assert all(at["said"]), at
    # At 18 px the columns hold four bars at ease; at 20 px the bars are closer, a line's four across its column.
    wide, close = seen[18]["rows"][0]["widths"][0], seen[20]["rows"][0]["widths"][0]
    assert wide / 18 > close / 20 and 4 * close <= seen[20]["column"] + 6, seen


def test_columns_narrower_than_four_bars_at_ease_hold_a_line_of_bars_drawn_closer(tmp_path):
    # widest() measures a row of bars at its bars' closest (--bar-min), the least it runs unwrapped: at 1440 px three
    # columns are 21.7 em of 20 px text each, narrower than four bars at ease, and hold the song's lines and its rows of bars, each on one row.
    with Chromium(tmp_path / "profile", size="1440,1100") as browser:
        tab = opened(browser, build_viewer(BARS), tmp_path, fragment="#necks=0&fs=20")
        seen = tab.eval(COLUMNS) | tab.eval(BAR_ROWS)
    assert seen["columns"] == "3", seen
    shows_whole(seen)
    assert all(row["on"] == 1 and row["within"] for row in seen["rows"]), seen
    assert not seen["wrapped"], seen


def test_printed_the_song_is_one_column(tmp_path):
    page = tmp_path / "Library" / "Artist" / "Title" / "sheet.html"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(build_viewer(SHORT_LINES), encoding="utf-8")
    with Browser(tmp_path / "profile", width=1920, height=1080) as b:
        b.open(page.as_uri())
        assert b.wait("document.documentElement.dataset.ready === '1'")
        screen = b.js(COLUMNS)
        b.send("Emulation.setEmulatedMedia", media="print")
        assert b.wait("matchMedia('print').matches")
        printed = b.js("""(() => { const s = document.getElementById("sheet");
          const lefts = new Set([...s.querySelectorAll(".sec > .l")].map((l) => Math.round(l.getBoundingClientRect().left)));
          return { count: getComputedStyle(s).columnCount, lefts: lefts.size }; })()""")
    assert screen["columns"] == "3", screen
    assert printed == {"count": "auto", "lefts": 1}, printed
