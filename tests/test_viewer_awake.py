"""Keeping the screen on (screen.js's ``caracoleScreen.awake``, which viewer.js and harptab.js call): while a viewer
page shows, a screen wake lock until the minutes More's Keep the screen on sets have passed since the last touch, key
or scroll (10 by default, Off to 60 by 5), and always while autoscroll counts in and scrolls. The page asks for it
again when it shows again, and never through ``navigator.permissions.query``, which Android's WebView answers "denied"
while it grants the lock. ``html[data-awake="1"]`` while the page holds one.

The minutes are kept for every page as the theme is: localStorage ``caracole-viewer-awake``, and ``awake=`` in the
address while they aren't 10, which a link to another page of the song and a songbook's next song take on, so that
they hold where the browser keeps nothing (caracole serve's sandbox). The harmonica tab's page has no control of its
own and follows them.

Each page is opened with a wake lock that writes down what it is asked and long timers held back (helpers/
viewer_pages.py's ``WAKE_LOCK`` and ``LONG_TIMERS``): ``skip(ms)`` passes minutes in a moment.
"""

from __future__ import annotations


from helpers.browser import CHROMIUM_MARKS
from helpers.viewer_pages import DENIED, LONG_TIMERS, WAKE_LOCK, key, tap, viewer, written
from test_viewer_scroll import LONG

pytestmark = CHROMIUM_MARKS  # every test here opens a page in Chromium

FAKES = [WAKE_LOCK, LONG_TIMERS]
MINUTE = 60_000
HELD = "document.documentElement.dataset.awake === '1'"
STATE = "document.getElementById('pill').dataset.state"


def wake_log(b) -> list[str]:
    return list(b.js("wakeLog"))


def held(b) -> bool:
    return b.js(HELD)


def scrolling(b) -> None:
    """Autoscroll started from the bar, then pressed again: running, with no countdown."""
    b.click("#scroll")
    b.click("#go")
    assert b.wait(STATE + " === 'running'")


def test_the_screen_stays_on_ten_minutes_after_the_last_touch(tmp_path):
    with viewer(tmp_path, written(tmp_path, LONG), before=FAKES) as b:
        assert b.wait(HELD)
        opened = wake_log(b)
        b.js(f"skip(9 * {MINUTE})")
        nine = [wake_log(b), held(b)]
        tap(b, "#sheet .w")  # a touch: ten minutes from now
        b.js(f"skip(9 * {MINUTE})")
        later = [wake_log(b), held(b)]
        b.js("skip(61000)")
        gone = [wake_log(b), held(b)]
        key(b, "a", 65)  # a key: on again
        assert b.wait("wakeLog.length === 3 && " + HELD)
        back = wake_log(b)
    assert opened == ["request screen"]
    assert nine == [["request screen"], True] and later == [["request screen"], True]
    assert gone == [["request screen", "release"], False]
    assert back == ["request screen", "release", "request screen"]


def test_autoscroll_keeps_it_on_past_the_minutes(tmp_path):
    with viewer(tmp_path, written(tmp_path, LONG), before=FAKES) as b:
        assert b.wait(HELD)
        scrolling(b)
        b.js(f"skip(15 * {MINUTE})")
        running = [wake_log(b), held(b), b.js(STATE)]
        tap(b, "#sheet .w")  # a finger pauses it: ten minutes from now
        assert b.wait(STATE + " === 'paused'")
        paused = [wake_log(b), held(b)]
        b.js(f"skip(10 * {MINUTE} + 1000)")
        after = [wake_log(b), held(b)]
    assert running == [["request screen"], True, "running"]
    assert paused == [["request screen"], True]
    assert after == [["request screen", "release"], False]


def test_a_denied_permission_never_stops_it(tmp_path):
    with viewer(tmp_path, written(tmp_path, LONG), before=[*FAKES, DENIED]) as b:
        assert b.wait(HELD)
        scrolling(b)
        seen = [wake_log(b), held(b), b.js("queried")]
    assert seen == [["request screen"], True, 0]
