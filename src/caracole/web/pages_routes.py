"""caracole serve's answers to the library page's question after an upgrade that draws sheets in a new design
(pages_design.py, docs/superpowers/specs/2026-12-04-sheet-design-version.md): the page asks in a card over its search
box while its data's ``server.redraw`` says so (library_page.py, after.js), and each answer queues a ``caracole render``.

    POST /pages/redraw    Redraw: ``caracole render --redraw --progress`` queued (``REDRAW``), every sheet's page drawn in
                          this version's design, how far it has got in the Journal ("Redrawing sheets · 3 of 40")
    POST /pages/not-now   Not now: ``caracole render --not-now`` queued (``NOT_NOW``), the version declined noted, the
                          pages left as they are

Each is one job at a time: asked again while it waits or runs, that one is the answer. Both are the queue's, under
caracole's lock as asked for now, as every change to the database is a command's (serve writes none itself).
"""

from __future__ import annotations

from caracole.web.app import Response, Route, WebApp

REDRAW = "pages:redraw"  # the job's key: one redraw at a time
NOT_NOW = "pages:not-now"

ROUTES = (
    Route("POST", "/pages/redraw", lambda app, asked, form: redraw(app)),
    Route("POST", "/pages/not-now", lambda app, asked, form: not_now(app)),
)


def redraw_steps() -> list[tuple[str, tuple[str, ...]]]:
    """Redraw: every sheet's page in this version's design."""
    return [("Redrawing the sheets", ("render", "--redraw", "--progress"))]


def not_now_steps() -> list[tuple[str, tuple[str, ...]]]:
    """Not now: the question noted answered for this design."""
    return [("Keeping the sheets as they are", ("render", "--not-now"))]


def redraw(app: WebApp) -> Response:
    job, _ = app.submit("Redraw the sheets", REDRAW, redraw_steps(), display="Redraw the sheets",
                        full="The queue is full: nothing queued. Ask again once it empties.")
    return app.queued(job)


def not_now(app: WebApp) -> Response:
    job, _ = app.submit("Sheets kept as they are", NOT_NOW, not_now_steps(), display="Sheets kept as they are",
                        full="The queue is full: nothing queued. Ask again once it empties.")
    return app.queued(job)
