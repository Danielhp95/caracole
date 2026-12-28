"""The demo library of public-domain songs, built with no request: docs/screenshots/make.py's (the README's
pictures), tests/helpers/shots.py's (a change's pages before and after) and tests/test_ui_smoke.py's.

``build(root)`` makes it under ``root`` the way the nightly run leaves one, with caracole's own functions: wanted.txt
synced, each chart kept as a fetched sheet is (``sheet.txt``, ``sheet.json``), Ultimate Guitar's index read from a
sitemap written here (as ``caracole index build --from`` reads one), a harmonica tab kept as harptabs.com's are, every
sheet and the songbook rendered, and the pages written. Its options:

- ``guitar``: a Chromium profile's folder, to keep Greensleeves' Guitar Pro file, written by alphaTab's own exporter
  (``CARACOLE_ALPHATAB_DIR``); none, no Guitar Pro file;
- ``pdfs``: the real chordpro makes the PDFs (``CARACOLE_PDF_FONTS``); else a stand-in writes a few bytes in each
  one's place, so the pages link them, and nothing waits for chordpro;
- ``auto``: Shenandoah gets a video's sound as its recording (helpers/recording.py: made here, its beats uneven, a bar
  of 2 and one of 3 among its 4s) and an auto sheet of it beside its human one, a chart: a tempo, bars, the video
  credited, chords from BTC; and its words' times in it, which its human sheet follows it by.

``python -m tests.helpers.demo_library FOLDER`` (in nix develop) makes it, with ``auto`` and no PDFs, as the computer a
device test syncs with (``FOLDER/computer/``, as helpers/e2e_library.py's, which serves it as one built before): the
one with a recording, android's RecordingTest's.

``serve(cfg)`` answers with caracole serve's own app on a free port of 127.0.0.1, its queue never started (no job
runs, no command, no request), the LaCuerda search the pages send by themselves off, its pages badged.

The songs are traditional or long out of copyright, and their chord charts are written below, by hand, in Ultimate
Guitar's markup.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

NOW = datetime(2026, 10, 22, 3, 0, tzinfo=UTC)
FETCHED = "2026-10-22T03:00:00Z"

# --- the songs --------------------------------------------------------------------------------------------------
# The repository is public, so every song is in the public domain: traditional (Scarborough Fair in the ballad's old
# words, Greensleeves, Shenandoah, 茉莉花), or published long ago by authors long dead (John Newton's 1779 hymn, Robert
# Burns's 1788 words, Stephen Foster's 1854 song, Frederic Weatherly's 1913 words); the chord charts are written for
# this script. Each is written with its chords inline, as ChordPro writes them ("[Am]Are you [G]going"), and a
# section by "# Name"; ``ug_markup`` turns it into Ultimate Guitar's chord lines over lyric lines, the shape a fetched
# sheet has.

SCARBOROUGH = """\
# Verse 1
[Am]Are you [G]going to [Am]Scarborough Fair?
[C]Parsley, [Am]sage, rose[C]mary [D]and [Am]thyme,
Re[Am]member [C]me to one who [G]lives there,
For [Am]once she [G]was a true love of [Am]mine.
# Verse 2
[Am]Tell her to [G]make me a [Am]cambric shirt,
[C]Parsley, [Am]sage, rose[C]mary [D]and [Am]thyme,
[Am]Without any [C]seam or [G]needlework,
And [Am]then she shall [G]be a true lover of [Am]mine.
# Verse 3
[Am]Tell her to [G]find me an [Am]acre of land,
[C]Parsley, [Am]sage, rose[C]mary [D]and [Am]thyme,
[Am]Between the salt [C]water and the [G]sea sand,
And [Am]then she shall [G]be a true lover of [Am]mine.
"""

GREENSLEEVES = """\
# Verse 1
A[Am]las, my [C]love, you [G]do me [Em]wrong,
To [Am]cast me off dis[E]courteously,
For [Am]I have [C]loved you [G]well and [Em]long,
De[Am]lighting [E7]in your [Am]company.
# Chorus
[C]Greensleeves was [G]all my [Em]joy,
[Am]Greensleeves was my [E]delight,
[C]Greensleeves was my [G]heart of [Em]gold,
And [Am]who but my [E7]lady [Am]Greensleeves?
# Verse 2
I [Am]have been [C]ready [G]at your [Em]hand
To [Am]grant whatever you would [E]crave;
I [Am]have both [C]waged [G]life and [Em]land,
Your [Am]love and [E7]good will for to [Am]have.
"""

SHENANDOAH = """\
# Verse 1
Oh [D]Shenan[G]doah, I [D]long to [Bm]see you,
A[G]way, you [A]rolling [D]river.
Oh [D]Shenan[G]doah, I [D]long to [Bm]see you,
A[Bm]way, I'm [G]bound a[D]way, 'cross the [A]wide Mis[D]souri.
# Verse 2
Oh [D]Shenan[G]doah, I [D]love your [Bm]daughter,
A[G]way, you [A]rolling [D]river.
For [D]her I'd [G]cross your [D]roaming [Bm]waters,
A[Bm]way, I'm [G]bound a[D]way, 'cross the [A]wide Mis[D]souri.
"""

DANNY_BOY = """\
# Verse 1
Oh [C]Danny [C7]boy, the [F]pipes, the pipes are [C]calling
From [C]glen to [Am]glen, and [D7]down the mountain [G7]side.
The [C]summer's [C7]gone, and [F]all the roses [Fm]falling,
'Tis [C]you, 'tis [Am]you must [G7]go and I must [C]bide.
# Refrain
But [G7]come ye back when [C]summer's in the [F]meadow,
Or [G7]when the valley's [C]hushed and white with [E7]snow,
'Tis [C]I'll be [C7]here in [F]sunshine or in [Fm]shadow,
Oh [C]Danny [Am]boy, oh [Dm]Danny [G7]boy, I [C]love you [F]so. [C]
"""

AMAZING_GRACE = """\
# Verse 1
A[G]mazing [G7]grace, how [C]sweet the [G]sound
That saved a [Em]wretch like [D]me.
I [G]once was [G7]lost, but [C]now am [G]found,
Was [Em]blind, but [D]now I [G]see.
# Verse 2
'Twas [G]grace that [G7]taught my [C]heart to [G]fear,
And grace my [Em]fears re[D]lieved;
How [G]precious [G7]did that [C]grace ap[G]pear
The [Em]hour I [D]first be[G]lieved.
# Verse 3
Through [G]many [G7]dangers, [C]toils and [G]snares
I have al[Em]ready [D]come;
'Tis [G]grace hath [G7]brought me [C]safe thus [G]far,
And [Em]grace will [D]lead me [G]home.
"""

HARD_TIMES = """\
# Verse 1
Let us [D]pause in life's [G]pleasures and [D]count its many [A]tears,
While we [D]all sup [G]sorrow [D]with the [A]poor;
There's a [D]song that will [G]linger for[D]ever in our [Bm]ears;
Oh! [D]Hard times [A]come again no [D]more.
# Chorus
'Tis the [G]song, the [D]sigh of the [A]weary,
[D]Hard times, hard [G]times, come a[D]gain no [A]more.
Many [D]days you have [G]lingered a[D]round my cabin [Bm]door;
Oh! [D]Hard times [A]come again no [D]more.
"""

AULD_LANG_SYNE = """\
# Verse 1
Should [G]auld acquaintance [D]be forgot,
And [G]never brought to [C]mind?
Should [G]auld acquaintance [D]be forgot,
And [Em]auld [C]lang [D]syne[G]!
# Chorus
For [G]auld lang [D]syne, my jo,
For [G]auld lang [C]syne,
We'll [G]tak a cup o' [D]kindness yet,
For [Em]auld [C]lang [D]syne[G].
"""

# 茉莉花 (Jasmine Flower), the folk song in its traditional words: the Chinese for the pinyin over it.
JASMINE = """\
# Verse 1
[G]好一朵[C]茉莉[G]花
[G]好一朵[C]茉莉[G]花
[C]满园花开[G]香也[Em]香不过[D]它
[G]我有心[C]采一朵[G]戴
[Em]又怕看[C]花的[D]人儿[G]骂
# Verse 2
[G]好一朵[C]茉莉[G]花
[G]好一朵[C]茉莉[G]花
[C]满园花开[G]比也[Em]比不过[D]它
[G]我有心[C]采一朵[G]戴
[Em]又怕来[C]年不[D]发[G]芽
"""

# (artist, title, chart, key): the library, in the order wanted.txt lists it.
SONGS = (
    ("Traditional", "Scarborough Fair", SCARBOROUGH, "Am"),
    ("Traditional", "Greensleeves", GREENSLEEVES, "Am"),
    ("Traditional", "Shenandoah", SHENANDOAH, "D"),
    ("Traditional", "茉莉花", JASMINE, "G"),
    ("John Newton", "Amazing Grace", AMAZING_GRACE, "G"),
    ("Frederic Weatherly", "Danny Boy", DANNY_BOY, "C"),
    ("Stephen Foster", "Hard Times Come Again No More", HARD_TIMES, "D"),
    ("Robert Burns", "Auld Lang Syne", AULD_LANG_SYNE, "G"),
)

# The rest of Ultimate Guitar's index, as its sitemaps list chords: what a search finds beside your songs.
INDEX = (
    ("stephen-foster", "beautiful-dreamer"), ("stephen-foster", "camptown-races"),
    ("stephen-foster", "jeanie-with-the-light-brown-hair"), ("stephen-foster", "my-old-kentucky-home"),
    ("stephen-foster", "oh-susanna"), ("stephen-foster", "old-folks-at-home"),
    ("robert-burns", "a-red-red-rose"), ("traditional", "the-water-is-wide"),
    ("traditional", "wayfaring-stranger"), ("traditional", "the-parting-glass"),
)
FIRST_TAB = 4000001  # the made-up tab id of the first song's sheet, and so on

SONGBOOK = "Campfire"
# Amazing Grace's melody as a harmonica tab, written for this script (holes over words, harptabs.com's way): on a
# G harp, the key of its sheet, these holes play it in G.
AMAZING_GRACE_HARP = """\
6  7   8    7      8   -8    7   6
A- ma- zing grace, how sweet the sound
6    7     8 7      8    9
That saved a wretch like me
8 9    8   7     6   -6  7  6
I once was lost, but now am found
6   7      8   7   -8 7
Was blind, but now I see
"""

SET_LIST = ("Traditional - Greensleeves", "John Newton - Amazing Grace", "Traditional - Scarborough Fair",
            "Traditional - Shenandoah", "Frederic Weatherly - Danny Boy", "Robert Burns - Auld Lang Syne")

# Greensleeves for the Guitar Pro page, in 3/4: its melody an octave down in open position, and its chords.
GREENSLEEVES_TEX = r"""\title "Greensleeves"
\artist "Traditional"
\tempo 84
.
\track "Melody"
\staff {score tabs}
\instrument 25
\ts 3 4
:2 r :4 2.3 |
:2 1.2 :4 3.2 | :4 0.1{d} :8 1.1 :4 0.1 | :2 3.2 :4 0.2 | :4 0.3{d} :8 2.3 :4 0.2 |
:2 1.2 :4 2.3 | :4 2.3{d} :8 1.3 :4 2.3 | :2 0.2 :4 1.3 | :2 2.4 :4 2.3 |
:2 1.2 :4 3.2 | :4 0.1{d} :8 1.1 :4 0.1 | :2 3.2 :4 0.2 | :4 0.3{d} :8 2.3 :4 0.2 |
:4 1.2{d} :8 0.2 :4 2.3 | :4 1.3{d} :8 4.4 :4 1.3 | :2 2.3{d} |
\track "Chords"
\staff {score tabs}
\instrument 25
\ts 3 4
:2 r :4 r |
"""
GREENSLEEVES_CHORDS = ("Am", "C", "G", "Em", "Am", "E", "E", "E", "Am", "C", "G", "Em", "Am", "E7", "Am")  # a bar each
SHAPES = {  # each chord's notes, fret.string from the first string
    "Am": "(0.1 1.2 2.3 2.4 0.5)", "C": "(0.1 1.2 0.3 2.4 3.5)", "G": "(3.1 0.2 0.3 0.4 2.5 3.6)",
    "Em": "(0.1 0.2 0.3 2.4 2.5 0.6)", "E": "(0.1 0.2 1.3 2.4 2.5 0.6)", "E7": "(0.1 3.2 1.3 0.4 2.5 0.6)",
}


def greensleeves_tex() -> str:
    """Greensleeves in alphaTex, its chords strummed once a bar, a dotted half each."""
    return GREENSLEEVES_TEX + " ".join(f":2 {SHAPES[c]}{{d}} |" for c in GREENSLEEVES_CHORDS) + "\n"


def slug(name: str) -> str:
    """A name as Ultimate Guitar's addresses write it: "Robert Burns" is robert-burns."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def width(ch: str) -> int:
    """The columns a character takes in a monospace font, as chordpro.py counts them: two for a Chinese one."""
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def ug_markup(chart: str) -> str:
    """A chart written inline, as Ultimate Guitar's markup: each chord over the column of its syllable."""
    out = []
    for line in chart.splitlines():
        if line.startswith("# "):
            out.append(f"[{line[2:]}]")
            continue
        chords, lyric, column = [], "", 0
        for part in re.split(r"(\[[^\]]+\])", line):
            if part.startswith("["):
                chords.append((column, part[1:-1]))
            else:
                lyric += part
                column += sum(width(c) for c in part)
        chord_line, used = "", 0
        for at, name in chords:
            if chord_line and at <= used:
                raise ValueError(f"chords too close together in {line!r}")
            chord_line += " " * (at - used) + f"[ch]{name}[/ch]"
            used = at + len(name)
        out += [f"[tab]{chord_line}", f"{lyric.rstrip()}[/tab]"] if lyric.strip() else [chord_line]
    return "\r\n".join(out) + "\r\n"


