"""The tuner's page in Chromium (web/tuner.js), its microphone stood in for (helpers/tuner.py): what it makes of a note, the
ways a microphone is refused or lost, when it listens and when it must not, and the way back to the sheet. What it hears
is test_web_tuner_pitch.py's."""

import threading
from urllib.parse import urlencode

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError, no_lookups
from helpers.tuner import ARGS, state, tuner

from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

pytestmark = CHROMIUM_MARKS

SHEET = "/Traditional/Greensleeves/sheet.html#key=2&inst=ukulele"
BY_NAME = "laptop.test"  # the computer by its name, over http: an address no browser trusts


@pytest.fixture
def base(cfg):
    app = WebApp(cfg, JobQueue(lambda args, emit: 0), allowed=allowed_hosts("127.0.0.1", extra=[BY_NAME]), csrf="tok")
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


@pytest.fixture
def page(tmp_path):
    try:
        browser = Browser(tmp_path / "chrome", args=(*ARGS, no_lookups([BY_NAME])))
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    yield browser
    browser.close()


def becomes(page, *states, timeout=10):
    """Whether the tuner comes to one of ``states``, and which one it is at if not."""
    there = page.wait(f"{list(states)}.includes(document.documentElement.dataset.tuner)", timeout)
    return True if there else state(page)


def note(page):
    return page.js("document.getElementById('note').textContent")


def named(page):
    """The notes the chart names, from its top: each name's text, in the order they stand on the screen."""
    return page.js("""["above", "here", "below"].map((id) => document.getElementById(id))
      .filter((name) => name.checkVisibility({ visibilityProperty: true }))
      .sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top).map((name) => name.textContent)""")


# How far the sound's dot stands under its note's line, where that note is named, as a share of a semitone.
UNDER = """(() => { const middle = (id) => { const box = document.getElementById(id).getBoundingClientRect();
  return (box.top + box.bottom) / 2; };
  return (middle("dot") - middle("here")) / (middle("below") - middle("here")); })()"""


def stands(page, off, within=2):
    """Whether the dot comes to stand ``off`` cents over its note's line (under it: less than 0)."""
    return page.wait(f"Math.abs({UNDER} + {off} / 100) <= {within} / 100") or page.js(UNDER)


# Where the equalizer's bars reach out furthest from their edge, in cents over the note's line; null while they rest.
REACH = """(() => { const bars = document.getElementById("bars"), whole = bars.getTotalLength(); let far = null;
  for (let at = 0; at <= whole; at += whole / 2000) {
    const spot = bars.getPointAtLength(at);
    if (!far || spot.x < far.x) far = spot;
  }
  return far.x < 75 ? 0 - far.y : null; })()"""


def told(page):
    """Whether a screen reader is told the very words shown under the note."""
    return page.wait("document.getElementById('words').textContent.length > 0 &&"
                     " document.getElementById('said').textContent === document.getElementById('words').textContent")


def hash_of(**asked):
    return "#" + urlencode(asked)


# --- what it shows ------------------------------------------------------------------------------------------------


def test_it_asks_for_the_microphone_as_it_is_and_names_the_note(page, base):
    page.send("Network.enable")
    tuner(page, base + "/tuner")
    assert becomes(page, "tuned") is True
    assert note(page) == "A2" and stands(page, 0) is True
    want = page.js("mic.want")["audio"]
    assert [want[name] for name in ("echoCancellation", "noiseSuppression", "autoGainControl")] == [False] * 3
    assert page.js("refused") == []
    asked = [e["params"]["request"]["url"] for e in page.events if e.get("method") == "Network.requestWillBeSent"]
    assert [url for url in asked if not url.startswith("data:")] == [base + "/tuner"]


@pytest.mark.parametrize("off, said, words", [(-30, "low", "Too low"), (-12, "low", "Too low"), (0, "tuned", "In tune"),
                                              (17, "high", "Too high"), (30, "high", "Too high")])
def test_it_says_which_way_a_note_is_off_and_stands_as_far_over_or_under_its_line(page, base, off, said, words):
    tuner(page, base + "/tuner", f"mic.hertz = 196 * 2 ** ({off} / 1200);")
    assert becomes(page, said) is True and note(page) == "G3"
    assert page.js("document.getElementById('words').textContent") == words
    assert stands(page, off) is True


def test_the_notes_beside_the_one_heard_are_named_over_and_under_it(page, base):
    tuner(page, base + "/tuner")
    assert becomes(page, "tuned") is True and named(page) == ["A#2", "A2", "G#2"]
    page.js("mic.tone.frequency.value = 130.81; 0")
    assert page.wait("document.getElementById('here').textContent === 'C3'") and named(page) == ["C#3", "C3", "B2"]
    page.open(base + "/tuner?flats" + hash_of(tuning="Eb Ab Db Gb Bb Eb"))
    assert becomes(page, "tuned") is True and named(page) == ["Bb2", "A2", "Ab2"]
    page.js("mic.loud.gain.value = 0; 0")
    assert becomes(page, "waiting", "dumb") is True and named(page) == []


