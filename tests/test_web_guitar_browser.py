"""caracole serve's Guitar Pro page in Chromium, with the real alphaTab (``CARACOLE_ALPHATAB_DIR``, which both dev
shells set) and the synthetic score (helpers/guitar.py): it opens on the guitar's track, breaks no rule of its
policy, loads nothing but alphaTab's bundle, mutes the tracks one by one (by mouse or keyboard), plays on a click,
reads a text tab, keeps its choices in the address; the library page's link opens it.

The Guitar Pro 3, 5 and GPX files of real songs were checked by hand against a library of copies (alphaTab reads
them all); no real song's tab is a fixture in this public repository."""

import base64
import hashlib
import json
import threading
from dataclasses import replace
from urllib.parse import parse_qs, quote, urlencode, urlsplit

import pytest
from helpers import cards
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.guitar import SYNTHETIC, SYNTHETIC_TEX, alphatab_dir, export_alphatex, keep_guitar, keep_text_tab
from helpers.textab import fixture

from caracole.web import alphatab
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

from conftest import add_song

pytestmark = CHROMIUM_MARKS

# Every policy violation and every request the page makes, noted from its first moment.
WATCH = """window.caracoleViolations = [];
document.addEventListener("securitypolicyviolation", (e) => window.caracoleViolations.push(
  e.effectiveDirective + " " + e.blockedURI + " " + (e.sample || "")), true);"""
RENDERED = "Number(document.documentElement.dataset.rendered) >= 1 && !!document.querySelector('#score canvas')"


def serving(cfg, conn, data, artist="caracole tests"):
    """caracole serve on a socket, with alphaTab and a song by ``artist`` whose Guitar Pro file is ``data``: it, its
    base address and the address of its Guitar Pro page (the caller shuts the server down)."""
    cfg = replace(cfg, alphatab_dir=alphatab_dir())
    song = add_song(conn, artist, "Synthetic Study")
    path = keep_guitar(conn, cfg, song, data)
    app = WebApp(cfg, JobQueue(lambda args, emit: 0), allowed=allowed_hosts("127.0.0.1"), csrf="tok")
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}/"
    return server, base, base + "guitar?" + urlencode({"file": path})


def serving_text(cfg, conn, data, name="tab.txt", title="Synthetic Study"):
    """As ``serving``, the song's text tab ``name`` holding ``data``."""
    cfg = replace(cfg, alphatab_dir=alphatab_dir())
    song = add_song(conn, "caracole tests", title)
    path = keep_text_tab(conn, cfg, song, data, name=name)
    app = WebApp(cfg, JobQueue(lambda args, emit: 0), allowed=allowed_hosts("127.0.0.1"), csrf="tok")
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}/"
    return server, base, base + "guitar?" + urlencode({"file": path})


@pytest.fixture
def served(cfg, conn):
    """caracole serve on a socket, with alphaTab and a song whose Guitar Pro file is the synthetic score; the address
    of its Guitar Pro page."""
    server, base, url = serving(cfg, conn, SYNTHETIC.read_bytes())
    yield base, url
    server.shutdown()
    server.server_close()


def opened(tmp_path, url, **size):
    try:
        page = Browser(tmp_path / "chrome", **size)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    page.send("Network.enable")
    page.send("Page.addScriptToEvaluateOnNewDocument", source=WATCH)
    page.open(url)
    return page


def requests(page):
    return [e["params"]["request"]["url"] for e in page.events if e.get("method") == "Network.requestWillBeSent"]


def test_the_page_draws_the_guitar_s_track_within_its_policy_and_loads_the_bundle_alone(served, tmp_path):
    base, url = served
    page = opened(tmp_path, url)
    try:
        assert page.wait(RENDERED, 30), page.js("document.getElementById('gp-status').textContent")
        assert page.js("document.getElementById('gp-status').classList.contains('failed')") is False
        # The lead guitar, not the vocals before it, though a Guitar Pro 3 file writes them as a tab too.
        assert page.js("document.documentElement.dataset.track") == "1"
        assert page.js("window.caracoleGuitar.tracks.map((t) => t.name)") == ["Lead guitar"]
        assert page.wait("document.documentElement.dataset.player === 'ready'", 30)
        assert page.js("window.caracoleViolations") == []
        at = alphatab.load(alphatab_dir())
        # The page, the bundle by its address and the worker made from it: nothing else, from nowhere else.
        asked = [u for u in requests(page) if not u.startswith("data:")]
        assert asked[:2] == [url, base.rstrip("/") + at.href]
        assert all(u.startswith("blob:null/") for u in asked[2:]) and len(asked) <= 4, asked
        # The stylesheet alphaTab added for its font is the one the policy allows by its hash: an alphaTab whose
        # stylesheet differs fails here (web/alphatab.py's font_face).
        styles = page.js("[...document.querySelectorAll('style')].map((s) => s.textContent)")
        added = [s for s in styles if "@font-face" in s]
        assert len(added) == 1
        assert "'sha256-" + base64.b64encode(hashlib.sha256(added[0].encode()).digest()).decode() + "'" == at.font_face
        # Its own shared stylesheet it never added: the page's empty one stands in for it.
        assert page.js("!!document.getElementById('alphaTabStyleShared')") is False
    finally:
        page.close()


