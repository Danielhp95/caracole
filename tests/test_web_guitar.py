"""caracole serve's Guitar Pro page (web/guitar_routes.py, guitar_page.py) and alphaTab's bundle (web/alphatab.py),
without a browser: what is shown, what is refused, the policy, the bundle's headers and hashes, and the links to
the page from the library page and the sheet viewer. test_web_guitar_browser.py opens the page in Chromium."""

import base64
import hashlib
import json
import os
import re
from dataclasses import replace
from html import escape, unescape
from pathlib import Path
from urllib.parse import quote, urlencode

import pytest
from helpers.guitar import SYNTHETIC, keep_guitar, keep_text_tab
from helpers.rendered import rendered_song

from caracole.inbox import text_tab_files
from caracole.inline import sha256_source
from caracole.library import keep_file, song_dir
from caracole.library_page import WebControls, build_library_page
from caracole.overrides import Overrides
from caracole.render import render_all
from caracole.songs import get_song
from caracole.versions import upsert_version
from caracole.web import alphatab, guitar_page
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue

from conftest import add_song
from test_web_app import ALLOWED, Recorder, get, header, text

LIBRARY = b"/*! alphaTab, as far as these tests go */\n!function(t){t.alphaTab={}}(this);\n"
FONT = b"wOF2 not a real font"
SOUND_FONT = b"sfbk not a real SoundFont"


@pytest.fixture
def fake_alphatab(tmp_path):
    """A folder with alphaTab's three file names, holding stand-ins: the server reads them, no browser runs them."""
    folder = tmp_path / "alphatab"
    folder.mkdir()
    for name, data in zip(alphatab.FILES, (LIBRARY, FONT, SOUND_FONT), strict=True):
        (folder / name).write_bytes(data)
    return folder


@pytest.fixture
def app(cfg, fake_alphatab):
    return WebApp(replace(cfg, alphatab_dir=fake_alphatab), JobQueue(Recorder()), allowed=ALLOWED, csrf="tok")


def guitar_url(path):
    return "/guitar?" + urlencode({"file": path})


def song_with_gp(conn, cfg, name="guitar-1.gp", data=None):
    song = add_song(conn, "caracole tests", "Synthetic Study")
    return song, keep_guitar(conn, cfg, song, SYNTHETIC.read_bytes() if data is None else data, name=name)


def b64(data):
    return base64.b64encode(data).decode("ascii")


def sha_source(data):
    return "'sha256-" + b64(hashlib.sha256(data).digest()) + "'"


# --- the bundle ------------------------------------------------------------------------------------------------


def test_the_bundle_holds_the_library_in_a_function_with_the_font_and_the_soundfont(fake_alphatab):
    at = alphatab.load(fake_alphatab)
    body = at.body.decode("utf-8")
    font = "data:font/woff2;base64," + b64(FONT)
    assert f"font: {json.dumps(font)}," in body and f"soundFont: {json.dumps(b64(SOUND_FONT))}," in body
    # The library itself, whole, inside the function the page makes its worker from, which the bundle calls.
    assert "library: function () {\n" + LIBRARY.decode() + "\n}\n" in body
    assert body.endswith("window.caracoleAlphaTab.library();\n")
    # Its name holds its hash: a new alphaTab is a new address, so the old one may be kept for good.
    assert re.fullmatch(r"alphatab-1\.8\.4-[0-9a-f]{16}\.js", at.name)
    assert at.name[len("alphatab-1.8.4-"):-3] == hashlib.sha256(at.body).hexdigest()[:16]
    assert at.integrity == "sha256-" + b64(hashlib.sha256(at.body).digest())
    assert at.script_source == sha_source(at.body)
    assert at.font_face == sha_source(alphatab.font_face(font).encode())
    assert at.href == "/assets/alphatab/" + at.name


def test_without_alphatab_s_files_there_is_no_bundle(tmp_path, fake_alphatab):
    assert not alphatab.available(None) and not alphatab.available(tmp_path / "nowhere")
    assert alphatab.available(fake_alphatab)
    short = tmp_path / "short"
    short.mkdir()
    for name in alphatab.FILES[:2]:
        (short / name).write_bytes((fake_alphatab / name).read_bytes())
    with pytest.raises(alphatab.Missing, match="can't be read"):
        alphatab.load(short)


