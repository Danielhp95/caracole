"""caracole serve's Guitar Pro page in Chromium, with the real alphaTab (``CARACOLE_ALPHATAB_DIR``, which both dev
shells set) and the synthetic score (helpers/guitar.py): it opens on the guitar's track, breaks no rule of its
policy, loads nothing but alphaTab's bundle, lays the tracks out as buttons that show them and mute them one by one
(by mouse, keyboard or finger), draws the score's header in the page's text colour, dark or light, cuts no part of
the score at its top or its bottom, plays on a click or Space, and has one bar at its foot in the sheet viewer's
form; the library page's link opens it.

The Guitar Pro 3, 5 and GPX files of real songs were checked by hand against a library of copies (alphaTab reads
them all); no real song's tab is a fixture in this public repository."""

import base64
import hashlib
import json
import threading
import time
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
# Every call to renderTracks, counted.
SPY_DRAW = """(() => { const api = window.caracoleGuitar; const real = api.renderTracks.bind(api);
  window.draws = 0; api.renderTracks = (tracks) => { window.draws += 1; return real(tracks); }; })()"""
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


def test_the_tracks_are_laid_out_as_buttons_and_a_tap_shows_one(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url)
    try:
        assert page.wait(RENDERED, 30)
        assert page.js("document.querySelector('#tracks select, #tracks details')") is None
        assert page.js("document.getElementById('tracks').hidden") is False
        # Each its name and its kind: its strings, the drums (which a track named so doesn't say twice), or no tab.
        assert page.js(f"{TRACKS}.map((t) => [...t.querySelector('.show').children].map((s) => s.textContent))") == [
            [VOCALS, "6 strings"], ["Lead guitar", "6 strings"], ["Bass", "4 strings"], ["Keys", "no tab"],
            ["Drums"]]
        assert accessible_names(page, "#tracks .show") == [
            VOCALS + ", 6 strings", "Lead guitar, 6 strings", "Bass, 4 strings", "Keys, no tab", "Drums"]
        # A name too long for its button is cut short, and whole in its title.
        assert page.js("[...document.querySelectorAll('#tracks .show')].map((b) => b.title)") == [
            VOCALS, "", "", "", ""]
        assert pressed(page, "#tracks .show") == ["false", "true", "false", "false", "false"]
        page.click(SHOW.format(n=3))
        assert page.wait("document.documentElement.dataset.track === '2'")
        assert page.wait("Number(document.documentElement.dataset.rendered) >= 2", 30)
        assert page.js("window.caracoleGuitar.tracks.map((t) => t.name)") == ["Bass"]
        assert pressed(page, "#tracks .show") == ["false", "false", "true", "false", "false"]
        # Shift (or Ctrl) and a tap adds a track to those shown, and takes it away again; the last one stays.
        for kind in ("mousePressed", "mouseReleased"):
            box = page.js(f"(() => {{ const r = document.querySelector({SHOW.format(n=2)!r})"
                          ".getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()")
            page.send("Input.dispatchMouseEvent", type=kind, x=box[0], y=box[1], button="left", clickCount=1,
                      modifiers=8)
        assert page.wait("document.documentElement.dataset.track === '1,2'")
        assert page.wait("Number(document.documentElement.dataset.rendered) >= 3", 30)
        assert page.js("window.caracoleGuitar.tracks.map((t) => t.name)") == ["Lead guitar", "Bass"]
        assert pressed(page, "#tracks .show") == ["false", "true", "true", "false", "false"]
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()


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


def finger(page, selector, kind):
    """A finger on the element ``selector`` finds, brought into the row's view: put down (``touchStart``) or lifted
    (``touchEnd``)."""
    box = page.js(f"(() => {{ const e = document.querySelector({selector!r}); "
                  "e.scrollIntoView({block: 'nearest', inline: 'center'}); const r = e.getBoundingClientRect(); "
                  "return [r.x + r.width / 2, r.y + r.height / 2]; })()")
    page.send("Input.dispatchTouchEvent", type=kind, touchPoints=[{"x": box[0], "y": box[1]}] if kind == "touchStart"
              else [])


FRAMES = "new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => done(true))))"


def test_a_long_press_shows_a_track_beside_those_shown_on_a_touch_screen(served, tmp_path):
    _, url = served
    # A wide touch screen: under 1200 px the sheet stands for the chips.
    page = opened(tmp_path, url, width=1280, height=1000, mobile=True)
    try:
        assert page.wait(RENDERED, 30)
        # Held, the bass is shown beside the guitar, at once, the finger still down; let go, nothing more.
        finger(page, SHOW.format(n=3), "touchStart")
        assert page.wait("document.documentElement.dataset.track === '1,2'", 5)
        finger(page, SHOW.format(n=3), "touchEnd")
        assert page.js(FRAMES)
        assert page.js("document.documentElement.dataset.track") == "1,2"
        assert pressed(page, "#tracks .show") == ["false", "true", "true", "false", "false"]
        assert page.wait("Number(document.documentElement.dataset.rendered) >= 2", 30)
        assert page.js("window.caracoleGuitar.tracks.map((t) => t.name)") == ["Lead guitar", "Bass"]
        # Held again, taken away.
        finger(page, SHOW.format(n=2), "touchStart")
        assert page.wait("document.documentElement.dataset.track === '2'", 5)
        finger(page, SHOW.format(n=2), "touchEnd")
        assert page.js(FRAMES)
        assert page.js("document.documentElement.dataset.track") == "2"
        # A tap shows a track alone, as a click does.
        finger(page, SHOW.format(n=4), "touchStart")
        finger(page, SHOW.format(n=4), "touchEnd")
        assert page.wait("document.documentElement.dataset.track === '3'", 5)
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()


SCHEME = """(() => { const c = [...document.querySelectorAll('#score canvas')]
  .sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top)[0];
  const { data, width } = c.getContext('2d').getImageData(0, 0, c.width, c.height);
  const counts = {}; let top = null;
  for (let i = 0; i < data.length; i += 4) {
    if (data[i + 3] < 255) continue;
    const key = data[i] + ',' + data[i + 1] + ',' + data[i + 2];
    counts[key] = (counts[key] || 0) + 1;
    if (top === null) top = Math.floor(i / 4 / width);
  }
  const surface = getComputedStyle(document.documentElement).getPropertyValue('--surface').trim();
  return { counts, top, ratio: window.devicePixelRatio, surface }; })()"""


def luminance(rgb):
    def channel(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def header_text(page):
    """The colour most of the score's header (the title, the artist) is drawn in, the page's surface under it, and
    the first row of the header's canvas that has ink."""
    seen = page.js(SCHEME)
    assert seen["counts"], "the header canvas has no ink"
    colour = max(seen["counts"], key=seen["counts"].get)
    surface = seen["surface"].lstrip("#")
    return (tuple(int(c) for c in colour.split(",")), tuple(int(surface[i:i + 2], 16) for i in (0, 2, 4)),
            seen["top"])


def test_the_score_s_header_is_drawn_in_the_page_s_text_colour_dark_or_light(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url)
    try:
        page.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark"}])
        page.open(url)
        assert page.wait(RENDERED, 30)
        # Drawn again in the same colours, as a track's tap, the switch or a turned phone draw it: alphaTab's canvas
        # then started the header in the colour the last drawing ended in, which a fresh canvas hadn't got (black).
        page.js("window.caracoleGuitar.render()")
        assert page.wait("Number(document.documentElement.dataset.rendered) >= 2", 30)
        text, surface, top = header_text(page)
        assert luminance(text) > luminance(surface), (text, surface)  # light on dark
        assert contrast(text, surface) >= 4.5, (text, surface)
        assert top >= 4, top  # the title's first line isn't cut at the top
        page.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "light"}])
        assert page.wait("Number(document.documentElement.dataset.rendered) >= 3", 30)
        page.js("window.caracoleGuitar.render()")
        assert page.wait("Number(document.documentElement.dataset.rendered) >= 4", 30)
        text, surface, _ = header_text(page)
        assert luminance(text) < luminance(surface)  # dark on light
        assert contrast(text, surface) >= 4.5, (text, surface)
    finally:
        page.close()


# Each canvas of the score: its height in rows and the first and the last row it has ink on (-1: none).
INK_ROWS = """[...document.querySelectorAll('#score canvas')].map((c) => {
  const { data, width, height } = c.getContext('2d').getImageData(0, 0, c.width, c.height);
  let first = -1, last = -1;
  for (let i = 3; i < data.length; i += 4) if (data[i]) { const row = Math.floor(i / 4 / width);
    if (first < 0) first = row; last = row; }
  return [height, first, last]; })"""


@pytest.mark.parametrize("size", [{"width": 390, "height": 844, "mobile": True}, {"width": 1280, "height": 800}],
                         ids=["phone", "wide"])
def test_no_part_of_the_score_is_cut_at_its_top_or_its_bottom(served, tmp_path, size):
    """alphaTab draws each part of the score (the header, the tuning's box, each line of bars, its name at the
    foot) on a canvas of its own: nothing it draws reaches the first or the last row of its canvas, where it would
    be cut, as the lead guitar's dropped D was ("Guitar Dropped D Tuning" over the circled strings, which lost
    their bottoms), or a title's tops."""
    _, url = served
    page = opened(tmp_path, url, **size)
    try:
        assert page.wait(RENDERED, 30)
        assert page.js("window.caracoleGuitar.tracks[0].staves[0].stringTuning.name") == "Guitar Dropped D Tuning"
        parts = page.js(INK_ROWS)
        assert len(parts) >= 3, parts  # the header, the tuning's box, the bars
        for height, first, last in parts:
            assert first == -1 or (first > 0 and last < height - 1), parts
        # And drawn again (a track's tap, the switch, a turned phone).
        page.js("window.caracoleGuitar.render()")
        assert page.wait("Number(document.documentElement.dataset.rendered) >= 2", 30)
        for height, first, last in page.js(INK_ROWS):
            assert first == -1 or (first > 0 and last < height - 1)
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


# Every playPause the page asks of alphaTab, counted.
SPY_PLAY = """(() => { const api = window.caracoleGuitar; const real = api.playPause.bind(api);
  window.toggles = 0; api.playPause = () => { window.toggles += 1; return real(); }; })()"""
PLAYER = "document.documentElement.dataset.player === '{state}'"