# --- the library ------------------------------------------------------------------------------------------------


def environment(root: Path) -> dict[str, str]:
    """What caracole's config reads: every folder under ``root``, and the dev shell's fonts and alphaTab."""
    env = {"HOME": str(root / "home"), "STATE_DIRECTORY": str(root / "state"),
           "CACHE_DIRECTORY": str(root / "cache"), "CARACOLE_YTDLP_BIN": str(root / "no-yt-dlp")}
    for name in ("CARACOLE_CJK_FONT", "CARACOLE_PDF_FONTS", "CARACOLE_ALPHATAB_DIR"):
        if os.environ.get(name):
            env[name] = os.environ[name]
    return env


def stand_in_chordpro(cmd, **kwargs) -> subprocess.CompletedProcess:
    """In chordpro's place where ``build`` makes no PDF: a few bytes at its ``--output=``, so the pages link a PDF."""
    out = Path(next(a.split("=", 1)[1] for a in cmd if a.startswith("--output=")))
    out.write_bytes(b"%PDF-1.4 stand-in\n")
    return subprocess.CompletedProcess(list(cmd), 0, stdout="", stderr="")


def build(root: Path, guitar: Path | None = None, *, pdfs: bool = True, auto: bool = False, cfg=None):
    """The demo library under ``root``, or in ``cfg``'s folders (the module's docstring says what ``guitar``, ``pdfs``
    and ``auto`` add); its config."""
    from helpers.ug_pages import version_dict

    from caracole import db
    from caracole.config import load_config
    from caracole.library import keep_file, song_dir, write_atomic, write_info
    from caracole.normalize import identity_key, ug_slug_key
    from caracole.overrides import Overrides
    from caracole.render import render_all
    from caracole.songbook import make_songbook, render_songbooks, set_song_setting, songbooks_file
    from caracole.songs import find_song, get_song, refresh_status, update_song
    from caracole.todo import write_pages
    from caracole.ug.index import build_index
    from caracole.ug.page import strip_markup
    from caracole.versions import upsert_version
    from caracole.viewer.version import Setting
    from caracole.wanted import sync_wanted

    for name, asked in (("CARACOLE_PDF_FONTS", pdfs), ("CARACOLE_ALPHATAB_DIR", guitar is not None)):
        if asked and not os.environ.get(name):
            sys.exit(f"{name} isn't set: run this in nix develop")
    runner = subprocess.run if pdfs else stand_in_chordpro
    cfg = cfg or load_config(None, env=environment(root))
    cfg.library_dir.mkdir(parents=True)
    cfg.wanted_file.write_text("".join(f"{a} - {t}\n" for a, t, _, _ in SONGS), encoding="utf-8")
    conn = db.connect(cfg.db_path)
    sync_wanted(conn, cfg.wanted_file, NOW)

    sitemap = []
    for n, (artist, title, chart, key) in enumerate(SONGS):
        song = find_song(conn, identity_key(artist, title))
        content = ug_markup(chart)
        raw = version_dict(FIRST_TAB + n, song=title, artist=artist, tonality_name=key, rating=4.8, votes=120)
        vid = upsert_version(conn, provider="ug", tab_id=str(raw["id"]), song_id=song.id, slot="sheet",
                             kind="chords", rating=4.8, votes=120, version=1, label=None, url=raw["tab_url"],
                             raw=raw, now=FETCHED)
        keep_file(conn, cfg.library_dir, song=song, version_id=vid, name="sheet.txt",
                  data=strip_markup(content).encode("utf-8"), rank=1)
        doc = {"version": raw, "content": content, "url": raw["tab_url"], "meta": []}
        write_atomic(song_dir(cfg.library_dir, song) / "sheet.json", json.dumps(doc, ensure_ascii=False).encode())
        if title.isascii():  # as the match and fetch steps leave a song they found
            sitemap.append((slug(artist), slug(title), FIRST_TAB + n))
            update_song(conn, song.id, match_decision="accept", match_step="exact", match_score=100.0,
                        match_artist_key=ug_slug_key(slug(artist)), match_song_key=ug_slug_key(slug(title)),
                        matched_at=FETCHED, ug_dirty=False, ug_checked_at=FETCHED)
        refresh_status(conn, song.id, ignored=False)
        write_info(conn, cfg.library_dir, get_song(conn, song.id))
    sitemap += [(a, s, FIRST_TAB + 100 + n) for n, (a, s) in enumerate(INDEX)]

    sitemaps = root / "sitemaps"
    sitemaps.mkdir()
    urls = "".join(f"<url><loc>https://tabs.ultimate-guitar.com/tab/{a}/{s}-chords-{tab}</loc></url>\n"
                   for a, s, tab in sitemap)
    (sitemaps / "sitemap1.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}</urlset>\n", encoding="utf-8")
    build_index(conn, None, NOW, from_dir=sitemaps)

    if guitar is not None:
        from helpers.guitar import keep_guitar

        greensleeves = find_song(conn, identity_key("Traditional", "Greensleeves"))
        keep_guitar(conn, cfg, greensleeves, guitar_file(guitar), name="guitar-1.gp")
    if auto:
        keep_auto_sheet(conn, cfg, find_song(conn, identity_key("Traditional", "Shenandoah")))
    grace = find_song(conn, identity_key("John Newton", "Amazing Grace"))  # a harmonica tab, as harptabs.com's are kept
    harp = upsert_version(conn, provider="harptabs", tab_id="1", song_id=grace.id, slot="guitar", kind="harmonica",
                          rating=0, votes=0, version=1, label=None, url="https://www.harptabs.com/song.php?ID=1",
                          raw={}, now=FETCHED)
    keep_file(conn, cfg.library_dir, song=grace, version_id=harp, name="harmonica-1.txt",
              data=AMAZING_GRACE_HARP.encode("utf-8"), rank=1)

    render = render_all(conn, cfg, Overrides(), runner=runner)
    if render.failed:
        sys.exit(f"rendering failed: {render}")
    book = songbooks_file(cfg.library_dir)
    make_songbook(book, SONGBOOK, list(SET_LIST))
    set_song_setting(book, SONGBOOK, "John Newton - Amazing Grace", Setting(key="A", capo=0))
    books = render_songbooks(conn, cfg, Overrides(), runner=runner)
    if books.failed or books.error:
        sys.exit(f"the songbook failed: {books}")
    for made in (cfg.library_dir / "_songbooks" / SONGBOOK).iterdir():  # the day the Songbooks tab says it changed
        os.utime(made, (NOW.timestamp(), NOW.timestamp()))
    write_pages(conn, cfg, Overrides(), NOW)
    conn.commit()
    conn.close()
    return cfg