@pytest.mark.parametrize("off", [-30, 0, 17])
def test_the_bars_reach_out_for_the_sound_at_its_own_height_and_rest_once_it_is_gone(page, base, off):
    tuner(page, base + "/tuner", f"mic.hertz = 196 * 2 ** ({off} / 1200);")
    assert becomes(page, "low", "tuned", "high") is True
    assert page.wait(f"{REACH} !== null && Math.abs({REACH} - {off}) < 5") or page.js(REACH)
    page.js("mic.loud.gain.value = 0; 0")
    assert becomes(page, "waiting", "dumb") is True
    assert page.wait(f"{REACH} === null")


@pytest.mark.parametrize("motion", ["no-preference", "reduce"])
def test_what_it_heard_trails_behind_the_sound_but_where_less_motion_is_asked_for(page, base, motion):
    page.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": motion}])
    tuner(page, base + "/tuner", "mic.hertz = 108;")
    assert becomes(page, "low") is True
    trails = """(() => { const trail = document.getElementById("trail"), box = trail.getBoundingClientRect();
      return trail.checkVisibility() && box.width > 20; })()"""
    page.js("mic.tone.frequency.linearRampToValueAtTime(110, mic.tone.context.currentTime + 1); 0")
    assert becomes(page, "tuned") is True
    assert page.js(trails) is (motion == "no-preference")
    assert (page.js(REACH) is None) is (motion == "reduce")
    assert stands(page, 0) is True


def test_a_string_brought_up_to_its_note_comes_into_tune(page, base):
    tuner(page, base + "/tuner", "mic.hertz = 142;")
    assert becomes(page, "low", "high") is True
    page.js("mic.tone.frequency.linearRampToValueAtTime(146.83, mic.tone.context.currentTime + 1); 0")
    assert becomes(page, "tuned") is True
    assert note(page) == "D3"


def test_the_note_stays_to_be_read_once_it_has_died_away_and_then_goes(page, base):
    tuner(page, base + "/tuner")
    assert becomes(page, "tuned") is True
    page.js("mic.loud.gain.value = 0; 0")
    assert becomes(page, "last") is True and note(page) == "A2"
    assert becomes(page, "waiting", "dumb") is True and "A" not in note(page)


def test_a_microphone_that_gives_no_sound_at_all_is_told_from_a_quiet_room(page, base):
    tuner(page, base + "/tuner")
    assert becomes(page, "tuned") is True
    page.js("mic.loud.gain.value = 0; 0")
    assert becomes(page, "dumb") is True
    assert told(page) is True
    page.js("mic.loud.gain.value = 0.1; 0")
    assert becomes(page, "tuned") is True


def test_a_screen_reader_hears_that_it_listens(page, base):
    tuner(page, base + "/tuner", "mic.hertz = 4;")  # no note, but not silent either
    assert becomes(page, "waiting") is True
    assert told(page) is True


@pytest.mark.parametrize("rate", [16000, 96000])
def test_it_hears_at_the_rate_its_microphone_has(page, base, rate):
    tuner(page, base + "/tuner", f"""const Plain = window.AudioContext;
      window.AudioContext = class extends Plain {{ constructor(how) {{ super({{ ...how, sampleRate: {rate} }}); }} }};""")
    assert becomes(page, "tuned") is True
    assert note(page) == "A2"


def test_a_is_440_hertz_whatever_the_page_is_given(page, base):
    # The owner's word of 2026-12-31: no other, and nothing to choose one with.
    tuner(page, base + "/tuner" + hash_of(a="442", a4="442", tuning="A=442"),
          "mic.hertz = 442; for (const key of ['a', 'a4', 'caracole-tuner-a']) localStorage.setItem(key, '442');")
    assert becomes(page, "high") is True and note(page) == "A4"
    assert stands(page, 7.85, within=1) is True
    assert page.js("[...document.querySelectorAll('button, input, select')].map((one) => one.id)") == ["listen"]


# --- the sheet it was opened from ---------------------------------------------------------------------------------


def test_the_sheets_tuning_is_shown_as_its_words_alone(page, base):
    tuner(page, base + "/tuner" + hash_of(tuning="E A D G B E"))
    assert page.js("[document.getElementById('tuning').hidden, document.getElementById('tuning-now').textContent]") == [
        False, "E A D G B E"]
    page.open(base + "/tuner?another" + hash_of(tuning="<img src=x onerror=alert(1)>"))
    assert page.js("document.getElementById('tuning-now').textContent").startswith("<img src=x")
    assert page.js("document.querySelectorAll('img').length") == 0
    page.open(base + "/tuner?none")
    assert page.js("document.getElementById('tuning').hidden") is True


