"""Library/index.html: browse and search the whole library, on a phone or a laptop (A7).

One self-contained file, rewritten wherever ``_todo.md`` is. It opens from the
Syncthing folder with no server: it loads nothing from the network (a
Content-Security-Policy with the hashes of its one script and one stylesheet
makes the browser enforce that), and it links to each song's files by
relative paths. That script and that stylesheet are the files of
library_assets/, inlined as they are (``STYLESHEETS``, ``SCRIPTS``), and so
is the markup around the songs (``TEMPLATES``); its Songbooks tab's data is
songbook_section.py's.

Every song is in a ``<script type="application/json">`` block. Titles come
from wanted.txt, which every synced device can write, so the page's script builds every
element with ``createElement`` and ``textContent``, never ``innerHTML``, and
the JSON has each ``<`` written as ``\\u003c``: escaping only ``</`` would
still let a ``<!--`` change how the HTML tokenizer reads the block.

Each song carries a search string: its artist, title and display name folded
(accents stripped, lowercase), the same without punctuation ("acdc"), and
pinyin for Chinese ("ban ma ban ma", "banma"), and its title's initials
("wywh", typed whole). The page folds what you type the same way, so "musica"
finds "Música" and "ban ma" finds 斑马，斑马.
Of a song's key, the string holds only the mode ("minor"): the script reads a
key typed in the box ("a minor", "f#m") and compares it, as the Filter panel's
Key does, by the tonic's pitch class and the mode, so "Gb minor" finds "F#
minor".

The songs are lines (``resultRow``, ROWS_SCRIPT's), a
song a row, on a laptop and on a phone, about twenty to a laptop's screen; on a phone a
status a song needs (Needs review) is a row of its own under it. By artist, the order the page opens in, they
are grouped under their artist's name, artists A to Z, each group's header saying how many of their
songs you have, whatever the search or a filter leaves out ("Soda Stereo · you
have 2"); by title or by when they came,
they stand alone, each with its artist. A line holds the song's title, which
opens its card as its chevron does, and right after it a button for each thing it holds to play from, none of
them first (card.js ``plays``: its sheet, its Guitar Pro file, its text tab, its harmonica tab, its tabs of game
music, a score: read from its files and ``instruments``), each opening it at once (its viewer, its harmonica tab's
page, the Guitar Pro page, the file), its instrument's glyph marked with the sites its versions came from and
counting them; its status when it needs something (Wanted, Needs review, Ignored: a found song says nothing), its
key in muted bold letters and, served, its main action, where it has one: Fetch now's download glyph, or Pick the
match. Everything else a song has is under its chevron, which
unfolds it in place as a card (library_assets/card.js): its facts (the key in words
and where it came from, the transposition, the lyrics, when it came), its
review's picker, where its audio comes from; a tile for each thing it holds, read
from its ``files``, every one alike: its sheet, its Guitar Pro file, its text tab, its harmonica tab, its tabs of
game music, its lyrics, a score you filed (a harmonica tab with its page beside it, ``harmonicaPage``: render.py's
``harmonica-N.html``, opens that page), each with a chevron that opens its drawer under it: its formats as downloads
(the sheet's PDF exports among them, each file's ``version``), then its versions a part a source:
Ultimate Guitar's (``versions``: those kept, the one and those
beside it, sheet_versions.py's, each opening its viewer page, and those not kept
counted), LaCuerda's (``lacuerdaVersions``), the auto sheet beside a human one
(``autoSheet``), a source's files; which sites have it, had nothing for it or weren't asked yet (``sites``,
song_sites.py: a site's mark each, rows.js ``siteMarks``); its progressions, its search
and buy links, Add to a songbook… (the Select mode, the song picked) and, served,
Look everything up again and Use LaCuerda's sheet (``lacuerdaSheet``, or the search's LaCuerda
row of it: each a ``POST /lookup`` for the song) and
Remove. Served, a Guitar Pro file caracole serve shows in the browser (its
``guitarPage``, ``guitar_pages``) opens there from its tile and its drawer
(web/guitar_routes.py); without alphaTab there (``WebControls.guitar``), a note says they are downloads. An
artist's name searches for them (``artistSearch``, ROWS_SCRIPT's; library.js ``searchFor``), served or from a
file: their name in the box, as typed; no view of one artist's songs alone.  On a phone the header is short (the numbers beside
the title, then one row of buttons and menus that scrolls sideways), so the first
song starts on the first screen; the bar stays at the top, with an edge once the
page scrolls under it. The address remembers the search, the filters, the sort
and the key.

On a touch screen (``pointer: coarse``) every control is a thumb's target, 44
px each way at the least: buttons, folds, chips, menus, letters, a line's
button and chevron and an artist's name; a mouse keeps the compact sizes. Fields,
menus and the Select boxes have the ``--control-edge`` colour, 3:1 or more
against every background (WCAG 1.4.11); boxes and dividers keep the soft
``--border``. base.css carries both to the pages caracole
serve writes itself (web/pages.py).

Each file and link, and a site's song's line, shows where it came from (icons.py): the site's own
icon, inlined in the data as a ``data:`` URI (the CSP allows images from
``data:`` alone), else the site's lettered badge, or a glyph for the audio
model and the inbox; each is named "from Ultimate Guitar" for a screen reader.
A song of yours' line marks each of its buttons with them instead. An auto sheet made from the audio caracole took from
YouTube shows YouTube's on its files (``icons.kept_sources``), and its line's panel the video.

The seam for lists library.js doesn't make itself (a songbook's Add songs, songbooks.js):
``window.caracole.resultRow(result)`` returns a line as a
song's is (``article.line``: ``.line-title``, ``.line-status``, ``.line-sources``,
``.line-key``, ``.line-action``, ``.line-more``), to put in a ``<div class="lines">``.
``result`` is a plain object, every field optional:

- ``title``, ``artist``: text; ``onSearch``, a function, makes the artist a button that
  searches for them (``Search Radiohead``), as a group's name is; a line shows its
  artist only where no artist's group holds it;
- ``href``: what the title opens, the same way as ``action``'s link; out of the Tab order,
  since the button says what it opens;
- ``plays``, for a line: a Node put right after its title (a song of yours' buttons, one for
  each thing it holds to play from: card.js ``plays``);
- ``source``: a key of the data's ``icons`` (``icons.SOURCES``: "ug", "lacuerda"…), or, for
  a line, ``sources``, several, each marked once;
- ``key`` ("A minor"), and ``keyText``, what a screen reader hears for it;
- ``status``, which its ``data-status`` gets; ``badges``: ``[{kind, text}]``,
  ``kind`` a badge class (found, wanted, review, auto…); ``facts``: a line of text;
- ``action``: the main control, a Node, or ``{label, href, source}``: an http(s)
  link opens in a new tab, any other address stays relative or goes nowhere;
- ``more``: what its chevron shows, Nodes or
  ``{heading, links: [{label, href, source}]}``.

``window.caracole.sourceMark(key)`` gives a source's mark alone, and
``window.caracole.icons`` the icons' data. ``ROWS_SCRIPT`` also draws the
offline indexes' hits, as ``/api/search`` and ``/api/artist`` give them: for
this page's search, a song of the sites as a line (``indexLine``: one
line however many sites have it, its artist and name and a glyph a kind of thing
they have, its ``data-hit`` its identity; opened, a card with a tile a kind,
card.js ``siteTiles``) and the pages known by their title alone (``titleLine``); and what a
search says beside its results: under the box, what each site found, a mark and a
count each, your songs first, then the sites that found something, named in full
where the row fits on one line (``fitCounts``), then the rest in one quiet mark,
"0 on N more", and no row at all when every count is 0 (``countMarks``, from
``looked`` and the answer's rows, drawn by ``drawCountMarks``; ``countsSaid``, the
same in words for the line a screen reader hears); for a query
that found nothing on the sites, a group of its own, its heading "Nothing found in
your songs or the site catalogues" (``nothingFound``); under the results and the request
form, "Why isn't it found?" folded, from ``unseen`` (``whyUnseen``); and what the line under
the search box calls the first (``meantName``: "Hotel California by Eagles"). With them
``readArtistPage``, which asks the server to read an artist's page, ``readOutcome``, what
a site answered a read that left nothing to list, and ``lacuerdaSearcher``, which asks
LaCuerda for the query.

**One bar.** The search box filters your songs as you type, here. The file can
ask nothing of anyone: Enter shows the ``caracole search`` line to run, with
Copy, above your songs (in their empty list when none match). Served, typing
searches the sites too, from the third letter (two with a Chinese character,
as ``/api/search`` looks nowhere for fewer), a moment after the last key, no
Enter and no button: the results take the list's place until Escape, under the
same artist headers as the list's (the script's ``mergeSites``), each artist's
header counting your songs of theirs and, for an artist the query names, the
songs Ultimate Guitar's and LaCuerda's indexes list ("Estopa · you have 2 · UG
60 · LaCuerda 159"). Under an artist: your songs that match, as their own lines;
the songs you removed that match ("Removed 2026-10-20", Add again: a
``POST /request`` with Fetch it now, as the request form asks, whose wanted.txt
line brings it back); then the indexes' songs (``GET /api/search``: the newest
query alone), a song a
line, keyed by its identity key's two parts (the rows' ``artist_key`` and
``title_key``, an artist's ``group_key``; a song of yours by its ``identity``),
so that Ultimate Guitar's, LaCuerda's and gtptabs.com's rows of one song are
one line, and a row of a song of yours is your song's line, its artist's rows
under your artist's header. An artist the query names shows their most tabbed
songs, then "More by Estopa · 57", the rest in the group fifty at a time
(``/api/artist``); a LaCuerda artist "More on LaCuerda", the rest the index holds of theirs, their page read first
where caracole never has (``POST /lacuerda/artist``). harptabs.com's harmonica tabs known by their title alone come last
(``titleLine``, by each one's ``source``). A row for one instrument says which (``instrumentBadges``:
Ukulele for UG's Ukulele Chords, Harmonica for harptabs.com's, Score for a score you filed;
a song's card's ``instruments``, ``instruments_of``), and nothing is filtered by one. Under the box, in the
bar kept at the top, what each site found: your songs' count by the page's logo, then each site's mark and its
count, 0 quieter, its index's state in a colour and a glyph (amber and a pie in part, a
dashed edge empty or turned off), each one's detail its tooltip; the counts in words are the line's live region,
a screen reader's while the marks show. A query that found nothing on the sites ends the list with a group of its own, "Nothing found" (rows.js
``nothingFound``), over the request form, open by itself then, the one Request; a typo's "Did you mean" is an
artist's band of its own, first, whose "Their 7 songs on UG ›" opens that artist's group from ``/api/artist``.
A line's Get it (``POST /lookup``) shows its request's
line in the line itself. Enter moves the focus to the first result and asks for no song.
LaCuerda is always asked for what its index can't answer (the owner's choice of 2026-12-28), when
``/api/search``'s ``lacuerda_search`` says ``auto``: once the query has settled, or at once by Enter
(rows.js ``lacuerdaSearcher``). A wanted song whose sheet you picked on LaCuerda says that tonight's
run gets it (``lacuerda``), and isn't a song not found (``notFound``). The
request form sits under the results, filled in from the query (where they found nothing, once Request opens it).

``caracole serve`` serves the same page with ``controls`` (``WebControls``): the
search of the sites as you type, a form to request a song, a Fetch now button (the download glyph) on each wanted
song, a "Remove"
button under each song's "⋯" (it counts down five seconds, with Undo, before it sends anything), and a
CSP that lets the forms post to the server (``form-action 'self'``) and the script
ask it how its requests go (``connect-src 'self'``). The script posts the forms
with fetch(), so the page stays where it is: each song's line shows its
request's one line (web/status.py), a line of its own across it, from ``/jobs.json``, asked every
1.5 s while one waits or runs, and is drawn again from the song's new data once the
request is over. Pick the match (a review held up a fetch), or Removing…, is a line's button then;
the picker and Look in the index are under its "⋯". A song new to the library gets a line of its own
under the bar, and two requests or more also show in a corner, folded to one line that opens upwards. Without
JavaScript the forms post as forms. The file on disk has none of it, and lets
no form be sent and nothing be asked.

A sheet from a YouTube video (web/youtube_routes.py): where this caracole makes one (``youtube_fetch.route_problem``,
the data's ``server.youtube``), the request form has a YouTube video field, whose request makes the song's sheet
from it in place of a lookup, and a song's card (its ``youtubeSheet``: not ignored, no purchase)
has Sheet from a YouTube video under its "⋯" (library.js ``youtubeSheet``), posting ``POST /youtube`` in place;
elsewhere the form says why in one line, and the cards offer nothing.

Lyrics transcribed from a song's audio (web/transcribe_routes.py): where this caracole transcribes
(``youtube_fetch.transcribe_reason``), the data's ``server.transcribe`` lists the songs offered one
(``transcript.offers``: audio of its own, every lyrics site missed) and how long one takes here (``transcribe_time``),
and such a song's card has Transcribe the lyrics (library.js ``transcribeOffer``), as its request that ended Ready has
in the Requests tab (requests.js), posting ``POST /transcribe`` in place; asked for, it is gone from both. The owner's
word over caracole's goes there too: a song heard to have nothing sung (``nothing``), or said not sung (``unsung``, its
hint the owner's word), has Transcribe anyway, one with a transcript kept (``transcribed``) Not sung: chords only
(library.js ``overrideOffer``), each posting ``POST /transcribe`` with ``force=1`` or ``none=1`` in place. Once a song's
job ends, the page reads the member again (``GET /transcribe``, ``transcribe_member``): a sheet from a video that found
no lyrics offers it at once, a failed transcription offers it again, one made meanwhile from a terminal offers it no
more. The card's own data says nothing of it (the phone, which transcribes nothing, writes the same cards); elsewhere no
card offers it.

Lyrics under another name (web/lyrics_routes.py): where the data's ``server.lyricsSearch`` says so (caracole serve's
page alone), a song's card, not ignored and with no request of it on its way, has a panel (library.js
``lyricsPanel``): above Transcribe the lyrics, open, for a song with no lyrics found, else folded, a row of the card. Its
Artist and Title, and Search, which alone sends ``POST /lyrics/search``; the list of what LRCLIB, Megalobiz and
AZLyrics have under that name, read with no request (``GET /api/lyrics/search``), each row's Use these lyrics posting
``POST /lyrics/pick`` in place, and Clear the pick ``POST /lyrics/clear``. The file on disk has none; the phone's
served page has it (its LyricsRoutes).

A sheet from an audio file of yours (web/audio_routes.py): where this caracole makes chords (``audio_member``, the
data's ``server.audio``), the search bar has a "+" that chooses a file, or takes one dropped on the library, uploads it
and shows what it names in a dialog, whose Make sheet posts ``POST /audio`` as the request form posts a request; and a
song's card, not ignored, has Sheet from an audio file… for that song (library.js; beside a human sheet, Make auto
chords). The file
on disk and the phone have neither.

Remove stays on the page: one tap and the song's own line says "Removing in 5 s
· Undo", the focus on Undo, with what goes in one sentence under it (the
server's answer to the question, ``removal.brief``: caracole's files of the
song, its record, its wanted.txt line; never Music/). Nothing else is sent for
those five seconds, and Undo stops it ("Not removed", the focus back on
Remove); then the page posts the removal with the song's key, and the line
follows it ("Removing", "Removing from caracole", then "Removed"), as tall as
it was. The song's line is then a ``gone`` one, its name alone, as tall as it was and
its request line where it was, until the page is loaded again. Without JavaScript,
Remove's question is a page of the server's; Remove it, and Keep it, come back
to this page as it was left (Remove sends the address after # along, ``back``),
at the song's line: ``song=ID`` in the address, which the script scrolls to and
focuses, then drops.

**The tabs.** Library, all of the above, Songbooks and, served, Requests, the last (library_assets/tabs.js:
``#tab=NAME`` in the address, none for the library; a tab put in body.html, before Requests, is one more).

Requests (``#tab=requests``; ``job=N`` opens that request's output and brings it into view: a request line's
Details, and where the server sends a form back) is every request caracole serve remembers, drawn from
``/requests.json`` (web/feed.py) by library_assets/requests.js, and counted on its tab while some wait or run, as
Songbooks counts its songbooks: under Now the one that runs, with its steps, and those queued, each with Cancel;
then what ended, newest first under Today and Earlier, each with its outcome, its reason, its next step (Open, Pick
the match, Get it from there, Try again…) and when it ended, and every one with its Output folded away. The file on
disk has no such tab, as it can ask nothing of anyone.

Songbooks (``#tab=songbooks`` in the address, ``book=NAME`` the songbook open;
library_assets/songbooks.js draws it from the data's ``songbooks``, songbook_section.py's): on the left the
songbooks as lines, each with how many songs, how many still without a sheet and
when caracole last made its files, and "+ New songbook" (Select, on the
library); on the right, side by side from 900 px and one at a time on a phone,
the songbook opened as a set list, each song with where the songbook plays it
(``songbook.plays_in``) and a guitar after its title when caracole keeps a Guitar
Pro file for it (its Guitar Pro page served, else the file), and its files: the PDF, the phone
page, ChordPro. The file on disk shows it read-only, with the ``caracole songbook`` commands that
change it. Served, a song's grip drags it to its place (or ↑ and ↓ move it, sent
a moment after the last key), its chip changes where it plays (its key, mode and
capo, ``POST /songbook/set``, the capo always sent with them, or its own
version), × takes it out, Get it looks it up now (``POST /songbook/get`` with
the song: its lookup, then the songbook made again), Get the N missing songs
now looks each up; Add a song searches your songs and the indexes as you type
(``/api/search``, which asks no site) and puts one in, looked up first when the
library hasn't got it (``POST /songbook/add-song``); Rename and Delete, under
Rename or delete. Each posts with fetch(): the songbook's status line says how
its change goes, a lookup's line its song's, and once a change is over
``/jobs.json`` brings the songbooks as they are now, which the tab draws again,
each line where it was (a song taken out, or a songbook deleted, says so where
it was until your next click or key, so that nothing moves meanwhile). Select's
Make songbook (or Add to) lands in the tab, on the songbook, its songs there at
once.

**Progressions.** Each song carries its sheet's progressions as its last render read them
(``progressions.library_progressions``: each cycle's key, the same in every key and rotation, and how
the song plays it, and the named progressions a section plays within it by their name's key), and the page
the catalogue's names by key (``catalogue``). A song's "⋯" lists them,
each a button that shows the songs that play it alone, and so does ``#prog=<key>`` in the address (a
viewer's Harmony panel links there), under a line that says which ("Songs with I–V–vi–IV, the pop
progression · Show all"); a named progression stands for every progression of its name, so the pop
progression read in A minor is there too. Served, a progression typed or named in the bar
(``/api/search``'s ``progression``) says how many of your songs play it, with Show them. Each progression
carries its section's ``steps`` too, the intervals that need no key ("" for one played within a section), and
each song its ``colours`` that are chips (``progressions.library_colours``: base ids in ``colours.CHIPS``' order),
the page each chip's name and how it is often heard (``colours``: ``progressions.colours_table``), and every other
colour's name and why it is no chip (``noChip``: ``progressions.colours_not_chips``). Each progression says the parts
of the sheet that play it (``parts``, ``[[at, name], …]``: a part's place among the sheet's sections, and its name,
as the record keeps them) and the chip colours of those that play it whole (``colours``, left out where none); and a
song whose record names any part its ``colourParts`` (each of its chips' parts, ``[[at, name, key], …]``, ``key`` the
section's own cycle's) and ``partCount`` (how many parts its record has), both from ``progressions.library_parts``,
left out of a song with none (an older caracole's record, or none at all). A chip under a song's chevron
shows the songs that play it (``#colour=<id>``); ``#like=<identity>`` those whose steps share the most rare runs
with its own (worked out in the page: library.js ``similar``, whose button no card shows while ``SIMILAR_OFFERED``
is false).

A song in review carries its candidates (``review_choices``), numbered as
``caracole review`` numbers them, and its line a picker under its "⋯" (the script's
``makePicker``): a disclosure that lists them, each with its UG names, its
score, why the matcher thought of it and a link to its UG page. On the file
it is read-only, with the ``caracole review --song`` line that picks one;
served, it is a radio group posted to ``/review`` (web/review_routes.py), which the line's
Pick the match opens, in place of the "Review first" button, the focus on the first candidate.
A pick posts with fetch() as the other forms do, and the song's line says how
it goes; while any request of the song waits or runs, the picker offers no
pick, and the line's "Pick the match" (a request that ended in a review)
opens it.
A song not found carries ``notFound`` (its line says so by UG's grey mark), and its served line's "⋯" links to
``/review?song=ID``, which offers what ``caracole search`` finds for it: a
search per song would cost every page a moment each.

**The Android app's copy.** The file on disk is where caracole's Android app starts (caracole serve's
``/api/offline``, web/offline_routes.py): the pages write it with its SHA-256 and length recorded
(``write_library_page``, kv ``library_page:written``), and the server sends it only while it is still
those bytes (``pages_written``), with the policy its ``<meta>`` tag holds (``page_csp``); the app copies
every file it links to (``linked_files``).
"""