TRACKS = "[...document.querySelectorAll('#tracks .track')]"
VOCALS = "Vocals, the melody written as a tab"
SHOW = "#tracks .track:nth-child({n}) .show"
MUTE = "#tracks .track:nth-child({n}) .mute"
# Every call to changeTrackMute, noted: the tracks' indexes and whether muted.
SPY_MUTE = """(() => { const api = window.caracoleGuitar; const real = api.changeTrackMute.bind(api);
  window.mutes = []; api.changeTrackMute = (tracks, muted) => {
    window.mutes.push([tracks.map((t) => t.index), muted]); return real(tracks, muted); }; })()"""


def pressed(page, selector):
    return page.js(f"[...document.querySelectorAll({selector!r})].map((b) => b.getAttribute('aria-pressed'))")


def accessible_names(page, selector):
    """What a screen reader names each element ``selector`` finds."""
    root = page.send("DOM.getDocument")["root"]["nodeId"]
    names = []
    for node in page.send("DOM.querySelectorAll", nodeId=root, selector=selector)["nodeIds"]:
        tree = page.send("Accessibility.getPartialAXTree", nodeId=node, fetchRelatives=False)["nodes"]
        names.append(tree[0]["name"]["value"])
    return names


def test_each_track_mutes_on_its_own_whichever_is_shown(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url)
    try:
        assert page.wait(RENDERED, 30)
        page.js(SPY_MUTE)
        labels = page.js(f"{TRACKS}.map((t) => t.querySelector('.mute').getAttribute('aria-label'))")
        assert labels == ["Mute " + VOCALS, "Mute Lead guitar", "Mute Bass", "Mute Keys", "Mute Drums"]
        assert pressed(page, "#tracks .mute") == ["false"] * 5
        page.click(MUTE.format(n=3))  # the bass, not shown
        assert page.wait("window.mutes.length === 1")
        assert page.js("window.mutes") == [[[2], True]]
        assert pressed(page, "#tracks .mute") == ["false", "false", "true", "false", "false"]
        assert page.js("window.caracoleGuitar.score.tracks.map((t) => t.playbackInfo.isMute)") == [
            False, False, True, False, False]
        assert page.js("document.querySelector('#tracks .track:nth-child(3)').classList.contains('muted')") is True
        assert page.js("document.documentElement.dataset.track") == "1"  # muting shows nothing else
        # Showing the bass keeps it muted, and the sound alphaTab loads again is told so.
        page.click(SHOW.format(n=3))
        assert page.wait("Number(document.documentElement.dataset.rendered) >= 2", 30)
        assert pressed(page, "#tracks .mute") == ["false", "false", "true", "false", "false"]
        assert page.js("window.caracoleGuitar.score.tracks[2].playbackInfo.isMute") is True
        assert all(call == [[2], True] for call in page.js("window.mutes"))
        # Unmuted again with a tap.
        page.click(MUTE.format(n=3))
        assert page.wait("window.mutes.at(-1)[1] === false")
        assert page.js("window.mutes.at(-1)") == [[2], False]
        assert pressed(page, "#tracks .mute") == ["false"] * 5
    finally:
        page.close()


def test_the_tracks_work_from_the_keyboard(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url)
    try:
        assert page.wait(RENDERED, 30)
        page.js(SPY_MUTE)
        page.js(f"document.querySelector({SHOW.format(n=3)!r}).focus()")
        page.press("Enter")
        assert page.wait("document.documentElement.dataset.track === '2'")
        page.js(f"document.querySelector({MUTE.format(n=2)!r}).focus()")
        page.press("Enter")
        assert page.wait("window.mutes.length === 1")
        assert pressed(page, "#tracks .mute") == ["false", "true", "false", "false", "false"]
        # Every track's buttons are in the order Tab goes through.
        assert page.js("[...document.querySelectorAll('#tracks button')].every((b) => b.tabIndex === 0)") is True
    finally:
        page.close()


def test_play_starts_on_a_click_and_stop_stops(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url)
    try:
        assert page.wait("document.documentElement.dataset.player === 'ready' && !document.getElementById('play')"
                         ".disabled", 30)
        page.click("#play")
        assert page.wait("document.documentElement.dataset.player === 'playing'", 15)
        assert page.wait("window.caracoleGuitar.timePosition > 0", 15)
        # Play's word and its title say what a press does: Pause while it plays.
        assert page.js("document.querySelector('#play .gp-w').textContent") == "Pause"
        assert page.js("document.getElementById('play').title") == "Pause"
        assert accessible_names(page, "#play") == ["Pause"]
        assert page.js("getComputedStyle(document.querySelector('#play .i-pause')).display") != "none"
        assert page.js("getComputedStyle(document.querySelector('#play .i-play')).display") == "none"
        # Back to the start is in More, which it closes.
        page.click("#gp-more > summary")
        page.click("#stop")
        assert page.wait("document.documentElement.dataset.player === 'paused'", 15)
        assert page.js("document.getElementById('gp-more').open") is False
        assert page.js("document.querySelector('#play .gp-w').textContent") == "Play"
        assert accessible_names(page, "#play") == ["Play"]
        assert page.js("getComputedStyle(document.querySelector('#play .i-play')).display") != "none"
        assert page.js("window.caracoleViolations") == []
        # The tempo: 50 to 125 %, alphaTab's playbackSpeed.
        page.js("(() => { const t = document.getElementById('tempo'); t.value = '75';"
                " t.dispatchEvent(new Event('input')); })()")
        assert page.js("window.caracoleGuitar.playbackSpeed") == 0.75
        assert page.js("document.getElementById('tempo-now').textContent") == "72 bpm · 75%"
    finally:
        page.close()


