"""The tuner a sheet's bar opens, for the phone: tests/conformance/vectors/web/tuner.jsonl, which the Kotlin port's
``server.tuner.TunerPage`` and ``routes.TunerRoutes`` replay (``server.testing.replays.TunerReplay``). A record a line:

- ``{"fn": "caracole.web.tuner_page.policy", "out": text}``: the page's policy, its hashes masked
  (``helpers.corpus.masked``);
- ``{"fn": "caracole.web.tuner_page.build_page", "library_name": [name, badge], "out": {"masked"}}``: the page of a
  library so named, its SHA-256 masked (each of ``page_assets()`` it inlines as ``\\0asset:NAME\\0``), and one page whole
  (``"page"``);
- ``{"fn": "GET", "target", "out": {"status", "headers", "masked"}}``: caracole serve's answer to a GET of ``target``
  for the phone's library (``NAME``): its headers in order, a policy's hashes masked, and its page by its digest masked.

Regenerate with ``CARACOLE_CORPUS=write nix develop -c pytest -q -n 0 tests/test_conformance_tuner.py``.
"""

from __future__ import annotations

from typing import Any

import pytest
from helpers.corpus import VECTORS, check, jsonl, masked, masked_digest

from caracole.library_assets import read
from caracole.library_name import LibraryName
from caracole.web import tuner_page
from caracole.web.app import Request, WebApp
from caracole.web.jobs import JobQueue
from caracole.web.pages import PAGE_STYLE, STYLESHEETS

MADE_BY = "tests/test_conformance_tuner.py"
VECTOR = VECTORS / "web" / "tuner.jsonl"

NAME = LibraryName("Music", "Phone")  # the library's name on the phone, after a sync gave it
# What the title may say: no name, a badge alone, letters past ASCII, markup, and a library called as a blank of the page.
NAMES = (NAME, LibraryName("", "Phone"), LibraryName("Tabs", None), LibraryName("", None), LibraryName("Ñandú’s 譜 𝄞", None),
         LibraryName("</title><script>\"R&B\" 'x'", "a < b"), LibraryName("__STYLE__ & __SCRIPT__ $1 \\1", "__TITLE__"))
TARGETS = ("/tuner", "/tuner?", "/tuner?from=%2FA%2FB%2Fsheet.html&tuning=E+A+D+G+B+E", "/tuner#from=%2F", "/tuner?%ff",
           "/%74uner", "/tuner/", "/Tuner", "/tuner.html")


def page_assets() -> list[tuple[str, str]]:
    """What an answer may inline, as ``helpers.corpus.masked`` takes it: the stylesheets caracole serve's own pages
    share, the tuner's own (theme.css, then tuner.css) and its scripts."""
    pitch, script = tuner_page.scripts()
    return [*((name, read(name)) for name in STYLESHEETS), ("tuner.css", tuner_page.style().removeprefix(PAGE_STYLE)),
            ("tuner_pitch.js", pitch), ("tuner.js", script)]


def page_record(name: LibraryName, whole: bool = False) -> dict[str, Any]:
    page = tuner_page.build_page(name)
    out: dict[str, Any] = {"fn": "caracole.web.tuner_page.build_page", "library_name": [name.name, name.badge],
                           "out": {"masked": masked_digest(page, page_assets(), any_of=True)}}
    if whole:
        out["page"] = masked(page, page_assets(), any_of=True)
    return out


def _app(cfg) -> WebApp:
    def runner(args, emit):
        raise AssertionError(f"the tuner ran {args}")

    app = WebApp(cfg, JobQueue(runner), allowed=frozenset({"localhost"}), csrf="tok", searches_lacuerda=False,
                 searches_youtube=False)
    app.library_name = NAME
    return app


def get_record(app: WebApp, target: str) -> dict[str, Any]:
    response = app.handle(Request("GET", target, {"host": "localhost", "sec-fetch-site": "same-origin"}))
    return {"fn": "GET", "target": target, "out": {
        "status": response.status, "headers": [[n, masked(v, ())] for n, v in response.headers],
        "masked": masked_digest(response.body.decode("utf-8"), page_assets(), any_of=True)}}


@pytest.fixture
def made(cfg) -> list[dict[str, Any]]:
    app = _app(cfg)
    return [{"fn": "caracole.web.tuner_page.policy", "out": masked(tuner_page.policy(), ())},
            *(page_record(name, whole=name is NAME) for name in NAMES), *(get_record(app, target) for target in TARGETS)]


def test_tuner_jsonl_is_the_tuner_s_answers(made):
    check(VECTOR, jsonl(made, corpus="web/tuner", made_by=MADE_BY))


def test_the_cases_meet_what_they_name(made):
    status = {r["target"]: r["out"]["status"] for r in made if r["fn"] == "GET"}
    assert status == {"/tuner": 200, "/tuner?": 200, "/tuner?from=%2FA%2FB%2Fsheet.html&tuning=E+A+D+G+B+E": 200,
                      "/tuner#from=%2F": 200, "/tuner?%ff": 200, "/%74uner": 200, "/tuner/": 404, "/Tuner": 404,
                      "/tuner.html": 404}
    whole = [r["page"] for r in made if "page" in r]
    assert len(whole) == 1 and "<title>Phone · Tuner · caracole · Music</title>" in whole[0]
    assert all(f"\0asset:{name}\0" in whole[0] for name in ("base.css", "tuner.css", "tuner_pitch.js", "tuner.js"))
