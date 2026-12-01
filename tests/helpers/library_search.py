"""The library page's search, driven into the sites' results as the owner does it.

Since 2026-11-30 typing lists your songs alone (the owner's choice): a query that matches a song of yours reaches the
sites' results by its one search button ("Search the sites for …", or "More by …" when the query is an artist's name)
or Enter; one that matches none of yours goes there by itself. A test about the sites' results types its query with ``into_sites``, which takes whichever way the page
offers, then waits for the query's answer to be drawn.
"""

from __future__ import annotations

import json

IN_SITES = "document.body.classList.contains('searching-all')"
SITES_LINE = "document.querySelector('#list .search-sites button')"
MORE_LINE = "document.querySelector('#list .more-sites button')"


def into_sites(page, query: str, *, answered: bool = True) -> None:
    """``query`` typed into the bar, a key at a time, then the sites' results entered: by Enter in the box when they
    don't show by themselves (a query none of yours match goes there at once); ``answered``: wait until the answer to
    ``query`` is drawn."""
    page.js("document.getElementById('q').focus()")
    page.js("document.getElementById('q').select()")
    page.type(query)
    assert page.wait(f"{IN_SITES} || ({SITES_LINE} !== null) || ({MORE_LINE} !== null)"), \
        "neither the sites' results nor a way to them under yours"
    if not page.js(IN_SITES):
        page.js("document.getElementById('q').focus()")
        page.press("Enter")
        assert page.wait(IN_SITES)
    if answered:
        normal = " ".join(query.split())
        assert page.wait(f"document.getElementById('found').dataset.query === {json.dumps(normal)}")