MUTED = """\\title "Muted in the file"
\\tempo 96
.
\\track "Lead guitar"
\\staff {score tabs}
\\tuning e4 b3 g3 d3 a2 e2
\\instrument 27
:4 0.1 2.1 3.1 0.1 | 3.2 1.2 0.2 1.2 |
\\track "Guide" { mute }
\\staff {score tabs}
\\tuning e4 b3 g3 d3 a2 e2
\\instrument 27
:4 0.1 2.1 3.1 0.1 | 3.2 1.2 0.2 1.2 |
"""


def served_from_tex(cfg, conn, tmp_path, tex, artist="caracole tests"):
    """caracole serve with the Guitar Pro file alphaTab writes of ``tex``, a song by ``artist``: the server, and the
    page's address."""
    try:
        maker = Browser(tmp_path / "maker")
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    try:
        data = export_alphatex(maker, tex)
    finally:
        maker.close()
    server, _, url = serving(cfg, conn, data, artist=artist)
    return server, url


def test_a_track_the_file_saves_muted_is_shown_unmuted_for_the_page_mutes_nothing_of_itself(cfg, conn, tmp_path):
    """alphaTab never applies a track's saved mute to the synthesizer, so showing it would be a lie."""
    server, url = served_from_tex(cfg, conn, tmp_path, MUTED)
    try:
        page = opened(tmp_path, url, width=1280, height=800)
        try:
            assert page.wait(RENDERED, 30)
            assert page.js("window.caracoleGuitar.score.tracks.map((t) => t.playbackInfo.isMute)") == [False, True]
            assert page.js("document.querySelectorAll('#tracks .track.muted, #tracks-sheet .muted').length") == 0
            assert pressed(page, "#tracks .mute, #tracks-sheet .mute") == ["false"] * 4
            # The first tap mutes it, as it does any track.
            page.js(SPY_MUTE)
            page.js("document.querySelector('#tracks .track:nth-child(2) .mute').click()")
            assert page.wait("window.mutes.length === 1", 5)
            assert page.js("window.mutes") == [[[1], True]]
            assert pressed(page, "#tracks .mute, #tracks-sheet .mute") == ["false", "true", "false", "true"]
        finally:
            page.close()
    finally:
        server.shutdown()
        server.server_close()


def test_the_served_library_page_opens_it(served, tmp_path):
    base, url = served
    page = opened(tmp_path, base)
    try:
        assert page.wait("!!document.querySelector('.line-more')", 15)
        card = cards.open_card(page, "#list .line")
        opener = f"document.querySelector('{card} .tile-guitar a.tile-open')"  # the card's Guitar Pro tile
        assert page.wait(f"!!{opener}")
        assert page.js(f"{opener}.href") == url
        assert "#" not in page.js(f"{opener}.href")  # from the library: Auto and 100 %
        page.click(f"{card} .tile-guitar > button.tile-more")  # its drawer: its download
        assert page.js(f"[...document.querySelectorAll('{card} .drawer a.dl')].some((a) => "
                       "a.getAttribute('href').endsWith('guitar-1.gp'))")
        page.js(f"{opener}.click()")
        assert page.wait("location.pathname === '/guitar'", 15)
        assert page.wait(RENDERED, 30)
    finally:
        page.close()


