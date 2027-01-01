"""caracole.viewer.book: songbook.html, a songbook as one page for the phone, in the sheet viewer."""

from __future__ import annotations

import base64
import hashlib
import json
import re
import subprocess
import sys
import textwrap
from dataclasses import replace
from pathlib import Path

import pytest
from conftest import subprocess_pythonpath
from helpers import browser
from helpers.browser import Browser, in_chromium

from caracole.chordpro import to_chordpro
from caracole.viewer.book import BookSong, assets_version, build_songbook, songbook_csp

FIXTURES = Path(__file__).parent / "fixtures" / "chordpro"
UG_CHO = (FIXTURES / "ug_sheet.cho").read_text(encoding="utf-8")  # key G, capo 2
MINOR = to_chordpro("[ch]Am[/ch]        [ch]F[/ch]\nTiny minor words\n[ch]C[/ch]       [ch]G[/ch]\nand back home",
                    title="Minor Song", artist="Others", key="Am")
ZH = to_chordpro("[ch]C[/ch]       [ch]G[/ch]\n这是一个合成的例子", title="斑马斑马", artist="宋冬野")

SONGS = [
    BookSong("Synthetic Test Song", "The Placeholders", cho=UG_CHO, id="aaaa"),
    BookSong("Hysteria", "Muse", missing="no sheet yet", id="bbbb"),
    BookSong("Minor Song", "Others", cho=MINOR, key="Am", key_source="tab", transpose=2, id="cccc"),
    BookSong("Removed Song", "Gone Band", missing="not in the library", id="dddd"),
    BookSong("斑马斑马", "宋冬野", cho=ZH, id="eeee"),
]


def page(songs=SONGS, **kwargs) -> str:
    kwargs.setdefault("pdf", "songbook.pdf")
    kwargs.setdefault("cho", "songbook.cho")
    return build_songbook("Campfire", songs, **kwargs)


def data(html: str, n: int) -> dict:
    found = re.search(rf'<script type="application/json" id="data-{n}">(.*?)</script>', html, re.DOTALL)
    assert found, f"no data for song {n}"
    return json.loads(found.group(1))


def contents(html: str) -> str:
    found = re.search(r'<nav class="toc" id="contents"[^>]*>(.*?)</nav>', html, re.DOTALL)
    assert found
    return found.group(1)


def sha(text: str) -> str:
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode() + "'"


# --- the static page -----------------------------------------------------------------------------


def test_the_contents_list_every_song_in_order_and_name_the_missing_ones():
    html = page()
    toc = contents(html)
    titles = re.findall(r'<span class="t"(?: data-zh="[^"]*")?>([^<]*)</span>', toc)  # a Chinese song's marked
    assert titles == ["Synthetic Test Song", "Hysteria", "Minor Song", "Removed Song", "斑马斑马"]
    assert re.findall(r'<a class="row" href="#song-(\d+)"', toc) == ["1", "3", "5"]
    missing = re.findall(r'<li class="missing">(.*?)</li>', toc, re.DOTALL)
    assert len(missing) == 2 and "Missing · no sheet yet" in missing[0] and "Missing · not in the library" in missing[1]
    assert "href" not in "".join(missing)  # nothing to open


def test_each_song_with_a_sheet_has_a_section_and_its_own_data():
    html = page()
    assert re.findall(r'<section class="song" id="song-(\d+)"', html) == ["1", "3", "5"]
    first, minor = data(html, 1), data(html, 3)
    assert first["key"]["tonic"] == 7 and first["capoSheet"] == 2  # G, from the sheet
    assert minor["transpose"] == 2 and minor["key"] == {"tonic": 9, "mode": "aeolian", "from": "from the tab"}
    assert "voicings" not in first  # shared by every song: one copy for the page
    shared = json.loads(re.search(r'<script type="application/json" id="voicings">(.*?)</script>', html, re.DOTALL).group(1))
    assert {"", "m"} <= set(shared)  # major and minor shapes, for every song's chords