from __future__ import annotations

import html as html_text
import json
import re
import sqlite3
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import quote, urlencode

from caracole import pages_design
from caracole.config import Config
from caracole.db import kv_get_json, kv_set_json
from caracole.download_names import download_name
from caracole.icons import kept_sources, page_icons, source_of
from caracole.inbox import SCORE_EXTENSIONS, guitar_files, harmonica_page
from caracole.inline import json_block, json_text_block, sha256_source
from caracole.keys import SongKey, key_name, song_key
from caracole.library import lyrics_from, song_dir, write_atomic
from caracole.library_assets import BASE_STYLE, ROWS_SCRIPT, ROWS_STYLE  # noqa: F401
from caracole.library_assets import read as read_asset
from caracole.normalize import clean_title, fold, has_han, romanize, slug_key
from caracole.overrides import Overrides
from caracole.library_name import LibraryName
from caracole.page_icon import mark as page_mark
from caracole.progressions import (catalogue, colours_not_chips, colours_table, library_colours, library_parts,
                                   library_progressions)
from caracole.sites import sites_data
from caracole.songbook_section import songbooks_data
from caracole.songs import HUMAN_SHEET, Song, is_export, list_songs
from caracole.todo import search_links, songs_to_buy
from caracole.youtube_fetch import (
    BLOCKED,
    CHORDS,
    DECLINED,
    DOWNLOADED,
    MISSING,
    QUEUED,
    UNUSABLE,
    SongState,
    route_problem,
    route_reason,
    song_states,
    transcribe_reason,
    transcribe_time,
    videos_by_audio,
)

if TYPE_CHECKING:
    from caracole.sheet_versions import SheetVersion
    from caracole.web.library_kept import Kept

