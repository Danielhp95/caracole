"""caracole serve's page of how a harmonica tab is read (web/harmonica_routes.py): the readings caracole weighs, best
first, each with its Q and a form that pins it in overrides.toml's ``[harmonica]``; harptabs.com's own notation; back
to caracole's guess; each a ``caracole harmonica`` command queued, which writes the pin and renders the song again."""

import json
import re
from html import unescape
from urllib.parse import quote, urlencode

import pytest

from caracole.overrides import add_harmonica
from caracole.render import render_all
from caracole.web.status import details_href

from conftest import add_song
from helpers.rendered import fake_chordpro
from test_render_harmonica import keep_tab
from test_viewer_harptab_notation import SPOKEY
from test_web_app import ALLOWED, Recorder, get, post, text

FOLDER = "Cowboy Bebop/Spokey Dokey"
PAGE = f"{FOLDER}/harmonica-1.html"
DISPLAY = "Cowboy Bebop - Spokey Dokey"


class Pinning(Recorder):
    """The commands queued, recorded; ``caracole harmonica`` done as the real one does it: the pin written (or taken
    out) in overrides.toml, then the song rendered again."""

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg

    def __call__(self, args, emit):
        from caracole import db
        from caracole.overrides import load_overrides

        code = super().__call__(args, emit)
        if args[0] == "harmonica":
            tab = next(a.split("=", 1)[1] for a in args if a.startswith("--tab="))
            spec = next((a.split("=", 1)[1] for a in args if a.startswith("--as=")), None)
            add_harmonica(self.cfg.overrides_file, DISPLAY, tab, spec)
            conn = db.connect(self.cfg.db_path)
            try:
                render_all(conn, self.cfg, load_overrides(self.cfg.overrides_file), runner=fake_chordpro)
            finally:
                conn.close()
        return code


@pytest.fixture
def runner(cfg):
    return Pinning(cfg)


@pytest.fixture
def app(cfg, runner):
    from caracole.web.app import WebApp
    from caracole.web.jobs import JobQueue

    return WebApp(cfg, JobQueue(runner, limit=5), allowed=ALLOWED, csrf="tok")


@pytest.fixture
def spokey(conn, cfg):
    """Spokey Dokey, its harmonica tab kept and its page rendered and recorded."""
    song = add_song(conn, "Cowboy Bebop", "Spokey Dokey")
    keep_tab(conn, cfg, song, SPOKEY)
    render_all(conn, cfg, load(cfg), runner=fake_chordpro)
    return song


def load(cfg):
    from caracole.overrides import load_overrides

    return load_overrides(cfg.overrides_file)


def shown(response) -> str:
    """The page's words, its style's text left out."""
    return " ".join(unescape(re.sub(r"<style>.*?</style>|<[^>]+>", " ", text(response), flags=re.S)).split())


def tiles(response) -> list[tuple[bool, str]]:
    """Each way to read the tab: whether it is the one it is read by now, and its words."""
    return [(" on" in cls, " ".join(unescape(re.sub(r"<[^>]+>", " ", inner)).split()))
            for cls, inner in re.findall(r'<div class="tile((?: [^"]*)?)">(.*?)(?=<div class="tile[ "]|</section>)',
                                         text(response), re.S)]


def forms(response) -> list[tuple[str, dict[str, str], str]]:
    """Each form of the page: its action, its fields and its button's words."""
    found = []
    for action, body in re.findall(r'<form[^>]*action="([^"]+)"[^>]*>(.*?)</form>', text(response), re.S):
        fields = {name: unescape(value) for name, value in
                  re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)">', body)}
        button = re.search(r"<button[^>]*>(.*?)</button>", body, re.S).group(1)
        found.append((action, fields, " ".join(unescape(re.sub(r"<[^>]+>", " ", button)).split())))
    return found


def page_url(page=PAGE, extra=""):
    return "/harmonica?" + urlencode([("page", page)]) + extra