def test_the_font_face_alphatab_adds_is_its_template_with_the_font_s_data_uri():
    css = alphatab.font_face("data:font/woff2;base64,AAAA")
    assert css.startswith("\n            @font-face {\n                font-display: block;\n")
    assert "src: url(\"data:font/woff2;base64,AAAA\") format('woff2');" in css
    assert ".at-surface.at .at {" in css and "font-size: 36px;" in css and css.endswith("!important;\n            }")


# --- the asset route ----------------------------------------------------------------------------------------------


def test_the_bundle_is_served_to_any_origin_and_kept_for_good(app, fake_alphatab):
    at = alphatab.load(fake_alphatab)
    response = get(app, at.href)
    assert response.status == 200 and response.body == at.body
    assert header(response, "content-type") == "text/javascript; charset=utf-8"
    assert header(response, "access-control-allow-origin") == "*"
    assert header(response, "cross-origin-resource-policy") == "cross-origin"
    assert header(response, "cache-control") == "public, max-age=31536000, immutable"
    assert header(response, "x-content-type-options") == "nosniff"
    # Each header once: the route's own wins over the ones every answer has.
    names = [k.lower() for k, _ in response.headers]
    assert len(names) == len(set(names))
    assert header(response, "content-security-policy") == "default-src 'none'; frame-ancestors 'none'"
    assert "sha256-" + b64(hashlib.sha256(response.body).digest()) == at.integrity


def test_any_other_name_there_is_not_found(app, fake_alphatab):
    for name in ("alphaTab.min.js", "Bravura.woff2", "sonivox.sf3", "alphatab-1.8.4-0000000000000000.js", "",
                 "../alphatab/" + alphatab.load(fake_alphatab).name):
        assert get(app, "/assets/alphatab/" + name).status == 404, name


def test_without_alphatab_the_page_says_so_and_there_is_no_bundle(cfg, conn):
    plain = WebApp(cfg, JobQueue(Recorder()), allowed=ALLOWED, csrf="tok")
    _, path = song_with_gp(conn, cfg)
    response = get(plain, guitar_url(path))
    assert response.status == 503 and "CARACOLE_ALPHATAB_DIR" in text(response)
    assert get(plain, "/assets/alphatab/alphatab.js").status == 404
    assert get(plain, "/" + quote(path)).status == 200  # the file is a download all the same


# --- the page ---------------------------------------------------------------------------------------------------


def test_the_page_holds_the_file_and_loads_alphatab_by_its_hash(app, conn, cfg, fake_alphatab):
    song, path = song_with_gp(conn, cfg)
    response = get(app, guitar_url(path))
    assert response.status == 200
    html = text(response)
    at = alphatab.load(fake_alphatab)
    assert f'<script type="application/octet-stream" id="gp">{b64(SYNTHETIC.read_bytes())}</script>' in html
    assert (f'<script src="{at.href}" integrity="{at.integrity}" crossorigin="anonymous"></script>') in html
    # The header is the sheet viewer's: a ‹ back to the song, the title and the artist's line, then at its right
    # the sheet (none here) and ⋯, which holds the file and the view; no logo line.
    assert '<header class="gp-head">' in html and '<header class="top">' not in html
    assert "<h1>Synthetic Study</h1>" in html
    assert '<span class="by">caracole tests</span>' in html and 'title="guitar-1.gp">Guitar Pro 1</span>' in html
    assert (f'<a class="gp-back" href="/#song={song.id}" aria-label="Back to the song" title="Back to the song">'
            '‹</a>') in html
    assert 'aria-label="Sheet"' not in html  # the song has no sheet viewer
    # No pill floating over the score and no row of tracks under the header: one bar at the foot.
    assert 'id="gp-pill"' not in html and 'id="gp-bar"' not in html and 'class="gp-go"' not in html
    foot = html.split('<div class="gp-foot" id="gp-foot" role="region" aria-label="Player">', 1)[1]
    assert ('<button type="button" class="gp-tool gp-play" id="play" title="Play" disabled><span class="gp-disc">'
            '<svg class="i-play" viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 2.4v11.2c0 .6.7 1 1.2.6l8.8-5.6'
            'a.7.7 0 0 0 0-1.2L5.7 1.8c-.5-.4-1.2 0-1.2.6z"/></svg><svg class="i-pause" viewBox="0 0 16 16" '
            'aria-hidden="true"><rect x="3" y="2" width="3.6" height="12" rx="1"/><rect x="9.4" y="2" width="3.6" '
            'height="12" rx="1"/></svg></span><span class="gp-w">Play</span></button>') in foot
    menu = foot.split('id="gp-more"', 1)[1].split("</details>", 1)[0]
    assert f'<a class="gp-menu-item" id="gp-file" href="/{quote(path)}" download>Download</a>' in menu
    assert 'id="tempo"' in foot and 'title="Tempo"' in foot
    # The page's own script and stylesheet, and the empty stylesheet that keeps alphaTab's shared rules out.
    assert f"<script>{guitar_page.script()}</script>" in html and f"<style>{guitar_page.style()}</style>" in html
    assert f'<style id="alphaTabStyle">{guitar_page.SHARED_STUB}</style>' in html
    # 44 px targets: Play, the tempo and its tool, the tracks and their tool, Back to the start, the view switch.
    for control in ('id="play"', 'id="stop"', 'id="tempo"', 'id="tempo-open"', 'id="tracks"', 'id="tracks-open"',
                    'name="view" value="tab"', 'name="view" value="score"'):
        assert control in html, control