# Importable from here too: the style and script caracole serve's own pages share with this one (BASE_STYLE, ROWS_STYLE,
# ROWS_SCRIPT: library_assets/), and the Songbooks tab's data (songbook_section.py).

PAGE_NAME = "index.html"
WRITTEN_KEY = "library_page:written"  # kv: the SHA-256 and the length of the index.html last written

# Kept files, in the order a song's line lists them: the sheets' viewers and PDFs, then the song's exports (the
# sheet's PDF in other versions, by their versions), the rest of the first group; guitar-N.* goes between the two
# groups.
_SHEET_PAGES = ("sheet.html", "sheet.pdf", "sheet (Traditional).pdf", "sheet (auto).html", "sheet (auto).pdf",
                "sheet (auto, Traditional).pdf")  # a Chinese sheet's PDF in Traditional characters beside its own
_FIRST = (*_SHEET_PAGES, "sheet.txt", "sheet.cho", "lyrics.txt", "lyrics.lrc")
_LAST = ("tab.txt", "sheet (auto).txt", "sheet (auto).cho", "info.json")
_GUITAR = re.compile(r"guitar-(\d+)(\.[A-Za-z0-9]+)")
# Scores filed from _inbox/ (inbox.py), after the guitar files, in SCORE_EXTENSIONS' order.
_SCORE = re.compile(r"score-(\d+)(\.[a-z]+)")
# Harmonica tabs kept from harptabs.com (harptabs_fetch.py), after the scores.
_HARMONICA = re.compile(r"harmonica-(\d+)\.txt")
# Text tabs of game music kept from gametabs.net (gametabs_fetch.py), after them: opened as text, as tab.txt is.
_GAMETAB = re.compile(r"gametab-(\d+)\.txt")
_SCORE_FORMATS = {".mscz": "MuseScore", ".mxl": "MusicXML", ".musicxml": "MusicXML", ".pdf": "PDF", ".mid": "MIDI",
                  ".midi": "MIDI"}
_LABELS = {
    "sheet.html": "Sheet viewer",  # caracole/viewer: the sheet for the phone
    "sheet (auto).html": "Auto sheet viewer",
    "sheet.pdf": "Sheet PDF",
    "sheet (auto).pdf": "Auto sheet PDF",
    "sheet (Traditional).pdf": "Sheet PDF, Traditional",  # render.py: a Chinese sheet's, beside its own Simplified
    "sheet (auto, Traditional).pdf": "Auto sheet PDF, Traditional",
    "sheet.txt": "Sheet text",
    "sheet.cho": "ChordPro",
    "lyrics.txt": "Lyrics",
    "lyrics.lrc": "Timed lyrics",
    "tab.txt": "Tab",
    "sheet (auto).txt": "Auto sheet text",
    "sheet (auto).cho": "Auto ChordPro",
    "info.json": "Info",
}
_HUMAN_SHEETS = ("sheet.txt", "sheet.pdf")
_AUTO_SHEETS = ("sheet (auto).txt", "sheet (auto).pdf")
# Letters normalize.fold transliterates because NFKD can't decompose them; the page folds
# typed queries with this table, so the values come from fold itself.
_TRANSLITERATED = "øØæÆœŒßẞđĐłŁþÞðÐıħĦ"
_PUNCTUATION = re.compile(r"[\W_]+")
_APOSTROPHES = re.compile(r"['’‘`´ʼ]")
_WORD = re.compile(r"[^\W_]+")


@dataclass(frozen=True)
class WebControls:
    """What ``caracole serve`` adds to the page it serves (caracole/web/).

    ``csrf`` is the token every form posts back; ``busy`` holds the songs with a
    fetch queued or running, whose lines say so instead of offering another;
    ``active`` is how many requests are queued or running, the Requests tab's count;
    ``held`` holds the songs a fetch must wait for a review of, whose lines say so;
    ``removing`` holds the songs with a removal queued or running, whose lines
    say so instead of offering Remove; ``jobs`` are the requests queued or
    running, as ``/jobs.json`` gives them, so they show their progress from the
    start: a song's, and a removal's, on its song's line, and a songbook's change
    on its songbook in the Songbooks tab (``kind``). ``timers``, which only the tests that
    drive the page on real time set (``WebApp(timers=...)``), are the script's
    timers in milliseconds in place of its own: ``poll``, between two asks of
    ``/jobs.json``, and of ``/requests.json`` while the Requests tab shows a request that waits or runs
    (1500), ``idle``, between two asks of ``/requests.json`` while it shows none (10000), and ``undo``, Remove's
    countdown (5000), ``gone``, how long a removed song's line says Removed before it leaves the list (2000), and
    ``press``, how long what moves the page waits at most for a pointer still down (3000), and ``say``, how long a
    message at the foot stays (6000: message.js); the page users get carries none. ``guitar``: whether it shows Guitar Pro files in the browser (it has alphaTab:
    web/alphatab.py), so a song's Guitar Pro files offer Open in the browser beside Download. ``badge``: the server's
    badge for a library that isn't the usual one (library_name.py: "Scratch library", ``caracole serve --label``),
    beside the library's name and first in the title; the file never has one. ``sync``: how it syncs with another
    caracole (sync.js): ``"tab"``, caracole serve's, the Sync tab last, after Requests, with its panel and the sync's
    sheet (sync-tab.html, sync-panel.html and sync-sheet.html, put in as they are); ``"sheet"``, the sheet alone, as
    the phone's page has it (the app's sync button opens it); None, neither. ``in_app``: the page is the Android
    app's, whose own bar names the library, so the page draws no library-name row (the title still names it), and
    its tab row ends in Sync and Settings, links the app answers (app-tools.html).
    ``lyrics_search``: a song's card looks its lyrics up under another name, lists what the lyrics sites have and
    takes one (web/lyrics_routes.py, library.js ``lyricsPanel``): caracole serve's, and the phone's (LyricsRoutes).
    ``start``: the Getting started card's ``server.start`` as given, the phone's (StartCard.kt: the site catalogues,
    the first song, a computer); without it caracole serve's (``sync == "tab"``) is ``start_member``'s.
    ``behind``: the phone's alone, while its version and the computer's differ (core.sync.Behind) as its last sync left
    them (a comparison's answer says it anew): ``said``, the sentence the Sync sheet says at its top, and ``named``, the
    Sync button's dot for a screen reader; caracole serve's page says nothing of the phone.
    ``catalogues``: the phone's alone too, a newer file of the site catalogues to offer over the search box (after.js;
    CataloguesCheck.toSay): ``said``, its day and size, "1 Dec · 52 MB".
    ``page``: the served page's token (web/library_kept.py ``page_token``: its data's fingerprint and the queue's
    change count as it was served), its ``server.page``, which the page compares with ``/jobs.json?page=1``'s once
    shown again from the browser's cache; None (the conformance cases', a test's) writes none.
    """

    csrf: str
    busy: frozenset[int] = frozenset()
    active: int = 0
    held: frozenset[int] = frozenset()
    removing: frozenset[int] = frozenset()
    jobs: tuple[dict[str, Any], ...] = ()
    timers: Mapping[str, int] | None = None
    guitar: bool = False
    badge: str | None = None
    sync: str | None = None
    in_app: bool = False
    lyrics_search: bool = False
    start: Mapping[str, Any] | None = None
    behind: Mapping[str, str] | None = None
    catalogues: Mapping[str, str] | None = None
    page: str | None = None


def build_library_page(conn: sqlite3.Connection, cfg: Config, overrides: Overrides, now: datetime, *,
                       controls: WebControls | None = None, youtube: dict[int, SongState] | None = None,
                       note: Callable[[Mapping[str, Any]], None] | None = None,
                       keep: Callable[[Callable[[], dict[str, Any]]], Kept] | None = None) -> str:
    """The whole page: every song, its files, and the links to find what's missing.

    With ``controls``, the page ``caracole serve`` serves: the same, with its forms. ``youtube``: as
    ``song_cards`` takes it. ``note`` is given the page's data once whole, for its line in the log
    (page_log.py ``PageBuild.note``). ``caracole``, beside ``generated``, is the version of the caracole that wrote
    it, which the page's foot names ("Updated by caracole 0.9.9 · 4 Dec, 10:43.").

    Its two halves, for caracole serve, which keeps the first between requests (web/library_kept.py): ``page_data``,
    everything but ``server``, and ``server_member``, the requests of now, put in with ``with_server``. ``keep``, with
    ``controls``, is serve's (``KeptLibrary.kept`` under the fingerprint of now): given the function that builds
    ``page_data`` (``note`` given that data), it answers the data kept or built, and the page is written around it,
    the ``server`` member of now put in (``library_kept.payload``).
    """
    if keep is not None and controls is not None:
        from caracole.web.library_kept import payload

        kept = keep(lambda: page_data(conn, cfg, overrides, now, served=True, held=controls.held, youtube=youtube,
                                      note=note))
        server = server_member(conn, cfg, overrides, controls)
        return assemble_page(payload(kept, server), controls, problem=server["youtube"]["why"],
                             library_name=cfg.library_name, hears=hears(cfg, server))
    data = page_data(conn, cfg, overrides, now, served=controls is not None,
                     held=controls.held if controls is not None else frozenset(), youtube=youtube)
    server = server_member(conn, cfg, overrides, controls) if controls is not None else None
    if server is not None:
        data = with_server(data, server)
    if note is not None:
        note(data)
    return assemble_page(data, controls, problem=server["youtube"]["why"] if server is not None else None,
                         library_name=cfg.library_name, hears=hears(cfg, server))


def page_data(conn: sqlite3.Connection, cfg: Config, overrides: Overrides, now: datetime, *, served: bool,
              held: frozenset[int] = frozenset(), youtube: dict[int, SongState] | None = None,
              note: Callable[[Mapping[str, Any]], None] | None = None) -> dict[str, Any]:
    """The page's data but its ``server`` member, in the page's order: what the library holds as of ``now``, read
    from the database, overrides.toml, songbooks.toml, the songs' and songbooks' folders and the icons kept. With
    ``served`` (caracole serve's page), each song's ``fetchable``: not one of ``held``, whose fetch waits for a review.
    ``note``: as ``build_library_page`` takes it, given this data."""
    from caracole import __version__

    songs = song_cards(conn, cfg, overrides, now, youtube=youtube)
    data: dict[str, Any] = {
        "generated": now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "caracole": __version__,
        "fold": {c: fold(c) for c in _TRANSLITERATED},
        "songs": songs,
        "icons": page_icons(cfg.cache_dir),  # each source's name, badge and inlined icon (icons.py)
        "catalogue": catalogue(),  # the progressions with a name, by key: #prog= finds each name's every reading
        "colours": colours_table(),  # the colours offered as chips (colours.CHIPS), each one's name and "heard as"
        "noChip": colours_not_chips(),  # every other colour's name and why it is none: #colour= typed by hand says it
    }
    if served:
        for song in songs:
            song["fetchable"] = song["id"] not in held
    data["songbooks"] = songbooks_data(conn, cfg, overrides)  # the Songbooks tab's (songbooks.js draws it)
    data["sites"] = sites_data(conn, cfg, songs, now)  # the Sites tab's (sites.js draws it)
    if note is not None:
        note(data)
    return data