# Shenandoah as a video plays it, a bar a chord, about 96 bpm: two bars before the words, then each verse, a line's bars
# at a time as its sheet writes their chords.
AUTO_BEFORE = (("D", 4), ("A", 4))
AUTO_VERSE = ((("D", 4), ("G", 4), ("D", 4), ("Bm", 4)),
              (("G", 4), ("A", 2), ("D", 4), ("D", 4)),
              (("D", 4), ("G", 4), ("D", 4), ("Bm", 4)),
              (("Bm", 4), ("G", 4), ("D", 4), ("A", 4), ("D", 4), ("D", 3)))
AUTO_BEAT = 60 / 96
AUTO_VIDEO = ("Sh3nand0ah0", "Shenandoah (traditional, a demo recording)", "Public Domain Songs")


def keep_auto_sheet(conn, cfg, song) -> None:
    """Shenandoah's recording and what was heard in it, kept as autochords/run.py and youtube_fetch.py leave a song made
    from a video: the video's sound in the cache and the song's audio; its auto sheet's text from ``make_sheet`` (the
    video credited, a tempo, bars) and its raw from ``raw_of``. The song had no lyrics then, so the sheet is a chart; its
    timed ones, found since, are as long as the recording."""
    from helpers.recording import played, sound

    from caracole.autochords.audio import sha16
    from caracole.autochords.merge import youtube_credit
    from caracole.autochords.sheet import make_sheet, raw_of
    from caracole.db import kv_set_json
    from caracole.library import keep_file
    from caracole.lyrics import Lyrics
    from caracole.songs import update_song
    from caracole.versions import upsert_version
    from caracole.youtube import Video

    lines = [line for _ in range(2) for line in AUTO_VERSE]
    heard = played([*AUTO_BEFORE, *(bar for line in lines for bar in line)], AUTO_BEAT)
    video = Video(*AUTO_VIDEO, duration=heard.duration)
    path = cfg.cache_dir / "youtube" / f"{song.id}-{video.id}.wav"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(sound(heard))
    made = make_sheet(song, heard, source=youtube_credit(video.title, video.channel, video.id))
    raw = raw_of(song, made, video=video) | {"audio_sha16": sha16(path)}
    vid = upsert_version(conn, provider="auto", tab_id=f"auto-{song.id}", song_id=song.id, slot="sheet", kind="auto",
                         rating=0, votes=0, version=1, label=None, url=video.url, raw=raw, now=FETCHED)
    keep_file(conn, cfg.library_dir, song=song, version_id=vid, name="sheet (auto).txt",
              data=made.text.encode("utf-8"), rank=1)
    kv_set_json(conn, f"youtube:{song.id}", {"audio": str(path), "video": {
        "id": video.id, "title": video.title, "channel": video.channel, "duration": video.duration}})
    words = [re.sub(r"\[[^]]*\]", "", line) for line in SHENANDOAH.splitlines() if not line.startswith("#")]
    beat, stamped = sum(n for _, n in AUTO_BEFORE), []
    for text, bars in zip(words, lines, strict=True):
        minutes, seconds = divmod(heard.beats[beat] - 0.25, 60)  # a breath before its first bar
        stamped.append(f"[{int(minutes):02}:{seconds:05.2f}]{text}")
        beat += sum(n for _, n in bars)
    mtime = path.stat().st_mtime
    update_song(conn, song.id, audio_path=str(path), audio_mtime=mtime, autochords_mtime=mtime, lyrics_status="found",
                lyrics_json=Lyrics(plain="\n".join(words), synced="\n".join(stamped), instrumental=False,
                                   duration=heard.duration, lrclib_id=1).to_json())