def test_each_song_says_where_it_is_and_links_its_neighbours():
    html = page()
    first = re.search(r'<section class="song" id="song-1".*?</section>', html, re.DOTALL).group(0)
    minor = re.search(r'<section class="song" id="song-3".*?</section>', html, re.DOTALL).group(0)
    last = re.search(r'<section class="song" id="song-5".*?</section>', html, re.DOTALL).group(0)
    assert "Song 1 of 5" in first and 'href="#song-3" rel="next"' in first and 'rel="prev"' not in first
    assert 'href="#song-1" rel="prev"' in minor and 'href="#song-5" rel="next"' in minor  # missing ones skipped
    assert 'rel="next"' not in last and 'href="#contents"' in last
    assert 'id="sheet-3"' in minor and 'id="facts-3"' in minor and 'id="strip-3"' in minor
    assert 'lang="zh"' in last


def test_each_song_says_what_its_capo_means_as_its_sheet_html_does():
    html = page()

    def facts(n: int) -> dict[str, str]:
        found = re.search(rf'<dl class="facts" id="facts-{n}">\n(.*?)</dl>\n', html, re.S).group(1)
        return dict(re.findall(r'<div class="fact" data-fact="(\w+)"><dt>\w+</dt><dd>(.*?)</dd></div>', found))

    assert facts(1) == {"tuning": "E A D G B E", "capo": "2",
                        "key": '<b>G</b> shapes · sounds <b>A</b>'}
    assert facts(3) == {"tuning": "E A D G B E", "capo": "none",
                        "key": '<b>Am</b>'}


def section(html: str, n: int) -> str:
    found = re.search(rf'<section class="song" id="song-{n}".*?<script type="application/json" id="data-{n}">',
                      html, re.DOTALL)
    assert found, f"no section for song {n}"
    return found.group(0)


def seen(markup: str) -> str:
    """The text a reader sees: without what only a screen reader hears (``.vh``)."""
    return re.sub(r"<[^>]+>", "", re.sub(r'<span class="vh">[^<]*</span>', "", markup))


def heard(markup: str) -> str:
    """The text a screen reader reads out: without what is hidden from it (``aria-hidden``)."""
    return re.sub(r"<[^>]+>", "", re.sub(r'<span[^>]*aria-hidden="true"[^>]*>[^<]*</span>', "", markup))


def pager_links(pager: str) -> dict[str, str]:
    return dict((rel, inner) for rel, inner in re.findall(r'<a href="#song-\d+" rel="(prev|next)"[^>]*>(.*?)</a>', pager))


def test_the_pager_names_the_song_before_and_the_song_after():
    html = page()
    for n, before, after in ((1, None, "Minor Song"), (3, "Synthetic Test Song", "斑马斑马"), (5, "Minor Song", None)):
        pagers = re.findall(r'<nav class="pager"[^>]*>.*?</nav>', section(html, n), re.DOTALL)
        assert len(pagers) == 2
        for pager in pagers:  # above the sheet and after it, the same
            links = pager_links(pager)
            if before is None:
                assert "prev" not in links
            else:  # missing songs skipped
                assert seen(links["prev"]) == f"‹ {before}" and heard(links["prev"]) == f"Previous: {before}"
            if after is None:
                assert "next" not in links
            else:
                assert seen(links["next"]) == f"Next: {after} ›" and heard(links["next"]) == f"Next: {after}"
            assert seen(re.search(r'<a href="#contents"[^>]*>(.*?)</a>', pager).group(1)) == "Contents"


def toc_rows(html: str) -> list[str]:
    """Each row of the contents as a reader sees it, its parts apart: number, artist, title, key and capo."""
    rows = re.findall(r"<li[^>]*>(.*?)</li>", contents(html), re.DOTALL)
    part = r'<span class="(?:n|t|a|k|why)"(?: data-zh="[^"]*")?>(.*?)</span>(?= <span class="(?:n|t|a|k|why)"|$|</a>|</span>$)'  # a name marked
    return [" | ".join(seen(found) for found in re.findall(part, row)) for row in rows]