def test_the_served_sheet_viewer_offers_the_guitar_pro_tab_in_its_version_list(cfg, conn, tmp_path):
    from helpers.rendered import fake_chordpro, rendered_song

    from caracole.overrides import Overrides
    from caracole.render import render_all

    cfg = replace(cfg, alphatab_dir=alphatab_dir())
    song = rendered_song(conn, cfg)
    path = keep_guitar(conn, cfg, song, SYNTHETIC.read_bytes(), name="guitar-1.gp5")
    render_all(conn, cfg, Overrides(), runner=fake_chordpro)
    app = WebApp(cfg, JobQueue(lambda args, emit: 0), allowed=allowed_hosts("127.0.0.1"), csrf="tok")
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}/"
    page = opened(tmp_path, base + "Soda%20Stereo/De%20M%C3%BAsica%20Ligera/sheet.html")
    try:
        assert page.js("document.getElementById('guitar-row')") is None  # the version list's alone
        page.js("document.getElementById('theme-dark').click()")  # Dark, chosen on the sheet
        page.js("document.getElementById('awake-up').click()")  # and the screen kept on 15 minutes, not 10
        page.click("#ver-now")
        page.click("section.kind-group[data-kind='guitar'] .kind-head")  # its tile opened
        link = "document.querySelector('section.kind-group[data-kind=\"guitar\"] a')"
        assert page.wait(f"{link} && {link}.offsetParent !== null")
        assert "in the browser" in page.js(f"{link}.textContent")
        assert page.js(f"{link}.href") == base + "guitar?file=" + quote(path, safe="") + "#theme=dark&awake=15"
        page.js(f"{link}.click()")
        assert page.wait("location.pathname === '/guitar'", 15)
        assert page.wait(RENDERED, 30)
        # The tab in the sheet's theme, and its Sheet icon carrying the sheet's choices back (theme and awake).
        assert page.js("document.documentElement.dataset.theme") == "dark"
        assert page.js(SHEET_HREF).endswith("#theme=dark&awake=15")
        assert page.js("window.caracoleViolations") == []
        page.js("window.caracoleLeft = true; document.querySelector('a.gp-sheet').click()")
        assert page.wait("window.caracoleLeft === undefined && location.pathname.endsWith('/sheet.html')", 15)
        assert page.wait("document.documentElement.dataset.theme === 'dark'", 5)
        assert page.wait("window.caracoleScreen && window.caracoleScreen.minutes() === 15", 5)
    finally:
        page.close()
        server.shutdown()
        server.server_close()


def test_the_fixture_is_what_alphatab_makes_of_its_alphatex(tmp_path):
    try:
        page = Browser(tmp_path / "chrome")
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    try:
        assert export_alphatex(page, SYNTHETIC_TEX.read_text(encoding="utf-8")) == SYNTHETIC.read_bytes()
    finally:
        page.close()


# --- a text tab ------------------------------------------------------------------------------------------------------

WRITTEN = "document.getElementById('as-written')"


def test_a_text_tab_is_converted_drawn_and_played_with_the_tab_as_written_beneath(cfg, conn, tmp_path):
    data = fixture("gt-rhythm.txt").encode() + b"caf\xe9 </script><b>x</b>\n"  # a Latin-1 byte, markup
    server, base, url = serving_text(cfg, conn, data, name="gametab-1.txt")
    page = opened(tmp_path, url)
    try:
        assert page.wait(RENDERED, 30), page.js("document.getElementById('gp-status').textContent")
        assert json.loads(page.js("document.documentElement.dataset.textab")) == {
            "beats": 26, "blocks": 2, "timed": 2, "spaced": 0, "skipped": 0}
        assert page.js("window.caracoleGuitar.score.tracks.map((t) => t.name)") == ["Guitar"]
        assert page.js("window.caracoleGuitar.score.title") == "Synthetic Study"
        assert page.js("window.caracoleGuitar.score.masterBars.length") == 3
        assert page.js("document.getElementById('tracks').hidden") is True  # one track: no buttons
        assert page.js(f"{WRITTEN}.open") is False
        assert page.js(f"{WRITTEN}.querySelector('summary').textContent") == "The tab as written"
        assert page.js(f"{WRITTEN}.querySelector('pre').textContent") == data.decode("utf-8", errors="replace")
        assert page.js(f"{WRITTEN}.querySelector('pre').children.length") == 0  # text, never markup
        assert page.js(f"{WRITTEN}.previousElementSibling.id") == "score"
        assert page.js("document.getElementById('gp-note')") is None  # timed: no even-eighths line
        assert page.js("document.querySelector('.gp-sub .file').textContent") == "Game music tab 1"
        assert page.js("window.caracoleViolations") == []
        asked = [u for u in requests(page) if not u.startswith("data:")]
        assert asked[:2] == [url, base.rstrip("/") + alphatab.load(alphatab_dir()).href]
        assert all(u.startswith("blob:null/") for u in asked[2:])
        assert page.wait("document.documentElement.dataset.player === 'ready'", 30)
        page.click("#play")
        assert page.wait("document.documentElement.dataset.player === 'playing'", 30)
        page.click("#gp-more > summary")
        page.click("#stop")
        assert page.wait("document.documentElement.dataset.player !== 'playing'", 30)
        assert page.js("document.getElementById('gp-more').open") is False
        # The tempo and the view switch are the Guitar Pro page's own: a view's change draws it again.
        page.click("#gp-view > summary")
        page.click(".view label:nth-of-type(1)")
        assert page.wait("Number(document.documentElement.dataset.rendered) >= 2", 30)
    finally:
        page.close()
        server.shutdown()
        server.server_close()