def test_the_page_offers_each_way_to_read_the_tab_best_first_and_says_which_is_now(app, spokey):
    response = get(app, page_url())
    assert response.status == 200
    said = shown(response)
    assert "How it's read" in said and "Cowboy Bebop Spokey Dokey" in said and "try another" in said
    assert tiles(response) == [
        (True, "4b blow, 4d draw 9 of 10 notes fit · * bend · - joins · (h) hold · (w) wah Now"),
        (False, "4b blow, 4d draw 9 of 10 notes fit · * bend · - joins Use"),
        (False, "4 blow, (4) draw 3 of 10 notes fit · b bend · - joins Use"),
        (False, "4 blow, 4- draw 2 of 10 notes fit Use"),
        (False, "4+ blow, 4 draw 2 of 10 notes fit Use"),
        (False, "4 blow, -4 draw 2 of 10 notes fit · b bend · * slide Use")]
    found = forms(response)
    assert [(action, button) for action, _, button in found] == [("/harmonica/pin", "Use")] * 5
    assert found[0][1] == {"csrf": "tok", "page": PAGE, "as": "letters"}
    assert [fields["as"] for _, fields, _ in found] == ["letters", "brackets", "signs after", "barrett", "signs"]
    assert f'<a class="close" href="/{quote(FOLDER)}/harmonica-1.html"' in text(response)  # back to the tab
    assert "Let caracole choose" not in said  # nothing pinned


def test_a_reading_with_a_symbol_changed_is_posted_whole(app, conn, cfg):
    # The one it is read by has no button; once another is pinned, it has: its whole table.
    song = add_song(conn, "Cowboy Bebop", "Spokey Dokey")
    keep_tab(conn, cfg, song, "-1 -2 -3* -3*\nla la la la\n", harp="Diatonic")
    add_harmonica(cfg.overrides_file, DISPLAY, "harmonica-1.txt", "signs")
    render_all(conn, cfg, load(cfg), runner=fake_chordpro)
    response = get(app, page_url())
    [bent] = [fields["as"] for _, fields, _ in forms(response) if fields.get("as", "").startswith("{")]
    assert json.loads(bent) == {"as": "signs", "*": "bend"}
    assert (False, "4 blow, -4 draw Every note fits · * bend Use") in tiles(response)


@pytest.mark.parametrize("q, said", [(1.0, "Every note fits"), (.995, "Every note fits"), (.99, "9 of 10 notes fit"),
                                     (.85, "9 of 10 notes fit"), (.5, "5 of 10 notes fit"), (.01, "1 of 10 notes fit"),
                                     (.004, "No note fits"), (0.0, "No note fits")])
def test_how_well_a_reading_fits_is_said_in_tenths_and_every_or_none_only_when_it_is_so(q, said):
    from caracole.web.harmonica_routes import _fits

    assert _fits(q) == said


def test_a_pin_is_a_command_queued_and_the_page_says_how_it_goes(app, runner, spokey):
    response = post(app, "/harmonica/pin", {"page": PAGE, "as": "letters"})
    assert response.status == 303
    location = dict(response.headers)["Location"]
    assert location.startswith(page_url() + "&job=")
    app.queue.run_pending()
    assert runner.calls == [["harmonica", "--tab=harmonica-1.txt", "--as=letters", "--", "Cowboy Bebop",
                             "Spokey Dokey"]]
    after = get(app, location)
    assert tiles(after)[1] == (True, "4b blow, 4d draw 9 of 10 notes fit · * bend · - joins Now")
    assert forms(after)[-1][0] == "/harmonica/clear" and "It isn't read that way yet" not in shown(after)
    assert f'href="/{quote(FOLDER)}/harmonica-1.html"' in text(after)
    assert load(app.cfg).harmonica == {spokey.key: {"harmonica-1.txt": "letters"}}


def test_a_table_and_the_guess_again_are_commands_too(app, runner, spokey):
    reading = json.dumps({"as": "signs", "*": "bend", "(w)": "wah"})
    assert post(app, "/harmonica/pin", {"page": PAGE, "as": reading}).status == 303
    app.queue.run_pending()
    assert runner.calls[-1] == ["harmonica", "--tab=harmonica-1.txt", "--as=signs", "--symbol=*=bend",
                                "--symbol=(w)=wah", "--", "Cowboy Bebop", "Spokey Dokey"]
    add_harmonica(app.cfg.overrides_file, DISPLAY, "harmonica-1.txt", "letters")
    response = post(app, "/harmonica/clear", {"page": PAGE})
    assert response.status == 303
    app.queue.run_pending()
    assert runner.calls[-1] == ["harmonica", "--tab=harmonica-1.txt", "--clear", "--", "Cowboy Bebop",
                                "Spokey Dokey"]
    after = get(app, dict(response.headers)["Location"])
    assert tiles(after)[0][0] and "Your choice is still there" not in shown(after)  # its own, the best first


