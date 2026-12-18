"""An auto sheet's credit on its viewer: the YouTube video its audio came from, which render.py gives the page as its
data's ``video`` (test_render_all.py) and viewer.js draws as the last of the head's facts, after the model that heard
its chords (test_viewer_sheet_facts.py): YouTube's mark, the video's title a link to it, and its channel, muted. No
address and no "Audio from YouTube" on the page; served in its sandbox, the link opens YouTube in the same tab, as the
page's other links do, with no flag added to the sandbox."""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path

from helpers.browser import in_chromium
from helpers.icon_files import png
from helpers.viewer_pages import viewer

from caracole.chordpro import to_chordpro
from caracole.icons import sanitize
from caracole.viewer import build_viewer

URL = "https://www.youtube.com/watch?v=lzN7Thn3FV4"
ICON = "data:image/png;base64," + base64.b64encode(sanitize(png(32))).decode("ascii")
VIDEO = {"title": "Somos vikingos veganos - Hyperfanes", "href": URL, "channel": "kintanedu",
         "mark": {"name": "YouTube", "letters": "YT", "src": ICON}}
# An auto sheet from YouTube as render.py hands it to its viewer: without the line naming the video, which is
# the page's data instead.
AUTO = to_chordpro("[ch]Em[/ch]       [ch]C[/ch]\nSomos vikingos de prueba\n[ch]G[/ch]        [ch]D[/ch]\n"
                   "comemos lechuga de prueba\n", title="Vikingos veganos", artist="Nick Cani", auto=True)
FOLDER = Path("Nick Cani") / "Vikingos veganos"


def data_of(html: str) -> dict:
    return json.loads(re.search(r'<script type="application/json" id="song">(.*?)</script>', html, re.S).group(1))


def test_the_page_carries_the_video_in_its_data_and_its_place_after_the_model():
    html = build_viewer(AUTO, video=VIDEO)
    assert data_of(html)["video"] == VIDEO
    assert re.search(r'<div class="fact notice" data-fact="model"><dt>Chords from</dt><dd>[^<]*</dd></div>\n'
                     r'<div class="fact credit" data-fact="video" id="credit" hidden><dt></dt><dd></dd></div>\n</dl>\n',
                     html)


def test_a_page_given_no_video_has_neither():
    html = build_viewer(AUTO)
    assert "video" not in data_of(html) and 'id="credit"' not in html


# --- drawn, in Chromium ------------------------------------------------------------------------------------------


def written(tmp_path: Path, html: str) -> Path:
    page = tmp_path / FOLDER / "sheet (auto).html"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(html, encoding="utf-8")
    return page


@in_chromium
def test_an_address_that_isnt_a_youtube_videos_is_drawn_as_no_link(tmp_path):
    # render.py writes a watch address from the video's id alone; anything else in its place is no link at all.
    for href in ("javascript:alert(1)", "https://example.com/watch?v=lzN7Thn3FV4"):
        page = written(tmp_path, build_viewer(AUTO, video={**VIDEO, "href": href}))
        with viewer(tmp_path, page.as_uri()) as b:
            assert b.js("document.getElementById('credit').hidden && !document.querySelector('#credit a')")