def test_the_foot_is_the_sheets_bar_five_tools_in_order(app, conn, cfg):
    _, path = song_with_gp(conn, cfg)
    html = text(get(app, guitar_url(path)))
    assert 'id="gp-pill"' not in html and 'id="gp-bar"' not in html and 'class="gp-go"' not in html
    start = html.index('<div class="gp-foot" id="gp-foot" role="region" aria-label="Player">')
    assert start > html.index('id="score"')
    foot = html[start:html.index("</div>\n<script", start)]
    # Play, Tempo, Tracks (the chips, and the tool that opens their sheet), View, More: in that order.
    places = [html.index(x) for x in ('id="play"', 'id="tempo-open"', 'id="tracks"', 'id="tracks-open"',
                                      'id="gp-view"', 'id="gp-more"')]
    assert places == sorted(places) and places[0] > start, places
    for word in ("Play", "Tempo", "Tracks", "View", "More"):
        assert foot.count(f'<span class="gp-w">{word}</span>') == 1, word
    assert '<span class="gp-val" id="tempo-val" aria-hidden="true">100%</span>' in foot
    # The slider's word beside it, which names it, and the bpm it comes to with its %.
    assert '<span class="gp-tempo-w" id="tempo-w">Tempo</span>' in foot
    assert 'aria-labelledby="tempo-w"' in foot
    assert '<output id="tempo-now" for="tempo"><span id="tempo-bpm"></span><span id="tempo-pct">100%</span></output>' in foot
    # More: the file, then Back to the start; the view is View's alone.
    more = foot.split('id="gp-more"', 1)[1].split("</details>", 1)[0]
    assert 'id="gp-file"' in more
    stop = '<button type="button" class="gp-menu-item" id="stop" disabled>Back to the start</button>'
    assert more.index('id="gp-file"') < more.index(stop)
    view = foot.split('id="gp-view"', 1)[1].split("</details>", 1)[0]
    assert 'fieldset class="view"' in view and 'fieldset class="view"' not in more
    # Play is named by its word: no aria-label.
    play = foot.split('id="play"', 1)[0].rsplit("<button", 1)[1] + foot.split('id="play"', 1)[1].split(">", 1)[0]
    assert "aria-label" not in play


