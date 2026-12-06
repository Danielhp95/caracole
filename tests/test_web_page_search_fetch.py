"""helpers.search_rows held to the library page: for each record of vectors/search-fetch/lookups.jsonl
(tests/test_conformance_search_fetch.py), its world served by a real ``caracole serve``, its query searched on the
library page in Chromium, and its line's Fetch pressed: the body of the ``POST /lookup`` the page sends is the record's
``posted`` (the form token aside), which the helper made from the same answer. The answer itself is the record's
``search``: the world, read back from the record's fixture, searches as the generator's did.
"""

from __future__ import annotations

import json
import threading
import time
from contextlib import closing
from pathlib import Path
from urllib.parse import parse_qs

import pytest
from helpers.browser import CHROMIUM_MARKS, Browser, BrowserError
from helpers.corpus import replay_fixture
from helpers.library_search import into_sites
from helpers.search_rows import MEMBERS
from test_conformance_search_fetch import LOOKUPS

from caracole import db
from caracole.config import load_config
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue
from caracole.web.search_routes import _found_for
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

pytestmark = CHROMIUM_MARKS


def records() -> list[dict]:
    return [r for r in map(json.loads, LOOKUPS.read_text("utf-8").splitlines()) if not r.get("header")]


class Served:
    """One record's world served: a ``caracole serve`` whose queue runs nothing, noting each ``POST /lookup``."""

    def __init__(self, where: Path, record: dict):
        self.cfg = load_config(None, env={"HOME": str(where / "home"), "STATE_DIRECTORY": str(where / "state"),
                                          "CACHE_DIRECTORY": str(where / "cache")})
        self.cfg.state_dir.mkdir(parents=True)
        self.cfg.library_dir.mkdir(parents=True)
        with closing(db.connect(self.cfg.db_path)) as conn:
            replay_fixture(conn, record["fixture"], self.cfg.library_dir)
            conn.commit()
        self.queue = JobQueue(lambda args, emit: 0)  # never started: the lookup is the record's, not this page's
        self.app = WebApp(self.cfg, self.queue, allowed=allowed_hosts("127.0.0.1"), csrf="tok",
                          searches_lacuerda=False, searches_youtube=False)
        self.posted: list[bytes] = []
        answer = self.app.handle

        def handle(request):
            if request.method == "POST" and request.target.startswith("/lookup"):
                self.posted.append(request.body)
            return answer(request)

        self.app.handle = handle
        self.server = make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}/"

    def answer(self, query: str) -> dict:
        with closing(db.connect(self.cfg.db_path)) as conn:
            found = json.loads(json.dumps(_found_for(self.app, conn, query)))
        return {k: found[k] for k in MEMBERS if k in found}

    def body(self, timeout: float = 10.0) -> bytes:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.posted:
                return self.posted[0]
            time.sleep(0.05)
        raise AssertionError("the page posted no lookup")

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def browser(tmp_path):
    try:
        page = Browser(tmp_path / "chrome")
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    yield page
    page.close()


def test_each_lines_fetch_posts_what_the_helper_says(tmp_path, browser):
    for n, record in enumerate(records()):
        served = Served(tmp_path / str(n), record)
        try:
            assert served.answer(record["query"]) == record["search"], record["case"]
            browser.open(served.base)
            into_sites(browser, record["query"])
            fetch = (f"document.querySelector({json.dumps('article.line[data-hit=' + json.dumps(record['line']) + ']')})"
                     "?.querySelector('.line-action button.line-fetch, .row-action button.line-fetch')")
            assert browser.wait(f"({fetch}) != null"), (record["case"], browser.js(
                "[...document.querySelectorAll('article.line')].map((l) => l.dataset.hit)"))
            browser.js(f"({fetch}).dataset.pressMe = '1'")
            browser.click("button[data-press-me]")
            body = {k: v for k, (v,) in parse_qs(served.body().decode("utf-8")).items()}
            assert body.pop("csrf") == "tok"
            assert body == record["posted"], record["case"]
        finally:
            served.close()