@pytest.mark.parametrize("page", [
    f"{FOLDER}/harmonica-2.html", f"{FOLDER}/sheet.html", f"{FOLDER}/harmonica-1.txt", "Unknown/Song/harmonica-1.html",
    f"{FOLDER}/../{FOLDER}/harmonica-1.html", "harmonica-1.html", ""])
def test_a_page_that_is_no_harmonica_tabs_page_caracole_wrote_is_refused(app, spokey, page):
    response = get(app, page_url(page))
    assert response.status == 404 and "No such harmonica tab in the library." in shown(response)
    assert post(app, "/harmonica/pin", {"page": page, "as": "letters"}).status == 404


def test_what_cant_be_done_is_refused_and_nothing_queued(app, runner, spokey):
    assert post(app, "/harmonica/pin", {"page": PAGE, "as": "staff"}).status == 400
    assert post(app, "/harmonica/pin", {"page": PAGE, "as": "{not json"}).status == 400
    assert post(app, "/harmonica/pin", {"page": PAGE, "as": json.dumps({"*": "squeak"})}).status == 400
    refused = post(app, "/harmonica/clear", {"page": PAGE})
    assert refused.status == 409 and "caracole chooses how to read it already" in shown(refused)
    add_harmonica(app.cfg.overrides_file, DISPLAY, "harmonica-1.txt", "letters")
    same = post(app, "/harmonica/pin", {"page": PAGE, "as": "letters"})
    assert same.status == 409 and "read that way already" in shown(same)
    assert post(app, "/harmonica/pin", {"page": PAGE, "as": "letters"}, csrf="other").status == 403
    app.queue.run_pending()
    assert runner.calls == []


def test_a_pinned_tab_offers_caracoles_own_choice_again(app, spokey):
    add_harmonica(app.cfg.overrides_file, DISPLAY, "harmonica-1.txt", "signs")
    response = get(app, page_url())
    assert [now for now, _ in tiles(response)] == [False] * 5 + [True]
    assert forms(response)[-1] == ("/harmonica/clear", {"csrf": "tok", "page": PAGE},
                                   "Let caracole choose It takes the one that fits best")
    assert "signs" not in [fields.get("as") for _, fields, _ in forms(response)]  # it is, now


def test_while_a_reading_is_on_its_way_its_tile_says_so_and_nothing_else_is_asked(app, spokey):
    where = dict(post(app, "/harmonica/pin", {"page": PAGE, "as": "brackets"}).headers)["Location"]
    waits = get(app, where)  # queued: the queue runs nothing yet
    assert (False, "4 blow, (4) draw Reading it this way") in tiles(waits) and forms(waits) == []
    assert '<span class="bar"' in text(waits) and "It goes on by itself." in shown(waits)
    assert 'http-equiv="refresh"' in text(waits)


def test_a_job_that_failed_says_so_with_its_output(cfg, spokey):
    from caracole.web.app import WebApp
    from caracole.web.jobs import JobQueue

    app = WebApp(cfg, JobQueue(lambda args, emit: (emit("overrides.toml can't be written"), 1)[1], limit=5),
                 allowed=ALLOWED, csrf="tok")
    response = post(app, "/harmonica/pin", {"page": PAGE, "as": "letters"})
    app.queue.run_pending()
    after = get(app, dict(response.headers)["Location"])
    job = int(dict(response.headers)["Location"].rsplit("=", 1)[1])
    assert "It didn't work overrides.toml can't be written" in shown(after)
    assert f'href="/#tab=requests&amp;job={job}"' in text(after) and details_href(job) == f"#tab=requests&job={job}"


def test_a_pins_request_is_the_songs_change_never_one_of_its_requests(app, spokey):
    from test_web_app import answer, get_json

    post(app, "/harmonica/pin", {"page": PAGE, "as": "letters"})
    [queued] = answer(get_json(app, "/jobs.json"))["jobs"]
    assert (queued["kind"], queued["songId"], queued["line"]["text"]) == ("export", None, "Queued")
    app.queue.run_pending()
    [done] = answer(get_json(app, "/jobs.json?jobs=1"))["jobs"]
    assert done["line"] == {"tone": "ready", "text": "Tab read as you set it",
                            "link": {"label": "Open tab", "href": quote(PAGE)}, "details": None}
    requests = json.dumps(answer(get_json(app, "/requests.json")))  # the Requests tab says what it did
    assert "Tab read as you set it" in requests and "Added" not in requests