def server_member(conn: sqlite3.Connection, cfg: Config, overrides: Overrides,
                  controls: WebControls) -> dict[str, Any]:
    """The served page's ``server`` member: its form token and the requests of now (``controls``), and what this
    caracole can do, each read now."""
    problem = route_reason(cfg)
    server: dict[str, Any] = {
        "csrf": controls.csrf, "busy": sorted(controls.busy), "active": controls.active,
        "removing": sorted(controls.removing), "jobs": list(controls.jobs),
        "guitar": controls.guitar,
        # A sheet from a YouTube video (web/youtube_routes.py): whether this caracole makes one,
        # why not, and whether you turned YouTube off, when the cards say nothing of it.
        "youtube": {"ok": problem is None, "why": problem,
                    "off": not cfg.provider("youtube").enabled},
        # Lyrics transcribed from a song's audio (web/transcribe_routes.py), served alone: the
        # cards' own data stays the phone's too.
        "transcribe": transcribe_member(conn, cfg, overrides),
        # A sheet from an audio file of yours (web/audio_routes.py): the bar's "+", served alone.
        "audio": audio_member(cfg),
        # A song's lyrics looked up under another name (web/lyrics_routes.py), served alone.
        "lyricsSearch": controls.lyrics_search}
    if controls.page is not None:  # the page's token (web/library_kept.py page_token), right after lyricsSearch
        server["page"] = controls.page
    if controls.timers is not None:
        server["timers"] = dict(controls.timers)
    if controls.start is not None:  # the phone's Getting started, as its server writes it (StartCard.kt)
        server["start"] = dict(controls.start)
    elif controls.sync == "tab":  # caracole serve's Getting started
        server["start"] = start_member(conn)
    if (question := pages_design.question(conn)) is not None:  # Redraw your N sheets? (web/pages_routes.py)
        server["redraw"] = question
    if controls.behind is not None:  # the phone's: one side behind (core.sync.Behind), its sentence and dot's name
        server["behind"] = dict(controls.behind)
    if controls.catalogues is not None:  # the phone's: a newer file of the site catalogues (after.js)
        server["catalogues"] = dict(controls.catalogues)
    return server


def with_server(data: Mapping[str, Any], server: Mapping[str, Any]) -> dict[str, Any]:
    """``data`` with its ``server`` member put where the page has it, before ``songbooks``."""
    out: dict[str, Any] = {}
    for name, value in data.items():
        if name == "songbooks":
            out["server"] = server
        out[name] = value
    return out


def hears(cfg: Config, server: Mapping[str, Any] | None) -> bool:
    """Whether the served page's request form says a video's lyrics are heard from it: only where a sheet from a
    video hears them, this caracole transcribes and ``[autochords] transcribe`` is on (youtube_sheet.py
    ``_why_not_heard``'s TURNED_OFF); ``server.transcribe.ok`` stays whether it can, as the card's Transcribe the
    lyrics is offered with the setting off. Never on the file (no ``server``)."""
    return (server is not None and cfg.autochords.transcribe
            and (server.get("transcribe") or {}).get("ok") is True)


def transcribe_member(conn: sqlite3.Connection, cfg: Config, overrides: Overrides) -> dict[str, Any]:
    """The served page's ``server.transcribe``, as ``GET /transcribe`` answers it too (web/transcribe_routes.py), the
    page asking it again once a song's job ends: whether this caracole transcribes (``ok``), why not (``why``,
    ``youtube_fetch.transcribe_reason``), the songs offered one (``songs``), those offered Transcribe anyway, heard to
    have nothing sung (``nothing``) or said not sung by the owner (``unsung``), and those with a transcript kept,
    offered Not sung: chords only (``transcribed``), all four ``transcript.offers``, read with no model; and how long
    one takes here (``time``, ``transcribe_time``); none offered and no time where it can't; and whether a sheet from
    a video or an audio file hears its words (``hears``: this caracole transcribes and ``[autochords] transcribe`` is
    on, as youtube_sheet.py's ``_why_not_heard`` answers), which the dialogs' lines say. The phone's
    (LibraryPage.kt) is the same shape."""
    from caracole.autochords.transcript import offers

    why = transcribe_reason(cfg)
    if why is not None:
        return {"ok": False, "why": why, "songs": [], "nothing": [], "unsung": [], "transcribed": [], "time": "",
                "hears": False}
    return {"ok": True, "why": None, **offers(conn, cfg, overrides), "time": transcribe_time(cfg),
            "hears": cfg.autochords.transcribe}


def start_member(conn: sqlite3.Connection) -> dict[str, Any]:
    """caracole serve's ``server.start``, the Getting started card's steps (library.js ``startCard``, the spec's 4.4):
    Look up your first song, done once the page has a song, and Sync with your phone, done once this caracole synced
    with any other (a kv key of ``peer_sync.BASE_KEY`` or ``peer_push.PEER_KEY``), which leads to the Sync tab. The
    phone's (LibraryPage.kt ``withServer``) is the same shape, with the site catalogues first."""
    from caracole.peer_push import PEER_KEY
    from caracole.peer_sync import BASE_KEY

    synced = conn.execute("SELECT 1 FROM kv WHERE substr(key, 1, ?) IN (?, ?) LIMIT 1",
                          (len(BASE_KEY), BASE_KEY, PEER_KEY)).fetchone() is not None
    return {"steps": ["song", "phone"], "done": {"phone": synced}, "size": None, "go": {"phone": "#tab=sync"}}


def audio_member(cfg: Config) -> dict[str, Any]:
    """The served page's ``server.audio``: whether this caracole makes a song's sheet from an audio file (``ok``:
    auto-chords and its model files, ``youtube_fetch.autochords_problem``; neither YouTube nor yt-dlp), why not
    (``why``, in a few words), and the most an upload takes (``limit``, ``audio_store.AUDIO_MAX``; 0 where none is
    taken), and the upload route's words for a file past it (``too_big``, ``audio_store.TOO_BIG``, which the page
    says before sending one); a video's the same (``video_limit``, ``VIDEO_MAX``, 0 where no ffmpeg takes the sound out
    of one; ``video_too_big``). Where it is, the bar has its "+" and a song's card a sheet from a file (library.js
    ``audioSheet``); where it isn't, a file is still taken as a song's recording, to play (``keepRecording``).
    The phone's (LibraryPage.kt) is the same shape, its ``why`` the phone's own (Phone.audioProblem)."""
    from caracole import video
    from caracole.audio_store import AUDIO_MAX, TOO_BIG, VIDEO_MAX, VIDEO_TOO_BIG
    from caracole.youtube_fetch import autochords_problem, autochords_reason

    problem = autochords_problem(cfg)
    return {"ok": problem is None, "why": None if problem is None else autochords_reason(problem),
            "limit": AUDIO_MAX, "too_big": TOO_BIG,
            "video_limit": VIDEO_MAX if video.programs(cfg) else 0, "video_too_big": VIDEO_TOO_BIG}


def assemble_page(data: Mapping[str, Any] | str, controls: WebControls | None, *, problem: str | None,
                  library_name: str | None, hears: bool = False) -> str:
    """The page around its ``data``: the templates of library_assets/ filled in, the stylesheets and scripts inlined,
    the data as its JSON block (a ``str`` is that JSON already written, by ``inline.json_text`` or
    ``inline.json_members``: caracole serve's kept page, web/library_kept.py). A pure function of its arguments and the
    assets, which the phone's server builds the same way (android/server's ``LibraryPage``, from the same files).

    ``controls``, as ``build_library_page`` takes them (None: the file on disk); ``problem``, why this caracole makes
    no sheet from a YouTube video (``youtube_fetch.route_problem``), for the request form, and ``hears``, whether a
    sheet from a video hears its words (``youtube_fetch.transcribe_reason`` None and ``[autochords] transcribe`` on:
    never on the phone), for its line;
    ``library_name``, the configured name (``Config.library_name``).
    """
    # The page caracole serve serves may also ask it how its requests go (connect-src), show the thumbnail of a
    # video it suggests for a search (img-src 'self': web/youtube_routes.py's) and play a song's recording from its
    # card (media-src 'self': web/audio_routes.py's GET /audio/song); the file can't.
    csp = (_CSP.replace("__FORMS__", "'self'; connect-src 'self'")
           .replace("img-src data:", "img-src data: 'self'; media-src 'self'")
           if controls is not None else _CSP.replace("__FORMS__", "'none'"))
    # Which library it is (library_name.py): its name after caracole's, and the server's badge beside it, if any
    shown = LibraryName(library_name, controls.badge if controls is not None else None)
    return (
        _HEAD.replace("__CSP__", csp).replace("__ICON__", shown.icon()).replace("__STYLE__", _PAGE_STYLE)
        .replace("__TITLE__", html_text.escape(shown.title()))
        + _BODY.replace("__MARK__", page_mark()).replace("__LIBRARY__", "" if controls is not None and controls.in_app else shown.markup("p"))
        .replace("__APPTOOLS__", _app_tools(controls))
        .replace("__TABSYNC__", _sync_tab(controls)).replace("__TABREQUESTS__", _requests_tab(controls))
        .replace("__SYNC__", _sync_panel(controls))
        .replace("__REQUESTS__", _requests_panel(controls)).replace("__REQUEST__", _request_form(controls, problem, hears))
        .replace("__REQUESTED__", _requested(controls))
        + (json_text_block("songs", data) if isinstance(data, str) else json_block("songs", data))
        + f"<script>{_PAGE_SCRIPT}</script>\n</body>\n</html>\n"
    )


def song_cards(conn: sqlite3.Connection, cfg: Config, overrides: Overrides, now: datetime,
               songs: list[Song] | None = None, *, youtube: dict[int, SongState] | None = None) -> list[dict[str, Any]]:
    """The songs' data (each song's "card", as ``/jobs.json`` names it), as the page's JSON holds it: of
    every song, or of ``songs``; a song in review with its candidates, for the picker (``_add_picks``);
    each file with where it came from. ``youtube``: where each song stands on the YouTube route
    (``song_states``; empty with the route off), when the caller has it already, else asked of these
    songs alone."""
    from caracole.render import chinese_songs, pdf_transpose
    from caracole.viewer.hanzi import names as in_either

    browsable = guitar_pages(conn)
    sources = _downloaded(conn)
    origins = kept_sources(conn)
    ukulele = ukulele_sheets(conn)
    exports = _exports(conn)
    library = list_songs(conn) if songs is None else songs
    keys = {s.id: song_key(conn, cfg.library_dir, s) for s in library}
    to_buy = {s.id for s in songs_to_buy(conn, library, overrides, now)[0]}  # the to-do page's buy list
    # With the YouTube route on, caracole takes those songs' audio itself: their lines say how it goes,
    # and only a song you turned YouTube down for is for buying.
    if youtube is None:
        youtube = song_states(conn, overrides, now, songs=library) if route_problem(cfg) is None else {}
    if youtube:
        to_buy = {i for i in to_buy if i not in youtube or youtube[i].state == DECLINED}
    from caracole.audio_store import NAME_KEY

    from_youtube = videos_by_audio(conn)  # the audio caracole took from YouTube: any other linked is a purchase
    given = {int(k.removeprefix(NAME_KEY)): v for k, v in conn.execute(
        "SELECT key, value FROM kv WHERE key LIKE ?", (f"{NAME_KEY}%",)) if k.removeprefix(NAME_KEY).isdigit()}
    asked = None if songs is None else {s.id for s in songs}  # a card or a few: their rows alone
    heard = _heard_in(conn, asked)
    met = _lacuerda_versions(conn, asked)
    ug = _ug_versions(conn, cfg, overrides, library)
    cards = [_song(cfg.library_dir, s, overrides, keys.get(s.id), s.id in to_buy,
                   sources.get(s.id, {}),
                   _youtube_note(youtube.get(s.id)), origins=origins.get(s.id, {}), exports=exports.get(s.id, {}),
                   transpose=pdf_transpose(conn, overrides, s), lacuerda=met.get(s.id, []),
                   versions=ug.get(s.id), guitar=browsable.get(s.id), ukulele=s.id in ukulele,
                   purchase=bool(s.audio_path) and s.audio_path not in from_youtube,
                   recording=_recording(s, from_youtube.get(s.audio_path or ""), given.get(s.id), heard.get(s.id)))
             for s in library]
    _add_picks(conn, library, cards)
    _add_sites(conn, cfg, library, cards, now, origins=origins, lacuerda=met, youtube=youtube)
    played = library_progressions(conn)  # each song's, as its last render read its sheet
    coloured = library_colours(conn)  # its colours that are chips, from the same record
    parts = library_parts(conn)  # where each of them is played, and how many parts it has: a record that names any
    chinese = chinese_songs(conn)
    for song, card in zip(library, cards, strict=True):
        card["progressions"] = played.get(song.id, [])
        card["colours"] = coloured.get(song.id, [])
        if song.id in parts:  # absent, never empty, to keep index.html small: the page reads it as none
            card.update(parts[song.id])
        # A Chinese song's title and artist in either script, as its viewer shows them (library.js: the choice kept)
        if song.id in chinese and any((names := in_either([card["title"], card["artist"]])).values()):
            card["hanzi"] = names
    return cards


