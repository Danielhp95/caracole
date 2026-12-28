"""caracole serve's page of how a harmonica tab is read: the readings caracole weighs for it, best first, each with
its Q, and the one that reads it now; any of them pinned in overrides.toml's ``[harmonica]``, harptabs.com's own
notation among them, or the pin taken out, back to caracole's guess.

    GET  /harmonica?page=&job=   the readings of the tab whose page ``page`` is (its library path, a
                          ``harmonica-N.html`` caracole wrote), each with a form that pins it; then, with ``&job=``,
                          how it goes
    POST /harmonica/pin    Read it so: ``caracole harmonica --tab=… --as=… [--symbol=…]`` queued (``as``: a notation's
                          name, "legend", or a table as JSON, ``{"as": "signs", "*": "bend"}``), and back to the page
    POST /harmonica/clear  Back to caracole's guess: ``caracole harmonica --tab=… --clear`` queued

A harmonica tab's page served from the library runs in a sandbox, with no way to post a form to the server, so its
Read as line (or, for a tab read by harptabs.com's own key or shown as written, a link at its foot) links ``GET
/harmonica?page=…``, a page of the server's own with no script, whose forms ``POST`` with the form token like the
others (harptab.js makes the link, served alone). Each post is one command queued, under a key of its own (the song's
key, the tab and the reading, ``jobs.READING``…``jobs.MINE``), so it joins no request of the song's, and the same reading
asked twice is one job. The server writes no overrides.toml itself: the command does, under caracole's lock, then
renders the song again. Once the job is done, the page says what it came to from overrides.toml and the tab, read
again, never from the command's exit.

Each refusal is a ``Refused``: a page that is no harmonica tab's page caracole wrote for a song of the library (404),
a reading that is none (400: no notation's name, no table harptab.py's ``check_spec`` takes), the tab read so already
or no pin to take out (409), and an ignored song (409), whose page says so and offers no other reading.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qsl, quote, urlencode, urlsplit

from caracole.web import pages, parts
from caracole.web.app import Response, Route, WebApp, html_response, ignored
from caracole.web.jobs import MINE, READING, Job
from caracole.web.pages import Refused
from caracole.web.status import details_href

if TYPE_CHECKING:
    from caracole.inbox import HarmonicaFile
    from caracole.songs import Song
    from caracole.viewer.harptab import Reading

COMMAND = "harmonica"

ROUTES = (
    Route("GET", "/harmonica", lambda app, asked: harmonica_page(app, asked.target)),
    Route("POST", "/harmonica/pin", lambda app, asked, form: harmonica_post(app, "pin", form),
          page="the tab's page of readings"),
    Route("POST", "/harmonica/clear", lambda app, asked, form: harmonica_post(app, "clear", form),
          page="the tab's page of readings"),
)

_NOT_AN_ADDRESS = Refused(400, "Not an address", "Can't read that address.")
_NO_TAB = Refused(404, "Not found", "No such harmonica tab in the library.")
_NOT_A_READING = Refused(400, "Not a reading", "Read how? The form names no notation we know.")


@dataclass(frozen=True)
class _Asked:
    """What a page or a post names: the song, the tab's page (its library path) and its folder (quoted), the tab,
    its text, how overrides.toml has it read (``pin``, None for caracole's guess), how it is read now, and why nothing
    is asked for it, an ignored song."""

    song: Song
    page: str
    folder: str
    tab: HarmonicaFile
    text: str
    pin: Any
    now: Reading
    ignored: str | None

    @property
    def href(self) -> str:
        """The tab's page, as an address of the server's."""
        return f"/{self.folder}/{quote(self.tab.page)}"


def harmonica_page(app: WebApp, target: str) -> Response:
    """The page of ``GET /harmonica?…`` (``target`` is the request's)."""
    try:
        params = dict(parse_qsl(urlsplit(target).query, keep_blank_values=True, errors="strict", max_num_fields=10))
    except (UnicodeDecodeError, ValueError):
        raise _NOT_AN_ADDRESS from None
    job_id = params.get("job")
    if job_id is not None and not (job_id.isascii() and job_id.isdigit() and len(job_id) < 12):
        raise _NOT_AN_ADDRESS
    # The request first, then how the tab is read: versions_routes.versions_page says why
    job = app.queue.job(int(job_id)) if job_id is not None else None
    asked = _asked(app, params.get("page", ""))
    if job is not None and not (job.song_key.startswith(f"{READING}{asked.song.key}:{asked.tab.name}:")
                                and job.steps and job.steps[0].args[:1] == (COMMAND,)):
        job = None  # another request's: not this page's to show
    return html_response(200, _body(app, asked, job))


def harmonica_post(app: WebApp, do: str, form: dict[str, str]) -> Response:
    """``POST /harmonica/<do>``: the command queued, and back to the page, which says how it goes."""
    asked = _asked(app, form.get("page", ""))
    spec = _reading(form.get("as", "")) if do == "pin" else None
    tab_page = (asked.href, "Open the tab")
    if do == "pin" and spec == asked.pin:
        raise Refused(409, "Nothing to do", "The tab is read that way already.", tab_page)
    if do == "clear" and asked.pin is None:
        raise Refused(409, "Nothing to do", "caracole chooses how to read it already.", tab_page)
    if asked.ignored is not None:
        raise Refused(409, "Ignored", asked.ignored, tab_page)
    song, tab = asked.song, asked.tab
    if spec is None:
        title = f"Let caracole read {tab.name} of {song.display}"
        label, options = "Choosing how to read it again", ("--clear",)
    else:
        options = (f"--as={spec}",) if isinstance(spec, str) else (
            f"--as={spec.get('as', 'signs')}", *(f"--symbol={k}={v}" for k, v in spec.items() if k != "as"))
        title, label = f"Read {tab.name} of {song.display} as you set it", "Reading the tab as you set it"
    steps = [(label, (COMMAND, f"--tab={tab.name}", *options, "--", song.artist, song.title))]
    job, _ = app.submit(title, f"{READING}{song.key}:{tab.name}:{_key(spec)}{MINE}", steps, display=song.display,
                        song_id=song.id)
    return app.queued(job, "/harmonica?" + urlencode([("page", asked.page), ("job", str(job.id))]))


def _key(spec: Any) -> str:
    """A reading as a request's key names it: the same one asked twice is one request ("clear" for caracole's own)."""
    return "clear" if spec is None else json.dumps(spec, sort_keys=True, ensure_ascii=False)


# --- what a page or a post names ---------------------------------------------------------------


def _reading(text: str) -> Any:
    """The reading a form posts: a notation's name, "legend", or a table as JSON; Refused (400) else."""
    from caracole.viewer.harptab import check_spec

    spec: Any = text
    if text.startswith("{"):
        try:
            spec = json.loads(text)
        except ValueError:
            raise _NOT_A_READING from None
    try:
        check_spec(spec)
    except ValueError:
        raise _NOT_A_READING from None
    return spec


def _asked(app: WebApp, page: str) -> _Asked:
    """The song and the harmonica tab a page's library path names, as caracole wrote that page for it; raises
    Refused."""
    from caracole.harmonica_cmd import tab_text
    from caracole.inbox import HARMONICA_PAGE, harmonica_files
    from caracole.library import songs_in_folder
    from caracole.render import written_file
    from caracole.viewer.harptab import parse, pinned

    parts = tuple(page.split("/"))
    if len(parts) != 3 or any(p in ("", ".", "..") for p in parts) or not HARMONICA_PAGE.fullmatch(parts[-1]):
        raise _NO_TAB
    overrides = app.overrides()
    with app.db() as conn:
        song = next((s for s in songs_in_folder(conn, parts[:-1]) if written_file(conn, s.id, parts[-1])), None)
        tab = next((t for t in harmonica_files(conn, song.id) if t.page == parts[-1]), None) if song else None
        text = tab_text(app.cfg, conn, song, tab) if tab is not None else None
    if song is None or tab is None or text is None:
        raise _NO_TAB
    pin = overrides.harmonica.get(song.key, {}).get(tab.name)
    notation = None
    if pin is not None:
        try:
            notation = pinned(pin, text)
        except ValueError:
            notation = None
    now = parse(text, harp=tab.harp, notation=notation).reading
    return _Asked(song, page, "/".join(quote(p) for p in parts[:-1]), tab, text, pin, now, ignored(song, overrides))


# --- the page --------------------------------------------------------------------------------------


def _fits(q: float) -> str:
    """How much of the tab a reading explains as notes a harmonica plays (its Q), in tenths of its notes."""
    if q >= .995:
        return "Every note fits"
    return "No note fits" if q < .005 else f"{min(max(int(q * 10 + .5), 1), 9)} of 10 notes fit"


def _body(app: WebApp, asked: _Asked, job: Job | None) -> str:
    """The ways to read the tab, best first, a tile each: how it writes a hole blown and one drawn, how many notes fit,
    and Use, which pins it; the one it is read by now in green. With one pinned, a row that takes the pin out. While a
    request waits or runs, the reading it is for says so, caracole's own best for one that takes the pin out."""
    from caracole.normalize import clean_title
    from caracole.viewer.harptab import parse, pinned, readings, spec_of

    song, tab = asked.song, asked.tab
    listed = readings(asked.text, harp=tab.harp)
    specs = [spec_of(r) for r in listed]
    best = specs[0]
    current = asked.pin if asked.pin is not None else best
    if asked.pin is not None and asked.pin not in specs:  # a pin of yours caracole weighs no candidate for
        listed.insert(0, asked.now)
        specs.insert(0, asked.pin)
    if "signs" not in specs:  # harptabs.com's own key, always offered: a reading alike, but less common, took its place
        listed.append(parse(asked.text, harp=tab.harp, notation=pinned("signs", asked.text)).reading)
        specs.append("signs")
    running = job is not None and job.active
    wanted = job.song_key.removeprefix(f"{READING}{song.key}:{tab.name}:").removesuffix(MINE) if running else ""
    if wanted == _key(None):
        wanted = _key(best)
    waits = "Waiting for its turn" if running and job.state == "queued" else "Reading it this way"
    tiles = []
    for reading, spec in zip(listed, specs):
        said = " · ".join(part for part in (_fits(reading.q), reading.others()) if part)
        if running and _key(spec) == wanted:
            tiles.append(parts.tile("harmonica", reading.written(), waits, parts.bar()))
        elif spec == current:
            tiles.append(parts.tile("harmonica", reading.written(), said, parts.state("Now"), cls="on"))
        else:
            use = "" if running or asked.ignored else parts.form("/harmonica/pin", (
                ("csrf", app.csrf), ("page", asked.page),
                ("as", spec if isinstance(spec, str) else json.dumps(spec, ensure_ascii=False))),
                '<button class="btn" type="submit">Use</button>')
            tiles.append(parts.tile("harmonica", reading.written(), said, use))
    said = [parts.who(song.artist, clean_title(song.title)),
            parts.lead("People write harmonica tabs in different ways. If the notes look wrong, try another."),
            _came_to(asked, job) if job is not None and not running else "",
            parts.section("Ways to read it", parts.tiles(*tiles), held="best first")]
    if running:
        said.append(parts.lead("You can go back to the tab. It goes on by itself."))
    elif asked.ignored is not None:
        said.append(parts.lead(asked.ignored))
    elif asked.pin is not None:
        said.append(parts.form("/harmonica/clear", (("csrf", app.csrf), ("page", asked.page)), parts.rows(parts.row(
            "undo", "Let caracole choose", "It takes the one that fits best", submit=("clear", "1")))))
    head = f'<meta http-equiv="refresh" content="{pages.REFRESH}">\n' if running else ""
    return pages.page(f"How it's read · {song.display}", "\n".join(filter(None, said)), heading="How it's read",
                      close=asked.href, head=head, library_name=app.library_name)


def _came_to(asked: _Asked, job: Job) -> str:
    """A box that says a request that is over didn't do what it was for, overrides.toml read again; "" for one that
    did: the tile it is read by now says it."""
    output = f"/{details_href(job.id)}"
    if job.state != "done":
        last = next((line for step in job.steps for line in reversed(step.output) if line.strip()), "")
        return parts.stopped(job.state, last, output)
    cleared = "--clear" in job.steps[0].args
    if cleared == (asked.pin is None):
        return ""
    return parts.rows(parts.row("info", "Your choice is still there" if cleared else "It isn't read that way yet",
                                "See what it did", href=output, cls="failed"))