def guitar_file(profile: Path) -> bytes:
    """Greensleeves as a Guitar Pro 7 file, written by alphaTab's own exporter in a page of nothing."""
    from helpers import browser
    from helpers.guitar import export_alphatex

    browser.marked = True  # the helpers' guard for the test suite: this is no test
    with browser.Browser(profile / "export") as b:
        return export_alphatex(b, greensleeves_tex())


# --- caracole serve ---------------------------------------------------------------------------------------------


def serve(cfg, port: int = 0, *, address: str = "127.0.0.1", hosts: tuple[str, ...] = (), badge: str = "Demo"):
    """caracole serve's app for ``cfg`` on ``address`` (answering to ``hosts`` too), its queue never started; the
    server and its address."""
    from caracole.web.app import WebApp
    from caracole.web.jobs import JobQueue
    from caracole.web.security import allowed_hosts
    from caracole.web.server import make_server

    def refuse(args, emit):
        raise RuntimeError(f"the demo runs no command: {args}")

    app = WebApp(cfg, JobQueue(refuse), allowed=allowed_hosts(address, extra=hosts), searches_lacuerda=False,
                 badge=badge)
    server = make_server(app, address, port)
    threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}/"


def main(argv: list[str]) -> None:
    from helpers.e2e_library import Computer, write_config

    computer = Computer(Path(argv[0]))
    write_config(computer)
    build(computer.root, pdfs=False, auto=True, cfg=computer.cfg())
    (computer.dir / "scenario.json").write_text("{}\n", encoding="utf-8")  # no scenario: e2e_library serve's "built"
    print(computer.root)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    main(sys.argv[1:])