def result_cards(conn: sqlite3.Connection, cfg: Config, songs: list[Song]) -> dict[int, dict[str, Any]]:
    """What a list the page doesn't make itself shows of each song as its line does (caracole serve's
    ``/api/search`` and ``/api/artist``): its files, relative to the library and
    percent-encoded, the primary one marked (its viewer, else its PDF, else its text), each with where
    it came from; where its sheet came from; its key. By song id."""
    origins = kept_sources(conn)
    exports = _exports(conn)
    browsable = guitar_pages(conn)
    ukulele = ukulele_sheets(conn)
    cards = {}
    for s in songs:
        names = _file_names(song_dir(cfg.library_dir, s))
        files = _files(cfg.library_dir, s, names, {}, origins.get(s.id, {}),
                       exports.get(s.id, {}), browsable.get(s.id), ukulele=s.id in ukulele)
        key = song_key(conn, cfg.library_dir, s)
        cards[s.id] = {"links": files, "source": next((f["source"] for f in files if f["primary"]), None),
                       "key": key.key if key else None, "instruments": instruments_of(names, ukulele=s.id in ukulele)}
    return cards


def sheet_href(library_dir: Path, song: Song) -> str | None:
    """The link to the song's sheet, its line's main file (relative to index.html), or None without one."""
    names = _file_names(song_dir(library_dir, song))
    return next((f["href"] for f in _files(library_dir, song, names, {}) if f["primary"]), None)