def test_the_contents_give_each_songs_key_and_capo_under_its_title():
    html = page()
    assert toc_rows(html) == [
        "1 | The Placeholders | Synthetic Test Song | G capo 2",  # its sheet's key and capo
        "2 | Muse | Hysteria | Missing · no sheet yet",
        "3 | Others | Minor Song | Bm",  # in Am, up 2: its [transpose], the key the viewer opens it in
        "4 | Gone Band | Removed Song | Missing · not in the library",
        "5 | 宋冬野 | 斑马斑马 | C",  # estimated from its chords
    ]
    first = re.search(r'<span class="a">(.*?)</span>(?=</a>)', contents(html)).group(1)
    assert heard(first) == "The Placeholders Synthetic Test Song key G capo 2"  # what "G" is, for a screen reader
    alone = build_songbook("Campfire", [BookSong("Untitled", "", cho=MINOR, key="Am", key_source="tab", id="a")])
    assert toc_rows(alone) == ["1 | Untitled | Am"]  # no artist: the key alone


# Each song where its songbook plays it (songbook.py: its setting, else its own version), as the viewer's address
# writes a version (viewer/version.py)
IN_SETTINGS = [
    replace(SONGS[0], start="t=0&capo=0"),  # where it sounds, without the capo: A shapes
    SONGS[1],
    replace(SONGS[2], transpose=-2, start="t=-2&mode=dorian&capo=0"),  # Am in G dorian
    *SONGS[3:],
]


def test_each_song_starts_in_its_setting_and_the_contents_say_where():
    html = page(IN_SETTINGS)
    assert data(html, 1)["start"] == "t=0&capo=0" and data(html, 3)["start"] == "t=-2&mode=dorian&capo=0"
    assert data(html, 5)["start"] is None  # no version of its own: its [transpose] alone, as sheet.html
    rows = toc_rows(html)
    assert rows[0] == "1 | The Placeholders | Synthetic Test Song | A"  # G shapes up 2, capo 2 off: no capo
    assert rows[2] == "3 | Others | Minor Song | G dorian"
    assert data(page(), 3)["start"] is None


def test_the_page_links_the_pdf_and_the_chordpro_file_when_there_are_some():
    html = page()
    assert 'href="songbook.pdf"' in html and 'href="songbook.cho"' in html
    html = page(pdf=None, cho=None)
    assert "songbook.pdf" not in html and "songbook.cho" not in html
    assert 'href="../../index.html"' in html


def test_each_songs_artist_links_to_the_library_page_for_their_songs_as_a_sheet_html_does():
    html = page()
    heads = re.findall(r'<section class="song" id="song-(\d+)".*?<header class="head">(.*?)</header>', html, re.DOTALL)
    artists = {n: re.search(r'<p class="artist"><a href="([^"]*)" title="([^"]*)"><span>([^<]*)</span></a></p>',
                            head).groups()
               for n, head in heads}
    assert artists == {
        "1": ("../../index.html#by=The%20Placeholders", "Songs by The Placeholders", "The Placeholders"),
        "3": ("../../index.html#by=Others", "Songs by Others", "Others"),
        "5": ("../../index.html#by=%E5%AE%8B%E5%86%AC%E9%87%8E", "Songs by 宋冬野", "宋冬野"),
    }
    # The songbook's own line ("5 songs") is no artist's, and the contents' rows are links already.
    assert '<p class="artist">5 songs</p>' in html and "#by=" not in contents(html)


def test_what_the_songs_say_is_text_never_markup():
    evil = "</script><script>alert(1)</script>"
    cho = to_chordpro("[ch]G[/ch]\n" + evil, title=evil, artist="<b>x</b>")
    html = build_songbook(evil, [BookSong(evil, "<b>x</b>", cho=cho, id="x"), BookSong(evil, "<i>", missing="no sheet yet")])
    assert "<script>alert" not in html and "<b>x</b>" not in html
    for block in re.findall(r'<script type="application/json"[^>]*>(.*?)</script>', html, re.DOTALL):
        assert "<" not in block


def test_the_policy_allows_exactly_its_scripts_and_styles():
    html = page()
    csp = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', html).group(1)
    scripts = re.findall(r"<script>(.*?)</script>", html, re.DOTALL)
    styles = re.findall(r"<style>(.*?)</style>", html, re.DOTALL)
    # screen.js in the head; book.js, strum.js, overlay.js, instruments.js, winds.js, layers.js, hold.js, viewer.js after it
    assert len(scripts) == 10 and len(styles) == 2
    assert csp.startswith("default-src 'none'; ") and "unsafe" not in csp
    assert all(sha(s) in csp for s in scripts + styles)
    assert "form-action 'none'" in csp and "base-uri 'none'" in csp
    assert songbook_csp(html.encode("utf-8")) == "sandbox allow-scripts allow-downloads; " + csp  # the policy of those bytes


