"""Every fold opens by one mark: the chevron rows.js draws (``GLYPHS.chevron``), turned when the fold is open, never
the browser's triangle or a "›" (the clean design's section 6). The rule is base.css's, which the library page, caracole
serve's own pages and the lookup page carry, and viewer.css's, for the sheet's pages; a fold that is a button of its
own (the request box, a picker, the Guitar Pro page's tools, a sheet's Notes) keeps its own look."""

from __future__ import annotations

import pytest
from helpers.browser import in_chromium

from test_songbooks_tab import CAMPFIRE, library, opened, serve  # noqa: F401  (library, serve: the fixtures)

CHEVRON = "M6 9l6 6 6-6"

# Each fold the page shows but the four kept (one in a hidden part has no box to turn): its summary's text, the mask,
# its list-style and ::before folded, its ::after's transform folded and open. Each is put back as it was.
FOLDS = """
(() => {
  const KEPT = "details.request, details.picker, details.gp-pop, details.pre";
  return Array.from(document.querySelectorAll("details > summary"))
    .filter((s) => !s.parentElement.matches(KEPT) && s.checkVisibility()).map((s) => {
      const fold = s.parentElement, was = fold.open;
      fold.open = false;
      const after = getComputedStyle(s, "::after");
      const shut = [after.maskImage || after.webkitMaskImage || "", getComputedStyle(s).listStyleType,
                    getComputedStyle(s, "::before").content, after.transform];
      fold.open = true;
      const opened = getComputedStyle(s, "::after").transform;
      fold.open = was;
      return [s.textContent.trim(), ...shut, opened];
    });
})()
"""


def done(args, emit):
    emit(f"ran {args[0]}")
    return 0


def adds(app):
    app.submit("Add Radiohead - Creep", "radiohead/creep", [("Adding to the library", ("add", "--", "Radiohead",
                                                                                       "Creep"))],
               display="Radiohead - Creep")


def chevrons(page) -> dict[str, list]:
    found = {text: rest for text, *rest in page.js(FOLDS)}
    for text, (mask, listed, before, shut, open_) in found.items():
        assert CHEVRON in mask, (text, mask)
        assert listed == "none" and before in ("none", "normal"), (text, listed, before)
        assert shut == "none" and open_ == "matrix(-1, 0, 0, -1, 0, 0)", (text, shut, open_)
    return found


@pytest.mark.slow
@in_chromium
def test_every_fold_opens_by_the_chevron(serve, cfg, library, tmp_path):  # noqa: F811
    url, _ = serve(done, before=adds)
    with opened(tmp_path, 1280, 800) as page:
        page.open(url + "#tab=requests")
        assert page.wait("document.querySelector('#requests .req-output > summary') !== null", timeout=20)
        assert "Output" in chevrons(page)
        page.open(url + CAMPFIRE)
        assert page.wait("document.querySelector('#songbooks details.book-more') !== null", timeout=10)
        assert "Rename or delete" in chevrons(page)
        page.open(url + "lookup")
        assert page.wait("document.getElementById('by-name-box') !== null", timeout=10)
        assert "Not in the list? Look it up by name" in chevrons(page)
        sheet = next(cfg.library_dir.rglob("sheet.html"))
        page.open(sheet.as_uri())
        assert page.wait("document.querySelector('details.licence') !== null", timeout=10)
        assert "chords-db licence" in chevrons(page)