def test_the_page_s_policy_is_a_sandbox_that_loads_the_bundle_and_nothing_else(app, conn, cfg, fake_alphatab):
    _, path = song_with_gp(conn, cfg)
    at = alphatab.load(fake_alphatab)
    page = guitar_page
    expected = (
        "sandbox allow-scripts allow-downloads; default-src 'none'; "
        f"script-src {at.script_source} {sha_source(page.THEME_HEAD.encode())} {sha_source(page.textab().encode())} "
        f"{sha_source(page.script().encode())}; "
        f"style-src {sha_source(page.style().encode())} {sha_source(page.SHARED_STUB.encode())} {at.font_face}; "
        "img-src data:; font-src data:; worker-src blob:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    )
    response = get(app, guitar_url(path))
    assert header(response, "content-security-policy") == expected
    # No connect-src: the page asks caracole serve for nothing but the bundle.
    assert "connect-src" not in expected and "unsafe" not in expected


def test_the_theme_is_read_in_the_head_by_a_script_its_policy_allows(app, conn, cfg, fake_alphatab):
    _, path = song_with_gp(conn, cfg)
    response = get(app, guitar_url(path))
    html = text(response)
    at = alphatab.load(fake_alphatab)
    # Last in the head, after the stylesheets: the theme set before the body is drawn.
    assert (f'<style id="alphaTabStyle">{guitar_page.SHARED_STUB}</style>\n'
            f"<script>{guitar_page.THEME_HEAD}</script>\n</head>") in html
    assert sha256_source(guitar_page.THEME_HEAD) in guitar_page.policy(at)
    assert sha256_source(guitar_page.THEME_HEAD) in header(response, "content-security-policy")
    # It reads the address's theme alone, light or dark, and touches nothing else.
    assert '"theme"' in guitar_page.THEME_HEAD and "dataset.theme" in guitar_page.THEME_HEAD
    assert "localStorage" not in guitar_page.THEME_HEAD


def test_more_is_settings_text_then_file(app, conn, cfg):
    _, path = song_with_gp(conn, cfg)
    html = text(get(app, guitar_url(path)))
    foot = html.split('<div class="gp-foot" id="gp-foot" role="region" aria-label="Player">', 1)[1]
    more = foot.split('id="gp-more"', 1)[1].split("</details>", 1)[0]
    assert '<section class="gp-settings" id="gp-settings" aria-labelledby="gp-settings-title">' in more
    assert '<h2 id="gp-settings-title">Settings</h2>' in more
    assert ('<button type="button" class="gp-x" id="gp-settings-x" aria-label="Close" title="Close">×</button>'
            in more)
    assert re.findall(r'<h3 class="gp-set-head" id="[^"]+">([^<]+)</h3>', more) == ["Text", "File"]
    assert re.findall(r'<button type="button" id="(smaller|bigger)"', more) == ["smaller", "bigger"]
    assert '>A\u2212<' in more and '>A+<' in more and '<output id="size-now">100%</output>' in more
    assert 'aria-label="Smaller tab"' in more and 'aria-label="Bigger tab"' in more
    assert re.findall(r'id="theme-(\w+)" aria-pressed="(\w+)">(\w+)<', more) == [
        ("auto", "true", "Auto"), ("light", "false", "Light"), ("dark", "false", "Dark")]
    assert more.index("Text</h3>") < more.index('id="smaller"') < more.index("File</h3>") < more.index('id="gp-file"')
    assert more.index('id="gp-file"') < more.index('id="stop"') and 'class="gp-menu"' not in more


BASE_CSS = Path(guitar_page.__file__).resolve().parent.parent / "library_assets" / "base.css"
GUITAR_CSS = Path(guitar_page.__file__).resolve().parent / "guitar.css"


def tokens(block):
    return dict(re.findall(r"(--[\w-]+):\s*([^;]+?)\s*;", block))


def rule(css, selector):
    """The declarations of the first rule ``selector`` opens in ``css`` (no nested braces in it)."""
    return css.split(selector + " {", 1)[1].split("}", 1)[0]


def test_each_theme_holds_base_css_s_palette_whole():
    base = re.sub(r"/\*.*?\*/", "", BASE_CSS.read_text(encoding="utf-8"), flags=re.S)
    light = tokens(rule(base, ":root"))
    dark = tokens(base.split("@media (prefers-color-scheme: dark) {", 1)[1].split("}", 1)[0])
    assert dark and set(dark) <= set(light)
    # The palette is what the dark scheme sets again: the radii and --sp (which an @supports sets) are no colours.
    palette = {name: light[name] for name in dark}
    css = re.sub(r"/\*.*?\*/", "", GUITAR_CSS.read_text(encoding="utf-8"), flags=re.S)
    chosen_light, chosen_dark = rule(css, ':root[data-theme="light"]'), rule(css, ':root[data-theme="dark"]')
    assert tokens(chosen_light) == palette and "color-scheme: light;" in chosen_light
    assert tokens(chosen_dark) == dark and "color-scheme: dark;" in chosen_dark


def test_the_page_links_the_song_s_sheet_viewer(app, conn, cfg):
    song = rendered_song(conn, cfg)
    path = keep_guitar(conn, cfg, song, SYNTHETIC.read_bytes(), name="guitar-2.gp5")
    html = text(get(app, guitar_url(path)))
    assert (f'<a class="gp-icon gp-sheet" href="/{quote("Soda Stereo/De Música Ligera/sheet.html")}" '
            'aria-label="Sheet" title="Sheet">') in html
    assert 'title="guitar-2.gp5">Guitar Pro 2</span>' in html


def test_every_format_alphatab_reads_is_shown_and_a_power_tab_file_is_refused(app, conn, cfg):
    song = add_song(conn, "caracole tests", "Every Format")
    for n, ext in enumerate((".gp3", ".gp4", ".gp5", ".gpx", ".gp"), start=1):
        path = keep_guitar(conn, cfg, song, SYNTHETIC.read_bytes() + bytes([n]), name=f"guitar-{n}{ext}", tab=str(n))
        assert get(app, guitar_url(path)).status == 200, ext
    ptb = keep_guitar(conn, cfg, song, b"ptab", name="guitar-9.ptb", tab="9")
    refused = get(app, guitar_url(ptb))
    assert refused.status == 404 and "Power Tab" in unescape(text(refused))


def test_only_a_guitar_pro_file_caracole_keeps_is_shown(app, conn, cfg):
    song, path = song_with_gp(conn, cfg)
    folder = song_dir(cfg.library_dir, song)
    (folder / "guitar-2.gp").write_bytes(SYNTHETIC.read_bytes())  # put there by hand: no record
    (folder / "info.json").write_text("{}")
    for asked in ("caracole tests/Synthetic Study/guitar-2.gp", "caracole tests/Synthetic Study/info.json",
                  "caracole tests/Synthetic Study/../Synthetic Study/guitar-1.gp", "../" + path, "/" + path,
                  path + "\n", "", "state/caracole.sqlite"):
        response = get(app, guitar_url(asked))
        assert response.status == 404, asked
        assert "Not a Guitar Pro file or a guitar tab in the library." in unescape(text(response))
    assert get(app, "/guitar").status == 404
    assert get(app, guitar_url(path) + "&" + urlencode({"file": path})).status == 404  # one file, not two


def test_a_link_in_place_of_the_file_or_of_its_folder_is_refused(app, conn, cfg, tmp_path):
    song, path = song_with_gp(conn, cfg)
    file = cfg.library_dir / path
    elsewhere = tmp_path / "elsewhere.gp"
    elsewhere.write_bytes(SYNTHETIC.read_bytes())
    file.unlink()
    file.symlink_to(elsewhere)
    response = get(app, guitar_url(path))
    assert response.status == 404 and "is gone from the library" in unescape(text(response))
    # The song's folder a link to another folder, the file in it: still refused.
    file.unlink()
    folder = song_dir(cfg.library_dir, song)
    os.rename(folder, tmp_path / "moved")
    (tmp_path / "moved" / "guitar-1.gp").write_bytes(SYNTHETIC.read_bytes())
    folder.symlink_to(tmp_path / "moved")
    assert get(app, guitar_url(path)).status == 404


def test_a_file_gone_from_the_library_says_so(app, conn, cfg):
    _, path = song_with_gp(conn, cfg)
    (cfg.library_dir / path).unlink()
    response = get(app, guitar_url(path))
    assert response.status == 404 and "is gone from the library" in unescape(text(response))


# --- a text tab -------------------------------------------------------------------------------------------------

TAB = b"e|--0--3--|\nB|--1-----|\nG|--------|\nD|--------|\nA|--------|\nE|--------|\n"


def test_text_tab_files_are_ug_s_tab_and_gametabs_tabs_by_their_versions_kind(conn, cfg):
    song = add_song(conn, "caracole tests", "Synthetic Study")
    keep_text_tab(conn, cfg, song, TAB)
    game2 = keep_text_tab(conn, cfg, song, TAB + b"2", name="gametab-2.txt")
    keep_text_tab(conn, cfg, song, TAB + b"1", name="gametab-1.txt")
    keep_guitar(conn, cfg, song, SYNTHETIC.read_bytes())
    # Names of the right shape under another kind, and other names under the right kinds: none of them.
    other = add_song(conn, "caracole tests", "Other")
    chords = upsert_version(conn, provider="ug", tab_id="7", song_id=other.id, slot="sheet", kind="chords", rating=4,
                            votes=1, version=1, label=None, url="https://tabs.ultimate-guitar.com/tab/7", raw={},
                            now="2026-10-01T00:00:00Z")
    keep_file(conn, cfg.library_dir, song=other, version_id=chords, name="tab.txt", data=TAB, rank=1)
    keep_text_tab(conn, cfg, other, TAB, name="gametab-x.txt")
    keep_text_tab(conn, cfg, other, TAB, name="Tab.txt")
    found = text_tab_files(conn)
    assert [(f.name, f.number, f.label) for f in found] == [
        ("tab.txt", None, "Guitar tab"), ("gametab-1.txt", 1, "Game music tab 1"),
        ("gametab-2.txt", 2, "Game music tab 2")]
    assert [f.path for f in text_tab_files(conn, path=game2)] == [game2]
    assert [f.name for f in text_tab_files(conn, song_id=song.id)] == ["tab.txt", "gametab-1.txt", "gametab-2.txt"]
    assert text_tab_files(conn, path="nowhere/tab.txt") == [] and text_tab_files(conn, song_id=song.id + 99) == []


def test_a_text_tab_s_page_holds_its_bytes_and_says_what_it_is(app, conn, cfg, fake_alphatab):
    song = add_song(conn, "caracole tests", "Synthetic Study")
    path = keep_text_tab(conn, cfg, song, TAB)
    response = get(app, guitar_url(path))
    html = text(response)
    assert response.status == 200
    assert f'<script type="application/octet-stream" id="gp" data-kind="text">{b64(TAB)}</script>' in html
    assert 'title="tab.txt">Guitar tab</span>' in html and "<title>Synthetic Study · Guitar tab" in html
    assert f'<a class="gp-menu-item" id="gp-file" href="/{quote(path)}">Text</a>' in html and ">Download<" not in html
    assert "Turn on JavaScript to hear the tab, or open it as text." in html
    at = alphatab.load(fake_alphatab)
    tail = (f'<script src="{at.href}" integrity="{at.integrity}" crossorigin="anonymous"></script>\n'
            f"<script>{guitar_page.textab()}</script>\n<script>{guitar_page.script()}</script>\n</body>\n</html>\n")
    assert html.endswith(tail)
    assert header(response, "content-security-policy").startswith("sandbox allow-scripts allow-downloads; ")
    game = keep_text_tab(conn, cfg, song, TAB + b"3", name="gametab-3.txt")
    assert 'title="gametab-3.txt">Game music tab 3</span>' in text(get(app, guitar_url(game)))


def test_a_text_tab_s_page_carries_the_tempo_its_song_s_sheet_states(app, conn, cfg, tmp_path):
    song = add_song(conn, "caracole tests", "Timed")
    path = keep_text_tab(conn, cfg, song, TAB)
    folder = song_dir(cfg.library_dir, song)
    gp_tag = '<script type="application/octet-stream" id="gp" data-kind="text"'

    def tag():
        response = get(app, guitar_url(path))
        assert response.status == 200
        html = text(response)
        return html[html.index(gp_tag):].split(">", 1)[0] + ">"

    assert tag() == gp_tag + ">"  # no sheet: no tempo
    # The auto sheet's head says the heard tempo.
    (folder / "sheet (auto).txt").write_text("{title: Timed}\n{comment: auto}\nTempo: 96 bpm\n[C]la\n", "utf-8")
    assert tag() == gp_tag + ' data-tempo="96">'
    # The human sheet first, when it states one; one that states none, or one out of range, gives way to the auto one.
    (folder / "sheet.txt").write_text("{title: Timed}\n[G]la\n", encoding="utf-8")
    assert tag() == gp_tag + ' data-tempo="96">'
    (folder / "sheet.txt").write_text("{title: Timed}\nTempo: 500\n[G]la\n", encoding="utf-8")
    assert tag() == gp_tag + ' data-tempo="96">'
    (folder / "sheet.txt").write_text("{title: Timed}\ntempo = 120\n[G]la\n", encoding="utf-8")
    assert tag() == gp_tag + ' data-tempo="120">'
    # A sheet that can't be read is none, never an error: not UTF-8, a link, a folder.
    (folder / "sheet.txt").write_bytes(b"Tempo: 120\n\xff\n")
    assert tag() == gp_tag + ' data-tempo="96">'
    (folder / "sheet.txt").unlink()
    (tmp_path / "elsewhere.txt").write_text("Tempo: 140\n", encoding="utf-8")
    (folder / "sheet.txt").symlink_to(tmp_path / "elsewhere.txt")
    assert tag() == gp_tag + ' data-tempo="96">'
    (folder / "sheet (auto).txt").unlink()
    (folder / "sheet (auto).txt").mkdir()
    assert tag() == gp_tag + ">"


def test_a_guitar_pro_file_s_page_carries_no_tempo_whatever_the_sheet_says(app, conn, cfg):
    song, path = song_with_gp(conn, cfg)
    (song_dir(cfg.library_dir, song) / "sheet.txt").write_text("Tempo: 120 bpm\n[C]la\n", encoding="utf-8")
    assert '<script type="application/octet-stream" id="gp">' in text(get(app, guitar_url(path)))


def test_build_page_marks_a_tempo_on_the_bytes_and_is_the_same_page_without_one(fake_alphatab):
    at = alphatab.load(fake_alphatab)
    kw = dict(title="T", artist="A", song_id=1, path="A/T/tab.txt", label="Guitar tab", data=TAB, at=at, kind="text")
    plain = guitar_page.build_page(**kw)
    assert guitar_page.build_page(**kw, tempo=None) == plain
    timed = guitar_page.build_page(**kw, tempo=132)
    assert timed == plain.replace('id="gp" data-kind="text">', 'id="gp" data-kind="text" data-tempo="132">')
    gp = guitar_page.build_page(**{**kw, "kind": "gp"}, tempo=80)
    assert '<script type="application/octet-stream" id="gp" data-tempo="80">' in gp


def test_a_guitar_pro_page_carries_the_same_scripts_and_keeps_its_words(app, conn, cfg):
    _, path = song_with_gp(conn, cfg)
    html = text(get(app, guitar_url(path)))
    assert '<script type="application/octet-stream" id="gp">' in html and "data-kind" not in html.split("<script>")[0]
    assert f"<script>{guitar_page.textab()}</script>\n<script>{guitar_page.script()}</script>" in html
    assert " download>Download<" in html and "Turn on JavaScript to see and hear the tab, or download the file." in html


def test_a_text_tab_past_512_kib_is_too_large_and_one_at_it_is_shown(app, conn, cfg):
    song = add_song(conn, "caracole tests", "Long")
    path = keep_text_tab(conn, cfg, song, TAB)
    (cfg.library_dir / path).write_bytes(b"-" * (512 * 1024))
    assert get(app, guitar_url(path)).status == 200
    (cfg.library_dir / path).write_bytes(b"-" * (512 * 1024 + 1))
    assert get(app, guitar_url(path)).status == 413


def test_a_text_tab_gone_or_a_link_in_its_place_says_so(app, conn, cfg, tmp_path):
    song = add_song(conn, "caracole tests", "Gone")
    path = keep_text_tab(conn, cfg, song, TAB)
    (cfg.library_dir / path).unlink()
    response = get(app, guitar_url(path))
    assert response.status == 404
    assert "That tab is gone from the library. Tonight's run fetches it again." in unescape(text(response))
    (tmp_path / "elsewhere.txt").write_bytes(TAB)
    (cfg.library_dir / path).symlink_to(tmp_path / "elsewhere.txt")
    assert get(app, guitar_url(path)).status == 404


def test_a_text_file_caracole_keeps_as_no_tab_is_refused_in_the_shared_words(app, conn, cfg):
    song = add_song(conn, "caracole tests", "Other")
    path = keep_text_tab(conn, cfg, song, TAB)
    folder = song_dir(cfg.library_dir, song)
    (folder / "gametab-9.txt").write_bytes(TAB)  # by hand: no record
    (folder / "lyrics.txt").write_text("la la")
    for asked in (path.replace("tab.txt", "gametab-9.txt"), path.replace("tab.txt", "lyrics.txt"), path + "\n"):
        response = get(app, guitar_url(asked))
        assert response.status == 404 and "Not a tab file" in unescape(text(response))
        assert "Not a Guitar Pro file or a guitar tab in the library." in unescape(text(response))


def test_without_alphatab_a_text_tab_is_its_text_and_a_guitar_pro_file_still_says_so(cfg, conn):
    plain = WebApp(cfg, JobQueue(Recorder()), allowed=ALLOWED, csrf="tok")
    song = add_song(conn, "caracole tests", "Ñandú Study")
    tab = keep_text_tab(conn, cfg, song, TAB)
    response = get(plain, guitar_url(tab))
    assert response.status == 303 and header(response, "location") == "/" + quote(tab)
    assert get(plain, header(response, "location")).status == 200
    gp = keep_guitar(conn, cfg, song, SYNTHETIC.read_bytes())
    assert get(plain, guitar_url(gp)).status == 503 and get(plain, guitar_url("nowhere/tab.txt")).status == 503


# --- the links to it --------------------------------------------------------------------------------------------


def test_the_served_library_page_gives_each_guitar_pro_file_its_page(conn, cfg, tmp_path):
    from datetime import UTC, datetime

    song, path = song_with_gp(conn, cfg)
    keep_guitar(conn, cfg, song, b"ptab", name="guitar-2.ptb", tab="13")
    (song_dir(cfg.library_dir, song) / "guitar-3.gp5").write_bytes(b"by hand")  # not kept: a file like any
    now = datetime(2026, 10, 21, tzinfo=UTC)
    for guitar in (True, False):
        html = build_library_page(conn, cfg, Overrides(), now, controls=WebControls("tok", guitar=guitar))
        data = json.loads(re.search(r'<script type="application/json" id="songs">(.*?)</script>', html, re.S)[1])
        assert data["server"]["guitar"] is guitar
        files = {f["name"]: f for f in data["songs"][0]["files"]}
        assert files["guitar-1.gp"]["guitarPage"] == "guitar?" + urlencode({"file": path})
        assert "guitarPage" not in files["guitar-2.ptb"] and "guitarPage" not in files["guitar-3.gp5"]
    # The page opened as a file has the same data, and no server to open it: its script lists the file alone.
    html = build_library_page(conn, cfg, Overrides(), now)
    assert '"server"' not in html


def test_the_library_page_served_says_where_the_alphatab_is(app, conn, cfg):
    song_with_gp(conn, cfg)
    html = text(get(app, "/"))
    assert '"guitar":true' in html
    plain = WebApp(cfg, JobQueue(Recorder()), allowed=ALLOWED, csrf="tok")
    assert '"guitar":false' in text(get(plain, "/"))


def test_each_viewer_of_a_song_with_a_guitar_pro_file_names_it(conn, cfg):
    song = rendered_song(conn, cfg)
    sheet = song_dir(cfg.library_dir, song) / "sheet.html"
    assert 'id="guitar-row"' not in sheet.read_text() and '"guitar":' not in sheet.read_text()  # no such data key
    keep_guitar(conn, cfg, song, SYNTHETIC.read_bytes(), name="guitar-1.gpx")
    keep_guitar(conn, cfg, song, b"ptab", name="guitar-2.ptb", tab="13")
    from helpers.rendered import fake_chordpro

    render_all(conn, cfg, Overrides(), runner=fake_chordpro)
    page = sheet.read_text()
    assert 'id="guitar-row"' not in page and '"guitar":["guitar-1.gpx"]' in page  # linked by the version list
    assert get_song(conn, song.id).id == song.id


def test_the_files_line_names_no_library_but_the_tab_title_does(fake_alphatab):
    # The head's second line is the artist and the file alone, one "·" between them and none left hanging; a server
    # started with --label says which library in the tab's title (and its icon), never on that line.
    from caracole.library_name import LibraryName

    at = alphatab.load(fake_alphatab)
    named = LibraryName("Tabs", "Demo")
    html = guitar_page.build_page(title="Song", artist="Band", song_id=1, path="Band/Song/guitar-1.gp",
                                  label="Guitar Pro 1", data=b"x", at=at, library_name=named)
    sub = re.search(r'<p class="gp-sub">(.*?)</p>', html).group(1)
    assert sub == ('<span class="by">Band</span><span class="sep" aria-hidden="true">·</span>'
                   '<span class="file" title="guitar-1.gp">Guitar Pro 1</span>')
    assert "libname" not in html.split("</header>")[0].split("<body>")[1]
    assert f"<title>{escape(named.title('Song · Guitar Pro 1'))}</title>" in html
    # The head holds no menu (More is in the bar), and with no sheet no actions at all.
    assert "<details" not in html.split("</header>")[0]
    assert 'class="gp-acts"' not in html
    with_sheet = guitar_page.build_page(title="Song", artist="Band", song_id=1, path="Band/Song/guitar-1.gp",
                                        label="Guitar Pro 1", data=b"x", at=at, sheet="Band/Song/sheet.html")
    head = with_sheet.split("</header>")[0]
    assert '<nav class="gp-acts" aria-label="This song">' in head and 'class="gp-icon gp-sheet"' in head
    # No artist: the file alone, no "·".
    alone = guitar_page.build_page(title="Song", artist="", song_id=1, path="Band/Song/guitar-1.gp",
                                   label="Guitar Pro 1", data=b"x", at=at)
    assert re.search(r'<p class="gp-sub">(.*?)</p>', alone).group(1) == (
        '<span class="file" title="guitar-1.gp">Guitar Pro 1</span>')