def test_the_page_loads_nothing_and_holds_the_fingerings_licence_unseen():
    from caracole.page_icon import LINK

    html = page()
    assert html.count(LINK) == 1  # its icon, inline: a data: URI loads nothing
    shell = re.sub(r'<script type="application/json".*?</script>', "", html.replace(LINK, ""), flags=re.DOTALL)
    # The folds' chevron is a mask of a data: URI (base.css, viewer.css), which loads nothing either.
    assert not re.search(r"<(link|img|iframe|object|embed)\b|\bsrc=|@import|url\((?!\"data:image/svg\+xml,)", shell, re.IGNORECASE)
    hrefs = re.findall(r'href="([^"]*)"', shell)
    assert [h for h in hrefs if "://" in h] == []
    assert "Copyright (c) 2016 David Rubert" in "".join(re.findall(r"<!--.*?-->", html, re.DOTALL))
    shown = re.sub(r"<!--.*?-->|<(script|style)\b.*?</\1>", "", html, flags=re.DOTALL)
    assert not re.search("chords-db|Rubert|licen[cs]e|private page", shown, re.IGNORECASE)


def test_a_songbook_without_a_sheet_is_its_contents():
    html = build_songbook("Campfire", [BookSong("Hysteria", "Muse", missing="no sheet yet")])
    assert '<section class="song"' not in html and "Hysteria" in contents(html)


def test_the_assets_version_changes_with_the_scripts(monkeypatch, tmp_path):
    from caracole.viewer import book, page

    version = assets_version()
    assert re.fullmatch(r"[0-9a-f]{64}", version)
    copies = []
    for path in book.BOOK_FILES:
        copies.append(tmp_path / path.name)
        copies[-1].write_bytes(path.read_bytes())
    monkeypatch.setattr(book, "BOOK_FILES", tuple(copies))
    assert assets_version() == version
    seen = {version}
    for copy in copies:  # book.py, its script, its stylesheet
        copy.write_bytes(copy.read_bytes() + b"\n")
        seen.add(assets_version())
    monkeypatch.setattr(page, "build_version", lambda: "a newer viewer")  # the sheet viewer's own
    seen.add(assets_version())
    assert len(seen) == len(copies) + 2


@pytest.mark.slow
def test_the_assets_version_covers_every_module_and_file_the_pages_are_made_from():
    # A module the pages come to import, or a file of the viewer's they come to read, that the
    # versions leave out would leave every songbook.html as an older caracole made it.
    code = textwrap.dedent("""\
        import json, sys
        from caracole.viewer import book, build_viewer, page

        cho = "{title: 斑马}\\n{artist: A}\\n{key: Am}\\n[Am]la la [F]la\\n"
        build_viewer(cho, key="Am", key_source="tab", pdf="sheet.pdf")
        songs = [book.BookSong("斑马", "A", cho=cho, key="Am", key_source="tab"),
                 book.BookSong("Gone", "A", missing="no sheet yet")]
        book.build_songbook("B", songs, pdf="b.pdf", cho="b.cho")
        loaded = [m.__file__ for name, m in list(sys.modules.items())
                  if name.partition(".")[0] == "caracole" and getattr(m, "__file__", None)]
        hashed = [str(p) for p in (*page.BUILD_FILES, *book.BOOK_FILES)]
        print(json.dumps({"loaded": loaded, "hashed": hashed, "viewer": str(page.HERE)}))
    """)
    src = Path(__file__).resolve().parents[1] / "src"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                         env={"PYTHONPATH": subprocess_pythonpath(src)})
    found = json.loads(out.stdout)
    hashed = {Path(p).resolve() for p in found["hashed"]}
    modules = {Path(f).resolve() for f in found["loaded"] if Path(f).name != "__init__.py"}
    viewer = {p.resolve() for p in Path(found["viewer"]).iterdir()
              if p.is_file() and p.name not in ("__init__.py", "AGENTS.md") and p.suffix != ".pyc"}  # AGENTS.md: notes
    assert modules - hashed == set()
    assert viewer - hashed == set()
    assert len(hashed) == len(found["hashed"])  # each once


