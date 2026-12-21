"""A link held copies it (viewer/hold.js), on a sheet and on any page that inlines the script, the library's too: another
site's address, a file's name; a link about caracole is left alone, a tap still follows, and a copy the browser refuses
while the finger is down is made as it is lifted."""

from __future__ import annotations

import http.server
import threading
import time

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser
from helpers.viewer_pages import spot, tap_at, viewer
from test_viewer_credit import AUTO, VIDEO

from caracole.viewer import build_viewer
from caracole.viewer.page import HERE, viewer_csp

pytestmark = CHROMIUM_MARKS

# What the page copies, written down, the browser's own clipboard then asked; ``refuse``: how many times it says no.
COPIES = """(() => { window.copies = []; window.refuse = REFUSE;
  const real = navigator.clipboard && navigator.clipboard.writeText.bind(navigator.clipboard);
  const no = () => Promise.reject(new DOMException('not now', 'NotAllowedError'));
  const exec = document.execCommand.bind(document);
  document.execCommand = (...a) => (window.refused ? false : exec(...a));
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText(text) {
    window.refused = window.refuse > 0;
    window.refuse -= 1;
    if (window.refused) return no();
    window.copies.push(text);
    return real ? real(text) : Promise.resolve();
  } } });
})()"""
SAID = "(() => { const p = document.getElementById('held-say'); return p && !p.hidden ? p.textContent : ''; })()"


@pytest.fixture
def served():
    """``served(html)``: the page as caracole serve sends a sheet, in its sandbox; its address."""
    pages: dict[str, bytes] = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = pages.get(self.path.split("?")[0])
            self.send_response(200 if body else 404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            if body:
                self.send_header("Content-Security-Policy", viewer_csp(body))
            self.end_headers()
            self.wfile.write(body or b"")

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()

    def serve(html: str) -> str:
        pages["/sheet.html"] = html.encode("utf-8")
        return f"http://127.0.0.1:{server.server_address[1]}/sheet.html"

    yield serve
    server.shutdown()
    server.server_close()


def hold(b: Browser, selector: str, seconds: float = 0.7) -> None:
    x, y = spot(b, selector)
    b.send("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": x, "y": y}])
    time.sleep(seconds)
    b.send("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])


@pytest.mark.parametrize("refused", [0, 1])
def test_the_sheets_video_held_copies_its_address_and_says_so(tmp_path, served, refused):
    url = served(build_viewer(AUTO, video=VIDEO))
    with viewer(tmp_path, url, before=[COPIES.replace("REFUSE", str(refused))]) as b:
        hold(b, "#credit a")
        assert b.wait(f"{SAID} === 'Link copied'", 3), b.js(f"[{SAID}, copies, refuse]")
        assert set(b.js("copies")) == {VIDEO["href"]}  # twice where the browser itself refused the first
        assert b.js("location.pathname") == "/sheet.html"  # not followed


def test_what_each_link_held_copies_and_a_tap_still_follows(tmp_path):
    page = tmp_path / "links.html"
    page.write_text("""<!doctype html><meta name=viewport content="width=device-width"><body style="line-height:60px">
<a id=site href="https://tabs.example/tab/1">site</a><br><a id=pdf href="A/S/sheet.pdf">pdf</a><br>
<a id=gp href="A/S/guitar-1.gp5" download="A - S.gp5">gp</a><br><a id=song href="#song=3">song</a><br>
<a id=sheet href="A/S/sheet.html">sheet</a><br>
<div data-copy="Greensleeves.mp3"><a id=auto href="#auto">auto</a></div><p id=words>words</p>
<script>document.addEventListener("click", (e) => { (window.clicks = window.clicks || []).push(e.target.id);
  if (e.target.id !== "song") e.preventDefault(); });</script><script>"""
                    + (HERE / "hold.js").read_text(encoding="utf-8") + "</script>", encoding="utf-8")
    with Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as b:
        b.send("Page.addScriptToEvaluateOnNewDocument", source=COPIES.replace("REFUSE", "0"))
        b.open(page.as_uri())
        for name, said in (("site", "Link copied"), ("pdf", "Name copied"), ("gp", "Name copied"),
                           ("auto", "Name copied")):
            b.js("copies.length = 0; document.getElementById('held-say')?.setAttribute('hidden', '')")
            hold(b, f"#{name}")
            assert b.wait(f"copies.length && {SAID} === '{said}'", 3), (name, b.js(f"[{SAID}, copies]"))
            assert b.js("copies[0]") == {"site": "https://tabs.example/tab/1", "pdf": "sheet.pdf", "gp": "A - S.gp5",
                                         "auto": "Greensleeves.mp3"}[name]
        b.js("copies.length = 0")
        for name in ("song", "sheet", "words"):  # about caracole, or no link: nothing of ours
            hold(b, f"#{name}")
        assert b.js("copies") == []
        assert "site" not in (b.js("window.clicks") or [])
        b.js("window.clicks = []")
        tap_at(b, *spot(b, "#site"))
        assert b.wait("window.clicks.includes('site')", 3)  # a tap is a click as ever


def test_a_button_in_a_row_that_copies_a_name_is_a_button_held_or_tapped(tmp_path):
    page = tmp_path / "row.html"
    page.write_text("""<!doctype html><meta name=viewport content="width=device-width"><body style="line-height:60px">
<div data-copy="Greensleeves.mp3"><a id=auto href="#auto">auto</a> <button id=play>Play</button></div>
<script>document.addEventListener("click", (e) => { (window.clicks = window.clicks || []).push(e.target.id);
  e.preventDefault(); });</script><script>"""
                    + (HERE / "hold.js").read_text(encoding="utf-8") + "</script>", encoding="utf-8")
    with Browser(tmp_path / "chrome", width=390, height=844, mobile=True) as b:
        b.send("Page.addScriptToEvaluateOnNewDocument", source=COPIES.replace("REFUSE", "0"))
        b.open(page.as_uri())
        hold(b, "#play")
        time.sleep(0.5)
        assert b.js("copies") == []
        b.js("window.clicks = []")
        tap_at(b, *spot(b, "#play"))
        assert b.wait("window.clicks.includes('play')", 3)
        hold(b, "#auto")  # the row's link still copies the name
        assert b.wait("copies.length === 1", 3) and b.js("copies[0]") == "Greensleeves.mp3"