def test_space_is_the_browsers_and_a_focused_buttons_own(served, tmp_path):
    # The page takes no key (the owner's choice of 2026-11-22, for Vimium): Space on the page plays nothing, and on a
    # button it is that button's own press, Play's playing and pausing as a click does.
    _, url = served
    page = opened(tmp_path, url)
    try:
        assert page.wait(PLAYER.format(state="ready") + " && !document.getElementById('play').disabled", 30)
        page.js(SPY_PLAY)
        page.js("document.activeElement.blur()")
        page.press(" ")
        time.sleep(0.5)
        assert page.js("window.toggles") == 0 and page.js(PLAYER.format(state="ready")) is True
        page.js("document.getElementById('play').focus()")
        page.press(" ")
        assert page.wait(PLAYER.format(state="playing"), 15)
        page.press(" ")
        assert page.wait(PLAYER.format(state="paused"), 15)
        assert page.js("window.toggles") == 2
        # On a track's button, Space shows that track, as its click does.
        shown = page.js("document.documentElement.dataset.track")
        page.js(f"document.querySelector({SHOW.format(n=3)!r}).focus()")
        page.press(" ")
        assert page.wait(f"document.documentElement.dataset.track !== {shown!r}", 5)
        assert page.js(f"document.querySelector({SHOW.format(n=3)!r}).getAttribute('aria-pressed')") == "true"
        assert page.js("window.toggles") == 2
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()


def test_a_phone_gets_the_tab_alone_with_no_sideways_scroll(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url, width=390, height=844, mobile=True)
    try:
        assert page.wait(RENDERED, 30)
        assert page.js("document.querySelector('input[name=view]:checked').value") == "tab"
        assert page.js("window.caracoleGuitar.settings.display.staveProfile") == page.js("alphaTab.StaveProfile.Tab")
        assert page.js("window.caracoleGuitar.settings.display.scale") == 0.8
        assert page.js("document.documentElement.scrollWidth <= document.documentElement.clientWidth") is True
        # Every control shown a thumb's target (the chips are hidden: Tracks stands for them).
        small = page.js("[...document.querySelectorAll('#gp-foot button, #gp-foot summary, .gp-head a')]"
                        ".filter((e) => e.getClientRects().length)"
                        ".map((e) => e.getBoundingClientRect())"
                        ".filter((r) => r.height < 44 || r.width < 44).length")
        assert small == 0
        assert page.js("document.documentElement.dataset.track") == "1"
        assert page.js("scrollY") == 0
        # The bar's five tools are one row, at the foot.
        middles = page.js("[...document.querySelectorAll('#play, #tempo-open, #tracks-open, #gp-view > summary,"
                          " #gp-more > summary')]"
                          ".map((e) => { const r = e.getBoundingClientRect(); return r.top + r.height / 2; })")
        assert len(middles) == 5 and max(middles) - min(middles) < 4, middles
        # Score and tab, when asked for: in View.
        page.click("#gp-view > summary")
        page.click(".view label:nth-of-type(2)")
        assert page.wait("window.caracoleGuitar.settings.display.staveProfile === alphaTab.StaveProfile.Default")
        assert page.wait("Number(document.documentElement.dataset.rendered) >= 2", 30)
        assert page.js("document.documentElement.scrollWidth <= document.documentElement.clientWidth") is True
    finally:
        page.close()


PHONE = {"width": 390, "height": 844, "mobile": True}
SHEET = "document.getElementById('tracks-sheet')"
ROWS = "[...document.querySelectorAll('#tracks-sheet .row')]"
TICK = "#tracks-sheet .row:nth-child({n}) input"
ROW_MUTE = "#tracks-sheet .row:nth-child({n}) .mute"
OURS = "!!(history.state && history.state.tracksSheet)"  # the sheet's own entry is the page's current one


def open_sheet(page):
    """The sheet opened by its button, and still: it slides up (guitar.css), which a click aimed at a row would miss."""
    page.click("#tracks-open")
    assert page.wait(f"{SHEET}.open && {SHEET}.getAnimations().length === 0", 5)