# --- in a real browser ---------------------------------------------------------------------------

def open_page(html: str, tmp_path: Path, fragment: str = "", *, harness: str = "", size: str = "390,844",
              budget: int = 4000) -> str:
    """The DOM of songbook.html in Chromium after its scripts ran, in a browser context of its own
    (helpers/browser.py). ``harness`` is JavaScript that runs on every load, after the page's
    scripts; ``out`` set there is in the DOM as data-result."""
    path = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    if harness:
        html = re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]*>\n', "", html)
        script = ("<script>\nwindow.addEventListener(\"load\", () => { setTimeout(() => {\n"
                  "const q = (s) => document.querySelector(s);\nlet out;\n" + harness
                  + "\nif (out !== undefined) document.body.dataset.result = JSON.stringify(out);\n}, 50); });\n"
                  "</script>\n")
        html = html.replace("</body>", script + "</body>")
    path.write_text(html, encoding="utf-8")
    width, height = (int(n) for n in size.split(","))
    return browser.dump_dom(path.as_uri() + fragment, (width, height), budget_ms=budget)


def result_of(dom: str):
    found = re.search(r'data-result="([^"]*)"', dom)
    assert found, "the harness didn't run"
    return json.loads(found.group(1).replace("&quot;", '"').replace("&amp;", "&"))


def visible_songs(dom: str) -> list[str]:
    return re.findall(r'<section class="song" id="song-(\d+)"(?![^>]*hidden)[^>]*>', dom)


def chords_of(dom: str) -> list[str]:
    sheet = re.search(r'<article[^>]*id="sheet"[^>]*>(.*?)</article>', dom, re.DOTALL)
    assert sheet, "no song open"
    return re.findall(r'<b class="c[^"]*" data-c="\d+"[^>]*>([^<]*)</b>', sheet.group(1))


@in_chromium
def test_the_page_opens_on_its_contents(tmp_path):
    dom = open_page(page(), tmp_path)
    assert 'data-view="contents"' in dom
    assert visible_songs(dom) == []
    assert re.search(r'<nav class="toc" id="contents"(?![^>]*hidden)', dom)


@in_chromium
def test_the_song_in_the_address_opens_whatever_else_the_address_keeps(tmp_path):
    # The viewer may keep its settings in the address as parameters (#song-3=&t=1, as URLSearchParams
    # writes a song's name back), where a sandbox gives it no storage.
    for fragment in ("#song-3=&t=1", "#song-3&mode=dorian"):
        dom = open_page(page(), tmp_path, fragment)
        assert 'data-view="song"' in dom and visible_songs(dom) == ["3"], fragment


@in_chromium
def test_the_address_keeps_a_songs_text_size(tmp_path):
    # Served, the page has no storage: the song's text size is in its address, as its key is.
    harness = 'out = [getComputedStyle(q("#sheet")).fontSize, location.hash];'
    assert result_of(open_page(page(), tmp_path, "#song-3=&fs=22", harness=harness)) == ["22px", "#song-3=&fs=22"]


@in_chromium
def test_a_song_opens_alone_in_the_viewer_in_its_own_key(tmp_path):
    dom = open_page(page(), tmp_path, "#song-3")
    assert 'data-view="song"' in dom and 'data-ready="1"' in dom  # the viewer ran, on this song
    assert visible_songs(dom) == ["3"]
    assert re.search(r'<nav class="toc" id="contents"[^>]*hidden', dom)
    assert chords_of(dom)[:4] == ["Bm", "G", "D", "A"]  # Am, F, C, G up 2: its [transpose]
    assert '<span class="vh" id="key-full">Key Bm · +2</span>' in dom
    assert "<title>Minor Song · Campfire</title>" in dom


@in_chromium
def test_the_phone_page_opens_each_song_in_its_setting(tmp_path):
    first = open_page(page(IN_SETTINGS), tmp_path, "#song-1")
    assert chords_of(first)[:4] == ["A", "E", "F#m", "D"]  # G, D, Em, C up 2, without the capo
    minor = open_page(page(IN_SETTINGS), tmp_path, "#song-3")
    assert chords_of(minor)[:4] == ["Gm", "Edim", "Bb", "F"]  # Am, F, C, G in A dorian, down to G
    last = open_page(page(IN_SETTINGS), tmp_path, "#song-5")
    assert chords_of(last)[:2] == ["C", "G"]  # as written


