"""caracole serve's tuner (web/tuner_routes.py, tuner_page.py), without a browser: one page, caracole's own, in no sandbox
(a sandboxed page is never given the microphone), that loads nothing. test_web_tuner_browser.py opens it."""

import re

import pytest

from caracole.inline import sha256_source
from caracole.library_name import LibraryName
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue

from test_web_app import ALLOWED, Recorder, get, header, post, text


def app(cfg, name="Tabs"):
    served = WebApp(cfg, JobQueue(Recorder()), allowed=ALLOWED, csrf="tok")
    served.library_name = LibraryName(name)
    return served


def markup(html):
    """The page without what its scripts and its stylesheet say."""
    return re.sub(r"<(script|style)>.*?</\1>", "", html, flags=re.S)


def test_the_tuner_is_caracoles_own_page_in_no_sandbox_and_runs_its_own_scripts_alone(cfg):
    answer = get(app(cfg), "/tuner")
    assert answer.status == 200 and header(answer, "Content-Type") == "text/html; charset=utf-8"
    html = text(answer)
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    styles = re.findall(r"<style>(.*?)</style>", html, re.S)
    assert len(styles) == 1 and len(scripts) == 3
    assert not re.findall(r"<(?:script|style|iframe|form|img)\b", markup(html))
    assert markup(html).count("<link") == 1  # its icon
    policy = dict(rule.strip().split(" ", 1) for rule in header(answer, "Content-Security-Policy").split(";"))
    assert policy == {"default-src": "'none'", "script-src": " ".join(map(sha256_source, scripts)),
                      "style-src": " ".join(map(sha256_source, styles)), "img-src": "data:", "base-uri": "'none'",
                      "form-action": "'none'", "frame-ancestors": "'none'"}


def test_it_loads_nothing_and_holds_nothing_of_the_library_but_its_name(cfg):
    html = text(get(app(cfg), "/tuner"))
    assert re.findall(r'(?:src|href)="(?!data:|#)([^"]*)"', html) == ["/"]  # the ‹, home
    assert "<title>Tuner · caracole · Tabs</title>" in html and html.count("Tabs") == 1
    assert "tok" not in markup(html)


@pytest.mark.parametrize("name", ["</title><script>alert(1)</script>", "__STYLE__ __SCRIPT__ & co"])
def test_a_librarys_name_is_its_characters_in_the_title(cfg, name):
    html = text(get(app(cfg, name), "/tuner"))
    plain = text(get(app(cfg), "/tuner"))
    title = re.search(r"<title>(.*?)</title>", html)[1]
    assert title == LibraryName(name).title("Tuner").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    assert html.replace(title, "") == plain.replace("Tuner · caracole · Tabs", "")


def test_it_is_only_read(cfg):
    page = get(app(cfg), "/tuner")
    assert page.status == 200 and get(app(cfg), "/tuner?from=elsewhere").body == page.body
    assert post(app(cfg), "/tuner", {}).status in (404, 405)
