"""caracole serve's tuner, which a sheet's bar opens.

    GET  /tuner    the page (tuner_page.py)

The same page for everyone: nothing is read for it, and it asks caracole for nothing more. It is served in no sandbox,
which no browser gives the microphone, with its own policy. A browser gives it one only at a safe address: 127.0.0.1,
or https; over http from another device the page says so.
"""

from __future__ import annotations

from caracole.web.app import FRAMES, Response, Route, WebApp, html_response

ROUTES = (Route("GET", "/tuner", lambda app, asked: tuner(app)),)


def tuner(app: WebApp) -> Response:
    from caracole.web import tuner_page

    return html_response(200, tuner_page.build_page(app.library_name), csp=f"{tuner_page.policy()}; {FRAMES}")