@in_chromium
def test_a_songs_made_up_flat_five_chord_is_written_as_its_viewer_writes_it(tmp_path):
    # C minor's G in phrygian is G, B and D-flat: "G(b5)" in the songbook as in sheet.html, never "Gb5".
    dark = to_chordpro("[ch]Cm[/ch]        [ch]G[/ch]\nSynthetic dark words", title="Dark Song", artist="Others",
                       key="Cm")
    harness = """
      const chip = (box, text) => [...document.querySelectorAll(box + " .chip")]
        .find((b) => b.firstChild.textContent === text);
      const g = () => q('#sheet .c[data-c="1"]').textContent;
      const before = g();
      q("#more").click();
      (() => { const m = document.querySelector("#mode-pick"); m.value = "phrygian"; m.dispatchEvent(new Event("change", {bubbles: true})); })();
      const shown = g();
      q('#sheet .c[data-c="1"]').click();  // its chord box
      out = [before, shown, q("#card-name").textContent];
    """
    dom = open_page(page([BookSong("Dark Song", "Others", cho=dark, key="Cm", key_source="tab", id="ffff")]),
                    tmp_path, "#song-1", harness=harness)
    assert result_of(dom) == ["G", "G(b5)", "G(b5)"]  # on the sheet, then in its chord box


@in_chromium
def test_next_and_swipes_go_from_song_to_song_skipping_the_missing(tmp_path):
    harness = """
      const step = Number(sessionStorage.getItem("step") || "0");
      sessionStorage.setItem("step", String(step + 1));
      const swipe = (dx) => {
        const at = (x) => [new Touch({identifier: 1, target: document.body, clientX: x, clientY: 300})];
        document.body.dispatchEvent(new TouchEvent("touchstart", {touches: at(300), changedTouches: at(300), bubbles: true}));
        document.body.dispatchEvent(new TouchEvent("touchend", {touches: [], changedTouches: at(300 + dx), bubbles: true}));
      };
      const shown = Array.from(document.querySelectorAll("section.song")).filter((s) => !s.hidden).map((s) => s.id);
      const seen = JSON.parse(sessionStorage.getItem("seen") || "[]");
      seen.push(shown.join(","));
      sessionStorage.setItem("seen", JSON.stringify(seen));
      if (step === 0) q('#song-1 a[rel="next"]').click();
      else if (step === 1) swipe(-160);
      else if (step === 2) swipe(160);
      else if (step === 3) q('#song-3 a[rel="prev"]').click();
      else out = seen;
    """
    dom = open_page(page(), tmp_path, "#song-1", harness=harness, budget=12000)
    assert result_of(dom) == ["song-1", "song-3", "song-5", "song-3", "song-1"]


# Each step from song to song, or to the contents, loads songbook.html again (book.js). A test of what it keeps
# across them takes each step on real time and waits for the page it loads (``again``): on Chromium's virtual
# clock, the next step came within a millisecond of the page's writes to its storage, and once in a while, as
# busy as a whole run makes the machine, the page loaded next read storage without them.
SHOWN = "Array.from(document.querySelectorAll('section.song')).filter((s) => !s.hidden).map((s) => s.id)"
KEY_SAID = "(document.getElementById('key-full') || {}).textContent || ''"


def book_page(tmp_path: Path, fragment: str) -> Browser:
    """songbook.html in a Chromium of its own, on a phone's screen, open on ``fragment`` once its scripts ran."""
    path = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page(), encoding="utf-8")
    b = Browser(tmp_path / "profile", width=390, height=844, mobile=True)
    try:
        b.open(path.as_uri() + fragment)
        assert b.wait(READY)
    except BaseException:
        b.close()
        raise
    return b


# The page's scripts have run: on a song, the viewer's too; on the contents, the songbook's alone.
READY = ("document.readyState === 'complete' && (document.documentElement.dataset.view === 'contents' || "
         "document.documentElement.dataset.ready === '1')")


