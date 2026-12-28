"""caracole serve's versions page: one of Ultimate Guitar's chords versions of a song's sheet, made the one the
title opens, kept beside the sheet, or the song taken back to caracole's pick; and the versions not kept yet,
fetched.

    GET  /versions?sheet=&tab=&do=   the version (``sheet``: the library path of the viewer it was asked from;
                          ``tab``: its UG tab; ``do``: choose, keep or clear) with the one form that does it,
                          then, with ``&job=``, how it goes and a link to what it made
    POST /versions/choose  Make it the default: ``caracole versions --choose --progress`` queued (``caracole get
                          --tab`` with the tab's own page, recorded under ``[pin]``), and back to the versions page
    POST /versions/keep    Keep it: ``caracole versions --keep --progress`` queued (one tab page, at the lookup
                          pace)
    POST /versions/clear   Back to caracole's pick: ``caracole versions --clear --progress`` queued, for a
                          song with a ``[pin]`` that chooses its sheet
    POST /versions/keep-more  Fetch them: ``caracole versions --keep-more --progress`` queued (the versions not
                          kept yet, as many as one lookup may), for a song with some left to keep

Each post names the version's song by the viewer it came from (``sheet``), or by its id (``song``), as the library
page's song card posts it, ``tab`` the version; Fetch them, which only the card posts, has no page of its own. A
post by ``sheet`` goes to the versions page that shows how it goes; one by ``song`` answers as the library page's
other requests do (``WebApp.queued``: its line in the Requests tab, or the job to the page's script).

A sheet viewer served from the library runs in a sandbox, with no way to post a form to the server, so its
switcher links ``GET /versions?…``, a page of the server's own with no script, whose form ``POST``s with the
form token like the others. Each post is one command queued under the song's key, as a lookup's is, so the
song's card shows it and its jobs join (jobs.py: a version made the one or kept, the versions not kept fetched,
or the pin taken out, is a pick of the song's as a lookup's ``--tab`` is): the same version asked twice is one
job, Make it the default takes the place of the song's lookup that still waits. The server writes no overrides.toml
and keeps no file itself: the command does, under caracole's lock, at the lookup pace and within its budgets.
Its progress lines are the job's stages, as a lookup's are. Once the job is done, the page says what it came to
from the song's state, read again, never from the command's exit (a block, a spent budget or the hour's cap
exits 0, the sheet as it was): the version the one, else its ``[pin]`` recorded for the nightly run, else
nothing changed; a version kept or not; the ``[pin]`` gone or still there.

The request a page follows may put away the viewer it was asked from: a version's page once that version is the one,
an auto sheet's once a version is kept as the sheet, sheet.html once no pin chooses it. The page finds its song by the
request then, and leads to the sheet there is. A ``[pin]`` is a new match, whose versions count only once a page of
Ultimate Guitar's is read again: until then the page of the version you chose still names it, on its way or not.

Each refusal is a ``Refused``, leading to the song's sheet where it keeps one: a sheet that is no viewer caracole
wrote for a song of the library (404), a tab that isn't a number (400) or isn't one of the song's chords versions on
Ultimate Guitar (404; 409, Fetch it first, for one the match before found), and, posted, what
can't be done (409): Make it the default on the one, Keep it on a version kept already, either on a version UG no
longer has or one under ``[block]`` (as ``caracole versions`` refuses it), Back to caracole's pick on a song
with no ``[pin]`` of its sheet (any other pin stays, a tab's, as ``caracole versions --clear`` leaves it), Fetch
them on a song with nothing left to keep (``sheet_versions.may_keep``: what the card counts as not kept), and an
ignored song. A ``song`` that isn't a number is refused (400), and one the library hasn't got (404). The page
itself says so for those, and offers no form.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING
from urllib.parse import parse_qsl, quote, urlencode, urlsplit

from caracole.web import pages, parts
from caracole.web.app import Response, Route, WebApp, html_response, ignored, same_song
from caracole.web.jobs import Job, version_steps
from caracole.web.pages import Refused
from caracole.web.status import details_href

if TYPE_CHECKING:
    from caracole.overrides import Overrides
    from caracole.sheet_versions import SheetVersion
    from caracole.songs import Song

DOINGS = ("choose", "keep", "clear")  # the versions page's
POSTS = (*DOINGS, "keep-more")  # Fetch them: the library page's card alone posts it
TABLESS = ("clear", "keep-more")  # what names no version
MAX_TAB = 12  # digits: UG's tab ids are seven or eight

ROUTES = (
    Route("GET", "/versions", lambda app, asked: versions_page(app, asked.target)),
    *(Route("POST", f"/versions/{do}", lambda app, asked, form, do=do: versions_post(app, do, form),
            page="the version's page" if do in DOINGS else "the library") for do in POSTS),
)

_NOT_AN_ADDRESS = Refused(400, "Not an address", "Can't read that address.")
_NO_SHEET = Refused(404, "Not found", "No such sheet in the library.")
_SOURCES = {"lacuerda": ("LaCuerda's sheet", "LC"), "auto": ("Auto chords", "")}


@dataclass(frozen=True)
class _Now:
    """What the song opens with now, as its tile says it: its name, a line under it, the letters of the site it is from
    ("" for none), its viewer page beside the songs, and whether it is the auto-chords sheet."""

    name: str
    said: str
    letters: str
    page: str
    auto: bool = False


@dataclass(frozen=True)
class _Asked:
    """What a versions page or post names: the song, the viewer it came from (its library path; a post by song,
    the song's sheet.html) and its folder (as a quoted address), the version (None for Back to caracole's pick
    and Fetch them), every version, what the song's sheet is now, the song's ``[pin]`` tabs that choose
    its sheet (``caracole versions --clear`` takes out those alone, never another pin, a tab's) and every one it
    has, the tabs under ``[block]``, the viewer Back to the sheet opens, the versions a keep may still keep
    (``sheet_versions.may_keep``, what Fetch them keeps), and why nothing is asked for it, an ignored song."""

    song: Song
    sheet: str
    folder: str
    version: SheetVersion | None
    versions: list[SheetVersion]
    the_one: _Now | None
    sheet_pins: tuple[int, ...]
    pins: tuple[int, ...]
    blocked: frozenset[int]
    back: str  # the viewer to go back to: ``sheet``, or, that one gone, the song's sheet now ("" for none: the library)
    to_keep: tuple[SheetVersion, ...]
    ignored: str | None

    @property
    def pinned(self) -> bool:
        return bool(self.sheet_pins)


def versions_page(app: WebApp, target: str) -> Response:
    """The page of ``GET /versions?…`` (``target`` is the request's)."""
    try:
        params = dict(parse_qsl(urlsplit(target).query, keep_blank_values=True, errors="strict", max_num_fields=10))
    except (UnicodeDecodeError, ValueError):
        raise _NOT_AN_ADDRESS from None
    do = params.get("do", "")
    if do not in DOINGS:
        raise Refused(400, "Not a version", "The address doesn't say what to do with the version.")
    job_id = params.get("job")
    if job_id is not None and not (job_id.isascii() and job_id.isdigit() and len(job_id) < 12):
        raise _NOT_AN_ADDRESS
    # The request first, then what the song keeps: one that ends in between is shown running, and the page looks again.
    # The other way round, its work would go unseen, and the page would say for good that it did nothing
    job = app.queue.job(int(job_id)) if job_id is not None else None
    asked = _asked(app, params.get("sheet", ""), params.get("tab", ""), do, job)
    if job is not None and (job.song_key != asked.song.key or not _runs(job, _steps(do, asked))):
        job = None  # another request's: not this page's to show
    return html_response(200, _body(app, do, asked, job))


def versions_post(app: WebApp, do: str, form: dict[str, str]) -> Response:
    """``POST /versions/<do>``: queue the command, and go to the page that shows how it goes (a post by song: as
    the library page's requests go)."""
    by_song = bool(form.get("song", "").strip())
    if by_song:
        asked = _asked_song(app, form, do)
    else:
        asked = _asked(app, form.get("sheet", ""), form.get("tab", ""), do)
    link = None if by_song else _leads(asked.song, asked.back)
    if (why := _cant(do, asked)) is not None:
        raise Refused(409, "Nothing to do", why, link)
    if asked.ignored is not None:
        raise Refused(409, "Ignored", asked.ignored, link)
    song = asked.song
    titles = {"choose": f"Choose a version: {song.display}", "keep": f"Keep a version of {song.display}",
              "clear": f"Let caracole pick the version of {song.display}",
              "keep-more": f"Fetch the other versions of {song.display}"}
    job, _ = app.submit(titles[do], song.key, _steps(do, asked), fetching=True, display=song.display)
    if by_song or do not in DOINGS:
        return app.queued(job)
    return app.queued(job, f"/versions?{_query(do, asked, job=job.id)}")


# --- what a page or a post names ---------------------------------------------------------------


def _a_tab(tab: str, do: str) -> None:
    """Refused (400) when ``do`` names a version and ``tab`` names no UG tab."""
    if do not in TABLESS and not (tab.isascii() and tab.isdigit() and len(tab) <= MAX_TAB):
        raise Refused(400, "Not a version", "The address names no version of Ultimate Guitar's.")


def _leads(song: Song, back: str) -> tuple[str, str] | None:
    """The way on from a page that turns one down: the song's sheet, its viewer ``back``; None where it keeps none."""
    from caracole.normalize import clean_title

    return (f"/{quote(back)}", f"Open {clean_title(song.title)}") if back else None


def _asked(app: WebApp, sheet: str, tab: str, do: str, job: Job | None = None) -> _Asked:
    """The song a viewer's library path names, as caracole wrote that viewer for it, and its version ``tab`` (not
    for ``clear`` and ``keep-more``); ``job``, the request its page follows; raises Refused."""
    from caracole.library import songs_in_folder
    from caracole.render import AUTO_OUTPUTS, HUMAN_OUTPUTS, written_file
    from caracole.sheet_versions import in_library
    from caracole.web.app import version_page_tab

    _a_tab(tab, do)
    parts = tuple(sheet.split("/"))
    if len(parts) < 2 or any(p in ("", ".", "..") for p in parts) or not (
            parts[-1] in (HUMAN_OUTPUTS[2], AUTO_OUTPUTS[2]) or version_page_tab(parts[-1]) is not None):
        raise _NO_SHEET
    overrides = app.overrides()
    page_tab = version_page_tab(parts[-1])
    with app.db() as conn:
        songs = songs_in_folder(conn, parts[:-1])
        song, back = next((s for s in songs if written_file(conn, s.id, parts[-1])), None), sheet
        if song is None:
            # What was asked for may have put the viewer it was asked from away: a version's, once it is the one (its
            # viewer is sheet.html then); an auto sheet's, once a version is kept as the sheet; sheet.html, once no pin
            # chooses it and caracole has no pick. The page still says how that went, and leads to the sheet there is
            song, back = next((s for s in songs if job is not None and job.song_key == s.key or page_tab is not None and any(
                v.tab_id == page_tab and v.chosen for v in in_library(conn, s.id, app.cfg.rank))), None), None
        if song is None:
            raise _NO_SHEET
        return _of(conn, app, overrides, song, tab, do, sheet, "/".join(quote(p) for p in parts[:-1]), back,
                   opens=True)


def _asked_song(app: WebApp, form: dict[str, str], do: str) -> _Asked:
    """The song a post names by its id (``song``, the library page's card, with its ``identity``: web/app.py
    ``same_song``), and its version ``tab`` (not for ``clear`` and ``keep-more``); raises Refused."""
    from caracole.library import song_folder
    from caracole.sheet_versions import SHEET_PAGE
    from caracole.songs import get_song
    from caracole.web.app import no_such_song, song_id

    tab = form.get("tab", "")
    _a_tab(tab, do)
    asked = song_id(form["song"])
    overrides = app.overrides()
    with no_such_song(), app.db() as conn:
        song = get_song(conn, asked)
    same_song(song, form)
    folder = song_folder(song.artist, song.title)
    sheet = "/".join((*folder, SHEET_PAGE))
    with app.db() as conn:
        return _of(conn, app, overrides, song, tab, do, sheet, "/".join(quote(p) for p in folder), sheet)


def _of(conn, app: WebApp, overrides: Overrides, song: Song, tab: str, do: str, sheet: str, folder: str,
        back: str | None, *, opens: bool = False) -> _Asked:
    """What a page or a post names, once its song is found, ``back`` None for the sheet it opens with now; Refused for
    a ``tab`` that isn't one of the song's versions (404), or one it had before its match changed (409, but the one
    you choose, which changed it), its page leading to ``back`` where that is a viewer caracole wrote (``opens``)."""
    from caracole.normalize import clean_title
    from caracole.sheet_versions import in_library, may_keep, sheet_pins

    versions = in_library(conn, song.id, app.cfg.rank)
    # Your pin is a new match, and Ultimate Guitar's versions are its own only once a page of theirs is read: until
    # then the one you chose, and the sheet, are among those the match before found
    held = in_library(conn, song.id, app.cfg.rank, stale=True)
    the_one = _the_one(conn, song.id, held)
    if back is None:
        back = "/".join((*sheet.split("/")[:-1], the_one.page)) if the_one is not None else ""
    yours = tuple(overrides.pin.get(song.key, ()))
    pins = tuple(sheet_pins(conn, song.id, yours))
    to_keep = tuple(may_keep(conn, song.id, versions, overrides.block))
    version = None
    if do not in TABLESS:
        before = next((v for v in held if v.tab_id == tab), None)
        version = next((v for v in versions if v.tab_id == tab), None) or (
            before if do == "choose" and int(tab) in yours else None)
        if version is None:
            title, link = clean_title(song.title), _leads(song, back) if opens else None
            if before is not None:
                raise Refused(409, "Fetch it first", f"Ultimate Guitar's versions of {title} are read again at its next "
                                                     "fetch. Fetch it on its card, then choose.",
                              (f"/#song={song.id}", "Back to the song"))
            mine = f" Your own sheet of {title} is still here." if link else ""
            raise Refused(404, "That version is gone", f"Ultimate Guitar doesn't have it any more.{mine}", link)
    return _Asked(song, sheet, folder, version, versions, the_one, pins, yours, overrides.block, back, to_keep,
                  ignored(song, overrides))


def _the_one(conn, song_id: int, versions: list[SheetVersion]) -> _Now | None:
    """The song's sheet now: its UG version, else the site or the auto-chords sheet it is; None for a song that keeps
    no sheet."""
    from caracole.library import kept_files
    from caracole.render import AUTO_OUTPUTS
    from caracole.sheet_versions import SHEET_PAGE
    from caracole.songs import AUTO_SHEET, HUMAN_SHEET
    from caracole.versions import get_version

    chosen = next((v for v in versions if v.chosen), None)
    if chosen is not None:
        return _Now(_name(chosen), _rated(chosen), "UG", SHEET_PAGE)
    files = {f.name: f for f in kept_files(conn, song_id)}
    if HUMAN_SHEET in files:
        provider = get_version(conn, files[HUMAN_SHEET].version_id).provider
        name, letters = _SOURCES.get(provider, (f"{provider}'s sheet", ""))
        return _Now(name, "", letters, SHEET_PAGE)
    if AUTO_SHEET in files:
        return _Now(*_SOURCES["auto"][:1], "", _SOURCES["auto"][1], AUTO_OUTPUTS[2], auto=True)
    return None


def _cant(do: str, asked: _Asked) -> str | None:
    """Why ``do`` can't be done for what the page names, in one sentence; None when it can."""
    v = asked.version
    if do == "clear":
        return None if asked.pinned else f"caracole picks {asked.song.display}'s version already."
    if do == "keep-more":
        return None if asked.to_keep else (f"Nothing left to keep of {asked.song.display}: every version is here, or "
                                           "can't be.")
    assert v is not None
    if v.gone:
        return "Ultimate Guitar doesn't have it any more."
    if int(v.tab_id) in asked.blocked and not v.chosen:
        return "It's under [block] in overrides.toml, so caracole never uses it. Take it out of there first."
    if do == "choose" and v.chosen or do == "keep" and v.kept and v.chosen:
        return "It's your default already."
    if do == "keep" and v.kept:
        return "You have it already, beside your default."
    return None


def _steps(do: str, asked: _Asked) -> list[tuple[str, tuple[str, ...]]]:
    """The command ``do`` queues, ``caracole versions``: Make it the default runs ``caracole get --tab`` with the
    tab's own page (UG answers a slugged tab at its slugged address alone), and checks again, when it runs, that
    the tab is still one of the song's versions, UG still has it and it isn't under ``[block]``; Fetch them reads
    again, when it runs, which are left to keep."""
    song, v = asked.song, asked.version
    tab = v.tab_id if v is not None else None
    return version_steps(song.artist, song.title, keep=tab if do == "keep" else None,
                         choose=tab if do == "choose" else None, keep_more=do == "keep-more")


def _runs(job: Job, steps: list[tuple[str, tuple[str, ...]]]) -> bool:
    """Whether the job runs these commands (another request of the song's may have joined it)."""
    held = {step.args for step in job.steps}
    return all(tuple(args) in held for _, args in steps)


def _query(do: str, asked: _Asked, *, job: int | None = None) -> str:
    fields = [("sheet", asked.sheet), ("tab", asked.version.tab_id if asked.version else ""), ("do", do)]
    return urlencode(fields + ([("job", str(job))] if job is not None else []))


# --- the page --------------------------------------------------------------------------------------


def _name(v: SheetVersion) -> str:
    return f"Version {v.number}" if v.number else f"Tab {v.tab_id}"


def _rated(v: SheetVersion) -> str:
    """"★ 4.86 · 408 votes", rounded as the card and the sheet's own list round it, and "New", their word, for a version
    nobody rated yet (Ultimate Guitar says 0, of 0 votes)."""
    if v.rating is None or not v.votes:
        return "New"
    return f"★ {v.rating:.2f} · {v.votes:,} vote{'' if v.votes == 1 else 's'}"


_DOES = {"choose": ("Make it the default", "check"), "keep": ("Keep this version", "download"),
         "clear": ("Let caracole pick", "undo")}
_TELLS = {"choose": "The song, its PDF and your songbooks open with the default.",
          "keep": "It's fetched once from Ultimate Guitar and stays beside your default.",
          "clear": "Your choice goes, and the song opens with the version caracole ranks first."}
_RUNNING = {"choose": "Fetching it from Ultimate Guitar", "keep": "Fetching it from Ultimate Guitar",
            "clear": "Picking again"}
_DONE = {"choose": _TELLS["choose"], "keep": "It's beside your default now, under the sheet's versions.",
         "clear": "caracole picks the version again."}
_GOES_ON = "You can go back to the sheet. It goes on by itself."


def _body(app: WebApp, do: str, asked: _Asked, job: Job | None) -> str:
    """The version, its one button (or why it has none), and what the song opens with now; while its request runs, a bar
    along the version's tile and no button; once it is over, what it came to."""
    from caracole.normalize import clean_title

    song, v, now = asked.song, asked.version, asked.the_one
    running = job is not None and job.active
    did, went = _came_to(app, do, asked, job) if job is not None and not running else (False, "")
    waits = _RUNNING[do] if job is not None and job.state != "queued" else "Waiting for its turn"
    said = [parts.who(song.artist, clean_title(song.title))]
    if v is not None:
        state, page = "", f"/{asked.folder}/{quote(v.page)}" if v.page is not None and v.kept and not v.chosen else ""
        if v.chosen:
            state, page = "Default", f"/{asked.folder}/{quote(now.page)}" if now is not None else ""
        elif did or v.kept:
            state = "Kept" if do == "keep" else ""
        end = parts.mark("UG") + (parts.bar() if running else parts.state(state) if state else parts.to() if page else "")
        tile = parts.tile("sheet", _name(v), waits if running else _rated(v), end, href=page,
                          cls="on" if state else "")
        said.append(parts.section("This version", parts.tiles(tile),
                                  *([f'<p class="quote">{parts.esc(v.note)}</p>'] if v.note else [])))
    why = _cant(do, asked) or asked.ignored
    if went:
        said.append(went)
    if did and (made := _made(app, do, asked)):
        said.append(parts.wide("Open this version" if do == "keep" else "Open the sheet", "sheet", href=made))
    elif why is None and not running:
        words, ico = _DOES[do]
        said.append(parts.form(f"/versions/{do}", (("csrf", app.csrf), ("sheet", asked.sheet),
                                                   ("tab", v.tab_id if v is not None else "")), parts.wide(words, ico)))
    if now is not None and not (v is not None and v.chosen):
        alone = running and v is None  # nothing but the default's own tile to say it on
        end = (parts.mark(now.letters) if now.letters else "") + (parts.bar() if alone else parts.to())
        said.append(parts.section("Your default now", parts.tiles(parts.tile(
            "sheet", now.name, waits if alone else now.said, end, href=f"/{asked.folder}/{quote(now.page)}",
            cls="auto" if now.auto else ""))))
    said.append(parts.lead(_GOES_ON if running else _DONE[do] if did else why if why is not None else _TELLS[do]))
    head = f'<meta http-equiv="refresh" content="{pages.REFRESH}">\n' if running else ""
    return pages.page(f"Another version · {song.display}", "\n".join(said), heading="Another version",
                      close=f"/{quote(asked.back)}", head=head, library_name=app.library_name)


def _came_to(app: WebApp, do: str, asked: _Asked, job: Job) -> tuple[bool, str]:
    """Whether a request that is over did what it was for, and, if it didn't, a box that says so, which leads to what it
    printed."""
    output = f"/{details_href(job.id)}"
    if job.state != "done":
        last = next((line for step in job.steps for line in reversed(step.output) if line.strip()), "")
        return False, parts.stopped(job.state, last, output)
    see = "See what it did"

    def not_done(name: str, why: str = see, ico: str = "info") -> tuple[bool, str]:
        return False, parts.rows(parts.row(ico, name, why, href=output, cls="" if ico == "clock" else "failed"))

    # caracole get exits 0 on a block, a spent budget or the hour's cap, the sheet as it was: what the job did is
    # the song's state, read again, never the command's exit.
    if do == "clear":
        return not_done("Your choice is still there") if asked.pinned else (True, "")
    assert asked.version is not None
    if do == "keep":
        kept = _kept_page(app, asked) is not None
        return (True, "") if kept else not_done("Not kept", _stage_detail(job, "version") or see)
    if asked.version.chosen:
        return True, ""
    why = _stage_detail(job, "sheet")
    if int(asked.version.tab_id) in asked.pins:
        return not_done("Noted, but not the default yet", why or "The next fetch makes it the default", "clock")
    return not_done("Still not the default", why or see)


def _made(app: WebApp, do: str, asked: _Asked) -> str:
    """The address of what a request that did its work made: the sheet the song opens with now ("" for one that keeps
    none, its choice gone and nothing to pick), or the version kept beside it."""
    page = _kept_page(app, asked) if do == "keep" else asked.the_one.page if asked.the_one is not None else None
    return f"/{asked.folder}/{quote(page)}" if page is not None else ""


def _stage_detail(job: Job, name: str) -> str:
    """What the job's stage ``name`` said when it ended, when it ended skipped or failed ("" else)."""
    stage = next((s for s in job.stages if s.name == name), None)
    return stage.detail.strip().rstrip(".") if stage is not None and stage.state in ("skipped", "failed") else ""


def _kept_page(app: WebApp, asked: _Asked) -> str | None:
    """The kept version's page, once caracole wrote it for the song (render.py's record)."""
    from caracole.render import written_file
    from caracole.sheet_versions import version_names

    assert asked.version is not None
    name = version_names(asked.version.tab_id)[2]
    try:
        with app.db() as conn:
            return name if written_file(conn, asked.song.id, name) is not None else None
    except Refused:
        return None
