"""LaCuerda asked by the library page's bar, by itself, in a real browser.

A real ``caracole serve`` (as test_web_page_lacuerda.py's ``live``) serves the pages; its queue runs
``FakeSearch``: ``caracole lacuerda --search`` as the command takes what LaCuerda answers into its index, with no
request, saying how it goes as ``--progress`` does. LaCuerda's index holds Estopa (their page read) and Joaquín Sabina
(not read); a query whose song it lacks, "corazon de tiza", or whose artist's page caracole hasn't read, is
LaCuerda's to answer. The page always asks, with no button (the owner's choice of 2026-12-28): by itself once the query
has settled (the box unchanged for 1.5 s), never while you type on; or at once by Enter, which does nothing else (no
lookup). By itself once a search, however lately the last one of the same words was (the owner's choice of the same
day), its results loaded again no new one; by Enter each time; nothing for a query its index answers; and while
LaCuerda turns caracole back, or no more asks are left this hour, the page says that its search waits. How many asks a
page sent is what the server heard (``heard``, ``asks``), not the queue's jobs: the route joins an ask still running,
which would hide a page sending it twice.
"""

from __future__ import annotations

import json
import threading
import time
from datetime import UTC, datetime
from urllib.parse import parse_qs

import pytest
from conftest import add_song
from helpers.browser import CHROMIUM_MARKS, OFFLINE, ONLINE, Browser, BrowserError
from helpers.lacuerda_site import search_page
from test_web_page_lacuerda import BUNBURY, SABINA, TITLES, lacuerda
from test_web_page_search import GROUPS, sites

from caracole import db
from caracole import lacuerda_index as li
from caracole.get import PROGRESS_PREFIX
from caracole.health import record_block
from caracole.lacuerda import parse_search
from caracole.lacuerda_index import store_search
from caracole.web.app import WebApp
from caracole.web.jobs import JobQueue
from caracole.web.security import allowed_hosts
from caracole.web.server import make_server

pytestmark = CHROMIUM_MARKS

LINE = "((document.querySelector('.lacuerda-search') || {}).textContent || '')"
# The buttons on the screen that name LaCuerda, but the row that lists more of an artist's songs there.
BUTTONS = ("[...document.querySelectorAll('button')].filter((b) => /LaCuerda/.test(b.textContent) && "
           "!/^More on/.test(b.textContent) && b.getClientRects().length).map((b) => b.textContent)")
QUERY = "corazon de tiza"
ANSWERED = f"document.getElementById('found').dataset.query === '{QUERY}'"
NOTHING = f"Nothing found: LaCuerda has no song for “{QUERY}”."
SAYS_NOTHING = f"{LINE} === {json.dumps(NOTHING)}"
IMAGINARIOS = ("imaginarios", "Los Imaginarios", [("corazon_de_tiza", "Corazón de Tiza", "RT-12")])
# The artists' pages LaCuerda has, by the query that names them: their slug, their name and the page.
PAGES = {"bunbury": ("bunbury", "Bunbury", BUNBURY), "joaquin sabina": ("joaquin_sabina", "Joaquín Sabina", SABINA)}


def ask(query):
    """The command that asks LaCuerda for ``query``, whoever sends it: the page by itself, or Enter."""
    return ("lacuerda", f"--search={query}", "--progress")


class FakeSearch:
    """The queue's caracole: ``lacuerda --search`` takes what LaCuerda answers a query into the index, the page of the
    artist it names (``PAGES``), else a page of its search with Los Imaginarios' song, as the command does, with no
    request, its stage said as ``--progress`` says it."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.fails = False  # LaCuerda answers what caracole can't read
        self.lacks = False  # LaCuerda has no song for the query

    def __call__(self, args, emit):
        query = args[1].removeprefix("--search=")
        assert args == ask(query), args
        emit(PROGRESS_PREFIX + json.dumps({"stage": "search", "state": "running", "detail": "asking LaCuerda"}))
        time.sleep(0.4)  # long enough for the page to say it searches
        said = "Not searched: LaCuerda failed (cut short). Try again later." if self.fails else self.answer(query)
        emit(PROGRESS_PREFIX + json.dumps({"stage": "search", "state": "skipped" if self.fails else "done",
                                           "detail": said}))
        emit(said)
        return 0

    def answer(self, query):
        if self.lacks:
            return f"Nothing found: LaCuerda has no song for “{query}”."
        conn = db.connect(self.cfg.db_path)
        try:
            if query in PAGES:
                slug, name, page = PAGES[query]
                li.store_artist_page(conn, slug, page)
                conn.commit()
                return f"Read: LaCuerda's page of {name} lists 2 songs."
            store_search(conn, parse_search(search_page(IMAGINARIOS, query=query)))
            conn.commit()
            return f"Searched: LaCuerda has 1 song for “{query}”, in the catalogue."
        finally:
            conn.close()


@pytest.fixture
def heard():
    """What the server heard, in order: each request's method, target and form, as the pages sent it."""
    return []