def again(b: Browser, step: str) -> None:
    """``step``, JavaScript that loads the page again (an address of another song, the contents, a reload), and
    the page it loads, once its scripts ran."""
    b.js("window.before = true; " + step)
    assert b.wait(f"window.before === undefined && {READY}")


@in_chromium
def test_the_page_remembers_the_song_and_each_songs_own_settings(tmp_path):
    with book_page(tmp_path, "#song-3") as b:
        b.js("document.getElementById('t-up').click()")  # song 3: up a semitone more, then song 1
        three = b.js(KEY_SAID)
        again(b, "location.hash = 'song-1'")
        one = b.js(KEY_SAID)  # song 1 keeps its own settings; back to song 3
        again(b, "location.hash = 'song-3'")
        back = b.js(KEY_SAID)  # song 3 as you left it; then the contents
        again(b, "location.hash = 'contents'")
        here = b.js("(document.querySelector('.toc .here') || {}).textContent || ''")  # where you were
        again(b, "location.hash = ''")  # then the page with no address
        shown = b.js(SHOWN)
    assert three == "Key Cm · +3" and one == "G shapes · capo 2 · sounds A" and back == "Key Cm · +3"
    assert "Minor Song" in here
    assert shown == ["song-3"]


@in_chromium
def test_each_song_keeps_its_own_text_size_and_scroll_speed(tmp_path):
    now = """[document.getElementById('pill-speed').textContent,
              getComputedStyle(document.getElementById('sheet')).fontSize, location.hash]"""
    with book_page(tmp_path, "#song-3") as b:
        # song 3: bigger, and faster; then song 1
        b.js("for (const id of ['bigger', 'scroll', 'pill-faster', 'pill-end']) "
             "document.getElementById(id).click()")
        three = b.js(now)
        again(b, "location.hash = 'song-1'")
        one = b.js(now)  # song 1 as it was; back to song 3
        again(b, "location.hash = 'song-3'")
        back = b.js(now)
    assert three == ["7", "20px", "#song-3=&fs=20&speed=7"]
    assert one[:2] == ["6", "18px"] and "fs=" not in one[2] and "speed=" not in one[2]
    assert back == three


@in_chromium
def test_a_song_in_the_songbook_scrolls_by_itself_too(tmp_path):
    path = tmp_path / "Library" / "_songbooks" / "Campfire" / "songbook.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page(), encoding="utf-8")
    with Browser(tmp_path / "profile", width=390, height=640, mobile=True) as b:
        b.open(path.as_uri() + "#song-1&speed=20")
        assert b.wait("document.documentElement.dataset.ready === '1'")
        b.click("#scroll")
        b.click("#go")
        label = b.js("document.querySelector('#go').getAttribute('aria-label')")
        assert b.wait("scrollY > 20", 5)
        shown = b.js("location.hash.startsWith('#song-1') && !document.querySelector('#pill').hidden")
    assert label == "Pause" and shown


@in_chromium
def test_the_song_the_page_reopens_is_in_its_address_so_a_reload_keeps_it(tmp_path):
    # Opened with no address, the page reopens the song you had open; the viewer then keeps that song's
    # settings in the address as well as in storage, so the address must name the song, or a reload
    # after a change finds only the settings ("#t=3") and opens the contents.
    with book_page(tmp_path, "#song-3") as b:
        again(b, "location.hash = ''")  # song 3; then the page with no address
        reopened = b.js(f"[{SHOWN}.join(','), location.hash]")  # song 3 again, named in the address
        b.js("document.getElementById('t-up').click()")  # up a semitone, and reload
        changed = b.js("location.hash")
        again(b, "location.reload()")
        reloaded = b.js(f"[{SHOWN}.join(','), {KEY_SAID}]")
    assert reopened[0] == "song-3" and reopened[1].startswith("#song-3")
    assert changed == "#song-3=&t=3"
    assert reloaded == ["song-3", "Key Cm · +3"]


def test_the_songbook_has_no_export_button_only_the_sheet_viewer_does():
    assert 'id="export' not in page()
    from caracole.viewer.page import _SHEET_CONTROLS
    assert 'id="export-fold"' in _SHEET_CONTROLS and 'id="export-file"' in _SHEET_CONTROLS