def test_a_file_with_nothing_readable_shows_it_as_written_and_no_score(cfg, conn, tmp_path):
    server, _, url = serving_text(cfg, conn, fixture("nothing.txt").encode())
    page = opened(tmp_path, url)
    try:
        assert page.wait("document.documentElement.dataset.player === 'none'", 30)
        assert page.js("document.getElementById('gp-status').textContent") == \
            "No tab in this file the player can read: it is below, as written."
        assert page.js(f"{WRITTEN}.open") is True and page.js("document.querySelector('#score canvas')") is None
        assert page.js("document.getElementById('play').disabled") is True
        assert page.js("window.caracoleGuitar === undefined") is True
        assert page.js("document.getElementById('gp-note')") is None and page.js("window.caracoleViolations") == []
    finally:
        page.close()
        server.shutdown()
        server.server_close()


# The converter stood in for by one that reads garbage: what alphaTab refuses though notes were read.
REFUSED = """Object.defineProperty(window, "caracoleTextab", { configurable: false, set() {}, get() {
  return { convert: () => ({ tex: "garbage ( ) here", beats: 3, blocks: 1, timed: 0, skipped: 0 }) }; } });"""


def test_a_tab_alphatab_refuses_says_so_and_shows_it_as_written(cfg, conn, tmp_path):  # Review Focus 5
    server, _, url = serving_text(cfg, conn, fixture("ug-bars.txt").encode())
    try:
        page = Browser(tmp_path / "chrome")
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    try:
        page.send("Page.addScriptToEvaluateOnNewDocument", source=REFUSED)
        page.open(url)
        assert page.wait("document.documentElement.dataset.player === 'none'", 30)
        assert page.js("document.getElementById('gp-status').textContent") == \
            "Couldn't read this tab: it is below, as written."
        assert page.js("document.getElementById('gp-status').classList.contains('failed')") is True
        assert page.js(f"{WRITTEN}.open") is True and page.js("document.getElementById('play').disabled") is True
        assert page.js("document.querySelector('#score canvas')") is None
    finally:
        page.close()
        server.shutdown()
        server.server_close()


def test_a_tab_that_states_no_tempo_plays_at_the_one_its_songs_sheet_states(cfg, conn, tmp_path):
    # guitar_routes.song_tempo puts it on #gp (data-tempo); guitar.js hands it to textab.js, which writes \tempo.
    server, _, url = serving_text(cfg, conn, fixture("ug-bars.txt").encode())
    path = parse_qs(urlsplit(url).query)["file"][0]
    (cfg.library_dir / path).parent.joinpath("sheet (auto).txt").write_text("Tempo: 132 bpm\n[G]la\n", encoding="utf-8")
    page = opened(tmp_path, url)
    try:
        assert page.wait(RENDERED, 30)
        assert page.js("document.getElementById('gp').dataset.tempo") == "132"
        assert page.js("window.caracoleGuitar.score.tempo") == 132
    finally:
        page.close()
        server.shutdown()
        server.server_close()


# A browser that restores a form's values on a reload (Firefox does, a range input's among them): the slider already
# at 60 % when the page's script first reads it.
RESTORED = """new MutationObserver((changes, watch) => {
  const slider = document.getElementById("tempo");
  if (slider) { slider.value = "60"; watch.disconnect(); }
}).observe(document, { childList: true, subtree: true });"""


def test_a_slider_the_browser_restored_is_the_speed_it_plays_at(served, tmp_path):
    _, url = served
    try:
        page = Browser(tmp_path / "chrome")
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    try:
        page.send("Page.addScriptToEvaluateOnNewDocument", source=RESTORED)
        page.open(url)
        assert page.wait(RENDERED + " && document.documentElement.dataset.player === 'ready'", 30)
        assert page.js("document.getElementById('tempo').value") == "60"
        assert page.js("document.getElementById('tempo-val').textContent") == "60%"
        assert page.js("window.caracoleGuitar.playbackSpeed") == 0.6
    finally:
        page.close()


# --- Settings, in More: the tab's size and the theme, kept in the page's address ---------------------------------

SCALE = "window.caracoleGuitar.settings.display.scale"
SIZE_NOW = "document.getElementById('size-now').textContent"
DRAWN = "Number(document.documentElement.dataset.rendered)"


def reload(page):
    page.js("window.caracoleLeft = true")
    page.send("Page.reload")
    assert page.wait("window.caracoleLeft === undefined && document.readyState === 'complete'", 15)


def redrawn_after(page, before):
    """Whether the score was drawn again after ``before`` drawings, its bounds known."""
    return page.wait(f"{DRAWN} > {before} && window.caracoleGuitar.renderer.boundsLookup.isFinished", 30)


def pressed_theme(page):
    return pressed(page, "#theme button")


SHEET_HREF = "document.querySelector('a.gp-sheet').getAttribute('href')"