def review_choices(conn: sqlite3.Connection, song: Song,
                   cands: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """The candidates of a song in review as the picker shows them, numbered as ``caracole review``
    numbers them (``review.candidates_of``), or ``cands`` (a song not found's search hits): the UG
    song (``ref``, as overrides.toml names it), its artist and title as UG writes them, its score, why
    the matcher thought of it (``review.step_words``), its tabs per type and a page of it on UG. A
    candidate the index no longer has is named from its keys, with no tabs and no page."""
    from caracole.review import candidates_of, ref, step_words
    from caracole.search import display_from_keys, index_song

    choices = []
    for n, cand in enumerate(candidates_of(song) if cands is None else cands, start=1):
        hit = index_song(conn, cand["artist_key"], cand["song_key"])
        artist, title = (hit.artist, hit.title) if hit else display_from_keys(cand["artist_key"], cand["song_key"])
        choices.append({
            "n": n,
            "ref": ref(cand),
            "artist": artist,
            "title": title,
            "score": round(float(cand.get("score") or 0)),
            "why": step_words(cand),
            "tabs": _tab_counts(hit.counts) if hit else "",
            "href": hit.url if hit else "",
        })
    return choices


def _add_picks(conn: sqlite3.Connection, library: list[Song], songs: list[dict[str, Any]]) -> None:
    """Give the data of each song in review (not ignored) its candidates, for the picker, and mark a song
    not found (``notFound``), whose served line links to its search hits: a search each would cost
    every page a moment per song."""
    for song, card in zip(library, songs, strict=True):
        if card["review"]:
            choices = review_choices(conn, song)
            if choices:
                card["candidates"] = choices
        elif song.match_decision == "not_found" and card["status"] != "ignored" and not card["lacuerda"]:
            card["notFound"] = True  # not for the sheet picked on LaCuerda, still to come: that is the song's


def _add_sites(conn: sqlite3.Connection, cfg: Config, library: list[Song], cards: list[dict[str, Any]],
               now: datetime, *,
               origins: Mapping[int, Mapping[str, str]], lacuerda: Mapping[int, list[Any]],
               youtube: Mapping[int, SongState]) -> None:
    """Give each song's data its ``sites``: which sites have it, which had nothing and which weren't asked yet, its
    card's marks in place of a "Not found" that named no site (song_sites.py)."""
    from caracole.song_sites import checked, shown, song_sites

    sites = shown(cfg)
    checks = checked(conn)
    for song, card in zip(library, cards, strict=True):
        state = youtube.get(song.id)
        card["sites"] = song_sites(song, sites, origins=origins.get(song.id, {}), checks=checks,
                                   lacuerda=bool(lacuerda.get(song.id)),
                                   youtube=state.state if state else None, now=now)


_TAB_KINDS = {"chords": "Chords", "tabs": "Tabs", "ukulele": "Ukulele Chords"}


def _tab_counts(counts: Any) -> str:
    """"Chords ×2 · Tabs ×1": a UG song's tabs per type, best type first, as ``caracole search`` counts them."""
    return " · ".join(f"{_TAB_KINDS.get(kind, kind)} ×{n}" for kind, n in counts.items())


def write_library_page(library_dir: Path, html: str, conn: sqlite3.Connection | None = None) -> Path:
    """Write ``index.html`` in the library folder, atomically, and return its path; with ``conn``, record its
    SHA-256 and length (kv ``library_page:written``), as ``todo.write_pages`` does, so that caracole serve sends
    it to the Android app only while it is still those bytes (``pages_written``)."""
    path = library_dir / PAGE_NAME
    data = html.encode("utf-8")
    sha = write_atomic(path, data)
    if conn is not None:
        kv_set_json(conn, WRITTEN_KEY, {"sha256": sha, "size": len(data)})
    return path


def pages_written(conn: sqlite3.Connection, library_dir: Path, parts: tuple[str, ...]) -> list[tuple[str, int]]:
    """The record of the library page a server is asked for, by its path's parts in the library: the SHA-256 and
    the length of the index.html caracole last wrote at the library's top (``write_library_page``), [] for any
    other path or none recorded (one written by an older caracole: the next command that writes the pages
    records it). As ``songbook.pages_written`` does for a songbook's page: anyone with a synced device can put a
    page in the library, whose script would run as the server's. ``library_dir`` goes unused: the lookups of the
    server's pages all take the same arguments."""
    from caracole.render import written_entry

    if parts != (PAGE_NAME,):
        return []
    written = written_entry(kv_get_json(conn, WRITTEN_KEY))
    return [] if written is None else [written]


# What a server says for a library page it won't send (web/offline_routes.py): the Android app asks for it first.
PAGE_REFUSED = ("This library page isn't the one we last wrote here (changed on a synced device, or not recorded "
                "yet), so it isn't sent. caracole todo writes it again.")


def page_csp(page: bytes) -> str:
    """The Content-Security-Policy header a server sends with ``page``, an index.html caracole wrote: the page's own
    policy, as its ``<meta>`` tag holds it (its script and stylesheet by their hashes, images from ``data:``, no
    form to send, nothing to connect to), which the header repeats. No sandbox, as caracole serve's own library
    page has none: its script needs no origin of its own, and its links to the sites open in a new tab, and its
    Guitar Pro files download, which a sandbox would stop. A page whose policy can't be read gets a sandbox that
    runs and loads nothing.

    Serve only a page still as caracole wrote it (``pages_written``, ``files.read_written_page``)."""
    found = _META_POLICY.search(page)
    try:
        policy = html_text.unescape(found.group(1).decode("utf-8")) if found else ""
    except UnicodeDecodeError:
        policy = ""
    return policy if _HEADER_TEXT.fullmatch(policy) else _NOTHING


def linked_files(page: bytes) -> list[str]:
    """The files of the library ``page`` (an index.html caracole wrote) links to, as paths in the library, decoded
    ("Soda Stereo/De Música Ligera/sheet.pdf"), each once, in the page's order: every relative link (``href``) in
    its data, its songs' files, their kept versions' pages and their harmonica tabs' pages, its songbooks' files and
    their songs' sheets and Guitar Pro files. A link to a site, or with a query or a fragment, is none; a page whose data can't be read
    links none."""
    from urllib.parse import unquote, urlsplit

    found = _DATA.search(page)
    try:
        data = json.loads(found.group(1)) if found else None
    except (ValueError, RecursionError):  # not UTF-8, not JSON, or too deep
        return []
    paths: dict[str, None] = {}
    stack = [data]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            href = node.get("href")
            if isinstance(href, str):
                try:
                    link = urlsplit(href)
                    path = unquote(link.path, errors="strict")
                except (UnicodeDecodeError, ValueError):
                    path = ""
                if path and not (link.scheme or link.netloc or link.query or link.fragment or path.startswith("/")):
                    paths[path] = None
            stack.extend(reversed([value for key, value in node.items() if key != "href"]))
        elif isinstance(node, list):
            stack.extend(reversed(node))
    return list(paths)


# The page's own policy, as head.html writes it; what a header may hold (no line break); the header for a page
# whose policy can't be read: a sandbox that runs and loads nothing (as viewer.viewer_csp's). And its data.
_META_POLICY = re.compile(rb'<meta http-equiv="Content-Security-Policy" content="([^"<>]*)">')
_HEADER_TEXT = re.compile(r"[ -~]+")
_NOTHING = "sandbox; default-src 'none'; base-uri 'none'; form-action 'none'"
_DATA = re.compile(rb'<script type="application/json" id="songs">(.*?)</script>', re.S)


# --- the data ---------------------------------------------------------------------------


_YOUTUBE_NOTES = {
    QUEUED: "No human sheet yet · we take its audio from YouTube next",
    BLOCKED: "No human sheet yet · YouTube turned us back; its audio waits",
    DOWNLOADED: "Audio from YouTube · auto-chords works out the chords next",
    CHORDS: "Auto sheet from YouTube",
    MISSING: "Nothing on YouTube fits · see the to-do page",
    UNUSABLE: "The [youtube] video can't be downloaded · see the to-do page",
}


def _lacuerda_pick(song: Song, overrides: Overrides, status: str) -> dict[str, str] | None:
    """The sheet you picked on LaCuerda (``[lacuerda]``), for a wanted song's line to say that tonight's run
    gets it; None once LaCuerda was asked for it, and for any other song."""
    pick = overrides.lacuerda.get(song.key)
    if pick is None or status != "wanted" or song.lacuerda_checked_at is not None:
        return None
    return {"label": "the sheet you picked on LaCuerda", "href": pick.url}


@dataclass(frozen=True)
class _UgVersions:
    """A song's Ultimate Guitar versions as the page counts them (``_ug_versions``): ``listed``, every one
    ``sheet_versions.in_library`` lists, in rank order, gone ones last; ``rest``, how many a keep may still keep
    (``sheet_versions.may_keep``); ``keep_more``, how many of those one press of Fetch them keeps (``caracole
    versions --keep-more``, a lookup: its ``lookup_requests`` at most); ``pinned``, whether a ``[pin]`` chooses its
    sheet (``sheet_versions.sheet_pins``)."""

    listed: list[SheetVersion]
    rest: int
    keep_more: int
    pinned: bool


def _ug_versions(conn: sqlite3.Connection, cfg: Config, overrides: Overrides,
                 songs: list[Song]) -> dict[int, _UgVersions]:
    """The UG versions of each of ``songs`` that has some listed for its sheet (``sheet_versions.in_library_of``: as
    its viewer lists them, read for every song at once), by song id, and ``may_keep``'s count of those a keep may
    still keep. A song with none recorded (or found under an earlier match alone) is none."""
    from caracole.sheet_versions import PROVIDER, in_library_of, may_keep, sheet_pins

    listings = in_library_of(conn, [s.id for s in songs], cfg.rank)
    budget = cfg.provider(PROVIDER).lookup_requests
    found: dict[int, _UgVersions] = {}
    for song in songs:
        listed = listings.get(song.id)
        if listed is None:
            continue
        rest = len(may_keep(conn, song.id, listed, overrides.block))
        found[song.id] = _UgVersions(listed=listed, rest=rest, keep_more=min(rest, budget),
                                     pinned=bool(sheet_pins(conn, song.id, overrides.pin.get(song.key, ()))))
    return found


def _versions_data(versions: _UgVersions | None, names: set[str], base: str) -> dict[str, Any] | None:
    """A song's Ultimate Guitar versions as its card shows them (``_ug_versions``), for library.js alone:

    - ``list``, the kept ones (the one and those kept beside it) in rank order, as ``as_data`` gives each, with the
      link that opens it (its viewer page, else its text while render hasn't written the page; the one, else its
      PDF, as its title opens it), where it came from (``source``, Ultimate Guitar), and what its lyric score was,
      ``coverage`` and ``complete`` (None for one never scored), and whether it is caracole's own pick (``pick``:
      the ranking's first, never a gone one, what the fetch keeps as the sheet with no ``[pin]``);
    - ``total``, the chords versions UG still has (neither gone nor found under an earlier match);
    - ``rest``, how many of those a keep may still keep, and ``keepMore``, how many one press of Fetch them keeps;
    - ``pinned``, whether a ``[pin]`` chooses its sheet (the drawer's default row then caracole's pick, whose Use, or
      the ✓ row's Unpin, takes the pin out).

    None for a song with no UG version recorded for its sheet. Not ``as_data``'s shape, which the viewer pages'
    ``versions`` is (every version, gone ones too): the library page lists what its folder holds, and counts the
    rest."""
    from caracole.sheet_versions import as_data, version_names

    if versions is None:
        return None
    data = as_data(versions.listed, len(versions.listed))
    listed = []
    for version, entry in zip(versions.listed, data["list"], strict=True):
        if not entry["kept"]:
            continue
        opens = ((entry["page"], "sheet.txt", "sheet.pdf") if entry["chosen"]
                 else (entry["page"], version_names(entry["tab"])[0]))
        name = next((n for n in opens if n in names), None)
        if name is not None:
            listed.append({**entry, "href": f"{base}/{quote(name, safe='')}", "source": "ug",
                           "complete": version.complete, "coverage": version.coverage,
                           "pick": version.rank == 1 and not version.gone})
    return {"total": sum(not v.gone for v in versions.listed), "list": listed, "rest": versions.rest,
            "keepMore": versions.keep_more, "pinned": versions.pinned}


def _lacuerda_versions(conn: sqlite3.Connection, ids: set[int] | None = None) -> dict[int, list[dict[str, Any]]]:
    """The LaCuerda sheets caracole met for each song (lacuerda_fetch.py records each, kept or not) that LaCuerda
    still has, the one that covers the most of its lyrics first, by song id: each its page (``href``), its
    ``coverage`` (None for one never scored), and whether it is the song's kept sheet (``sheet``). ``ids``: of these
    songs alone, else of every song."""
    only = "" if ids is None else " AND v.song_id IN (SELECT value FROM json_each(?))"
    rows = conn.execute(
        "SELECT v.song_id, v.url, v.coverage, f.id IS NOT NULL FROM versions v "
        "LEFT JOIN files f ON f.version_id = v.id AND f.song_id = v.song_id AND f.name = ? "
        "WHERE v.provider = 'lacuerda' AND v.slot = 'sheet' AND v.gone = 0"
        + only + " ORDER BY v.song_id, v.coverage IS NULL, v.coverage DESC, v.id",
        (HUMAN_SHEET,) if ids is None else (HUMAN_SHEET, json.dumps(sorted(ids))),
    )
    met: dict[int, list[dict[str, Any]]] = {}
    for song_id, url, coverage, sheet in rows:
        met.setdefault(song_id, []).append({"href": url, "coverage": coverage, "sheet": bool(sheet)})
    return met


def _lacuerda_sheet(song: Song, overrides: Overrides, status: str, origins: Mapping[str, str],
                    met: str | None) -> str | None:
    """The LaCuerda sheet a song of yours could be looked up with now (its served line's "Use LaCuerda's sheet",
    ``POST /lookup`` with it, as ``caracole get --lacuerda`` takes it): your pick on LaCuerda, else the best one
    caracole met for it (``_lacuerda_versions``' first); None when its kept sheet is LaCuerda's already, or the song
    is ignored."""
    if status == "ignored" or origins.get("sheet.txt") == "lacuerda":
        return None
    pick = overrides.lacuerda.get(song.key)
    url = pick.url if pick is not None else met
    return url if url and url.startswith("https://") else None


def _youtube_note(state: SongState | None) -> dict[str, Any] | None:
    """What a song's line says of it on the YouTube route, and the video its audio came from, named by its title alone
    (no channel: the owner's pick of 2026-12-04), else its address; ``heard`` once its chords are the sheet's."""
    if state is None or state.state not in _YOUTUBE_NOTES:
        return None
    video = state.video if state.state in (DOWNLOADED, CHORDS) else None
    return {"text": _YOUTUBE_NOTES[state.state],
            "video": {"label": video.title or video.url, "href": video.url} if video else None,
            **({"heard": True} if state.state == CHORDS else {})}


def _song(library_dir: Path, song: Song, overrides: Overrides, key: SongKey | None,
          for_buying: bool, sources: dict[str, str], youtube: dict[str, Any] | None = None, *,
          origins: dict[str, str] | None = None, exports: Mapping[str, str] | None = None,
          transpose: int = 0, lacuerda: list[dict[str, Any]] | None = None,
          versions: _UgVersions | None = None, guitar: Mapping[str, str] | None = None,
          ukulele: bool = False, purchase: bool = False, recording: dict[str, Any] | None = None) -> dict[str, Any]:
    """One song's data; ``for_buying`` when the to-do page's buy list holds it (``todo.songs_to_buy``),
    ``sources`` the site each file caracole downloaded for it came from, by name, and ``youtube`` where the song stands on the YouTube route.

    ``key`` and ``key_source`` are the song's key and where it came from, as in its info.json.
    ``origins`` is where each of its kept files came from (``icons.kept_sources``): each file gets
    its ``source``, and the song its primary file's. ``exports``: the PDFs caracole made of its sheet in
    other versions, by file name, each with its version's label (``_exports``); ``transpose``, how many semitones
    its PDF is moved by (``render.pdf_transpose``). ``lacuerda``: the LaCuerda sheets caracole met for it, best first
    (``_lacuerda_versions``), its ``lacuerdaVersions``, the first of which is the one ``lacuerdaSheet`` may name
    (``_lacuerda_sheet``). ``versions``: its UG versions as the page counts them, for a song with some recorded for
    its sheet (``_ug_versions``), its ``versions`` (``_versions_data``): its card's sheet drawer's part of Ultimate
    Guitar, kept ones listed and the rest counted. ``guitar``: the address of caracole serve's Guitar
    Pro page of each of its Guitar Pro files, by name (``guitar_pages``). ``ukulele``: its sheet is UG's Ukulele
    Chords version (``ukulele_sheets``), which its sheet's files say. ``autoSheet``: an auto sheet beside its human
    one (``_auto_sheet``), the sheet drawer's auto part. ``purchase``: its audio is a purchase linked from Music/,
    which auto-chords works from; ``youtubeSheet``, whether a sheet from a YouTube video is for it (not ignored, no
    purchase: web/youtube_routes.py; a human sheet no matter since the owner's choice of 2026-12-04, the auto sheet made
    beside it), which its served card offers. ``recording``: the audio it has, whatever sheets (``_recording``).
    """
    title = clean_title(song.title)
    status = "ignored" if song.key in overrides.ignore else song.status
    ignored = status == "ignored"
    names = _file_names(song_dir(library_dir, song))
    human = any(n in names for n in _HUMAN_SHEETS)
    auto = any(n in names for n in _AUTO_SHEETS)
    links, buy = _elsewhere(song, for_buying) if not (human or auto or ignored) else ([], [])
    files = _files(library_dir, song, names, sources, origins or {}, exports or {}, guitar, ukulele=ukulele)
    sort_artist, sort_title = _sort_key(song.artist), _sort_key(title)
    return {
        "id": song.id,
        "artist": song.artist,
        "artists": song.artists or [song.artist],
        "title": title,
        "display": song.display,
        "status": status,
        "review": bool(song.review) and not ignored,
        "added": song.added_at,
        "key": key.key if key else None,
        "key_source": key.source if key else None,
        "transpose": transpose,  # what its PDF is moved by (render.pdf_transpose): [version] wins over [transpose]
        "lyrics": song.lyrics_status,
        "lyricsFrom": lyrics_from(song),  # the page its lyrics' site asks a link to: its card's Lyrics tile has it
        "auto": not human and auto,
        "files": files,
        "instruments": instruments_of(names, ukulele=ukulele),  # what it holds for one instrument: its line's buttons
        "versions": _versions_data(versions, names, _folder_href(library_dir, song)),  # UG's: kept, and counted
        "autoSheet": _auto_sheet(library_dir, song, names),
        "recording": recording,  # its audio, to play and to follow
        "source": next((f["source"] for f in files if f["primary"]), None),  # where its sheet came from
        "links": links,
        "buy": buy,
        "youtube": None if ignored else youtube,
        "youtubeSheet": not ignored and not purchase,
        "lacuerda": _lacuerda_pick(song, overrides, status),
        "lacuerdaVersions": lacuerda or [],
        "lacuerdaSheet": _lacuerda_sheet(song, overrides, status, origins or {},
                                         lacuerda[0]["href"] if lacuerda else None),
        # Its identity key (normalize.identity_key): the served search puts it, and the sites' rows of its artist and
        # of it, under one header by the artist's part, as /api/search keys its rows.
        "identity": song.key,
        "sortArtist": sort_artist,
        "sortTitle": sort_title,
        # Only the key's mode, so that "minor" finds every minor song: the script finds a typed key
        # ("a minor", "f#m") by its pitch class instead, which a substring of "a minor" can't do.
        "search": _haystack([song.artist, *song.artists, title, song.display,
                             *([key_name(key.key).rpartition(" ")[2]] if key else [])]),
        **({"initials": initials} if (initials := _initials(title)) else {}),
    }


def _elsewhere(song: Song, for_buying: bool) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """A song's ``links`` and ``buy`` while it has no sheet and isn't ignored: where to look for one (Chordify,
    YouTube), and, when the to-do page's buy list holds it (``for_buying``), where to buy its audio."""
    found = search_links(song.artist, song.title)
    links = [{"label": "Chordify", "href": found["chordify"]},
             {"label": "YouTube", "href": found["youtube"], "source": "youtube"}]
    buy: list[dict[str, str]] = []
    if for_buying:  # not while caracole may still find a sheet, nor once you have the audio
        buy = [{"label": label, "href": found[name]}
               for label, name in (("Bandcamp", "bandcamp"), ("Qobuz", "qobuz"), ("iTunes", "itunes"))]
    return links, buy


# An auto sheet's files beside a human sheet, as the sheet drawer's auto part offers them, by the labels it shows.
_AUTO_OPENS = ("sheet (auto).html", "sheet (auto).pdf", "sheet (auto).txt")
_AUTO_FILES = (("sheet (auto).pdf", "PDF"), ("sheet (auto, Traditional).pdf", "PDF, Traditional"),
               ("sheet (auto).txt", "Text"), ("sheet (auto).cho", "ChordPro"))


def _auto_sheet(library_dir: Path, song: Song, names: set[str]) -> dict[str, Any] | None:
    """The auto sheet of a song that has a human sheet too, which is its sheet: its viewer (else its PDF, else its
    text, as a line's title opens a sheet) as ``href``, and its PDF, text and ChordPro that exist, each with the name
    it downloads under ("Eagles - Hotel California (auto).pdf", download_names.py's with "(auto)" after the title,
    so it never takes the human sheet's name). None for any other song: an auto sheet alone is the song's sheet,
    which its files and its title give."""
    if not (any(n in names for n in _HUMAN_SHEETS) and any(n in names for n in _AUTO_SHEETS)):
        return None
    base = _folder_href(library_dir, song)
    opens = next(n for n in _AUTO_OPENS if n in names)
    title = f"{clean_title(song.title)} (auto)"
    return {"href": f"{base}/{quote(opens, safe='')}",
            "files": [{"label": label, "href": f"{base}/{quote(n, safe='')}",
                       "download": download_name(song.artist, title, n)}
                      for n, label in _AUTO_FILES if n in names]}


def _heard_in(conn: sqlite3.Connection, ids: set[int] | None = None) -> dict[int, tuple[str, bool]]:
    """What each song's auto version was heard in (``versions.auto_version_of``'s, of every song at once, or of ``ids``
    alone), by its record: the first 16 hex digits of its audio's SHA-256 ("" in a record older than those), and whether
    this caracole heard it. None for one that keeps nothing heard."""
    from caracole.peer_sync import own_id
    from caracole.versions import AUTO

    own = own_id(conn)
    only = "" if ids is None else "AND song_id IN (SELECT value FROM json_each(?)) "
    found: dict[int, tuple[str, bool] | None] = {}
    for song_id, heard, sha16, by in conn.execute(  # a version's files by its song: no index finds them by version_id
            "SELECT song_id, json_type(raw, '$.heard'), json_extract(raw, '$.audio_sha16'), "
            f"json_extract(raw, '$.made_by') FROM versions v WHERE provider = ? {only}AND json_valid(raw) "
            "ORDER BY EXISTS (SELECT 1 FROM files f WHERE f.song_id = v.song_id AND f.version_id = v.id) DESC, id",
            (AUTO,) if ids is None else (AUTO, json.dumps(sorted(ids)))):
        found.setdefault(song_id, None if heard in (None, "null") else (
            sha16 if isinstance(sha16, str) else "", not isinstance(by, str) or by == own))
    return {song_id: said for song_id, said in found.items() if said is not None}


def _recording(song: Song, video: Any, given: str | None, heard: tuple[str, bool] | None) -> dict[str, Any] | None:
    """The song's recording, the one audio its record names (``audio_path``), which its card plays and its auto chords'
    row names; None for none.

    ``kind``: a video's sound ("youtube"), a file you gave ("given") or a purchase ("bought"); ``name``, the video's
    title, the name it was given under (``given``, audio_store's ``NAME_KEY``), else its file's; ``seconds``, whole,
    floored, the phone's too: the video's, a given file's own (you may give the song another version than its line has
    the length of), else the song's; ``video``, the address of the video (``video``, youtube_fetch's
    ``videos_by_audio``).
    ``here``: its file is on this device. ``type`` and ``src``: what a browser plays it as, and its address from the
    library page (GET /audio/song), its mark (``audio_store.mark_of``) another once the recording is; null for a kind
    no browser plays. ``heard``: the digest of the audio the song's auto version was heard in (``heard``,
    ``_heard_in``) where that is this one, "" where its record is too old to name it, else null; told by the song's
    record alone, no file read. The phone's card of one the computer has says so by ``on``, its name (``here`` once the
    phone keeps a copy: android's ComputersRecordings, which reads the computer's own ``src`` and ``heard`` here)."""
    from caracole.audio_store import AUDIO_TYPES, given_length, given_sha16, mark_of

    if not song.audio_path:
        return None
    path = Path(song.audio_path)
    own = given_sha16(song.audio_path)
    here = path.is_file()
    length = video.duration if video is not None else given_length(song.audio_path) if own is not None and here else None
    seconds = length or song.duration_s
    kind = AUDIO_TYPES.get(path.suffix.lower())
    same = heard is not None and (heard[0] == own if own is not None and heard[0] else heard[1] and
                                  song.autochords_mtime is not None and song.autochords_mtime == song.audio_mtime)
    return {"kind": "youtube" if video is not None else "bought" if own is None else "given",
            "name": (video.title or video.url) if video is not None else given or path.name,
            "seconds": int(seconds) if seconds else None, "video": video.url if video is not None else None,
            "here": here, "type": kind,
            "src": f"audio/song?song={song.id}&v={mark_of(song)}" if kind else None,
            "heard": heard[0] if same else None}


def _file_names(folder: Path) -> set[str]:
    try:
        return {p.name for p in folder.iterdir() if p.is_file() and not p.name.startswith(".")}
    except OSError:  # no folder yet
        return set()


def _files(library_dir: Path, song: Song, names: set[str], sources: dict[str, str],
           origins: dict[str, str] | None = None, exports: Mapping[str, str] | None = None,
           guitar: Mapping[str, str] | None = None, *, ukulele: bool = False) -> list[dict[str, Any]]:
    """Links to the kept files that exist, as paths relative to index.html, percent-encoded. The
    primary one is the sheet's PDF, else its text: never a score, whatever its format. Each says
    where it came from (``icons.source_of``). ``exports`` (``_exports``) are listed after the sheets' viewers
    and PDFs, by their labels, those still in the folder alone, each with its ``version`` ("G Dorian, capo 0"),
    which its line's "⋯" lists it by, under PDF exports. A version kept beside the sheet (``version-<tab>.*``) is
    none of them: the line lists it under Sheet versions (``_versions_data``). ``guitar`` (``guitar_pages``): each
    Guitar Pro file caracole serve shows in the browser gets that page's address, its ``guitarPage``, which the
    page it serves offers as Open in the browser beside the file's Download. A Guitar Pro or Power Tab file, and a
    score but its PDF, gets the name it downloads under, its ``download`` ("Eagles - Hotel California (2).gp5":
    download_names.py), its links' ``download`` attribute, as caracole serve's header names it. ``ukulele``: the
    sheet is UG's Ukulele Chords version (``ukulele_sheets``), and its files' labels say so ("Sheet viewer ·
    Ukulele Chords"). A harmonica tab whose page is beside it (``harmonica-N.html``, render.py) gets that page's
    address, its ``harmonicaPage`` (``{"href"}``, a link the offline copy takes: ``linked_files``), which its line
    lists as a group of its own, Open and Download (the text); the page is no file of the list."""
    pages = guitar or {}
    made = sorted((label, n) for n, label in (exports or {}).items() if n in names)  # the exports, by their labels
    ordered = _in_line_order(names, [n for _, n in made])
    primary = _primary(ordered)
    base = _folder_href(library_dir, song)
    labels = {n: f"Sheet PDF, {label}" for label, n in made}
    if ukulele:
        labels.update({n: f"{_LABELS[n]} · {UKULELE_SHEET}" for n in _UKULELE_LABELLED if n in names})
    versions = {n: label for label, n in made}
    downloads = {n: download_name(song.artist, clean_title(song.title), n) for n in ordered
                 if _GUITAR.fullmatch(n) or (_SCORE.fullmatch(n) and not n.endswith(".pdf"))}
    harp_pages = {n: page for n in ordered if (page := harmonica_page(n)) in names}  # a harmonica tab's, if written
    return [
        {"name": n, "label": labels.get(n) or _label(n, sources.get(n)), "href": f"{base}/{quote(n, safe='')}",
         "primary": n == primary, "source": source_of(n, origins or {}),
         **({"version": versions[n]} if n in versions else {}),
         **({"guitarPage": pages[n]} if n in pages else {}),
         **({"harmonicaPage": {"href": f"{base}/{quote(harp_pages[n], safe='')}"}} if n in harp_pages else {}),
         **({"download": downloads[n]} if n in downloads else {})}
        for n in ordered
    ]


def _in_line_order(names: set[str], exports: list[str]) -> list[str]:
    """The kept files of ``names`` in the order a song's line lists them: the sheets' viewers and PDFs, then
    ``exports`` as given, the rest of the first group (``_FIRST``), the Guitar Pro and Power Tab files, the scores,
    the harmonica tabs and the game music tabs, each by its number, then the last group (``_LAST``)."""
    return ([n for n in _SHEET_PAGES if n in names] + exports
            + [n for n in _FIRST if n in names and n not in _SHEET_PAGES]
            + _numbered(_GUITAR, names) + _scores(names) + _numbered(_HARMONICA, names)
            + _numbered(_GAMETAB, names) + [n for n in _LAST if n in names])


def _numbered(pattern: re.Pattern[str], names: set[str]) -> list[str]:
    """The names ``pattern`` matches, by the number it reads first in each ("guitar-2.gp5" before "guitar-10.gp5")."""
    found = sorted((int(m.group(1)), n) for n in names if (m := pattern.fullmatch(n)))
    return [n for _, n in found]


def _scores(names: set[str]) -> list[str]:
    """The scores filed from _inbox/ among ``names``, by their number, then in SCORE_EXTENSIONS' order; a file of
    another format is none."""
    found = sorted((int(m.group(1)), SCORE_EXTENSIONS.index(m.group(2)), n)
                   for n in names if (m := _SCORE.fullmatch(n)) and m.group(2) in SCORE_EXTENSIONS)
    return [n for _, _, n in found]


def _primary(ordered: list[str]) -> str | None:
    """The file a song's line opens, its primary one: the first of ``ordered`` that is a sheet's viewer or PDF, else
    the first that is a sheet's text; None for neither."""
    viewers = ("sheet.html", "sheet (auto).html", "sheet.pdf", "sheet (auto).pdf")
    return (next((n for n in ordered if n in viewers), None)
            or next((n for n in ordered if n in ("sheet.txt", "sheet (auto).txt")), None))


def _folder_href(library_dir: Path, song: Song) -> str:
    """The song's folder, relative to index.html and percent-encoded: its files' links start with it."""
    folder = song_dir(library_dir, song).relative_to(library_dir)
    return "/".join(quote(part, safe="") for part in folder.parts)


def _exports(conn: sqlite3.Connection) -> dict[int, dict[str, str]]:
    """The PDFs caracole made of each song's sheet in other versions (render.py ``render_version``, recorded in kv
    ``render:export:<song id>``), as {song id: {file name: its version's label, "G Dorian, capo 0"}}."""
    from caracole.render import EXPORT_KV

    found: dict[int, dict[str, str]] = {}
    rows = conn.execute("SELECT key, value FROM kv WHERE substr(key, 1, ?) = ?", (len(EXPORT_KV), EXPORT_KV))
    for key, value in rows:
        number = key[len(EXPORT_KV):]
        try:
            record = json.loads(value)
        except ValueError:
            continue
        if not (number.isascii() and number.isdigit()) or not isinstance(record, dict):
            continue
        for label, entry in record.items():
            name = entry.get("pdf") if isinstance(entry, dict) else None
            if isinstance(name, str) and is_export(name):
                found.setdefault(int(number), {})[name] = label
    return found


def _label(name: str, source: str | None = None) -> str:
    m = _GUITAR.fullmatch(name)
    if m:
        kind = "Power Tab" if m.group(2).lower() == ".ptb" else "Guitar Pro"
        return f"{kind} {m.group(1)}" + (f" · {source}" if source else "")
    m = _SCORE.fullmatch(name)
    if m:
        return f"Score {m.group(1)} ({_SCORE_FORMATS[m.group(2)]})"
    m = _HARMONICA.fullmatch(name)
    if m:
        return f"Harmonica tab {m.group(1)}" + (f" · {source}" if source else "")
    m = _GAMETAB.fullmatch(name)
    if m:
        return f"Game music tab {m.group(1)}" + (f" · {source}" if source else "")
    return _LABELS[name]


def instruments_of(names: set[str], *, ukulele: bool = False) -> list[str]:
    """What a song's folder holds for one instrument, which its line marks as the search's rows are (rows.js
    ``instrumentBadges``): "ukulele", its sheet one of UG's Ukulele Chords; "harmonica", a harmonica tab kept from
    harptabs.com; "score", a score you filed. A chord sheet is every instrument's, and is no mark."""
    found = ["ukulele"] if ukulele else []
    if any(_HARMONICA.fullmatch(n) for n in names):
        found.append("harmonica")
    if any((m := _SCORE.fullmatch(n)) and m.group(2) in SCORE_EXTENSIONS for n in names):
        found.append("score")
    return found


UKULELE_SHEET = "Ukulele Chords"  # what a sheet from UG's Ukulele Chords type is called on the page
_UKULELE_LABELLED = ("sheet.html", "sheet.pdf", "sheet.txt", "sheet.cho")  # the human sheet's files


def ukulele_sheets(conn: sqlite3.Connection) -> set[int]:
    """The songs whose sheet is a version of Ultimate Guitar's Ukulele Chords type (ug/fetch.py: a song with no
    chords there takes those), by the version its kept ``sheet.txt`` came from."""
    return {r[0] for r in conn.execute(
        "SELECT f.song_id FROM files f JOIN versions v ON v.id = f.version_id "
        "WHERE f.name = 'sheet.txt' AND v.provider = 'ug' AND v.kind = 'ukulele'")}


def guitar_pages(conn: sqlite3.Connection) -> dict[int, dict[str, str]]:
    """The address of caracole serve's Guitar Pro page (web/guitar_routes.py, relative to the library page) of each
    Guitar Pro file caracole keeps that it shows (``inbox.guitar_files``: not a Power Tab file), as {song id: {file
    name: "guitar?file=…"}}."""
    found: dict[int, dict[str, str]] = {}
    for f in guitar_files(conn):
        if f.in_browser:
            found.setdefault(f.song_id, {})[f.name] = "guitar?" + urlencode({"file": f.path})
    return found


_DOWNLOADED_FROM = {"gtptabs": "gtptabs", "harptabs": "harptabs", "gametabs": "gametabs"}


def _downloaded(conn: sqlite3.Connection) -> dict[int, dict[str, str]]:
    """The files caracole downloaded from gtptabs.com, harptabs.com and gametabs.net, as {song id: {file name:
    "gtptabs"}}: each site by its short name."""
    found: dict[int, dict[str, str]] = {}
    rows = conn.execute(
        "SELECT f.song_id, f.name, v.provider FROM files f JOIN versions v ON v.id = f.version_id "
        "WHERE v.provider IN ('gtptabs', 'harptabs', 'gametabs')"
    )
    for song_id, name, provider in rows:
        found.setdefault(song_id, {})[name] = _DOWNLOADED_FROM[provider]
    return found


def _sort_key(text: str) -> str:
    """Sorts "The Beatles" under B and 宋冬野 under S (by pinyin)."""
    return slug_key(romanize(text)) or fold(text)


def _initials(title: str) -> str:
    """A title's initials, "wywh" for Wish You Were Here (斑马斑马's by pinyin, "bmbm"): typed whole in the
    search box, they find it. None for a title of one word."""
    words = _WORD.findall(_APOSTROPHES.sub("", fold(romanize(title) if has_han(title) else title)))
    return "".join(w[0] for w in words) if len(words) > 1 else ""


def _haystack(texts: list[str]) -> str:
    """What the page's filter looks in: folded text, the same without punctuation, and pinyin."""
    parts: dict[str, None] = {}
    for text in texts:
        forms = [fold(text)]
        if has_han(text):
            forms.append(fold(romanize(text)))
        for form in forms:
            parts.setdefault(form, None)
            parts.setdefault(_PUNCTUATION.sub("", form), None)
    return " | ".join(p for p in parts if p)


# --- the page ---------------------------------------------------------------------------

# index.html's one stylesheet and one script: the files of library_assets/, in this order (what each one
# is: its __init__.py). BASE_STYLE, ROWS_STYLE and ROWS_SCRIPT, the ones caracole serve's own
# pages share, are importable from here too.
STYLESHEETS = ("base.css", "picker.css", "library.css", "filter.css", "rows.css", "tiles.css", "card.css",
               "steps.css", "library-screens.css", "songbooks.css", "sites.css", "sync.css", "requests.css",
               "message.css", "after.css")
SCRIPTS = ("../viewer/hold.js", "rows.js", "card.js", "message.js", "library.js", "after.js", "select.js", "tabs.js",
           "songbooks.js", "sites.js",
           "sync-words.js", "sync.js", "requests.js", "drawn.js")
_SCRIPT = read_asset("library.js")  # the page's own
_PAGE_STYLE = "".join(read_asset(name) for name in STYLESHEETS)
_PAGE_SCRIPT = "".join(read_asset(name) for name in SCRIPTS)


# default-src 'none' blocks every fetch the page could make; links still navigate. Forms may post
# only to caracole serve, and only on the page it serves. Images come from data: URIs alone: the
# sites' icons, inlined (icons.py).
_CSP = (
    f"default-src 'none'; script-src {sha256_source(_PAGE_SCRIPT)}; style-src {sha256_source(_PAGE_STYLE)}; "
    "img-src data:; base-uri 'none'; form-action __FORMS__"
)

# The page's skeleton, as templates whose __BLANKS__ build_library_page fills in: head.html and body.html;
# request.html, the form caracole serve adds under the search's results (a song for wanted.txt, written
# as `caracole add` writes it; the script fills it in from what was searched, and without the script it
# posts as a form); requested.html, what caracole serve adds under the bar (the songs just requested,
# each a line with its request line, and the requests, a short list in a corner); sync-tab.html, sync-panel.html and
# sync-sheet.html, the Sync tab, its panel and the sync's sheet, put in as they are where the page has them
# (``WebControls.sync``); app-tools.html, Sync and Settings at the tab row's end, the phone's page's alone
# (``WebControls.in_app``).
TEMPLATES = ("head.html", "body.html", "request.html", "requested.html", "sync-tab.html", "sync-panel.html",
             "sync-sheet.html", "app-tools.html")
(_HEAD, _BODY, _REQUEST, _REQUESTED, _SYNC_TAB, _SYNC_PANEL, _SYNC_SHEET,
 _APP_TOOLS) = (read_asset(name) for name in TEMPLATES)


def _app_tools(controls: WebControls | None) -> str:
    """Sync and Settings at the end of the tab row (app-tools.html), on the phone's page alone (``in_app``): links
    under ``/app/`` that the app answers itself, never the server; the computer's page and the file have neither."""
    return _APP_TOOLS if controls is not None and controls.in_app else ""


def _sync_tab(controls: WebControls | None) -> str:
    """The Sync tab, the last, after Requests, on caracole serve's page (``WebControls.sync`` ``"tab"``); else none:
    the phone's page has the sheet alone, which its sync button opens."""
    return _SYNC_TAB if controls is not None and controls.sync == "tab" else ""


def _sync_panel(controls: WebControls | None) -> str:
    """What sync.js draws the sync in: the Sync tab's panel (Sync with a server, Export, Import a file) and the sheet
    for ``"tab"``, the sheet alone for ``"sheet"`` (the phone's), else none."""
    if controls is None or controls.sync not in ("tab", "sheet"):
        return ""
    return (_SYNC_PANEL if controls.sync == "tab" else "") + _SYNC_SHEET


def _requests_tab(controls: WebControls | None) -> str:
    """The masthead's last tab, served: Requests, counting those that wait or run as Songbooks counts its songbooks
    (an empty count shows none); on the file, which can ask nothing of anyone, none. A tab that goes before it goes
    before it in body.html."""
    if controls is None:
        return ""
    n = str(controls.active) if controls.active else ""
    return ('<button type="button" class="tab" role="tab" id="tab-requests" aria-controls="requests" '
            f'aria-selected="false" tabindex="-1">Journal <span class="n">{n}</span></button>')


def _requests_panel(controls: WebControls | None) -> str:
    """The Requests tab's panel, served (requests.js draws it from ``/requests.json``); on the file, none."""
    if controls is None:
        return ""
    return '<section class="view reqs" id="requests" role="tabpanel" aria-labelledby="tab-requests" hidden></section>\n'


# The request form's YouTube video field, served where this caracole makes a sheet from one (web/youtube_routes.py).
_YOUTUBE_FIELD = (
    '<label class="name-row youtube-field"><span>YouTube</span>'
    '<input name="youtube" maxlength="600" autocomplete="off" inputmode="url" spellcheck="false" '
    'placeholder="video link, optional"></label>'
)
# Its line: the lyrics heard from the video only where a sheet from one hears them (``transcribe_reason`` None and
# ``[autochords] transcribe`` on), else the lyrics sites' alone (the phone's, which hears no words, among them).
_YOUTUBE_HINT = '<p class="hint">Sheet made from the video, its lyrics heard from it when no site has them</p>'
_YOUTUBE_HINT_SITES = '<p class="hint">Sheet made from the video, its lyrics from the lyrics sites</p>'

# What becomes of a song asked for by name, under the form's name: the nightly run's, which the phone hasn't.
_KEEPS = "caracole keeps looking each night"
_KEEPS_PHONE = "Not here? Look it up by its artist and title"


def _request_form(controls: WebControls | None, youtube_problem: str | None = None, hears: bool = False) -> str:
    """The request form, served: with its YouTube video field where this caracole makes a sheet from one, its line
    saying where the lyrics come from (``hears``: a sheet from a video hears its words here), else a line that says
    why not (``youtube_fetch.route_problem``); on the file, none."""
    if controls is None:
        return ""
    if youtube_problem is None:
        field, hint = _YOUTUBE_FIELD, _YOUTUBE_HINT if hears else _YOUTUBE_HINT_SITES
    else:
        field = ""
        hint = f'<p class="hint">No sheets from YouTube here: {html_text.escape(youtube_problem)}.</p>'
    return (_REQUEST.replace("__CSRF__", html_text.escape(controls.csrf, quote=True))
            .replace("__KEEPS__", _KEEPS_PHONE if controls.in_app else _KEEPS).replace("__YOUTUBE__", field).replace("__YOUTUBEHINT__", hint))


def _requested(controls: WebControls | None) -> str:
    return _REQUESTED if controls is not None else ""