def test_notes_are_named_as_the_sheets_tuning_names_them(page, base):
    tuner(page, base + "/tuner" + hash_of(tuning="Eb Ab Db Gb Bb Eb"), "mic.hertz = 77.78;")
    assert becomes(page, "tuned") is True and note(page) == "Eb2"
    for i, (tuning, name) in enumerate([("Drop D", "D#2"), ("EADGBE", "D#2"), ("half step down", "Eb2"), ("eb standard", "Eb2")]):
        page.open(f"{base}/tuner?{i}" + hash_of(tuning=tuning))
        assert becomes(page, "tuned") is True and note(page) == name, tuning


@pytest.mark.parametrize("asked, leads", [
    (SHEET, SHEET), ("", "/"), ("https://elsewhere.example/sheet.html", "/"), ("//elsewhere.example/x", "/"),
    ("/\\elsewhere.example/x", "/"), ("javascript:alert(1)", "/"), ("http://[", "/")])
def test_the_way_back_is_the_sheets_address_and_never_another_sites(page, base, asked, leads):
    tuner(page, base + "/tuner" + (hash_of(**{"from": asked}) if asked else ""))
    assert page.js("document.getElementById('back').href") == base + leads


def test_back_goes_back_to_the_page_it_was_opened_from_and_closes_the_microphone(page, base):
    tuner(page, base + "/search?q=before")
    page.leave(f"location.assign('/tuner' + {hash_of(**{'from': '/search?q=elsewhere'})!r})")
    assert becomes(page, "tuned") is True
    page.js("window.caracoleLeft = true")
    page.click("#back")
    assert page.wait("location.search === '?q=before' && document.readyState === 'complete'")


def test_back_in_a_tab_of_its_own_opens_the_sheet(page, base):
    page.js(f"location.replace({base + '/tuner' + hash_of(**{'from': '/search?q=sheet'})!r}); 0")
    assert page.wait("location.pathname === '/tuner' && document.readyState === 'complete' && history.length === 1")
    page.click("#back")
    assert page.wait("location.search === '?q=sheet'")


# --- a microphone refused, lost, or not to be held -----------------------------------------------------------------


@pytest.mark.parametrize("fails, said", [("NotAllowedError", "refused"), ("NotFoundError", "none"),
                                         ("NotReadableError", "busy"), ("AbortError", "busy")])
def test_a_microphone_it_cant_have_is_said_and_asked_for_again_by_listen(page, base, fails, said):
    tuner(page, base + "/tuner", f"mic.fail = {fails!r};")
    assert becomes(page, said) is True
    assert page.js("document.getElementById('message').textContent.trim().length") > 10
    page.js("mic.fail = ''; 0")
    page.click("#listen")
    assert becomes(page, "tuned") is True
    assert page.js("[mic.open, document.getElementById('listen').checkVisibility()]") == [1, False]


def test_at_an_address_browsers_dont_trust_it_says_so_and_asks_for_nothing(page, base):
    tuner(page, base.replace("127.0.0.1", BY_NAME) + "/tuner#tuning=DADGAD")
    assert page.js("[window.isSecureContext, navigator.mediaDevices === undefined]") == [False, True]
    assert becomes(page, "insecure") is True
    assert page.js("document.getElementById('listen').checkVisibility()") is False
    here = page.js("[...document.querySelectorAll('#message a')].map((a) => a.href)")
    assert here == [base + "/tuner#tuning=DADGAD"]
    title, message, said = page.js("['title', 'message', 'said'].map((id) => document.getElementById(id).textContent)")
    assert said == f"{title}. {message}"  # what a screen reader is told, its address too


def test_from_the_safe_address_it_gives_back_is_at_the_sheet(page, base):
    tuner(page, base.replace("127.0.0.1", BY_NAME) + "/search?q=before")
    page.leave(f"location.assign('/tuner' + {hash_of(**{'from': '/search?q=elsewhere'})!r})")
    assert becomes(page, "insecure") is True
    page.click("#message a")
    assert page.wait("location.hostname === '127.0.0.1' && document.readyState === 'complete'")
    assert becomes(page, "tuned") is True
    page.click("#back")
    assert page.wait("location.search === '?q=before' && document.readyState === 'complete'"), page.js("location.href")


def test_a_browser_that_wants_a_press_first_gets_one(page, base):
    tuner(page, base + "/tuner", """window.held = true;
      const Plain = window.AudioContext;
      window.AudioContext = class extends Plain {
        get state() { return held ? "suspended" : super.state; }
        resume() { return held ? new Promise(() => {}) : super.resume(); }
      };""")
    assert becomes(page, "press") is True
    assert page.js("mic.open") == 0
    page.js("window.held = false; 0")
    page.click("#listen")
    assert becomes(page, "tuned") is True