def test_the_address_keeps_the_choices_across_a_reload_and_ignores_what_it_doesnt_know(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url + "#theme=blue&size=130&awake=15", width=1280, height=800)
    try:
        assert page.wait(RENDERED, 30)  # Review Focus 1: no error, Auto and 100 %
        assert page.js("document.documentElement.hasAttribute('data-theme')") is False
        assert page.js(SIZE_NOW) == "100%" and page.js(SCALE) == 1
        assert pressed_theme(page) == ["true", "false", "false"]
        length = page.js("history.length")
        page.click("#gp-more > summary")
        before = page.js(DRAWN)
        page.click("#bigger")
        # What it doesn't own is kept; its own bad members are gone.
        assert page.js("location.hash") == "#awake=15&size=125"
        assert redrawn_after(page, before)
        page.click("#theme-dark")
        assert page.js("location.hash") == "#awake=15&size=125&theme=dark"
        assert page.js("history.length") == length  # written in place, no history step
        reload(page)
        assert page.wait(RENDERED, 30)
        assert page.js("document.documentElement.dataset.theme") == "dark"
        assert page.js(SIZE_NOW) == "125%" and page.js(SCALE) == pytest.approx(1.25)
        assert pressed_theme(page) == ["false", "false", "true"]
        # An address it can't read at all: Auto and 100 %, and no error.
        page.open(url + "#size=abc&theme=%E0%A4%A")
        reload(page)
        assert page.wait(RENDERED, 30)
        assert page.js(SIZE_NOW) == "100%"
        assert page.js("document.documentElement.hasAttribute('data-theme')") is False
        assert pressed_theme(page) == ["true", "false", "false"]
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()


# --- Practice: Count-in and Metronome beside the tempo, Loop in the bar ------------------------------------------

READY = RENDERED + " && document.documentElement.dataset.player === 'ready'"
VOLUMES = "[window.caracoleGuitar.countInVolume, window.caracoleGuitar.metronomeVolume]"


def test_count_in_and_metronome_set_alphatabs_volumes_and_the_address_keeps_them(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url + "#awake=15", width=390, height=844)
    try:
        assert page.wait(READY, 30)
        assert page.js(VOLUMES) == [0, 0]
        assert pressed(page, "#count-in, #metronome") == ["false", "false"]
        page.click("#tempo-open")
        page.click("#count-in")
        assert page.js(VOLUMES)[0] > 0 and page.js(VOLUMES)[1] == 0
        page.click("#metronome")
        assert all(v > 0 for v in page.js(VOLUMES))
        assert pressed(page, "#count-in, #metronome") == ["true", "true"]
        assert parse_qs(page.js("location.hash.slice(1)")) == {"awake": ["15"], "countin": ["1"], "metronome": ["1"]}
        reload(page)
        assert page.wait(READY, 30)
        assert all(v > 0 for v in page.js(VOLUMES))
        assert pressed(page, "#count-in, #metronome") == ["true", "true"]
        page.click("#tempo-open")
        page.click("#count-in")
        assert page.js(VOLUMES)[0] == 0 and page.js(VOLUMES)[1] > 0
        assert parse_qs(page.js("location.hash.slice(1)")) == {"awake": ["15"], "metronome": ["1"]}
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()


LOOP = "[window.caracoleGuitar.isLooping, window.caracoleGuitar.playbackRange && " \
       "[window.caracoleGuitar.playbackRange.startTick, window.caracoleGuitar.playbackRange.endTick]]"
# Each bar's ticks as alphaTab plays them: [start, end] of its first time.
BAR_TICKS = "window.caracoleGuitar.tickCache.masterBars.map((b) => [b.start, b.end])"


def set_number(page, selector, value):
    page.js(f"(() => {{ const i = document.querySelector({selector!r}); i.value = {str(value)!r};"
            " i.dispatchEvent(new Event('input', { bubbles: true }));"
            " i.dispatchEvent(new Event('change', { bubbles: true })); })()")


@pytest.mark.parametrize("width", [390, 1920])
def test_loop_loops_the_song_or_the_bars_chosen_and_off_clears_it(served, tmp_path, width):
    _, url = served
    page = opened(tmp_path, url, width=width, height=844 if width == 390 else 1000)
    try:
        assert page.wait(READY, 30)
        assert page.js(LOOP) == [False, None]
        page.click("#gp-loop > summary")
        page.click("#loop-song")
        assert page.js(LOOP) == [True, None]
        assert pressed(page, "#loop-mode button") == ["false", "true", "false"]
        bars = page.js(BAR_TICKS)
        assert len(bars) == 3
        set_number(page, "#loop-from", 2)
        set_number(page, "#loop-to", 3)
        assert page.js(LOOP)[0] is True
        start, end = page.js(LOOP)[1]
        assert start == bars[1][0] and bars[2][0] < end <= bars[2][1]
        assert pressed(page, "#loop-mode button") == ["false", "false", "true"]
        # A To before its From is the one bar.
        set_number(page, "#loop-to", 1)
        start, end = page.js(LOOP)[1]
        assert start == bars[1][0] and bars[1][0] < end <= bars[1][1]
        page.click("#loop-off")
        assert page.js(LOOP) == [False, None]
        assert pressed(page, "#loop-mode button") == ["true", "false", "false"]
        # Bars picked again come back as they were left.
        page.click("#loop-bars")
        assert page.js(LOOP)[0] is True and page.js(LOOP)[1][0] == bars[1][0]
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()


def mouse(page, kind, x, y):
    page.send("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left",
              buttons=0 if kind == "mouseReleased" else 1, clickCount=1)