def test_a_phone_s_tracks_are_one_button_that_opens_a_sheet(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(RENDERED, 30)
        # The chips give way to the bar's Tracks.
        assert page.js("getComputedStyle(document.getElementById('tracks')).display") == "none"
        opener = "document.getElementById('tracks-open')"
        assert page.js(f"getComputedStyle({opener}).display") != "none"
        assert page.js(f"{opener}.getBoundingClientRect().height") >= 44
        assert page.js(f"{opener}.querySelector('.gp-w').textContent") == "Tracks"
        assert page.js(f"{opener}.getAttribute('aria-haspopup')") == "dialog"
        assert page.js(f"{opener}.getAttribute('aria-expanded')") == "false"
        assert page.js(f"{SHEET}.open") is False
        open_sheet(page)
        assert page.js(f"{opener}.getAttribute('aria-expanded')") == "true"
        assert page.js(f"{SHEET}.contains(document.activeElement)") is True
        # One row a track, its name and kind as the chips say them, a tick on those shown.
        assert page.js(f"{ROWS}.map((r) => [r.querySelector('.name').textContent,"
                       " (r.querySelector('.kind') || {}).textContent])") == [
            [VOCALS, "6 strings"], ["Lead guitar", "6 strings"], ["Bass", "4 strings"], ["Keys", "no tab"],
            ["Drums", None]]
        assert page.js(f"{ROWS}.map((r) => r.querySelector('input').checked)") == [False, True, False, False, False]
        # The last one shown can't be unticked.
        assert page.js(f"{ROWS}.map((r) => r.querySelector('input').disabled)") == [False, True, False, False, False]
        assert page.js(f"{SHEET}.getBoundingClientRect().height") <= 0.7 * 844
        # Every target is 44 px each way at the least.
        assert page.js(f"{ROWS}.every((r) => r.getBoundingClientRect().height >= 44)") is True
        assert page.js("[...document.querySelectorAll('#tracks-sheet .mute, #tracks-done')].every((b) => {"
                       " const r = b.getBoundingClientRect(); return r.width >= 44 && r.height >= 44; })") is True
        assert page.js("getComputedStyle(document.querySelector('.tracks-list')).overflowY") == "auto"
        # A name too long for its row is cut, whole in the label's title; the sheet stays within the screen.
        assert page.js(f"{ROWS}[0].querySelector('label').title") == VOCALS
        assert page.js(f"{ROWS}[0].querySelector('.name').scrollWidth > {ROWS}[0].querySelector('.name').clientWidth")
        assert page.js(f"{SHEET}.getBoundingClientRect().right") <= 390
        assert page.js("document.documentElement.scrollWidth <= document.documentElement.clientWidth") is True
        # A tick draws nothing yet: the tracks are drawn once, when the sheet closes.
        before = page.js("document.documentElement.dataset.rendered")
        page.click(TICK.format(n=3))
        assert page.wait(f"{ROWS}[2].querySelector('input').checked", 5)
        assert page.js(f"{ROWS}[1].querySelector('input').disabled") is False
        assert page.js(f"{ROWS}[2].querySelector('input').disabled") is False
        assert page.js(FRAMES)
        assert page.js("document.documentElement.dataset.track") == "1"
        assert page.js("document.documentElement.dataset.rendered") == before
        page.click("#tracks-done")
        assert page.wait(f"!{SHEET}.open", 5)
        assert page.js(f"{opener}.getAttribute('aria-expanded')") == "false"
        assert page.js("document.activeElement.id") == "tracks-open"
        assert page.wait("document.documentElement.dataset.track === '1,2'", 5)
        assert page.wait("Number(document.documentElement.dataset.rendered) >= 2", 30)
        assert page.js("window.caracoleGuitar.tracks.map((t) => t.name)") == ["Lead guitar", "Bass"]
        assert page.js(f"{opener}.querySelector('.gp-w').textContent") == "Tracks"
        # Unticked again: only that one.
        open_sheet(page)
        assert page.js(f"{ROWS}.map((r) => r.querySelector('input').checked)") == [False, True, True, False, False]
        page.click(TICK.format(n=3))
        page.click("#tracks-done")
        assert page.wait("document.documentElement.dataset.track === '1'", 5)
        assert page.wait("Number(document.documentElement.dataset.rendered) >= 3", 30)
        # Done with nothing changed draws nothing.
        page.js(SPY_DRAW)
        open_sheet(page)
        page.click("#tracks-done")
        assert page.wait(f"!{SHEET}.open", 5)
        assert page.js(FRAMES)
        assert page.js("window.draws") == 0
        # Escape closes it as Done does.
        open_sheet(page)
        page.click(TICK.format(n=4))
        page.press("Escape")
        assert page.wait(f"!{SHEET}.open", 5)
        assert page.wait("document.documentElement.dataset.track === '1,3'", 5)
        assert page.js("document.activeElement.id") == "tracks-open"
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()


def tap(page, x, y):
    for kind in ("mousePressed", "mouseReleased"):
        page.send("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", clickCount=1)


def test_the_sheet_mutes_at_once_and_closes_by_escape_a_tap_outside_or_back(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(RENDERED, 30)
        page.js(SPY_MUTE)
        href = page.js("location.href")
        # A speaker mutes at once, the sheet stays open and the ticks stay as they were.
        open_sheet(page)
        assert page.js(OURS) is True
        page.click(ROW_MUTE.format(n=4))
        assert page.wait("window.mutes.length === 1", 5)
        assert page.js("window.mutes") == [[[3], True]]
        assert page.js("window.caracoleGuitar.score.tracks[3].playbackInfo.isMute") is True
        assert page.js(f"{ROWS}[3].classList.contains('muted')") is True
        assert page.js("document.querySelector('#tracks .track:nth-child(4)').classList.contains('muted')") is True
        assert page.js(f"{ROWS}[3].querySelector('.mute').getAttribute('aria-pressed')") == "true"
        assert page.js("document.documentElement.dataset.track") == "1"
        assert page.js(f"{SHEET}.open") is True
        # A tap on the sheet's own box where no child is (its top strip, beside the grip) is no tap outside.
        corner = page.js(f"(() => {{ const r = {SHEET}.getBoundingClientRect(); return [r.left + 10, r.top + 10]; }})()")
        assert page.js(f"document.elementFromPoint({corner[0]}, {corner[1]}) === {SHEET}") is True
        tap(page, *corner)
        assert page.js(FRAMES)
        assert page.js(f"{SHEET}.open") is True
        assert page.js(OURS) is True
        # Escape: closed, and its history entry taken away.
        page.press("Escape")
        assert page.wait(f"!{SHEET}.open && !({OURS})", 5)
        # A tap above the sheet, on the backdrop.
        open_sheet(page)
        tap(page, 195, 40)
        assert page.wait(f"!{SHEET}.open && !({OURS})", 5)
        assert page.js("document.activeElement.id") == "tracks-open"
        # Android's Back closes it and leaves the page where it is.
        open_sheet(page)
        page.js("history.back()")
        assert page.wait(f"!{SHEET}.open", 5)
        assert page.js("location.href") == href
        assert page.js(RENDERED) is True
        assert page.js(OURS) is False
        # Done takes its own entry back too.
        open_sheet(page)
        assert page.js(OURS) is True
        page.click("#tracks-done")
        assert page.wait(f"!{SHEET}.open && !({OURS})", 5)
        assert page.js("location.href") == href
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()


def test_a_sheet_open_as_the_screen_widens_closes_and_keeps_its_ticks(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(RENDERED, 30)
        open_sheet(page)
        page.click(TICK.format(n=3))
        assert page.wait(f"{ROWS}[2].querySelector('input').checked", 5)
        page.send("Emulation.setDeviceMetricsOverride", width=1280, height=1000, deviceScaleFactor=1, mobile=True)
        assert page.wait(f"!{SHEET}.open", 5)
        assert page.wait("document.documentElement.dataset.track === '1,2'", 5)
        assert page.wait(f"!({OURS})", 5)  # the entry goes with history.back(), which is asynchronous
        assert page.js("getComputedStyle(document.getElementById('tracks')).display") != "none"
        # The focus goes to the chip of the first track shown (the tracks' button it was on is hidden now).
        assert page.wait("document.activeElement === document.querySelector('#tracks .track:nth-child(2) .show')", 5)
        assert page.js("[...document.querySelectorAll('#tracks .show')].map((b) => b.getAttribute('aria-pressed'))"
                       ) == ["false", "true", "true", "false", "false"]
        assert page.wait("Number(document.documentElement.dataset.rendered) >= 2", 30)
    finally:
        page.close()


def test_the_only_tick_left_shuts_without_the_keyboard_losing_the_sheet(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(RENDERED, 30)
        open_sheet(page)
        page.click(TICK.format(n=3))
        assert page.wait(f"{ROWS}[2].querySelector('input').checked", 5)
        # Lead guitar's box is unticked while Bass's has the focus: Bass's is the one left, and shut.
        page.js(f"{ROWS}[2].querySelector('input').focus()")
        page.js(f"{ROWS}[1].querySelector('input').click()")
        assert page.wait(f"{ROWS}[2].querySelector('input').disabled", 5)
        assert page.js(f"{SHEET}.contains(document.activeElement)") is True
        assert page.js("document.activeElement.tagName") == "BUTTON"
    finally:
        page.close()


def test_space_ticks_mutes_and_closes_in_the_open_sheet_and_plays_nothing(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(PLAYER.format(state="ready") + " && !document.getElementById('play').disabled", 30)
        page.js(SPY_PLAY)
        page.js(SPY_MUTE)
        open_sheet(page)
        # Space on a box ticks it, as in any dialog; it doesn't press Play.
        page.js(f"{ROWS}[2].querySelector('input').focus()")
        page.press(" ")
        assert page.wait(f"{ROWS}[2].querySelector('input').checked", 5)
        assert page.js(FRAMES)
        assert page.js("window.toggles") == 0
        assert page.js(PLAYER.format(state="ready")) is True
        # On a speaker it mutes.
        page.js(f"{ROWS}[3].querySelector('.mute').focus()")
        page.press(" ")
        assert page.wait("window.mutes.length === 1", 5)
        assert page.js("window.toggles") == 0
        # On Done it closes the sheet, the ticks drawn.
        page.js("document.getElementById('tracks-done').focus()")
        page.press(" ")
        assert page.wait(f"!{SHEET}.open", 5)
        assert page.wait("document.documentElement.dataset.track === '1,2'", 5)
        assert page.js("window.toggles") == 0
        # Shut, Space is the browser's: it plays nothing.
        page.js("document.activeElement.blur()")
        page.press(" ")
        time.sleep(0.5)
        assert page.js("window.toggles") == 0 and page.js(PLAYER.format(state="ready")) is True
    finally:
        page.close()


def test_a_sheet_that_is_ticked_and_asked_for_again_at_once_opens_once_the_entry_is_taken_back(served, tmp_path):
    """Done, or the dialog's own close, then the button before the history entry the close takes away has gone: the
    sheet waits for it (the traversal must never take the new entry), opens, and Back then closes it."""
    _, url = served
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(RENDERED, 30)
        href = page.js("location.href")
        for close in ("document.getElementById('tracks-done').click()", f"{SHEET}.close()"):
            open_sheet(page)
            assert page.js(OURS) is True
            page.js(f"(() => {{ {close}; document.getElementById('tracks-open').click(); }})()")
            assert page.wait(f"{SHEET}.open && {OURS}", 5)
            assert page.js("location.href") == href
            page.js("history.back()")
            assert page.wait(f"!{SHEET}.open && !({OURS})", 5)
            assert page.js("location.href") == href
            assert page.js(RENDERED) is True
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()


def test_the_button_is_hidden_and_inert_while_the_screen_is_wide(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url, width=1280, height=800)
    try:
        assert page.wait(RENDERED, 30)
        length = page.js("history.length")
        page.js("document.getElementById('tracks-open').click()")
        assert page.js(FRAMES)
        assert page.js(f"{SHEET}.open") is False
        assert page.js("history.length") == length
        assert page.js(OURS) is False
    finally:
        page.close()


def test_the_tracks_tool_is_named_tracks(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(RENDERED, 30)
        assert accessible_names(page, "#tracks-open") == ["Tracks"]
    finally:
        page.close()


def test_done_is_a_44_px_target_under_a_fine_pointer_too(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url, width=500, height=800)  # a desktop window as narrow as a phone: the sheet, a mouse
    try:
        assert page.wait(RENDERED, 30)
        assert page.js("matchMedia('(pointer: coarse)').matches") is False  # base.css's 44 px for a finger isn't it
        open_sheet(page)
        assert page.js("(() => { const r = document.getElementById('tracks-done').getBoundingClientRect();"
                       " return r.width >= 44 && r.height >= 44; })()") is True
    finally:
        page.close()


def tracks_of(count):
    """AlphaTex of ``count`` tracks of one bar, each a guitar's."""
    head = "\\title \"Many tracks\"\n\\tempo 96\n.\n"
    one = ("\\track \"Track {n}\"\n\\staff {{score tabs}}\n\\tuning e4 b3 g3 d3 a2 e2\n\\instrument 27\n"
           ":4 0.1 2.1 3.1 0.1 |\n")
    return head + "".join(one.format(n=n) for n in range(1, count + 1))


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


def test_with_many_tracks_the_sheet_stays_within_its_cap_and_its_list_scrolls(cfg, conn, tmp_path):
    server, url = served_from_tex(cfg, conn, tmp_path, tracks_of(20))
    try:
        page = opened(tmp_path, url, width=390, height=500, mobile=True)
        try:
            assert page.wait(RENDERED, 30)
            assert page.js("window.caracoleGuitar.score.tracks.length") == 20
            open_sheet(page)
            assert page.js(f"{SHEET}.getBoundingClientRect().height") <= 0.7 * 500
            list_ = "document.querySelector('.tracks-list')"
            assert page.js(f"{list_}.scrollHeight > {list_}.clientHeight") is True
            # The last row can be scrolled into view, and Done, outside the list, never leaves.
            page.js(f"{list_}.scrollTop = {list_}.scrollHeight")
            assert page.js(f"(() => {{ const l = {list_}.getBoundingClientRect(), "
                           f"r = {ROWS}.at(-1).getBoundingClientRect(); "
                           "return r.top >= l.top - 1 && r.bottom <= l.bottom + 1; })()") is True
            assert page.js("(() => { const r = document.getElementById('tracks-done').getBoundingClientRect();"
                           " return r.top >= 0 && r.bottom <= innerHeight; })()") is True
            assert page.js("document.documentElement.scrollWidth <= document.documentElement.clientWidth") is True
        finally:
            page.close()
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("size", [PHONE, {"width": 1280, "height": 800}], ids=["phone", "wide"])
def test_a_track_the_file_saves_muted_is_shown_unmuted_for_the_page_mutes_nothing_of_itself(cfg, conn, tmp_path, size):
    """alphaTab never applies a track's saved mute to the synthesizer, so showing it would be a lie."""
    server, url = served_from_tex(cfg, conn, tmp_path, MUTED)
    try:
        page = opened(tmp_path, url, **size)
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


def test_the_sheet_slides_up_unless_motion_is_reduced(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(RENDERED, 30)
        for motion, moves in (("no-preference", True), ("reduce", False)):
            page.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": motion}])
            page.click("#tracks-open")
            assert page.wait(f"{SHEET}.open", 5)
            assert (page.js(f"getComputedStyle({SHEET}).animationName") != "none") is moves
            page.press("Escape")
            assert page.wait(f"!{SHEET}.open", 5)
    finally:
        page.close()


def test_a_wide_screen_keeps_its_chips_and_no_sheet(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url, width=1280, height=800)
    try:
        assert page.wait(RENDERED, 30)
        assert page.js("getComputedStyle(document.getElementById('tracks')).display") != "none"
        assert page.js("getComputedStyle(document.getElementById('tracks-open')).display") == "none"
        assert page.js(f"{SHEET}.open") is False
    finally:
        page.close()


def box_of(page, selector):
    return page.js(f"(() => {{ const r = document.querySelector({selector!r}).getBoundingClientRect();"
                   " return {top: r.top, bottom: r.bottom, left: r.left, right: r.right, middle: (r.top + r.bottom) / 2,"
                   " height: r.height}; })()")


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_a_wide_screen_s_bar_holds_the_slider_and_the_chips(served, tmp_path, dark):
    _, url = served
    page = opened(tmp_path, url, width=1280, height=800)
    try:
        if dark:
            page.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark"}])
        assert page.wait(RENDERED, 30)
        for tool in ("tempo-open", "tracks-open"):
            assert page.js(f"getComputedStyle(document.getElementById('{tool}')).display") == "none", tool
        for held in ("tempo", "tracks"):
            assert page.js(f"{FOOT}.contains(document.getElementById('{held}'))") is True, held
            assert page.js(f"document.getElementById('{held}').getBoundingClientRect().width > 0") is True, held
        assert page.js(f"{TRACKS}.length") == 5
        # One row: Play, the slider, the chips, View and More side by side.
        middles = [box_of(page, s)["middle"] for s in
                   ("#play", "#tempo", "#tracks", "#gp-view > summary", "#gp-more > summary")]
        assert max(middles) - min(middles) <= 4, middles
        foot = box_of(page, "#gp-foot")
        assert foot["height"] <= 70, foot
        tracks = box_of(page, "#tracks")
        assert tracks["right"] <= box_of(page, "#gp-view > summary")["left"], tracks
        # The chip shown is wholly in the chips' box.
        chip = box_of(page, "#tracks .show[aria-pressed=true]")
        assert tracks["left"] <= chip["left"] and chip["right"] <= tracks["right"], (tracks, chip)
        # A chip's speaker still mutes.
        page.js(SPY_MUTE)
        page.click(MUTE.format(n=3))
        assert page.wait("window.mutes.length === 1")
        assert page.js("window.mutes") == [[[2], True]]
        accent = page.js("(() => { const p = document.createElement('i'); p.style.color = 'var(--accent)';"
                         " document.body.append(p); const c = getComputedStyle(p).color; p.remove(); return c; })()")
        assert page.js("getComputedStyle(document.querySelector('#play .gp-disc')).backgroundColor") == accent
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()


ONE_TRACK = """\\title "One track"
\\tempo 96
.
\\track "Lead guitar"
\\staff {score tabs}
\\tuning e4 b3 g3 d3 a2 e2
\\instrument 27
:4 0.1 2.1 3.1 0.1 | 3.2 1.2 0.2 1.2 |
"""


# One guitar's 64 bars, quick: a score taller than a phone's window.
LONG = ("\\title \"Long study\"\n\\tempo 200\n.\n\\track \"Lead guitar\"\n\\staff {score tabs}\n"
        "\\tuning e4 b3 g3 d3 a2 e2\n\\instrument 27\n" + " | ".join([":4 0.1 2.1 3.1 0.1"] * 64) + " |\n")
LONG_ARTIST = "The Rather Long Named Traditional Ensemble"


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_the_files_line_keeps_to_one_line_the_artist_cut_never_the_file(cfg, conn, tmp_path, dark):
    server, url = served_from_tex(cfg, conn, tmp_path, ONE_TRACK, artist=LONG_ARTIST)
    page = opened(tmp_path, url, **PHONE)
    try:
        if dark:
            page.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark"}])
        assert page.wait(RENDERED, 30)
        sub = page.js("""(() => { const s = document.querySelector('.gp-sub'); const c = getComputedStyle(s);
          const line = c.lineHeight === 'normal' ? 1.2 * parseFloat(c.fontSize) : parseFloat(c.lineHeight);
          const box = (q) => s.querySelector(q).getBoundingClientRect();
          const file = s.querySelector('.file');
          return {height: s.getBoundingClientRect().height, line, sepTop: box('.sep').top, fileTop: box('.file').top,
            sepRight: box('.sep').right, fileLeft: box('.file').left,
            fileCut: file.scrollWidth > file.clientWidth}; })()""")
        assert sub["height"] < 1.6 * sub["line"], sub
        assert sub["sepTop"] == sub["fileTop"], sub
        assert sub["fileCut"] is False, sub
        assert sub["sepRight"] < sub["fileLeft"], sub
        assert page.js("document.documentElement.scrollWidth <= document.documentElement.clientWidth") is True
    finally:
        page.close()
        server.shutdown()
        server.server_close()


def test_play_scrolls_nothing_while_the_bar_played_is_in_view(cfg, conn, tmp_path):
    server, url = served_from_tex(cfg, conn, tmp_path, LONG)
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(RENDERED + " && " + PLAYER.format(state="ready") + " && !document.getElementById('play')"
                         ".disabled", 30)
        assert page.js("document.documentElement.scrollHeight > innerHeight + 200") is True  # a page to scroll
        assert page.js("scrollY") == 0
        page.click("#play")
        assert page.wait("window.caracoleGuitar.timePosition > 1000", 15)
        assert page.js("scrollY") == 0
        assert page.js("document.querySelector('.gp-head').getBoundingClientRect().top") >= 0
    finally:
        page.close()
        server.shutdown()
        server.server_close()


def test_playing_brings_the_bar_played_into_view_above_the_foot(cfg, conn, tmp_path):
    server, url = served_from_tex(cfg, conn, tmp_path, LONG)
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(RENDERED + " && " + PLAYER.format(state="ready") + " && !document.getElementById('play')"
                         ".disabled", 30)
        page.js("scrollTo(0, document.documentElement.scrollHeight)")
        time.sleep(0.3)
        end = page.js("scrollY")
        assert end > 200, end
        page.click("#play")
        assert page.wait(f"scrollY < {end}", 15)
        in_view = ("(() => { const c = document.querySelector('.at-cursor-bar'); if (!c) return false;"
                   " const r = c.getBoundingClientRect();"
                   f" return r.top >= 0 && r.bottom <= {FOOT}.getBoundingClientRect().top; }})()")
        assert page.wait(in_view, 5), page.js("(() => { const r = document.querySelector('.at-cursor-bar')"
                                              ".getBoundingClientRect(); return [r.top, r.bottom, scrollY]; })()")
    finally:
        page.close()
        server.shutdown()
        server.server_close()


def test_a_score_of_one_track_has_no_button_on_a_phone(cfg, conn, tmp_path):
    try:
        maker = Browser(tmp_path / "maker")
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    try:
        data = export_alphatex(maker, ONE_TRACK)
    finally:
        maker.close()
    server, _, url = serving(cfg, conn, data)
    try:
        page = opened(tmp_path, url, **PHONE)
        try:
            assert page.wait(RENDERED, 30)
            assert page.js("window.caracoleGuitar.score.tracks.length") == 1
            assert page.js("getComputedStyle(document.getElementById('tracks')).display") == "none"
            assert page.js("document.getElementById('tracks-open').hidden") is True
            assert page.js("getComputedStyle(document.getElementById('tracks-open')).display") == "none"
            assert page.js("document.querySelector('dialog')") is None
        finally:
            page.close()
    finally:
        server.shutdown()
        server.server_close()


def test_a_wide_screen_starts_with_the_score_and_the_tab(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url, width=1280, height=800)
    try:
        assert page.wait(RENDERED, 30)
        assert page.js("document.querySelector('input[name=view]:checked').value") == "score"
        assert page.js("window.caracoleGuitar.settings.display.scale") == 1
    finally:
        page.close()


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


def test_a_tab_with_no_rhythm_line_says_its_rhythm_is_guessed_from_the_spacing(cfg, conn, tmp_path):
    server, _, url = serving_text(cfg, conn, fixture("ug-bars.txt").encode())
    page = opened(tmp_path, url)
    try:
        assert page.wait(RENDERED, 30)
        # An ⓘ at the end of the file's line, its words in the accessibility tree.
        assert page.js("document.querySelector('#gp-note .gp-tip-text').textContent") == \
            "Rhythm guessed from the spacing: this tab gives no rhythm."
        assert page.js("document.getElementById('gp-note').closest('.gp-sub') !== null") is True
        assert page.js("document.querySelector('.gp-sub .file').textContent") == "Guitar tab"
        assert page.js("window.caracoleViolations") == []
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


def test_a_text_tab_s_text_link_opens_the_text(cfg, conn, tmp_path):
    data = fixture("ug-bars.txt").encode()
    server, _, url = serving_text(cfg, conn, data)
    page = opened(tmp_path, url)
    try:
        assert page.wait(RENDERED, 30)
        page.click("#gp-more > summary")
        page.click("#gp-file")
        assert page.wait("document.contentType === 'text/plain'", 30)
        assert page.js("document.body.textContent") == data.decode()
    finally:
        page.close()
        server.shutdown()
        server.server_close()


def test_a_phone_shows_a_text_tab_with_no_sideways_scroll(cfg, conn, tmp_path):
    server, _, url = serving_text(cfg, conn, fixture("gt-tie.txt").encode())
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(RENDERED, 30)
        page.click("#as-written summary")
        assert page.wait(f"{WRITTEN}.open")
        assert page.js("document.documentElement.scrollWidth <= innerWidth") is True
        pre = f"{WRITTEN}.querySelector('pre')"
        assert page.js(f"{pre}.scrollWidth > {pre}.clientWidth") is True  # the tab scrolls inside itself
        assert page.js(f"getComputedStyle({pre}).overflowX") == "auto"
        assert page.js(f"{WRITTEN}.querySelector('summary').getBoundingClientRect().height") >= 44
    finally:
        page.close()
        server.shutdown()
        server.server_close()


BROKEN = "e|--3--|\nB|--1--|\nG|--?--|\nD|-----|\nA|-----|\nE|-----|\n\n"


@pytest.mark.parametrize("left, said", [
    (1, "1 part of the tab is left out: it is below, as written."),
    (2, "2 parts of the tab are left out: they are below, as written.")])
def test_what_the_page_leaves_out_is_said_and_the_tab_as_written_opens(cfg, conn, tmp_path, left, said):
    server, _, url = serving_text(cfg, conn, (BROKEN * left + fixture("ug-bars.txt")).encode())
    page = opened(tmp_path, url)
    try:
        assert page.wait(RENDERED, 30)
        assert json.loads(page.js("document.documentElement.dataset.textab"))["skipped"] == left
        assert page.js("document.getElementById('gp-left').textContent") == said
        assert page.js("document.getElementById('gp-left').previousElementSibling.className") == "gp-head"
        assert page.js(f"{WRITTEN}.open") is True
        assert page.js("window.caracoleViolations") == []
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


def test_a_tab_timed_in_part_says_where_its_rhythm_is_guessed(cfg, conn, tmp_path):
    server, _, url = serving_text(cfg, conn, (fixture("gt-ten.txt") + "\n" + fixture("ug-bars.txt")).encode())
    page = opened(tmp_path, url)
    try:
        assert page.wait(RENDERED, 30)
        assert page.js("document.querySelector('#gp-note .gp-tip-text').textContent") == \
            "Rhythm guessed from the spacing where this tab gives no rhythm."
        assert page.js("document.getElementById('gp-left')") is None and page.js(f"{WRITTEN}.open") is False
    finally:
        page.close()
        server.shutdown()
        server.server_close()


# Every icon-only control of the page: its box, its name for a screen reader and its tooltip.
ICONS = """[...document.querySelectorAll('.gp-back, .gp-sheet')].map((e) => {
  const r = e.getBoundingClientRect();
  return [e.id || e.className, Math.round(r.width), Math.round(r.height), e.getAttribute('aria-label') || '',
    e.title || ''];
})"""
FOOT = "document.getElementById('gp-foot')"


@pytest.mark.parametrize("size, dark", [((390, 844, True), False), ((1280, 800, False), True)])
def test_the_foot_is_the_sheets_bar(served, tmp_path, size, dark):
    width, height, mobile = size
    _, url = served
    page = opened(tmp_path, url, width=width, height=height, mobile=mobile)
    try:
        if dark:
            page.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark"}])
        assert page.wait(RENDERED, 30)
        assert page.js(f"getComputedStyle({FOOT}).position") == "fixed"
        top, bottom, left, right = page.js(f"(() => {{ const r = {FOOT}.getBoundingClientRect();"
                                           " return [r.top, r.bottom, r.left, r.right]; })()")
        assert abs(bottom - height) <= 1 and left == 0 and right == width, (top, bottom, left, right)
        assert 60 <= bottom - top <= 70, bottom - top
        for name, w, h, label, title in page.js(ICONS):
            assert w >= 44 and h >= 44, (name, w, h)
            assert label and title, name
        # Play's disc in the page's accent, light or dark.
        accent = page.js("(() => { const p = document.createElement('i'); p.style.color = 'var(--accent)';"
                         " document.body.append(p); const c = getComputedStyle(p).color; p.remove(); return c; })()")
        assert page.js("getComputedStyle(document.querySelector('#play .gp-disc')).backgroundColor") == accent
        # Scrolled to the end, the score's last line is above the bar.
        page.js("scrollTo(0, document.documentElement.scrollHeight)")
        time.sleep(0.3)
        score = page.js("document.getElementById('score').getBoundingClientRect().bottom")
        assert score <= page.js(f"{FOOT}.getBoundingClientRect().top"), score
        assert page.js("document.documentElement.scrollWidth <= document.documentElement.clientWidth") is True
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()


def test_more_holds_the_file_and_closes_as_a_menu_does(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url)
    try:
        assert page.wait(RENDERED, 30)
        assert page.js("document.getElementById('gp-more').open") is False
        page.click("#gp-more > summary")
        assert page.js("document.getElementById('gp-more').open") is True
        assert page.js("document.getElementById('gp-file').textContent") == "Download"
        assert page.js("document.getElementById('stop').textContent") == "Back to the start"
        assert page.js("document.querySelector('#gp-more .view')") is None
        page.press("Escape")
        assert page.js("document.getElementById('gp-more').open") is False
        assert page.js("document.activeElement === document.querySelector('#gp-more > summary')") is True
        page.click("#gp-more > summary")
        page.click("#score")
        assert page.js("document.getElementById('gp-more').open") is False
        # A choice closes it: Back to the start.
        assert page.wait("!document.getElementById('stop').disabled", 30)
        page.click("#gp-more > summary")
        page.click("#stop")
        assert page.js("document.getElementById('gp-more').open") is False
    finally:
        page.close()


def test_view_holds_tab_only_and_score_and_tab_and_closes_as_a_menu_does(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url)
    try:
        assert page.wait(RENDERED, 30)
        view = "document.getElementById('gp-view')"
        assert page.js(f"{view}.open") is False
        page.click("#gp-view > summary")
        assert page.js(f"{view}.open") is True
        assert page.js("[...document.querySelectorAll('#gp-view .view label')].map((l) => l.textContent)") == [
            "Tab only", "Score and tab"]
        page.press("Escape")
        assert page.js(f"{view}.open") is False
        assert page.js("document.activeElement === document.querySelector('#gp-view > summary')") is True
        page.click("#gp-view > summary")
        page.click("#score")
        assert page.js(f"{view}.open") is False
        # One open at a time: More opening closes View.
        page.click("#gp-view > summary")
        page.click("#gp-more > summary")
        assert page.js(f"{view}.open") is False and page.js("document.getElementById('gp-more').open") is True
        page.press("Escape")
        page.click("#gp-view > summary")
        page.click(".view label:nth-of-type(1)")
        assert page.wait("window.caracoleGuitar.settings.display.staveProfile === alphaTab.StaveProfile.Tab")
        assert page.js(f"{view}.open") is False
    finally:
        page.close()


def test_tempo_opens_its_slider_over_the_bar_and_says_its_value(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(RENDERED + " && document.documentElement.dataset.player === 'ready'", 30)
        tool = "document.getElementById('tempo-open')"
        panel = "document.getElementById('tempo-panel')"
        assert page.js(f"{tool}.getAttribute('aria-expanded')") == "false"
        assert page.js(f"getComputedStyle({panel}).display") == "none"
        page.click("#tempo-open")
        assert page.js(f"{tool}.getAttribute('aria-expanded')") == "true"
        assert page.js(f"getComputedStyle({panel}).display") != "none"
        # A panel over the bar, within the screen, the slider wide enough to set.
        box = page.js(f"(() => {{ const r = {panel}.getBoundingClientRect(); return [r.bottom, r.left, r.right]; }})()")
        assert box[0] <= page.js(f"{FOOT}.getBoundingClientRect().top") and box[1] >= 0 and box[2] <= 390, box
        assert page.js("document.getElementById('tempo').getBoundingClientRect().width") >= 200
        # Its value said on the tool and in its title.
        page.js("(() => { const t = document.getElementById('tempo'); t.value = '75';"
                " t.dispatchEvent(new Event('input')); })()")
        assert page.js("document.getElementById('tempo-val').textContent") == "75%"
        assert page.js("document.getElementById('tempo-now').textContent") == "72 bpm · 75%"
        assert page.js(f"{tool}.title") == "Tempo: 75%"
        assert page.js("window.caracoleGuitar.playbackSpeed") == 0.75
        # Escape closes it, the focus back on the tool.
        page.js("document.getElementById('tempo').focus()")
        page.press("Escape")
        assert page.js(f"{tool}.getAttribute('aria-expanded')") == "false"
        assert page.js(f"getComputedStyle({panel}).display") == "none"
        assert page.js("document.activeElement.id") == "tempo-open"
        # A press outside closes it.
        page.click("#tempo-open")
        assert page.js(f"{tool}.getAttribute('aria-expanded')") == "true"
        page.click("#score")
        assert page.js(f"{tool}.getAttribute('aria-expanded')") == "false"
        # One open at a time: More opening closes it.
        page.click("#tempo-open")
        page.click("#gp-more > summary")
        assert page.js(f"{tool}.getAttribute('aria-expanded')") == "false"
        assert page.js(f"getComputedStyle({panel}).display") == "none"
        assert page.js("document.getElementById('gp-more').open") is True
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()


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


NOW = "document.getElementById('tempo-now').textContent"
SLIDE = "(() => {{ const t = document.getElementById('tempo'); t.value = '{v}'; t.dispatchEvent(new Event('input')); }})()"


def token_colour(page, name):
    """The computed colour of the page's token ``name``."""
    return page.js(f"(() => {{ const p = document.createElement('i'); p.style.color = 'var({name})';"
                   " document.body.append(p); const c = getComputedStyle(p).color; p.remove(); return c; })()")


def box(page, selector):
    return page.js(f"(() => {{ const r = document.querySelector({selector!r}).getBoundingClientRect();"
                   " return {top: r.top, bottom: r.bottom, left: r.left, right: r.right, height: r.height}; })()")


@pytest.mark.parametrize("size", [PHONE, {"width": 1280, "height": 800}], ids=["phone", "desk"])
def test_tempo_says_its_word_and_the_bpm_beside_the_slider(served, tmp_path, size):
    _, url = served
    page = opened(tmp_path, url, **size)
    try:
        assert page.wait(RENDERED + " && document.documentElement.dataset.player === 'ready'", 30)
        phone = size is PHONE
        if phone:
            page.click("#tempo-open")
        # The synthetic file's tempo, 96, at 100 %.
        assert page.js(NOW) == "96 bpm · 100%"
        assert page.js("getComputedStyle(document.getElementById('tempo-w')).display") != "none"
        assert page.js("document.getElementById('tempo-w').textContent") == "Tempo"
        assert accessible_names(page, "#tempo") == ["Tempo"]
        assert page.js("document.getElementById('tempo').getAttribute('aria-valuetext')") == "96 bpm, 100%"
        page.js(SLIDE.format(v=75))
        assert page.js(NOW) == "72 bpm · 75%"
        assert page.js("document.getElementById('tempo-val').textContent") == "75%"
        assert page.js("document.getElementById('tempo').getAttribute('aria-valuetext')") == "72 bpm, 75%"
        # The % muted, the bpm in the text's colour.
        assert page.js("getComputedStyle(document.getElementById('tempo-pct')).color") == token_colour(page, "--muted")
        assert page.js("getComputedStyle(document.getElementById('tempo-bpm')).color") == token_colour(page, "--text")
        word, words, slider = box(page, "#tempo-w"), box(page, "#tempo-now"), box(page, "#tempo")
        line = page.js("parseFloat(getComputedStyle(document.getElementById('tempo-now')).fontSize)")
        assert words["height"] < 2 * line, words  # the words on one line
        if phone:
            # "Tempo" at the left and the words at the right on one line, the slider under them at the panel's width.
            panel = box(page, "#tempo-panel")
            assert word["top"] == pytest.approx(words["top"], abs=2) and word["left"] < words["left"]
            assert slider["top"] > words["bottom"] - 1, (slider, words)
            assert slider["right"] - slider["left"] >= panel["right"] - panel["left"] - 40, (slider, panel)
            assert page.js("document.documentElement.scrollWidth <= document.documentElement.clientWidth") is True
        else:
            # In the bar: the word, the slider, the words, in a row; the bar's height as it was.
            assert word["right"] <= slider["left"] and slider["right"] <= words["left"]
            # The bar's height unchanged, 63 px with its line, though this file's five chips now scroll sideways.
            assert page.js("document.getElementById('tracks').scrollWidth > "
                           "document.getElementById('tracks').clientWidth") is True
            assert page.js(f"{FOOT}.getBoundingClientRect().height") == pytest.approx(63, abs=1)
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()


# One guitar track of four bars: 120 bpm, then 60 from bar 3.
TEMPOS = """\\title "Two tempos"
\\tempo 120
.
\\track "Lead guitar"
\\staff {score tabs}
\\tuning e4 b3 g3 d3 a2 e2
\\instrument 27
:4 0.1 2.1 3.1 0.1 | 3.2 1.2 0.2 1.2 | \\tempo 60 :4 0.1 2.1 3.1 0.1 | 3.2 1.2 0.2 1.2 |
"""


def test_the_bpm_follows_the_bar_the_cursor_is_in(cfg, conn, tmp_path):  # Review Focus 5
    server, url = served_from_tex(cfg, conn, tmp_path, TEMPOS)
    try:
        page = opened(tmp_path, url, **PHONE)
        try:
            assert page.wait(PLAYER.format(state="ready") + " && !document.getElementById('stop').disabled", 30)
            assert page.js("window.caracoleGuitar.score.masterBars[2].tempoAutomations[0].value") == 60
            assert page.js(NOW) == "120 bpm · 100%"  # nothing played yet: the file's first tempo
            assert page.wait("!!window.caracoleGuitar.tickCache", 15)
            page.js("window.caracoleGuitar.tickPosition = window.caracoleGuitar.tickCache.masterBars[2].start")
            assert page.wait(f"{NOW} === '60 bpm · 100%'", 15), page.js(NOW)
            # The slider moved in that bar: its tempo times the new %, not the file's first.
            page.js(SLIDE.format(v=55))
            assert page.js(NOW) == "33 bpm · 55%"
            page.click("#gp-more > summary")
            page.click("#stop")  # Back to the start
            assert page.wait(f"{NOW} === '66 bpm · 55%'", 15), page.js(NOW)
            assert page.js("window.caracoleViolations") == []
        finally:
            page.close()
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("head, sheet, said", [
    ("BPM- 127\n", None, "127 bpm · 100%"), ("", None, "100%"), ("", "Tempo: 132 bpm\n", "132 bpm · 100%"),
    ("BPM- 127\n", "Tempo: 132 bpm\n", "127 bpm · 100%")], ids=["stated", "none", "song", "stated-and-song"])
def test_a_text_tab_says_its_bpm_only_where_a_tempo_is_known(cfg, conn, tmp_path, head, sheet, said):
    # The bpm is the tempo played: the tab's own, else its song's sheet's (#gp's data-tempo, guitar_routes.song_tempo);
    # where neither states one, the converter's 90 is no tempo of the tab's, and the bar says the % alone.
    data = (head + "\n" + "".join(f"{n}|--{'1' if n == 'e' else '-'}--{'3' if n == 'e' else '-'}--|\n"
                                   for n in "eBGDAE")).encode()
    server, _, url = serving_text(cfg, conn, data)
    if sheet is not None:
        path = parse_qs(urlsplit(url).query)["file"][0]
        (cfg.library_dir / path).parent.joinpath("sheet (auto).txt").write_text(sheet + "[G]la\n", encoding="utf-8")
    page = opened(tmp_path, url, width=1280, height=800)
    try:
        assert page.wait(RENDERED + " && document.documentElement.dataset.player === 'ready'", 30)
        assert page.js(NOW) == said
        valuetext = "document.getElementById('tempo').getAttribute('aria-valuetext')"
        assert page.js(valuetext) == said.replace(" ·", ",")
        if said == "100%":
            assert page.js("document.getElementById('tempo-bpm').textContent") == ""
            assert page.js("getComputedStyle(document.getElementById('tempo-bpm')).display") == "none"
            # The % alone, in the text's colour.
            assert page.js("getComputedStyle(document.getElementById('tempo-pct')).color") == token_colour(
                page, "--text")
            page.js(SLIDE.format(v=80))
            assert page.js(NOW) == "80%"
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()
        server.shutdown()
        server.server_close()


def test_more_holds_the_file_and_back_to_the_start(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(PLAYER.format(state="ready") + " && !document.getElementById('play').disabled", 30)
        page.click("#play")
        assert page.wait("window.caracoleGuitar.timePosition > 500", 15)
        page.click("#gp-more > summary")
        menu = "document.getElementById('gp-settings')"
        assert page.js(f"{menu}.getBoundingClientRect().bottom") <= page.js(f"{FOOT}.getBoundingClientRect().top")
        assert page.js(f"{menu}.getBoundingClientRect().left") >= 0
        page.click("#stop")
        assert page.wait(PLAYER.format(state="paused"), 15)
        assert page.wait("window.caracoleGuitar.timePosition === 0", 15)
        assert page.js("document.getElementById('gp-more').open") is False
    finally:
        page.close()


def test_a_window_under_1200_px_has_the_tracks_tool_and_its_sheet(served, tmp_path):
    _, url = served
    page = opened(tmp_path, url, width=900, height=800)
    try:
        assert page.wait(RENDERED, 30)
        assert page.js("getComputedStyle(document.getElementById('tracks')).display") == "none"
        box = page.js("(() => { const r = document.getElementById('tracks-open').getBoundingClientRect();"
                      " return [r.width, r.height]; })()")
        assert box[0] >= 44 and box[1] >= 44, box
        page.click("#tracks-open")
        assert page.wait(f"{SHEET}.open", 5)
    finally:
        page.close()


def test_the_tab_s_note_is_an_info_button(cfg, conn, tmp_path):
    # With a mouse, which hovers (a touch screen's: test_on_a_touch_screen_the_tab_s_info_closes_…).
    from helpers.browser import FINE_POINTER

    server, _, url = serving_text(cfg, conn, fixture("ug-bars.txt").encode())
    page = opened(tmp_path, url, width=390, height=844, args=FINE_POINTER)
    try:
        assert page.wait(RENDERED, 30)
        button = "document.querySelector('#gp-note .gp-tip-btn')"
        words = "document.querySelector('#gp-note .gp-tip-text')"
        said = "Rhythm guessed from the spacing: this tab gives no rhythm."
        assert page.js(f"{button}.getAttribute('aria-label')") == "About this tab"
        # Its tooltip is its own popover (a title would show the words twice); the words describe the button.
        assert page.js(f"{button}.title") == ""
        assert page.js(f"document.getElementById({button}.getAttribute('aria-describedby')).textContent") == said
        assert page.js(f"{button}.getAttribute('aria-expanded')") == "false"
        box = page.js(f"(() => {{ const r = {button}.getBoundingClientRect(); return [r.width, r.height]; }})()")
        assert box[0] >= 44 and box[1] >= 44, box
        # Closed, the words are clipped but heard; tapped, they show; a second tap, Escape or a tap elsewhere close.
        assert page.js(f"{words}.getBoundingClientRect().width") <= 1
        assert accessible_names(page, "#gp-note .gp-tip-btn") == ["About this tab"]
        # Hovered, the words show; the pointer gone, they are clipped again.
        x, y = page.js(f"(() => {{ const r = {button}.getBoundingClientRect(); return [r.x + r.width / 2,"
                       " r.y + r.height / 2]; })()")
        page.send("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
        assert page.wait(f"{words}.getBoundingClientRect().width > 100", 5)
        page.send("Input.dispatchMouseEvent", type="mouseMoved", x=1, y=800)
        assert page.wait(f"{words}.getBoundingClientRect().width <= 1", 5)
        page.click("#gp-note .gp-tip-btn")
        assert page.js(f"{button}.getAttribute('aria-expanded')") == "true"
        assert page.js(f"{words}.getBoundingClientRect().width") > 100
        page.click("#gp-note .gp-tip-btn")
        assert page.js(f"{button}.getAttribute('aria-expanded')") == "false"
        page.click("#gp-note .gp-tip-btn")
        page.press("Escape")
        assert page.js(f"{button}.getAttribute('aria-expanded')") == "false"
        page.click("#gp-note .gp-tip-btn")
        page.click("#score")
        assert page.js(f"{button}.getAttribute('aria-expanded')") == "false"
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()
        server.shutdown()
        server.server_close()



def test_on_a_touch_screen_the_tab_s_info_closes_by_a_second_tap_or_escape(cfg, conn, tmp_path):
    from test_library_info_tip import tap

    server, _, url = serving_text(cfg, conn, fixture("ug-bars.txt").encode())
    page = opened(tmp_path, url, width=390, height=844, mobile=True)
    try:
        assert page.wait(RENDERED, 30)
        button = "document.querySelector('#gp-note .gp-tip-btn')"
        words = "document.querySelector('#gp-note .gp-tip-text')"
        tap(page, "#gp-note .gp-tip-btn")
        assert page.js(f"{button}.getAttribute('aria-expanded')") == "true"
        assert page.js(f"{words}.getBoundingClientRect().width") > 100
        tap(page, "#gp-note .gp-tip-btn")
        assert page.js(f"{button}.getAttribute('aria-expanded')") == "false"
        assert page.js(f"{words}.getBoundingClientRect().width") <= 1
        tap(page, "#gp-note .gp-tip-btn")
        page.press("Escape")
        assert page.js(f"{button}.getAttribute('aria-expanded')") == "false"
        assert page.js(f"{words}.getBoundingClientRect().width") <= 1
    finally:
        page.close()
        server.shutdown()
        server.server_close()


# --- Settings, in More: the tab's size and the theme, kept in the page's address ---------------------------------

MORE = "document.getElementById('gp-more')"
SUMMARY = "document.querySelector('#gp-more > summary')"
SCALE = "window.caracoleGuitar.settings.display.scale"
SIZE_NOW = "document.getElementById('size-now').textContent"
DRAWN = "Number(document.documentElement.dataset.rendered)"


def opened_in(tmp_path, url, scheme, **size):
    """As ``opened``, the system's colour scheme ``scheme`` from before the page's first moment."""
    try:
        page = Browser(tmp_path / "chrome", **size)
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    page.send("Page.addScriptToEvaluateOnNewDocument", source=WATCH)
    page.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": scheme}])
    page.open(url)
    return page


def reload(page):
    page.js("window.caracoleLeft = true")
    page.send("Page.reload")
    assert page.wait("window.caracoleLeft === undefined && document.readyState === 'complete'", 15)


def redrawn_after(page, before):
    """Whether the score was drawn again after ``before`` drawings, its bounds known."""
    return page.wait(f"{DRAWN} > {before} && window.caracoleGuitar.renderer.boundsLookup.isFinished", 30)


@pytest.mark.parametrize("size", [PHONE, {"width": 1280, "height": 800}], ids=["phone", "wide"])
def test_more_opens_settings_and_it_closes_as_the_spec_says(served, tmp_path, size):
    _, url = served
    page = opened(tmp_path, url, **size)
    try:
        assert page.wait(RENDERED, 30)
        foot = box(page, "#gp-foot")
        page.click("#gp-more > summary")
        assert page.js(f"{MORE}.open") is True
        panel = box(page, "#gp-settings")
        if size is PHONE:
            # A sheet at the foot, the screen's width, over the bar's top edge.
            assert panel["left"] == 0 and panel["right"] == 390, panel
            assert panel["bottom"] == pytest.approx(foot["top"], abs=1), (panel, foot)
        else:
            assert panel["right"] - panel["left"] == pytest.approx(400, abs=1), panel
            assert panel["right"] == pytest.approx(1280 - 16, abs=1), panel
            assert panel["bottom"] <= foot["top"] - 8 + 0.5, (panel, foot)
        # The bar's height is as it was: the panel opens over the tab.
        assert box(page, "#gp-foot")["height"] == pytest.approx(foot["height"], abs=0.5)
        # Its parts are thumbs' targets.
        small = page.js("[...document.querySelectorAll('#gp-settings button, #gp-settings a')]"
                        ".map((e) => e.getBoundingClientRect()).filter((r) => r.height < 44 || r.width < 44).length")
        assert small == 0
        # A press inside never closes it.
        page.click("#bigger")
        assert page.js(f"{MORE}.open") is True
        page.click("#theme-auto")
        assert page.js(f"{MORE}.open") is True
        # ×: closed, the focus back on More.
        page.click("#gp-settings-x")
        assert page.js(f"{MORE}.open") is False
        assert page.js(f"document.activeElement === {SUMMARY}") is True
        # Escape inside it: the same.
        page.click("#gp-more > summary")
        page.js("document.getElementById('smaller').focus()")
        page.press("Escape")
        assert page.js(f"{MORE}.open") is False
        assert page.js(f"document.activeElement === {SUMMARY}") is True
        # A press outside it.
        page.click("#gp-more > summary")
        page.click("#score")
        assert page.js(f"{MORE}.open") is False
        # More again.
        page.click("#gp-more > summary")
        page.click("#gp-more > summary")
        assert page.js(f"{MORE}.open") is False
        # One open at a time: View opening closes it.
        page.click("#gp-more > summary")
        page.click("#gp-view > summary")
        assert page.js(f"{MORE}.open") is False and page.js("document.getElementById('gp-view').open") is True
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()


# One guitar's 24 bars at 96: a score taller than a phone's window.
BARS_24 = ("\\title \"Long study\"\n\\tempo 96\n.\n\\track \"Lead guitar\"\n\\staff {score tabs}\n"
           "\\tuning e4 b3 g3 d3 a2 e2\n\\instrument 27\n" + " | ".join([":4 0.1 2.1 3.1 0.1"] * 24) + " |\n")
# The same, ten times as long.
BARS_240 = BARS_24.replace(" | ".join([":4 0.1 2.1 3.1 0.1"] * 24), " | ".join([":4 0.1 2.1 3.1 0.1"] * 240))
BAR_BOX = "window.caracoleGuitar.renderer.boundsLookup.findMasterBarByIndex({i}).visualBounds"
# Bar ``{i}``'s top in the window, by alphaTab's bounds (its index from 0).
BAR_TOP = ("(() => {{ const b = window.caracoleGuitar.renderer.boundsLookup.findMasterBarByIndex({i});"
           " return document.querySelector('#score .at-surface').getBoundingClientRect().top + b.visualBounds.y; }})()")


# The index of the first bar whose box ends below the window's top.
FIRST_IN_VIEW = """(() => { const lookup = window.caracoleGuitar.renderer.boundsLookup;
  const top = document.querySelector('#score .at-surface').getBoundingClientRect().top;
  for (const system of lookup.staffSystems) for (const bar of system.bars) {
    if (top + bar.visualBounds.y + bar.visualBounds.h > 0) return bar.index; }
  return null; })()"""


def test_a_size_redraws_the_score_and_keeps_the_bar_in_view(cfg, conn, tmp_path):
    server, url = served_from_tex(cfg, conn, tmp_path, BARS_24)
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(RENDERED, 30)
        page.js(f"scrollTo(0, scrollY + {BAR_TOP.format(i=11)} - 100)")
        time.sleep(0.3)
        assert page.js(BAR_TOP.format(i=11)) == pytest.approx(100, abs=2)
        # The bar kept: the first whose box ends below the window's top, its top where it was (12 px under the
        # window's top at the least).
        first = page.js(FIRST_IN_VIEW)
        assert first is not None and first <= 11
        place = max(12, page.js(BAR_TOP.format(i=first)))
        heading = page.js("getComputedStyle(document.querySelector('.gp-head h1')).fontSize")
        before = page.js(DRAWN)
        page.click("#gp-more > summary")
        page.click("#bigger")
        assert redrawn_after(page, before)
        assert page.js(SCALE) == pytest.approx(0.8 * 1.25)
        assert page.js(SIZE_NOW) == "125%"
        # That bar where it was once the drawing is over (postRenderFinished), and bar 12 still in view.
        assert page.wait(f"Math.abs({BAR_TOP.format(i=first)} - {place}) <= 2", 10), page.js(BAR_TOP.format(i=first))
        assert 0 <= page.js(BAR_TOP.format(i=11)) < box(page, "#gp-foot")["top"]
        assert page.js("location.hash") == "#size=125"
        # The page's own words keep their size.
        assert page.js("getComputedStyle(document.querySelector('.gp-head h1')).fontSize") == heading
        # Back to 100: no size in the address.
        before = page.js(DRAWN)
        page.click("#smaller")
        assert redrawn_after(page, before)
        assert page.js(SIZE_NOW) == "100%" and page.js("location.hash") == ""
        assert page.js(SCALE) == pytest.approx(0.8)
        # To 75, the smallest: A− says it is at its end, and a press draws nothing more.
        before = page.js(DRAWN)
        page.click("#smaller")
        assert redrawn_after(page, before)
        assert page.js(SIZE_NOW) == "75%" and page.js("location.hash") == "#size=75"
        assert page.js("document.getElementById('smaller').getAttribute('aria-disabled')") == "true"
        assert page.js("document.getElementById('bigger').getAttribute('aria-disabled')") == "false"
        before = page.js(DRAWN)
        page.click("#smaller")
        time.sleep(1)
        assert page.js(DRAWN) == before and page.js(SIZE_NOW) == "75%"
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()
        server.shutdown()
        server.server_close()


def test_a_size_pressed_while_a_theme_is_drawn_keeps_the_bar_in_view_through_its_own_drawing(cfg, conn, tmp_path):
    # Dark, then A+ as the theme's drawing begins (alphaTab's renderStarted), before it is over: that drawing, at the
    # old size and over first, is no size's, and the bar is put back where it was once the size's own is over.
    server, url = served_from_tex(cfg, conn, tmp_path, BARS_240)
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(RENDERED, 30)
        page.js(f"scrollTo(0, scrollY + {BAR_TOP.format(i=11)} - 100)")
        time.sleep(0.3)
        first = page.js(FIRST_IN_VIEW)
        assert first is not None and first <= 11
        place = max(12, page.js(BAR_TOP.format(i=first)))
        page.click("#gp-more > summary")
        before = page.js(DRAWN)
        page.js("(() => { let once = false; window.caracoleGuitar.renderStarted.on(() => {"
                " if (!once) { once = true; document.getElementById('bigger').click(); } });"
                " document.getElementById('theme-dark').click(); })()")
        assert redrawn_after(page, before + 1)
        assert page.js(SCALE) == pytest.approx(0.8 * 1.25)
        assert page.js(SIZE_NOW) == "125%"
        assert page.wait(f"Math.abs({BAR_TOP.format(i=first)} - {place}) <= 2", 10), page.js(BAR_TOP.format(i=first))
        assert page.js(FIRST_IN_VIEW) == first
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()
        server.shutdown()
        server.server_close()


def test_a_resize_drawn_while_a_size_is_owed_keeps_the_bar_through_the_size_s_own_drawing(cfg, conn, tmp_path):
    # Dark, then, as the theme's drawing begins, alphaTab's own resize drawing (a phone turned) and A+: the resize's
    # drawing is no press's (alphaTab's resize event, as it asks for one), and the bar is where it was once the size's
    # is over. (Here the drawings end close together; a resize's counted as a press's showed only when the size's
    # drawing was still underway two frames after it.)
    server, url = served_from_tex(cfg, conn, tmp_path, BARS_240)
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(RENDERED, 30)
        page.js(f"scrollTo(0, scrollY + {BAR_TOP.format(i=11)} - 100)")
        time.sleep(0.3)
        first = page.js(FIRST_IN_VIEW)
        place = max(12, page.js(BAR_TOP.format(i=first)))
        page.click("#gp-more > summary")
        before = page.js(DRAWN)
        page.js("(() => { const a = window.caracoleGuitar; window.resized = 0;"
                " a.resize.on(() => { window.resized += 1; }); let once = false; a.renderStarted.on(() => {"
                " if (!once) { once = true; a.triggerResize(); document.getElementById('bigger').click(); } });"
                " document.getElementById('theme-dark').click(); })()")
        assert redrawn_after(page, before + 2)
        assert page.js("window.resized") == 1
        assert page.js(SCALE) == pytest.approx(0.8 * 1.25)
        assert page.wait(f"Math.abs({BAR_TOP.format(i=first)} - {place}) <= 2", 10), page.js(BAR_TOP.format(i=first))
        assert page.js(FIRST_IN_VIEW) == first
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()
        server.shutdown()
        server.server_close()


# The reader's own scroll gestures, sent as the size's drawing begins.
GESTURES = {
    "wheel": "window.dispatchEvent(new WheelEvent('wheel', { deltaY: 600, bubbles: true }))",
    "touch": "document.getElementById('score').dispatchEvent(new Event('touchmove', { bubbles: true }))",
    "key": "document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'PageDown', bubbles: true }))",
}


@pytest.mark.parametrize("gesture", list(GESTURES))
def test_a_reader_who_scrolls_while_a_size_is_drawn_is_left_where_they_scrolled(cfg, conn, tmp_path, gesture):
    # A+, and the reader scrolls on while it is drawn: their scroll is the place now, never snapped back to the bar
    # kept before the press.
    server, url = served_from_tex(cfg, conn, tmp_path, BARS_240)
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(RENDERED, 30)
        page.js(f"scrollTo(0, scrollY + {BAR_TOP.format(i=11)} - 100)")
        time.sleep(0.3)
        page.click("#gp-more > summary")
        before = page.js(DRAWN)
        page.js("(() => { let once = false; window.caracoleGuitar.renderStarted.on(() => {"
                f" if (!once) {{ once = true; {GESTURES[gesture]}; scrollBy(0, 600); window.scrolled = scrollY; }} }});"
                " document.getElementById('bigger').click(); })()")
        assert redrawn_after(page, before)
        time.sleep(0.5)  # past the two frames a put-back waits for
        assert page.js(SIZE_NOW) == "125%"
        assert page.js("scrollY") == page.js("window.scrolled")
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize(("on", "key"), [("bigger", "PageDown"), ("link", " ")])
def test_a_scrolling_key_on_a_pressed_button_lets_the_kept_place_go(cfg, conn, tmp_path, on, key):
    # A+ clicked keeps the focus; PageDown there scrolls the page, as on the page itself: the reader's own scroll,
    # which lets the kept place go. Space on that button is its press, no scroll; on a link, which only Enter
    # presses, Space scrolls the page too.
    server, url = served_from_tex(cfg, conn, tmp_path, BARS_240)
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(RENDERED, 30)
        page.js(f"scrollTo(0, scrollY + {BAR_TOP.format(i=11)} - 100)")
        time.sleep(0.3)
        page.click("#gp-more > summary")
        before = page.js(DRAWN)
        page.js("(() => { const bigger = document.getElementById('bigger'); let once = false;"
                f" const at = {json.dumps(on)} === 'link' ? document.querySelector('a[href]') : bigger;"
                " window.caracoleGuitar.renderStarted.on(() => { if (!once) { once = true;"
                f" at.dispatchEvent(new KeyboardEvent('keydown', {{ key: {json.dumps(key)}, bubbles: true }}));"
                " scrollBy(0, 600); window.scrolled = scrollY; } });"
                " bigger.focus(); bigger.click(); })()")
        assert page.js("document.activeElement.id") == "bigger"
        assert page.js("document.querySelector('a[href]') !== null")
        assert redrawn_after(page, before)
        time.sleep(0.5)  # past the two frames a put-back waits for
        assert page.js("scrollY") == page.js("window.scrolled")
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()
        server.shutdown()
        server.server_close()


def test_a_drawing_at_no_width_keeps_no_place_for_a_later_press(cfg, conn, tmp_path):
    # The score hidden (width 0), Dark draws nothing and says nothing; shown again, the reader scrolls to another bar
    # and presses A+: that bar is kept, and the place seen before Dark is never put back.
    server, url = served_from_tex(cfg, conn, tmp_path, BARS_240)
    page = opened(tmp_path, url, **PHONE)
    try:
        assert page.wait(RENDERED, 30)
        page.js(f"scrollTo(0, scrollY + {BAR_TOP.format(i=11)} - 100)")
        time.sleep(0.3)
        page.click("#gp-more > summary")
        page.js("document.getElementById('score').style.display = 'none'")
        page.js("document.getElementById('theme-dark').click()")
        time.sleep(0.5)
        page.js("document.getElementById('score').style.display = ''")
        while True:  # shown again, alphaTab draws it at its width: settled
            settled = page.js(DRAWN)
            time.sleep(1.5)
            if page.js(DRAWN) == settled:
                break
        assert page.wait("window.caracoleGuitar.renderer.boundsLookup.isFinished", 30)
        page.js(f"scrollTo(0, scrollY + {BAR_TOP.format(i=40)} - 100)")
        time.sleep(0.3)
        first = page.js(FIRST_IN_VIEW)
        assert first is not None and first > 20
        place = max(12, page.js(BAR_TOP.format(i=first)))
        before = page.js(DRAWN)
        page.js("document.getElementById('bigger').click()")
        assert redrawn_after(page, before)
        assert page.wait(f"Math.abs({BAR_TOP.format(i=first)} - {place}) <= 2", 10), page.js(BAR_TOP.format(i=first))
        assert page.js(FIRST_IN_VIEW) == first
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()
        server.shutdown()
        server.server_close()


def test_a_phone_at_200_never_scrolls_sideways(served, tmp_path):  # Review Focus 4
    _, url = served
    page = opened(tmp_path, url + "#size=200", **PHONE)
    try:
        assert page.wait(RENDERED, 30)
        assert page.js(SIZE_NOW) == "200%"
        assert page.js(SCALE) == pytest.approx(1.6)
        assert page.js("document.getElementById('bigger').getAttribute('aria-disabled')") == "true"
        assert page.js("document.documentElement.scrollWidth") <= 390
        assert page.js(f"{FOOT}.getBoundingClientRect().height") == pytest.approx(63, abs=1)
    finally:
        page.close()


def test_three_presses_end_at_the_last_size(served, tmp_path):  # Review Focus 2
    _, url = served
    page = opened(tmp_path, url, width=1280, height=800)
    try:
        assert page.wait(RENDERED + " && window.caracoleGuitar.renderer.boundsLookup.isFinished", 30)
        first = page.js(f"{BAR_BOX.format(i=0)}.h")
        before = page.js(DRAWN)
        page.click("#gp-more > summary")
        page.js("for (let i = 0; i < 3; i += 1) document.getElementById('bigger').click()")
        assert page.js(SIZE_NOW) == "175%"
        assert redrawn_after(page, before)
        # The drawings settle, and the last is drawn at the last size: its first bar 1.75 times as tall.
        while True:
            settled = page.js(DRAWN)
            time.sleep(1.5)
            if page.js(DRAWN) == settled:
                break
        assert page.wait("window.caracoleGuitar.renderer.boundsLookup.isFinished", 10)
        assert page.js(SCALE) == pytest.approx(1.75)
        assert page.js(f"{BAR_BOX.format(i=0)}.h") == pytest.approx(first * 1.75, rel=0.02)
        assert page.js("window.caracoleGuitar.renderer.boundsLookup.isFinished") is True
        assert page.js("location.hash") == "#size=175"
    finally:
        page.close()


def pressed_theme(page):
    return pressed(page, "#theme button")


@pytest.mark.parametrize("scheme, theme", [("dark", "light"), ("light", "dark")])
def test_a_theme_chosen_wins_over_the_system_s_in_the_page_and_the_score(served, tmp_path, scheme, theme):
    _, url = served
    page = opened_in(tmp_path, url + "#theme=" + theme, scheme)
    try:
        assert page.wait(RENDERED, 30)
        assert page.js("document.documentElement.dataset.theme") == theme
        text, surface, _ = header_text(page)
        if theme == "light":
            assert luminance(text) < luminance(surface), (text, surface)  # dark on light
        else:
            assert luminance(text) > luminance(surface), (text, surface)  # light on dark
        assert contrast(text, surface) >= 4.5, (text, surface)
        assert page.js("getComputedStyle(document.documentElement).colorScheme") == theme
        assert pressed_theme(page) == [str(t == theme).lower() for t in ("auto", "light", "dark")]
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()


def serving_with_sheet(cfg, conn):
    """caracole serve with a song that has a sheet viewer and the synthetic score: it, and the score's page."""
    from helpers.rendered import rendered_song

    cfg = replace(cfg, alphatab_dir=alphatab_dir())
    song = rendered_song(conn, cfg)
    path = keep_guitar(conn, cfg, song, SYNTHETIC.read_bytes(), name="guitar-1.gp5")
    app = WebApp(cfg, JobQueue(lambda args, emit: 0), allowed=allowed_hosts("127.0.0.1"), csrf="tok")
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}/"
    return server, base + "guitar?" + urlencode({"file": path})


SHEET_HREF = "document.querySelector('a.gp-sheet').getAttribute('href')"


def test_pressing_a_theme_redraws_at_once_and_holds_the_system_s_flip(cfg, conn, tmp_path):  # Review Focus 3
    server, url = serving_with_sheet(cfg, conn)
    page = opened_in(tmp_path, url, "light")
    try:
        assert page.wait(RENDERED, 30)
        sheet = page.js(SHEET_HREF)
        assert "#" not in sheet
        before = page.js(DRAWN)
        page.click("#gp-more > summary")
        page.click("#theme-dark")
        assert page.js("document.documentElement.dataset.theme") == "dark"
        assert redrawn_after(page, before)
        text, surface, _ = header_text(page)
        assert luminance(text) > luminance(surface), (text, surface)  # light on dark
        assert page.js("location.hash") == "#theme=dark"
        assert page.js(SHEET_HREF) == sheet + "#theme=dark"
        assert pressed_theme(page) == ["false", "false", "true"]
        # Light, then the system goes dark: the page and the score stay light.
        before = page.js(DRAWN)
        page.click("#theme-light")
        assert redrawn_after(page, before)
        assert page.js(SHEET_HREF) == sheet + "#theme=light"
        before = page.js(DRAWN)
        page.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark"}])
        assert redrawn_after(page, before)
        text, surface, _ = header_text(page)
        assert luminance(text) < luminance(surface), (text, surface)  # dark on light
        assert contrast(text, surface) >= 4.5, (text, surface)
        # Auto: the system's (dark now), nothing in the address, the Sheet's link bare.
        before = page.js(DRAWN)
        page.click("#theme-auto")
        assert redrawn_after(page, before)
        assert page.js("document.documentElement.hasAttribute('data-theme')") is False
        assert page.js("location.hash") == "" and page.js(SHEET_HREF) == sheet
        text, surface, _ = header_text(page)
        assert luminance(text) > luminance(surface), (text, surface)
        assert page.js("window.caracoleViolations") == []
    finally:
        page.close()
        server.shutdown()
        server.server_close()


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