@pytest.fixture
def live(cfg, heard):
    runner = FakeSearch(cfg)
    queue = JobQueue(runner)
    queue.start()
    app = WebApp(cfg, queue, allowed=allowed_hosts("127.0.0.1"), csrf="tok")
    answer = app.handle

    def handle(request):
        heard.append((request.method, request.target, parse_qs(request.body.decode("utf-8", "replace"))))
        return answer(request)

    app.handle = handle
    server = make_server(app, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/", queue, runner
    server.shutdown()
    server.server_close()
    queue.stop()


@pytest.fixture
def browser(tmp_path):
    try:
        page = Browser(tmp_path / "chrome")
    except BrowserError as e:
        pytest.skip(f"chromium couldn't run: {e}")
    yield page
    page.close()


def turned_back(cfg) -> None:
    """LaCuerda cools down after a block: nothing is asked of it."""
    conn = db.connect(cfg.db_path)
    record_block(conn, "lacuerda", datetime.now(UTC), "LaCuerda blocked caracole")
    conn.commit()
    conn.close()


def jobs(queue) -> list[tuple[str, ...]]:
    return [job.steps[0].args for job in queue.snapshot()]


def asks(heard) -> list[str]:
    """The queries the pages asked LaCuerda for, as the server heard them."""
    return [form.get("q", [""])[0] for method, target, form in heard
            if method == "POST" and target.split("?")[0] == "/lacuerda/search"]


def until(check, timeout=10.0):
    """Whether ``check()`` holds within ``timeout`` seconds."""
    deadline = time.monotonic() + timeout
    while not check():
        if time.monotonic() > deadline:
            return False
        time.sleep(0.05)
    return True


def type_into(browser, field, text):
    browser.js(f"document.getElementById('{field}').focus()")
    browser.type(text)


def put(browser, text):
    """``text`` put into the search box in one go, as a paste: no answer for a part of it ("bunb") on the way."""
    browser.js("(() => { const q = document.getElementById('q'); q.focus(); q.value = " + json.dumps(text) + "; "
               "q.dispatchEvent(new Event('input', {bubbles: true})); })()")


def type_and_enter(browser, text, *after):
    """``text`` typed into the search box and Enter pressed in one go, then the keys ``after`` (Escape): before the
    query's answer, which the page asks for only once its timer, after the last key, has run. Gives the query whose
    answer the library page shows the moment the keys are pressed, read in the same go: none yet, however busy the
    machine (read by an evaluation of its own, after, it may be the answer, in by then)."""
    return browser.js(
        "(() => { const q = document.getElementById('q'); q.focus(); q.value = " + json.dumps(text) + "; "
        "q.dispatchEvent(new Event('input', {bubbles: true})); "
        "for (const key of " + json.dumps(["Enter", *after]) + ") "
        "q.dispatchEvent(new KeyboardEvent('keydown', {key, bubbles: true, cancelable: true})); "
        "const found = document.getElementById('found'); return found ? found.dataset.query : null; })()")


def keys_once(browser, ready, keys, seen="null"):
    """``keys`` (Enter, Escape) pressed in the search box by the page itself the moment ``ready`` holds, one after the
    other with nothing between them: no gap a busy machine may stretch past the 1.5 s after which a settled query's
    search goes by itself. Gives ``seen`` after each key."""
    said = browser.js(
        "new Promise((done) => { const q = document.getElementById('q'); const until = performance.now() + 10000; "
        "const go = () => { if (!(" + ready + ")) { if (performance.now() > until) done(null); "
        "else setTimeout(go, 5); return; } "
        "done(" + json.dumps(list(keys)) + ".map((key) => { "
        "q.dispatchEvent(new KeyboardEvent('keydown', {key, bubbles: true, cancelable: true})); "
        "return " + seen + "; })); }; go(); })")
    assert said is not None, f"never {ready}"
    return said


def test_a_query_that_settles_asks_lacuerda_once_by_itself_and_its_songs_arrive(cfg, live, browser, heard):
    base, queue, _ = live
    lacuerda(cfg)
    browser.open(base)
    type_into(browser, "q", QUERY)
    assert browser.wait(ANSWERED)
    assert asks(heard) == []  # the answer is in, and the query hasn't settled yet
    assert browser.js(BUTTONS) == []  # nothing to press: it goes by itself
    assert browser.wait(f"{LINE}.includes('Searching LaCuerda')", timeout=5)
    # Once it is over, the bar's search again: LaCuerda's song in its artist's group, and what LaCuerda answered.
    assert browser.wait(f"{TITLES}.includes('Corazón de Tiza')", timeout=10)
    assert jobs(queue) == [ask(QUERY)]
    assert browser.wait(f"{LINE}.startsWith('Searched: LaCuerda has 1 song')")
    time.sleep(2)  # settled again, with LaCuerda's answer: never sent twice
    assert asks(heard) == [QUERY] and browser.js(BUTTONS) == []


@pytest.mark.parametrize("query, group, titles", [
    ("joaquin sabina", "Joaquín Sabina", ["19 Días y 500 Noches", "Y Nos Dieron Las Diez"]),  # its listings name them
    ("bunbury", "Bunbury", ["Infinito", "Lady Blue"]),  # a letter its listings aren't read to yet
])
def test_an_artist_whose_page_caracole_hasnt_read_is_read_by_itself_and_their_songs_arrive(
        cfg, live, browser, heard, query, group, titles):
    base, queue, _ = live
    lacuerda(cfg, complete=False)
    browser.open(base)
    put(browser, query)
    assert browser.wait(f"{TITLES}.length === 2", timeout=10)
    assert sorted(browser.js(TITLES)) == titles
    assert browser.js(GROUPS)[0].startswith(group)
    assert jobs(queue) == [ask(query)]
    assert browser.wait(f"{LINE}.startsWith('Read: LaCuerda\\'s page of {group}')")
    time.sleep(2)
    assert asks(heard) == [query] and browser.js(BUTTONS) == []


def test_typing_on_asks_nothing_and_enter_asks_at_once_and_once(cfg, live, browser, heard):
    base, queue, _ = live
    lacuerda(cfg)
    browser.open(base)
    type_into(browser, "q", "corazon")
    for more in (" d", "e t", "iza"):  # a word every ~0.6 s: the box never settles
        time.sleep(0.6)
        browser.type(more)
    # Enter twice the moment the answer is in, long before the query settles: asked now, and once.
    keys_once(browser, ANSWERED, ["Enter", "Enter"])
    assert browser.wait(f"{LINE}.includes('Searching LaCuerda')", timeout=5)
    assert browser.wait(f"{TITLES}.includes('Corazón de Tiza')", timeout=10)
    assert browser.wait(f"{LINE}.startsWith('Searched: LaCuerda has 1 song')")
    browser.js("document.getElementById('q').focus()")
    browser.press("Enter")  # again, the same query: its catalogue answers it now
    time.sleep(2)  # long past the 1.5 s a settled query waits: the page's own sends nothing more
    assert jobs(queue) == [ask(QUERY)]
    assert asks(heard) == [QUERY]  # nothing for the words typed on the way, one request for the query


def test_enter_before_the_answer_asks_with_the_answer_and_moves_to_the_first_result(cfg, live, browser, heard):
    base, queue, _ = live
    lacuerda(cfg)
    sites(cfg, ug=[("los-imaginarios", "corazon-de-tiza", 2)])
    browser.open(base)
    # twice, before the answer: on its way
    assert type_and_enter(browser, QUERY, "Enter") != QUERY
    assert browser.wait("!!(document.activeElement && document.activeElement.closest('#found article'))")
    assert browser.wait(f"{LINE}.startsWith('Searched: ')", timeout=10)
    time.sleep(2)  # long past the 1.5 s a settled query waits
    assert jobs(queue) == [ask(QUERY)] and asks(heard) == [QUERY]  # once, and no song looked up


def test_enter_back_into_the_results_asks_once_their_answer_is_in(cfg, live, browser, heard):
    base, queue, _ = live
    lacuerda(cfg)
    browser.open(base)
    type_into(browser, "q", QUERY)
    # The moment the answer is in, Escape (back to your songs, the query kept), then Enter: the results again, and
    # LaCuerda asked with their answer.
    hidden = "document.getElementById('results').hidden"
    assert keys_once(browser, ANSWERED, ["Escape", "Enter"], hidden) == [True, False]
    assert browser.wait(f"{TITLES}.includes('Corazón de Tiza')", timeout=10)
    time.sleep(2)
    assert jobs(queue) == [ask(QUERY)] and asks(heard) == [QUERY]


def test_escape_before_the_answer_takes_back_the_enter_that_waited_for_it(cfg, live, browser, heard):
    base, queue, _ = live
    lacuerda(cfg)
    conn = db.connect(cfg.db_path)
    add_song(conn)  # a song of yours: the list, with none that matches, offers the sites' search again
    conn.commit()
    conn.close()
    browser.open(base)
    type_and_enter(browser, QUERY, "Escape")  # Enter, then Escape, before the query's answer
    time.sleep(2)
    assert browser.js("document.getElementById('results').hidden") and asks(heard) == []
    # The sites' results again by the list's button, no Enter: the query waits to settle, as one typed does, and
    # LaCuerda is asked by itself then.
    browser.js("[...document.querySelectorAll('button')].find((b) => b.textContent.startsWith('Search the sites for'))"
               ".click()")
    assert browser.wait(ANSWERED)
    assert browser.wait(f"{LINE}.startsWith('Searched: ')", timeout=10)
    assert asks(heard) == [QUERY] and jobs(queue) == [ask(QUERY)]


def test_a_search_made_offline_asks_once_the_network_is_back(cfg, live, browser, heard):
    base, queue, _ = live
    lacuerda(cfg)
    browser.open(base)
    browser.js(OFFLINE)
    type_into(browser, "q", QUERY)
    assert browser.wait(ANSWERED)
    time.sleep(2)  # settled, with no network to ask on
    assert asks(heard) == []
    browser.js(ONLINE)
    assert browser.wait(f"{LINE}.startsWith('Searched: ')", timeout=10)
    browser.js(OFFLINE)
    browser.js(ONLINE)  # gone and back under the same results: no new search
    time.sleep(2)
    assert asks(heard) == [QUERY] and jobs(queue) == [ask(QUERY)]


def test_while_lacuerda_turns_caracole_back_the_page_says_its_search_waits_and_asks_nothing(cfg, live, browser, heard):
    base, queue, _ = live
    lacuerda(cfg)
    turned_back(cfg)
    browser.open(base)
    type_into(browser, "q", QUERY)
    assert browser.wait(f"{LINE}.includes('search waits')", timeout=5)
    browser.press("Enter")
    time.sleep(2)
    assert asks(heard) == [] and jobs(queue) == [] and browser.js(BUTTONS) == []


def test_an_ask_the_route_refuses_says_why(cfg, live, browser, heard):
    base, queue, _ = live
    lacuerda(cfg)
    browser.open(base)
    type_into(browser, "q", QUERY)
    assert browser.wait(ANSWERED)
    turned_back(cfg)  # between the answer's gate and the page's request
    assert browser.wait(f"{LINE}.startsWith('LaCuerda turned us back')", timeout=6)
    time.sleep(2)
    assert asks(heard) == [QUERY] and jobs(queue) == [] and browser.js(BUTTONS) == []


def test_a_query_lacuerdas_index_answers_asks_nothing(cfg, live, browser, heard):
    base, queue, _ = live
    lacuerda(cfg)
    browser.open(base)
    type_into(browser, "q", "como camaron")
    assert browser.wait("document.body.textContent.includes('Como Camarón')")
    browser.press("Enter")
    time.sleep(2)
    assert jobs(queue) == [] and asks(heard) == []
    assert browser.js("document.querySelector('.lacuerda-search')") is None and browser.js(BUTTONS) == []


def test_a_search_asks_once_and_the_same_words_searched_again_ask_again(cfg, live, browser, heard):
    base, _, runner = live
    runner.lacks = True  # nothing for the index to answer the next search with
    lacuerda(cfg)
    browser.open(base)
    put(browser, QUERY)
    assert browser.wait(SAYS_NOTHING, timeout=10)
    put(browser, "corazon tiza")  # the same words to LaCuerda: the same search
    assert browser.wait("document.getElementById('found').dataset.query === 'corazon tiza'")
    time.sleep(2.5)  # settled again
    assert asks(heard) == [QUERY] and browser.js(SAYS_NOTHING)
    # Another query's results, then the same words again.
    put(browser, "como camaron")
    assert browser.wait("document.getElementById('found').dataset.query === 'como camaron'")
    assert browser.js(LINE) == ""
    put(browser, QUERY)
    assert browser.wait(ANSWERED) and browser.js(LINE) == ""
    assert browser.wait(SAYS_NOTHING, timeout=10)
    assert asks(heard) == [QUERY] * 2
    # The results left, then the box's Enter: a search once more; and Enter once it has answered, another.
    browser.press("Escape")
    browser.press("Enter")
    assert until(lambda: asks(heard) == [QUERY] * 3) and browser.wait(SAYS_NOTHING, timeout=10)
    browser.js("document.getElementById('q').focus()")
    browser.press("Enter")
    assert until(lambda: asks(heard) == [QUERY] * 4) and browser.wait(SAYS_NOTHING, timeout=10)
    time.sleep(2.5)
    assert asks(heard) == [QUERY] * 4


def test_a_searchs_results_loaded_again_are_no_new_search(cfg, live, browser, heard):
    base, _, runner = live
    runner.lacks = True
    lacuerda(cfg)
    browser.open(base)
    put(browser, QUERY)
    assert browser.wait(SAYS_NOTHING, timeout=10)
    browser.leave("location.reload()")
    assert browser.wait(f"{ANSWERED} && {SAYS_NOTHING}", timeout=10)
    browser.leave("location.href = '/no-such-page'")  # another page opened from them, and Back
    browser.js("setTimeout(() => history.back(), 0)")  # loaded again, or as the browser kept it
    assert browser.wait(f"!!document.getElementById('found') && {ANSWERED} && {SAYS_NOTHING}", timeout=10)
    time.sleep(2.5)  # settled
    assert asks(heard) == [QUERY]
    # The page opened anew, with no search in its address: the same words are a new one.
    browser.open(base)
    put(browser, QUERY)
    assert browser.wait(SAYS_NOTHING, timeout=10)
    assert asks(heard) == [QUERY] * 2


def test_an_ask_that_failed_says_so_and_goes_again_by_enter_or_as_the_page_loads_again(cfg, live, browser, heard):
    base, queue, runner = live
    runner.fails = True
    lacuerda(cfg)
    browser.open(base)
    type_into(browser, "q", QUERY)
    assert browser.wait(f"{LINE}.startsWith('Not searched: LaCuerda failed')", timeout=10)
    time.sleep(2.5)  # settled again: this page asks no more by itself
    assert asks(heard) == [QUERY] and browser.js(BUTTONS) == []
    runner.fails = False
    browser.js("document.getElementById('q').focus()")
    browser.press("Enter")  # a person asking
    assert browser.wait(f"{TITLES}.includes('Corazón de Tiza')", timeout=10)
    assert asks(heard) == [QUERY] * 2
    # Nothing keeps a failure: its results loaded again ask by themselves.
    runner.fails = True
    browser.open(base)
    type_into(browser, "q", "nubes de papel")
    assert browser.wait(f"{LINE}.startsWith('Not searched: LaCuerda failed')", timeout=10)
    browser.leave("location.reload()")
    assert until(lambda: asks(heard)[2:] == ["nubes de papel"] * 2)


def test_escape_before_the_settle_asks_nothing_with_nothing_of_the_sites_on_the_screen(cfg, live, browser, heard):
    # The answer says "auto" and arms the 1.5 s settle; Escape, back to your songs, before it: the timer sends nothing
    # (rows.js lacuerdaSearcher's leave), as the query's results are no longer on the screen.
    base, queue, _ = live
    lacuerda(cfg)
    browser.open(base)
    type_into(browser, "q", QUERY)
    hidden = "document.getElementById('results').hidden"
    assert keys_once(browser, ANSWERED, ["Escape"], hidden) == [True]
    time.sleep(2.5)  # past the settle
    assert browser.js(hidden)
    assert asks(heard) == [], jobs(queue)
