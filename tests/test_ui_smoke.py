"""Every kind of page caracole writes or serves, opened in Chromium at a phone's width and a desktop's: it draws itself,
and nothing goes wrong on the way (helpers/shots.py ``load``): no exception its scripts throw, no console error, no
Content-Security-Policy violation, no page wider than its window. The pages are the demo library's
(helpers/demo_library.py), as the screenshots take them; what each page shows is the other tests', and the owner's to
look at (``python -m tests.helpers.shots``). The ui gate runs it (helpers/gates.py ``SMOKE``)."""

from __future__ import annotations

import pytest

from helpers import shots
from helpers.browser import CHROMIUM_MARKS

pytestmark = CHROMIUM_MARKS


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    from helpers.demo_library import serve

    cfg = shots.demo(tmp_path_factory.mktemp("demo"))
    server, url = serve(cfg, badge="Preview")
    yield url
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize("size", list(shots.SIZES))
@pytest.mark.parametrize("name", list(shots.PAGES))
def test_the_page_draws_itself_and_nothing_goes_wrong(served, tmp_path, name, size):
    page = shots.PAGES[name]
    seen = shots.load(served + page.address, size, ready=page.ready, picture=False, profile=tmp_path)
    assert seen.errors == []


# A page that does all that goes wrong: the check must see each one.
BROKEN = """<!DOCTYPE html><html><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'">
</head><body><script>
const wide = document.createElement("div");
wide.style.width = "3000px";
wide.textContent = "wide";
document.body.append(wide);
document.documentElement.dataset.ready = "1";
console.error("said wrong");
const image = new Image(); image.src = "data:image/png;base64,AAAA";
setTimeout(() => { throw new Error("thrown late"); }, 0);
</script></body></html>"""


def test_the_check_sees_an_exception_a_console_error_a_refusal_and_a_page_too_wide(tmp_path):
    page = tmp_path / "broken.html"
    page.write_text(BROKEN, encoding="utf-8")
    seen = shots.load(page.as_uri(), "phone", picture=False, profile=tmp_path)
    said = "\n".join(seen.errors)
    for words in ("overflow: the page is", "csp: img-src", "console: said wrong", "thrown late"):
        assert words in said, said