def test_a_microphone_that_goes_away_leaves_no_note_standing(page, base):
    tuner(page, base + "/tuner")
    assert becomes(page, "tuned") is True
    page.js("mic.track.dispatchEvent(new Event('ended')); 0")
    assert becomes(page, "gone") is True
    page.click("#listen")
    assert becomes(page, "tuned") is True and page.js("mic.open") == 1


def test_hidden_it_closes_the_microphone_and_shown_it_opens_it_again(page, base):
    tuner(page, base + "/tuner")
    assert becomes(page, "tuned") is True
    page.js("shown(false); 0")
    assert page.wait("mic.open === 0")
    page.js("shown(true); 0")
    assert becomes(page, "tuned") is True and page.js("mic.open") == 1


def test_shown_and_hidden_in_quick_turns_it_never_holds_two(page, base):
    tuner(page, base + "/tuner")
    assert becomes(page, "tuned") is True
    page.js("for (let i = 0; i < 9; i++) { shown(false); shown(true); } 0")
    assert becomes(page, "tuned") is True and page.js("[mic.open, mic.most]") == [1, 1]
    page.js("for (let i = 0; i < 9; i++) { shown(true); shown(false); } 0")
    assert page.wait("mic.open === 0 && mic.waiting.length === 0")


@pytest.mark.parametrize("leaves", ["shown(false)", "dispatchEvent(new PageTransitionEvent('pagehide'))"])
def test_a_microphone_allowed_once_you_have_gone_is_closed_at_once(page, base, leaves):
    tuner(page, base + "/tuner", "mic.hold = true;")
    assert page.wait("mic.asked === 1")
    page.js(f"{leaves}; mic.hold = false; mic.answer(); 0")
    assert page.wait("mic.most === 1 && mic.open === 0")
    page.js("shown(true); 0")
    assert becomes(page, "tuned") is True and page.js("mic.open") == 1


def test_a_question_never_answered_says_nothing_over_a_tuner_that_hears(page, base):
    tuner(page, base + "/tuner", "mic.hold = true;")
    assert page.wait("mic.asked === 1")
    page.js("""dispatchEvent(new PageTransitionEvent('pagehide'));
      mic.hold = false;
      dispatchEvent(new PageTransitionEvent('pageshow')); 0""")
    assert becomes(page, "tuned") is True
    page.js("new Promise((done) => setTimeout(done, 1500))")
    assert state(page) == "tuned" and page.js("document.getElementById('face').checkVisibility()") is True


def test_a_refusal_is_not_asked_again_by_the_page_itself(page, base):
    # Android's own question hides the page while it is up: shown again, the page must not ask once more.
    tuner(page, base + "/tuner", "mic.hold = true; mic.fail = 'NotAllowedError';")
    assert page.wait("mic.asked === 1")
    page.js("shown(false); mic.answer(); 0")
    assert becomes(page, "refused") is True
    page.js("shown(true); 0")
    assert state(page) == "refused" and page.js("mic.asked") == 1


def test_it_stops_listening_after_two_minutes_without_a_note(page, base):
    tuner(page, base + "/tuner")
    assert becomes(page, "tuned") is True
    page.js("clock.ahead += 119000; 0")  # the note still sounds: it goes on
    assert becomes(page, "low", "high", "near", "tuned") is True and page.js("mic.open") == 1
    page.js("mic.loud.gain.value = 0; 0")
    assert becomes(page, "last", "waiting", "dumb") is True
    page.js("clock.ahead += 121000; 0")
    assert becomes(page, "quiet") is True and page.js("mic.open") == 0
    page.click("#listen")
    assert page.wait("mic.open === 1")


@pytest.mark.parametrize("closed", ["clock.ahead += 121000", "mic.track.dispatchEvent(new Event('ended'))"])
@pytest.mark.parametrize("away,back", [
    ("shown(false)", "shown(true)"),  # the app left and opened again, by its button on the home screen say
    ("dispatchEvent(new PageTransitionEvent('pagehide'))", "dispatchEvent(new PageTransitionEvent('pageshow'))")])
def test_come_back_to_it_listens_again_though_it_had_stopped_by_itself(page, base, closed, away, back):
    tuner(page, base + "/tuner")
    assert becomes(page, "tuned") is True
    page.js("mic.loud.gain.value = 0; 0")
    assert becomes(page, "last", "waiting", "dumb") is True
    page.js(f"{closed}; 0")
    assert becomes(page, "quiet", "gone") is True and page.js("mic.open") == 0
    page.js(f"{away}; 0")
    assert page.js("mic.open") == 0
    page.js(f"{back}; 0")
    assert page.wait("mic.open === 1") and becomes(page, "waiting", "dumb") is True
