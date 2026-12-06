"""What the library page posts for a search line's Fetch, from ``/api/search``'s answer, as its script does it.

The page (library_assets/library.js ``mergeSites``) puts each index's rows of a song on one line, keyed by the song's
identity (``artist_key/title_key``, the line's ``data-hit``), and the line's Fetch (rows.js ``indexLine``, its
``chosen``) posts ``POST /lookup`` with one pick: Ultimate Guitar's song (``ug``), else LaCuerda's sheet
(``lacuerda``), else iReal Pro's chart (``ireal``), else harptabs.com's tab (``harptabs``), else gametabs.net's tab
(``gametabs``), else the names alone (gtptabs.com's row, a LaCuerda row with no chords). Python mirrors it here,
pinned to the page by tests/test_web_page_search_fetch.py (the real page in Chromium, its body the same):

- ``lines(answer)``: ``{line key: {site: row}}``, each site's first row of the song, in mergeSites' order, the
  artists' most tabbed songs (``top``) among them; a title alone (MuseScore's pages, harptabs.com's tabs no read page
  names, iReal Pro's threads of no by-line) is no line, and has no Fetch.
- ``fetch_form(item)``: the fields the line's Fetch posts (the form token aside), or None for a removed song's Add
  again, which posts wanted.txt's line and is no lookup of a site's row.
- ``request_of(form)``: ``get.LookupRequest`` of those fields, as search_routes.py's ``lookup_request`` hands them to
  ``caracole get`` (held to the route by tests/test_conformance_search_fetch.py).
"""

from __future__ import annotations

import re
from typing import Any

# The members of /api/search's answer the page makes its lines of.
MEMBERS = ("query", "lead", "removed", "index", "artists", "lacuerda", "lacuerda_artists", "lacuerda_leads", "gtptabs",
           "harptabs", "harptabs_artists", "gametabs", "ireal")
SITES = ("ug", "lacuerda", "gtptabs", "harptabs", "gametabs", "ireal")
_HTTPS = re.compile(r"^https://", re.IGNORECASE)


def _objects(value: Any) -> list[dict[str, Any]]:
    return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []


def _https(url: Any) -> bool:
    return bool(_HTTPS.match(str(url or "")))


def lines(answer: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The answer's songs, a line each (mergeSites): ``{"artist_key/title_key": {site: row, ...}}``."""
    alone = [h for h in _objects(answer.get("ireal")) if h.get("read") is False and not h.get("artist")]
    ireal = [h for h in _objects(answer.get("ireal")) if h not in alone]
    harp_songs = [h for h in _objects(answer.get("harptabs")) if h.get("artist")]
    lc_leads = answer.get("lacuerda_leads") is True
    ug_lead = answer.get("lead") == "artist"
    lacuerda = [*(("artist", "lacuerda", a) for a in _objects(answer.get("lacuerda_artists"))),
                *(("song", "lacuerda", h) for h in _objects(answer.get("lacuerda")))]
    named = [("artist", "ug", a) for a in _objects(answer.get("artists"))]
    order = [*(("song", "removed", r) for r in _objects(answer.get("removed"))),
             *(lacuerda if lc_leads else []),
             *(named if ug_lead else []),
             *(("song", "ug", h) for h in _objects(answer.get("index"))),
             *([] if ug_lead else named),
             *([] if lc_leads else lacuerda),
             *(("song", "gtptabs", h) for h in _objects(answer.get("gtptabs"))),
             *(("artist", "harptabs", a) for a in _objects(answer.get("harptabs_artists"))),
             *(("song", "harptabs", h) for h in harp_songs),
             *(("song", "gametabs", h) for h in _objects(answer.get("gametabs"))),
             *(("song", "ireal", h) for h in ireal)]
    out: dict[str, dict[str, Any]] = {}

    def add(source: str, row: dict[str, Any], group: str | None = None) -> None:
        if row.get("song") is not None:
            raise ValueError("a row of a song of yours is keyed by your song's names, which this helper doesn't hold")
        key = f"{group if group is not None else row.get('artist_key') or ''}/{row.get('title_key') or ''}"
        out.setdefault(key, {}).setdefault(source, row)

    for kind, source, row in order:
        if kind == "artist":
            for top in _objects(row.get("top")):
                add(source, top, str(row.get("group_key") or ""))
        else:
            add(source, row)
    return out


def fetch_form(item: dict[str, Any]) -> dict[str, str] | None:
    """What the line's Fetch posts (indexLine's ``chosen``), the form token aside; None for Add again."""
    rows = [item.get(s) for s in SITES]
    mine = next((r["library"] for r in rows if r and isinstance(r.get("library"), dict)), None)
    if mine is None and item.get("removed"):
        return None
    first = next((r for r in rows if r), None) or {}
    base = ({"song": str(mine["id"]), "identity": str(mine["identity"])} if mine is not None
            else {"artist": str(first.get("artist") or ""), "title": str(first.get("title") or "")})
    ug, lc, ht, gt, ir = (item.get(s) for s in ("ug", "lacuerda", "harptabs", "gametabs", "ireal"))
    if ug:
        return {**base, "ug": str(ug["ug"])}
    if lc and _https(lc.get("sheet")) and _https(lc.get("url")):
        return {**base, "lacuerda": str(lc["url"])}
    if ir and _https(ir.get("url")):
        return {**base, "ireal": str(ir["url"])}
    if ht and _https(ht.get("url")):
        return {**base, "harptabs": str(ht["url"])}
    if gt and _https(gt.get("url")):
        return {**base, "gametabs": str(gt["url"])}
    return base


# The form's fields a lookup reads (search_routes.py ``lookup_request``: ``_pick``, ``lacuerda_field``,
# ``harptabs_field``, ``gametabs_field``, ``ireal_field``), each a field of get.LookupRequest of the same name.
PICKS = ("ug", "tab", "lacuerda", "harptabs", "gametabs", "ireal")


def request_of(form: dict[str, str]):
    """``get.LookupRequest`` of a form that names a song new to the library by its artist and title, each pick
    written as the route writes it (its own functions, library_routes.py's; ``_pick`` strips the UG song and tab)."""
    from caracole.get import LookupRequest
    from caracole.web.library_routes import gametabs_field, harptabs_field, ireal_field, lacuerda_field

    unknown = set(form) - {"artist", "title", *PICKS}
    if unknown:
        raise ValueError(f"a form this helper can't hand to a lookup: {sorted(unknown)}")
    written = {"ug": form.get("ug", "").strip() or None, "tab": form.get("tab", "").strip() or None,
               "lacuerda": lacuerda_field(form), "harptabs": harptabs_field(form), "gametabs": gametabs_field(form),
               "ireal": ireal_field(form)}
    return LookupRequest(artist=form["artist"], title=form["title"], **{k: v for k, v in written.items() if v})