# The middle of bar ``n`` (from 0) on the screen, of the first line of the score.
BAR_AT = """(() => { const api = window.caracoleGuitar; const s = document.querySelector('#score .at-surface')
  .getBoundingClientRect(); const b = api.renderer.boundsLookup.findMasterBarByIndex(N).visualBounds;
  return [s.left + b.x + b.w / 2, s.top + b.y + b.h / 2]; })()"""


def test_a_drag_across_the_score_loops_those_bars_and_a_click_keeps_the_loop(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url, width=1920, height=1000)
    try:
        assert page.wait(READY, 30)
        bars = page.js(BAR_TICKS)
        page.js("document.querySelector('#score').scrollIntoView()")
        x0, y0 = page.js(BAR_AT.replace("N", "0"))
        x1, y1 = page.js(BAR_AT.replace("N", "1"))
        mouse(page, "mousePressed", x0, y0)
        mouse(page, "mouseMoved", (x0 + x1) / 2, y1)
        mouse(page, "mouseMoved", x1, y1)
        mouse(page, "mouseReleased", x1, y1)
        assert page.wait("window.caracoleGuitar.isLooping === true", 5)
        start, end = page.js(LOOP)[1]
        assert start == bars[0][0] and bars[1][0] < end <= bars[1][1]  # whole bars, snapped
        assert pressed(page, "#loop-mode button") == ["false", "false", "true"]
        assert page.js("[document.getElementById('loop-from').value, document.getElementById('loop-to').value]") \
            == ["1", "2"]
        # A plain click on the score (a seek, which alphaTab takes as clearing its range) keeps the loop.
        mouse(page, "mousePressed", x1, y1)
        mouse(page, "mouseReleased", x1, y1)
        assert page.wait("!!window.caracoleGuitar.playbackRange", 5)
        assert page.js(LOOP)[1][0] == bars[0][0]
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()


@pytest.mark.parametrize("width", [390, 1920])
def test_from_here_loops_from_the_bar_the_cursor_is_in(served, tmp_path, width):
    _, url = served
    page = opened(tmp_path, url, width=width, height=844 if width == 390 else 1000)
    try:
        assert page.wait(READY, 30)
        bars = page.js(BAR_TICKS)
        # A click on bar 2 of the score puts the cursor there.
        page.js("document.querySelector('#score').scrollIntoView()")
        x, y = page.js(BAR_AT.replace("N", "1"))
        mouse(page, "mousePressed", x, y)
        mouse(page, "mouseReleased", x, y)
        assert page.wait(f"window.caracoleGuitar.tickPosition >= {bars[1][0]}", 5)
        page.click("#gp-loop > summary")
        page.click("#loop-here")
        assert page.js("window.caracoleGuitar.isLooping") is True
        start, end = page.js(LOOP)[1]
        assert start == bars[1][0] and end > bars[1][0]
        assert page.js("document.getElementById('loop-from').value") == "2"
        assert int(page.js("document.getElementById('loop-to').value")) >= 2
        assert pressed(page, "#loop-mode button") == ["false", "false", "true"]
        # To stays the box that changes its end.
        set_number(page, "#loop-to", 2)
        start, end = page.js(LOOP)[1]
        assert start == bars[1][0] and end <= bars[1][1]
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()


MARKED = "document.querySelectorAll('#score .at-selection div').length > 0"
STATUS = "[document.getElementById('gp-status').textContent, document.getElementById('gp-status').classList" \
         ".contains('failed')]"


def test_a_loop_of_bars_stays_marked_and_kept_when_another_track_is_shown(served, tmp_path):
    """The selection alphaTab keeps is of the first track shown: another track drawn alone takes it, never an error."""
    _, url = served
    page = opened(tmp_path, url, width=1920, height=1000)
    try:
        assert page.wait(READY, 30)
        bars = page.js(BAR_TICKS)
        page.click("#gp-loop > summary")
        set_number(page, "#loop-from", 2)
        set_number(page, "#loop-to", 3)
        assert page.wait(MARKED, 5)
        loop = page.js(LOOP)
        drawn = int(page.js("document.documentElement.dataset.rendered"))
        page.click(SHOW.format(n=3))  # the bass alone
        assert page.wait(f"Number(document.documentElement.dataset.rendered) > {drawn}", 30)
        assert page.wait(MARKED, 5), page.js(STATUS)
        assert page.js(STATUS) == ["", False]
        assert page.js(LOOP) == loop and loop[1][0] == bars[1][0]
        assert pressed(page, "#loop-mode button") == ["false", "false", "true"]
        # Another drawing after it (A+) draws, marked, with no error.
        drawn = int(page.js("document.documentElement.dataset.rendered"))
        page.js("document.getElementById('bigger').click()")
        assert page.wait(f"Number(document.documentElement.dataset.rendered) > {drawn}", 30)
        assert page.wait(MARKED, 5), page.js(STATUS)
        assert page.js(STATUS) == ["", False]
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()


