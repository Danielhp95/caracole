"""index.html's stylesheets, scripts and templates (library_page.py), and the ones caracole serve's
own pages share with it (web/pages.py), as files: real .css, .js and .html, laid
out as viewer/'s are, each read once, at import, and inlined exactly as it is, so a page's
Content-Security-Policy holds the hash of the very text it inlines. Nothing here is served as a
file, and none of it loads anything from the network.

- base.css (``BASE_STYLE``): colours, type and buttons, every page's. ``--border`` is the soft
  line of boxes and dividers; ``--control-edge`` the edge that tells a field, a menu or a box from
  what is around it, at 3:1 or more against every background (WCAG 1.4.11). On a touch screen
  (``pointer: coarse``) every button is a thumb's target, 44 px; a mouse keeps the compact ones. Every fold
  (``details > summary``) but those that are buttons of their own (the request box, a picker, the Guitar Pro page's
  tools, a sheet's Notes) ends in the chevron rows.js draws, a mask of ``GLYPHS.chevron``'s path, turned when open:
  never the browser's triangle or a "›" (viewer/viewer.css holds the same rule). Four corner radii, ``--radius-s`` 4 px (marks, ``code``), ``--radius-m`` 8 px
  (buttons, fields, chips), ``--radius-l`` 12 px (boxes, panels, sheets) and ``--radius-pill``, are every stylesheet's
  (square and 50 % besides); a stylesheet writes no other.
  It holds the mark of where a thing came from too (``.source``: a site's icon, its letters, a glyph).
- picker.css: the picker of a song in review's candidates, on its open card (library.js builds it; the picker's page of
  its own, web/pages.py's, is tiles).
- tiles.css: a thing as a tile (``.tile``: a glyph in a square, a name over a muted line, then marks and what to do with
  it), a box of rows (``.card-rows``), a section's heading, and a tile's drawer: the open card's (card.js) and the small
  pages' (web/parts.py), the same markup.
- page.css: the frame of the pages caracole serve writes itself (web/pages.py: a version, a harmonica tab's readings, the
  match to pick, a removal's question, a message; the phone's share screens too, and the tuner for its messages): a
  column with an × and a name over it, its wide buttons, and what a tile says there that a card's doesn't. After
  base.css and tiles.css; not index.html's.
- steps.css (``STEPS_STYLE``): a request's steps (web/outcome.py's) on index.html: a song's line, a bar of them while its lookup runs, frozen under the line once it ended otherwise than Ready, and
  the list of them (library.js ``stepList``, a line a step) under the song's open card and in the Requests tab, the
  running request's and every finished one's (requests.js), the same markup.
- rows.css and rows.js (``ROWS_STYLE``, ``ROWS_SCRIPT``): a list's lines, the marks
  of where each thing came from and the pages' glyphs (``glyph``: inline SVG, a stroke in the text's colour, made
  with createElementNS), the one date form (``caracoleDay``, "3 Dec", and ``caracoleSaid``, "3 Dec, 14:05", in the
  device's own time, the year only when it isn't this one, at the top level for every later script), ``caracoleRows``: index.html's songs (``resultRow``)
  and its search's results. It draws the count row under the search box with ``drawCountMarks``: yours, the
  sites that found something (named in full from 720 px while the row fits on one line, ``fitCounts``), then the
  rest in one quiet mark, "0 on N more"; no row when every count is 0.
- card.css and card.js (``caracoleCard``): a song of yours opened on index.html, a card under its line, or from 1200 px
  in the pane beside the list (library.js ``cardFor`` puts its parts in the line's panel, the first time it opens,
  under the line or in the pane: ``selectLine``): what you play from it as tiles, each with its drawer under the row
  of tiles that holds it (one list of rows, a version or a file each), then its sections
  (Find or make, Your library, Harmony, About and the rest). Drawn from the page's data alone: a tile
  or a drawer asks nothing of anyone; what a drawer's rows do (Use, Unpin, Fetch them, ▶) library.js makes, served.
- library.css, library-screens.css and library.js: index.html's own. library.css sets the bands: ``--band-h`` (34 px,
  an artist's, one line, their count on its right) and ``--fold-h`` (a folded line's: an artist of one line, library.js
  ``artistGroup``'s ``folded``, has no band, their name the line's overline over its title, rows.css's ``.line-by`` in
  their colour; from 720 px in the flat line's ``by`` column; 64 px on a phone's touch screen, its least height there,
  48 px with a mouse, 34 px from 720 px, 49 px from 720 px by touch), with ``--line-h``, a band's line's (49 px by
  touch, 47 px with a mouse, 29 px from 720 px), the heights a long list's estimates are made of: library.js
  ``render`` makes each band group of 50 lines or fewer, and
  each run (``div.run``) of 40 lines or folded artists, a ``.cv``, which library.css gives ``content-visibility: auto``
  and a ``contain-intrinsic-size`` from what it holds (``--bands``, ``--lines``, ``--folds``), so that what is off the
  screen isn't laid out; and the library's columns (body.html's
  ``.lib-cols``: one of 800 px from 720 px; from 1200 px the list and the pane, ``#card-pane``). library-screens.css
  comes after rows.css, as its scroll margin and its thumb's targets are a line's too. filter.css, after
  library.css: the toolbar over the songs (body.html's ``.toolbar``: the filters on as tags, then
  Filter and Sort) and the panel Filter opens (``#filter-panel``, a ``<dialog>``: a popover
  from 720 px, a sheet from the bottom on a phone), which library.js fills and opens.
  library.js's search mode (``body.search-mode``, with body.html's ``#leave``, the ← at the box's left): on as the
  box takes the focus or while it holds a query, a blur leaving it on, until the ←, Back or Escape in the empty
  box; entering it from the empty box is an entry of the browser's history (``{ search: 1 }``) and each artist's
  name pressed in it one more (``{ search: n + 1 }``), all of which the ← takes back at once; × clears the box and
  keeps the search. Recently opened: the box empty and focused shows up to five songs last opened to play (their
  line's play button, their card's tile or a drawer's Open, never another link of the line: ``OPENS``; ``#recent``,
  ``rememberOpened``, ``drawRecent``; localStorage ``caracole-library-recent``, a refusal leaving it empty), newest
  first, a song removed since left out; a press on one keeps the box's focus.
- songbooks.css, select.js and songbooks.js: the Songbooks tab, and the Select mode that makes a songbook.
  select.js runs after library.js: it finds the songs' lines by their song's id (any element of
  ``#list`` with a ``data-id``), puts a box on each and a panel to name the songbook over them, and builds
  everything with createElement and textContent, as the page does. The Songbooks tab's "+ New songbook"
  turns it on ("caracole:new-songbook"), and a line's "Add to a songbook" with that song picked
  ("caracole:pick"): the library's toolbar has no button for it. While it is on, a tap anywhere
  on a line picks it (the stylesheet puts its action and its chevron away, and lets the taps through to
  the line); the panel's × turns it off, the focus back where it began (else on the Library tab). The
  panel says how many are picked, and offers a new songbook, its name to type, and each there is; on a
  phone its handle folds it to its head. On caracole serve songbooks.js posts its songbook (the server's token, the songs' ids in
  the order picked; its "caracole:sent" says how the server answered: on its way, the picks go and the
  mode ends; refused, the panel says why), and it follows the songbooks once a request is over
  ("caracole:songbooks"); on the file on disk it shows the caracole songbook command to run instead,
  folded beside Copy.
  songbooks.js runs after select.js and tabs.js: the Songbooks tab (``book=`` in the address), drawn from the
  data's ``songbooks``
  (songbook_section.py) with createElement and textContent: the songbooks as lines, the one opened as a
  set list. library.js gives it its seam, ``window.caracoleLibrary``: ``track`` follows a job it posted as
  the page's own are, and every job's view is told back ("caracole:job"); ``showLine`` writes a request's
  line.

- tabs.js, before songbooks.js: the page's tabs (body.html's tablist in the masthead: Library, Songbooks, Sites and,
  served, Requests, then Sync on caracole serve's, the last; from 720 px Sites, Requests and Sync on the right: sync.css),
  each a ``tab-NAME`` button whose ``aria-controls`` names its panel, ``#tab=NAME`` in the
  address (none for the library); clicked, or with the tablist's keys, a tab shows its panel and hides the others,
  as a link to the page that names a tab does (a request line's Details), and Back to an address that names another.
  Back: leaving the library for another tab is one step of the browser's history (an entry of its own, ``{ tab: 1 }``,
  with search mode's ``search`` count beside it while ``body.search-mode`` is on), so Back returns to the library;
  between the other tabs each replaces the one before, and the library's tab pressed (or reached with the keys)
  while that step is there (``fromLibrary``, read again from the entry's marker at Back or Forward) is
  ``history.back()``, nothing added. An address that names a tab, as the page opens or by Back or Forward, shows it
  with no step; a browser that refuses the step changes the tab in place. Every address it writes in place keeps
  ``history.state``, as library.js's, songbooks.js's and sync.js's do.
  Its seam, ``window.caracoleTabs`` (``show``, ``current``), and "caracole:tab", which every tab's script hears: a
  tab put in body.html is one more, with no change to it.
- sites.css and sites.js, after songbooks.js: the Sites tab, in the file as served: a line a site, drawn once from
  the data's ``sites`` (sites.py: what each site's index holds, what your library keeps from it, the last nightly
  run's requests, its status), its icon ``caracoleRows``' ``sourceMark``; a line is a button that opens under itself
  to its facts (its index, the run, pace and last request), the site's terms and robots.txt in words, folded. It asks nothing of anyone.
- requests.css and requests.js, after sites.js: the Requests tab, on the page caracole serve serves alone (the
  file on disk has neither tab nor panel): every request the server remembers, drawn from ``/requests.json``
  (web/feed.py) with createElement and textContent, asked again while it shows (each request drawn again only
  when it changed, its Output as you left it); its Cancel, Try again and Get it from there post with fetch(), the
  request they queue followed on its song's line (``caracoleLibrary.track``), and so does Transcribe the lyrics, on
  the newest request that ended Ready of a song its card offers it on (``caracoleLibrary.offeredSong``, which
  library.js reads again from ``GET /transcribe`` once a song's request is over: ``caracoleLibrary.requestOver``).

- message.css and message.js, before library.js: a message at the foot (body.html's ``#say``), what a share or a
  sync came to, a few seconds, with one action at most, a link to this page or the phone's app's
  (``window.caracoleMessage.say``); library.js sets its timer and opens a song's card for its Open.
- after.css and after.js, after library.js: what an update leaves to do, a card over the search box on the served page
  (the sheets drawn in a newer design, and on the phone a newer file of the site catalogues), a row each with its
  button, and how far each has got once it runs, side by side.

- sync.css, sync-words.js, sync.js, sync-tab.html, sync-panel.html and sync-sheet.html: the sync with another
  caracole, one flow written once for both devices (``WebControls.sync``). On caracole serve's page, the Sync tab
  (``#tab=sync``), the last, after Requests: Sync with a computer (its address, Sync, the last
  sync), and by file Export and Import a file; on the phone's, no tab (its app's sync button opens the sheet). Both have the
  sheet (sync-sheet.html, a ``<dialog>``), which ``#sheet=sync``, ``#sheet=export`` and ``#sheet=import`` open at that
  flow (and ``#tab=sync`` on a page with no Sync tab; with ``alone=1`` on the phone's, the sheet alone over the app's
  Settings, its close back to ``app/settings``): what to sync (Library, Songbooks, Site catalogues, what waits in
  each), a card for each conflict (each side's version, as sync-words.js tells two unit documents apart), the sync
  followed to its end and what it did, a row a part that opens on it. Export makes the library's file and downloads it;
  Import a file sends one in parts, then syncs with it as with another caracole. sync-words.js
  (``window.caracoleSyncWords``) answers texts alone: how two versions differ, each change, the numbers and dates.
  The templates are put in as they are, so the page is the same pure function of these files on the computer and on
  the phone (the phone's server builds it from a copy of this folder).

- drawn.js: the last script, once every other has drawn what it draws: the page shows. Until then
  library.css keeps it unseen (its body is ``drawing``), so a slow machine that paints it before its
  scripts have run shows nothing that moves once they have (the list empty, the request form open,
  the library shown though you left the Songbooks tab open); two seconds on, it shows all the same.

- head.html, body.html, request.html and requested.html: index.html's skeleton, whose
  ``__BLANKS__`` library_page.py fills in (``assemble_page``): the policy, the style and, served, the Requests tab and
  its panel, the Sync tab, its panel and the sheet where the server syncs,
  the request form and the songs just requested.

index.html inlines the stylesheets and the scripts in the order of ``library_page.STYLESHEETS`` and
``library_page.SCRIPTS``, and fills in the templates of ``library_page.TEMPLATES``.
"""

from __future__ import annotations

from functools import cache
from pathlib import Path

HERE = Path(__file__).parent


@cache
def read(name: str) -> str:
    """A file of this folder, as its bytes say (read as bytes, so no line's end is turned into another),
    read once."""
    return (HERE / name).read_bytes().decode("utf-8")


BASE_STYLE = read("base.css")
STEPS_STYLE = read("steps.css")
ROWS_STYLE = read("rows.css")
ROWS_SCRIPT = read("rows.js")