# Bars 2 and 3 repeated, then D.C. al Fine: alphaTab plays bars 1 2 3 2 3 4 5 1 2 3 4, and bar 6 never.
REPEATS = """\\title "Repeats"
\\tempo 120
.
\\track "Lead guitar"
\\staff {score tabs}
\\tuning e4 b3 g3 d3 a2 e2
\\instrument 27
:4 0.1 2.1 3.1 0.1 | \\ro 3.2 1.2 0.2 1.2 | \\rc 2 0.3 2.3 3.3 0.3 | \\jump fine 1.1 1.1 1.1 1.1 |
\\jump dacapoalfine 2.1 2.1 2.1 2.1 | 3.1 3.1 3.1 3.1 |
"""
PLAYS = "window.caracoleGuitar.tickCache.masterBars.map((b) => [b.masterBar.index + 1, b.start, b.end])"
BARS_SAID = "[document.getElementById('loop-from').value, document.getElementById('loop-to').value]"


def test_bars_loops_what_its_numbers_say_on_a_score_with_repeats_and_jumps(cfg, conn, tmp_path):
    server, url = served_from_tex(cfg, conn, tmp_path, REPEATS)
    try:
        page = opened(tmp_path, url, width=1280, height=800)
        try:
            assert page.wait(READY, 30)
            plays = page.js(PLAYS)
            assert [bar for bar, _, _ in plays] == [1, 2, 3, 2, 3, 4, 5, 1, 2, 3, 4]
            start = {}
            end = {}
            for bar, s, e in plays:
                start.setdefault(bar, s)
                end.setdefault(bar, e)
            page.click("#gp-loop > summary")
            # A To never played after its From: To is the last bar the loop reaches, and it loops to there.
            set_number(page, "#loop-from", 4)
            set_number(page, "#loop-to", 6)
            assert page.js(BARS_SAID) == ["4", "5"]
            assert page.js(LOOP) == [True, [start[4], end[5] - 50]]
            # A From never played at all: never the whole song looped while Bars is pressed.
            set_number(page, "#loop-from", 6)
            looping, kept = page.js(LOOP)
            said = page.js(BARS_SAID)
            if pressed(page, "#loop-mode button") == ["false", "false", "true"]:
                assert looping is True and kept is not None
                first = int(said[0])
                assert kept[0] == start[first] and first != 6
            else:
                assert pressed(page, "#loop-mode button") == ["true", "false", "false"]
                assert looping is False and kept is None
            # From here in the repeat's second pass loops from that pass, and To changed keeps it.
            second = plays[3]
            assert second[0] == 2
            page.js(f"window.caracoleGuitar.tickPosition = {second[1] + 100}")
            page.click("#loop-here")
            looping, kept = page.js(LOOP)
            assert looping is True and kept[0] == second[1]
            assert page.js(BARS_SAID)[0] == "2"
            set_number(page, "#loop-to", 3)
            assert page.js(LOOP) == [True, [second[1], plays[4][2] - 50]]
            assert page.js("window.caracoleViolations") == []
        finally:
            page.close()
    finally:
        server.shutdown()
        server.server_close()


# alphaTab's sound held back until the test lets it go (window.caracoleSound()), so the page waits for its player.
HOLD_SOUND = """Object.defineProperty(window, "alphaTab", { configurable: true, set(lib) { this.caracoleLib = lib; },
  get() { const lib = this.caracoleLib; const proto = lib && lib.AlphaTabApi && lib.AlphaTabApi.prototype;
    if (proto && !proto.caracoleHeld) { proto.caracoleHeld = true; const real = proto.loadSoundFont;
      proto.loadSoundFont = function (...args) { window.caracoleSound = () => real.apply(this, args); return true; }; }
    return lib; } });"""


def test_a_drag_before_the_player_is_ready_is_what_loop_says_once_it_is(served, tmp_path):
    _, url = served
    try:
        page = Browser(tmp_path / "chrome", width=1920, height=1000)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    page.send("Page.addScriptToEvaluateOnNewDocument", source=WATCH + HOLD_SOUND)
    page.open(url)
    try:
        assert page.wait(RENDERED + " && !!window.caracoleSound", 30)
        assert page.js("document.documentElement.dataset.player") == "loading"
        page.js("document.querySelector('#score').scrollIntoView()")
        x0, y0 = page.js(BAR_AT.replace("N", "0"))
        x1, y1 = page.js(BAR_AT.replace("N", "1"))
        mouse(page, "mousePressed", x0, y0)
        mouse(page, "mouseMoved", (x0 + x1) / 2, y1)
        mouse(page, "mouseMoved", x1, y1)
        mouse(page, "mouseReleased", x1, y1)
        assert page.wait("!!window.caracoleGuitar.playbackRange", 5)  # alphaTab took it as its range
        page.js("window.caracoleSound()")
        assert page.wait(READY, 30)
        bars = page.js(BAR_TICKS)
        modes = pressed(page, "#loop-mode button")
        if modes == ["false", "false", "true"]:
            assert page.js(LOOP)[0] is True and page.js(LOOP)[1][0] == bars[0][0]
            assert page.js(BARS_SAID) == ["1", "2"]
        else:
            assert modes == ["true", "false", "false"] and page.js(LOOP) == [False, None]
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()
