"""iReal Pro's forum for the phone: what ireal.py's pure parts answer, written for the Kotlin port's core.ireal
(``IReal``, ``IRealNames``) to agree with (docs/superpowers/specs/2026-12-06-ireal-pro-on-the-phone.md, lane A).

A body is ``{"fixture": …}``, a file of tests/fixtures/, ``{"text": …}`` or ``{"base64": …}``: the page's bytes as
the lookup hands them to the parser. A tune is written as ``plain(Tune)`` with ``tonality`` and ``raw`` (``Tune.raw()``,
what a kept chart's version records), and its reading: ``chart`` (``Tune.chart()``) and ``time`` (``Tune.time``), or
``chart_err``, the ``IRealParseError``'s words when its music won't read. A call that raises is ``err``:
``"IRealParseError: <its words>"``. The decoder raises nothing else, on any input: a generator that meets another
error fails here, before any record is written.

**Vectors** (area ``ireal``):

- ireal/reader.jsonl:
  - ``caracole.ireal.parse_thread_page`` records, ``args`` the body and ``kw.url``: every fixture thread page of
    tests/fixtures/ireal/ whole (its title, path, forum, posts and every tune read), with and without its address,
    pages made from Thad Jones's (helpers/ireal_site.py ``thread_page``), and an edge set (a later page, a post's
    address, no canonical link, a canonical link elsewhere, posts without an id or a body, links quoted at depth,
    links whose markup lexbor mends: misnested, unclosed, in a table, ``<a href>`` with no value, bytes not UTF-8);
  - ``caracole.ireal.parse_link`` records, ``args`` ``[href]``, ``out`` its tunes: a link cut short, a playlist's
    name, the older ``irealbook://``, a scheme in capitals, fields too few, a title or music empty, each tempo form,
    escapes that aren't UTF-8;
  - ``caracole.ireal.Tune.chart`` records, ``args`` ``[title, composer, style, key, music, scheme]``, ``out`` the
    tune read: tests/test_ireal.py's musics, and the token tour below;
  - batches, ``args`` ``[inputs]`` and ``out`` the answer to each in turn: ``unscramble``, ``decoded`` (each
    ``[music, scheme]``), ``chord_name``, ``title_key``, ``begins_with`` (each ``[key, title]``), ``slug_key_of``,
    ``parse_page_url`` (the ``IndexRow``'s fields, or null), ``thread_of``, ``page_url``, ``composer_name``,
    ``composer_words`` (sorted), and ireal_fetch.py's names, which the lookup and the search compare by:
    ``artist_names`` (each ``[artists, artist]``; ``whole`` each name's words sorted, in their order, ``surnames``
    sorted), ``composer_surnames`` (sorted), ``composer_fits`` (each ``[artists, artist, composer]``) and
    ``names_an_artist`` (each ``[artists, artist, words, surnames]``).
- ireal/hostile.jsonl: ``parse_link``, ``Tune.chart`` and ``parse_thread_page`` records over input made by
  ``random.Random(SEED)``: every fixture link cut short every ``CUT_STEP`` characters (the long playlist's every
  ``CUT_STEP_LONG``), random hrefs of both schemes, random musics of both schemes with and without the magic, random
  pages; each answers as Python answered, an error its own.

**The token tour** (the tunes read beyond the fixtures'). The fixtures hold 20 tunes, the Jazz 1460 Standards' ten of
its 1,460 among them, so the tunes read are a sample made by rule, not picked: each token of ``TOKENS`` (every mark,
section, time, ending, repeat, comment, alternative, layout character and chord form ``_Reader`` reads, and characters
it reads as nothing) in each context of ``CONTEXTS`` (a bar's start, after a chord, after a section's bar line, at the
music's start, at its end), both schemes; every quality of ``QUALITIES`` (the 60 the Jazz 1460 playlist wrote, and the
app's own forms) on every root of ``ROOTS``; and ``RANDOM_TUNES`` tunes of 4 to 40 tokens drawn from ``TOKENS`` by
``random.Random(SEED)``.

Regenerate with ``CARACOLE_CORPUS=write`` (tests/conformance/README.md).
"""

from __future__ import annotations

import base64
import random
import urllib.parse
from types import SimpleNamespace
from typing import Any

from helpers.corpus import VECTORS, check, fixture_bytes, fixture_ref, jsonl, plain
from helpers.ireal_site import BASE, encode, fixture, link, thread_page

from caracole.ireal import (
    MAGIC,
    IRealParseError,
    Tune,
    begins_with,
    chord_name,
    composer_name,
    composer_words,
    decoded,
    page_url,
    parse_link,
    parse_page_url,
    parse_thread_page,
    slug_key_of,
    thread_of,
    title_key,
    unscramble,
)
from caracole.ireal_fetch import artist_names, composer_fits, composer_surnames, names_an_artist

MADE_BY = "tests/test_conformance_ireal.py"
READER = VECTORS / "ireal" / "reader.jsonl"
HOSTILE = VECTORS / "ireal" / "hostile.jsonl"
SEED = 20261206
RANDOM_TUNES = 300
CUT_STEP = 3
CUT_STEP_LONG = 17
THREADS = {
    "thread_groove-merchant-thad-jones.9518.html": "threads/groove-merchant-thad-jones.9518/",
    "thread_groove-merchant-jerome-richardson.14294.html": "threads/groove-merchant-jerome-richardson.14294/",
    "thread_jazz-1460-standards.12753.html": "threads/jazz-1460-standards.12753/",
}

# What _Reader reads, token by token: marks, sections, times, endings, repeats, comments, alternatives, layout, chords
# of each form, and what reads as nothing.
TOKENS = (
    "|", "[", "]", "{", "}", "Z", " ", "   ", "*A", "*B", "*C", "*D", "*i", "*v", "*I", "*V", "*x", "*é", "*\U0001d400",
    "*1", "* ", "*", "T44", "T34", "T24", "T54", "T64", "T22", "T32", "T68", "T98", "T12", "T4", "T", "TT44", "N1",
    "N2", "N3", "N0", "N", "Nx", "x", "r", "n", "Q", "S", "<a comment>", "<*74Fine>", "<  two   spaces >", "<", "<>",
    "(C7)", "(Db7", "()", "Y", "s", "l", "p", "U", "f", ",", "C", "C7", "C^7", "C^", "D-7", "D-", "Bh7", "Bh", "Eo7",
    "Eo", "C+", "C-^7", "C-^", "F#h9", "Ab-6", "G7b9", "C69", "D7sus", "Bb^7#11", "Eb-7b5", "Bb/Ab", "Eb-^9",
    "C13#11", "Co^7", "C*-^*", "F*7b9*/A", "C**", "C*7", "Cadd9", "Csus4", "C7alt", "W/C", "W", "W/", "Wb7", "XyQ",
    "LZ", "Kcl", "H", "J", "1", "9", "#", "b", "/", "=", "\n", "\t", "é", " ", "\U0001f3b7", "Ⅳ", "\x00",
)
CONTEXTS = ("[T44C7   |{tok}   |F7   Z", "[T44C7 {tok} F7   |G7   Z", "C7   ]{tok}[*AD7   Z", "{tok}C7   |F7   Z",
            "[C7   |F7   |{tok}")
ROOTS = ("A", "Ab", "A#", "B", "Bb", "C", "C#", "D", "Db", "D#", "E", "Eb", "F", "F#", "G", "Gb", "G#", "W")
QUALITIES = (
    "7", "-7", "", "^7", "6", "7b9", "h7", "o7", "-", "-6", "7sus", "7#11", "7#9", "7#5", "7b13", "^7#11", "13", "9",
    "-9", "-^7", "-11", "7alt", "69", "h", "^9", "7#9#5", "9sus", "7b5", "^", "13b9", "o", "9#11", "-b6", "+",
    "7b9#5", "add9", "sus", "13sus", "^7#5", "13#11", "7b9sus", "7b9b5", "9#5", "7b9b13", "-69", "7b9#11", "9b5",
    "7#9b5", "7#9#11", "-#5", "^9#11", "h9", "7b9#9", "7susadd3", "2", "o^7", "^13", "13#9", "7b13sus", "-^9",
    "*-^*", "*7b9*", "**", "*h*", "+7", "+^7", "o7b9", "hb9", "-^",
)


def text_of(given: dict[str, str]) -> bytes:
    if "fixture" in given:
        return fixture_bytes(given)
    if "base64" in given:
        return base64.b64decode(given["base64"])
    return given["text"].encode("utf-8")


def body(page: str | bytes | dict[str, str]) -> dict[str, str]:
    if isinstance(page, dict):
        return page
    if isinstance(page, bytes):
        return {"base64": base64.b64encode(page).decode("ascii")}
    return {"text": page}


# --- what a record holds -------------------------------------------------------------------------------------------


def tune(t: Tune) -> dict[str, Any]:
    """A tune as a record writes it: its fields, ``tonality``, ``raw``, and its reading or the error's words."""
    rec = plain(t) | {"tonality": t.tonality, "raw": t.raw()}
    try:
        rec["chart"] = t.chart()
        rec["time"] = t.time
    except IRealParseError as e:
        rec["chart_err"] = str(e)
    return rec


def page_record(case: str, page: str | bytes | dict[str, str], url: str | None = None) -> dict[str, Any]:
    given = body(page)
    rec: dict[str, Any] = {"fn": "caracole.ireal.parse_thread_page", "case": case, "args": [given], "kw": {"url": url}}
    try:
        read = parse_thread_page(text_of(given), url)
    except IRealParseError as e:
        rec["err"] = f"IRealParseError: {e}"
        return rec
    rec["out"] = {"path": read.path, "thread": read.thread, "title": read.title, "forum": read.forum,
                  "posts": [{"post": p.post, "tunes": [tune(t) for t in p.tunes]} for p in read.posts],
                  "charts": [[post.post, place, t.title] for post, place, t in read.charts()]}
    return rec


def link_record(case: str, href: str) -> dict[str, Any]:
    return {"fn": "caracole.ireal.parse_link", "case": case, "args": [href], "out": [tune(t) for t in parse_link(href)]}


def chart_record(case: str, music: str, scheme: str = "irealbook", *, title: str = "X", composer: str = "Jones Thad",
                 style: str = "Medium Swing", key: str = "C") -> dict[str, Any]:
    t = Tune(title, composer, style, key, music, scheme)
    return {"fn": "caracole.ireal.Tune.chart", "case": case, "args": [title, composer, style, key, music, scheme],
            "out": tune(t)}


def batch(fn: str, inputs: list[Any], answer) -> dict[str, Any]:
    return {"fn": f"caracole.{fn}", "args": [inputs], "out": [answer(x) for x in inputs]}


# --- the pages -----------------------------------------------------------------------------------------------------


def _thad() -> str:
    return fixture("thread_groove-merchant-thad-jones.9518.html")


def _without_canonical(page: str) -> str:
    start = page.index('<link rel="canonical"')
    return page[:start] + page[page.index(">", start) + 1:]


def page_records() -> list[dict[str, Any]]:
    records = []
    for name, path in THREADS.items():
        records.append(page_record(f"{name}, as captured", fixture_ref(f"ireal/{name}"), f"{BASE}/{path}"))
        records.append(page_record(f"{name}, with no url", fixture_ref(f"ireal/{name}")))
    thad = _thad()
    bare = _without_canonical(thad)
    path = THREADS["thread_groove-merchant-thad-jones.9518.html"]
    one = link([("Misty", "Garner Erroll", "Ballad", "Eb", "[T44Eb^7   |Bb-7 Eb7 Z ")])
    two = link([("Misty", "Garner Erroll", "Ballad", "Eb", "[T44Eb^7   Z ")], playlist="Mine")
    records += [
        page_record("no canonical link: the url's page", bare, f"{BASE}/{path}"),
        page_record("no canonical link: a later page's url", bare, f"{BASE}/{path}page-2"),
        page_record("no canonical link: a post's url", bare, f"{BASE}/{path}post-38106"),
        page_record("no canonical link: a url with a fragment", bare, f"{BASE}/{path}#post-38106"),
        page_record("no canonical link and no url", bare),
        page_record("no canonical link: a url of another host", bare, f"https://example.com/{path}"),
        page_record("no canonical link: a forum's url", bare, f"{BASE}/forums/jazz.6/"),
        page_record("no canonical link: a page number of seven digits", bare, f"{BASE}/{path}page-1234567"),
        page_record("the canonical link before the url", thad, f"{BASE}/threads/other-thread.1/"),
        page_record("a canonical link elsewhere: the url's",
                    thad.replace(f'href="{BASE}/{path}"', 'href="https://example.com/x"', 1), f"{BASE}/{path}"),
        page_record("an error page", "<html><body><h1>Oops! We ran into some problems.</h1></body></html>",
                    f"{BASE}/{path}"),
        page_record("a page cut short before its posts", thad[:thad.index("<article")]),
        page_record("an empty page", ""),
        page_record("a title of spaces alone", thad.replace("Groove Merchant - Thad Jones</h1>", " \n\t </h1>")),
        page_record("a made page", thread_page("Smile - Charlie Chaplin", [
            (7, [link([("Smile", "Chaplin Charles", "Ballad", "F", "[*AT44F^7   |D-7 Z ")], playlist="Mine")]),
        ], path="threads/smile-charlie-chaplin.77/")),
        page_record("a chart quoted in a reply is the post's it quotes", thread_page("Misty - Erroll Garner", [
            (100, [one]), (101, [], [two]), (102, [two], [one, two]),
        ], path="threads/misty-erroll-garner.3861/")),
        page_record("a page of another forum", thread_page("Misty", [(5, [one])], forum="forums/gypsy-jazz.17/")),
        page_record("a post with no chart and one with many", thread_page("Misty", [
            (1, []), (2, [one, two, "https://example.com/", "irealb://", one])])),
    ]
    # Markup a page could hold that lexbor mends: the links read are those the tree it builds puts in each body.
    article = '<article class="message message--post" data-content="post-{n}">{inner}</article>'
    head = ('<html><head><link rel="canonical" href="https://forums.irealpro.com/threads/misty.5/"></head><body>'
            '<div class="p-breadcrumbs"><a href="/forums/jazz.6/">Jazz</a></div><h1 class="p-title-value">Misty</h1>')

    def made(*inner: str, extra: str = "") -> str:
        return head + extra + "".join(article.format(n=n, inner=i) for n, i in enumerate(inner, 1)) + "</body></html>"

    body_of = '<div class="message-body">{}</div>'
    a = f'<a href="{one}">one</a>'
    b = f'<a href="{two}">two</a>'
    records += [
        page_record("an article with no id, one of post-0, one of another word, and one with its id", head
                    + '<article class="message message--post">' + body_of.format(a) + "</article>"
                    + '<article class="message message--post" data-content="post-0">' + body_of.format(a) + "</article>"
                    + '<article class="message message--post" data-content="reply-3">' + body_of.format(a) + "</article>"
                    + article.format(n=4, inner=body_of.format(b)) + "</body></html>"),
        page_record("an article whose only one has no id", made(body_of.format(a)).replace(
            ' data-content="post-1"', "")),
        page_record("a post without a body", made(a, body_of.format(b))),
        page_record("a quote two deep, and a link after it", made(body_of.format(
            f"<blockquote><div><blockquote>{a}</blockquote>{b}</div></blockquote>{a}"))),
        page_record("a body inside a quote", made(f"<blockquote>{body_of.format(a)}</blockquote>")),
        page_record("a quote never closed", made(body_of.format(f"<blockquote>{a}") + b)),
        page_record("a link inside a link", made(body_of.format(f'<a href="{one}">x<a href="{two}">y</a>z</a>'))),
        page_record("a link in a table's row with no cell", made(body_of.format(f"<table><tr>{a}</tr></table>{b}"))),
        page_record("links in a paragraph inside a link", made(body_of.format(f'<a href="{one}"><p>{b}</p></a>'))),
        page_record("a link with no value, and one of an empty value", made(body_of.format(
            f'<a href>none</a><a href="">empty</a>{a}'))),
        page_record("a link's address in capitals, spaces around it", made(body_of.format(
            f'<a href=" IREALB://{one[len("irealb://"):]} ">caps</a><a href="IrealBook://T=C=S=K=n=C7   Z">old</a>'))),
        page_record("a post's id of thirteen digits", made(body_of.format(a)).replace("post-1", "post-1234567890123")),
        page_record("the forum from the breadcrumbs' second link", made(body_of.format(a)).replace(
            '<a href="/forums/jazz.6/">Jazz</a>', '<a href="/">Home</a><a>none</a><a href="/forums/latin.9/x">Latin</a>')),
        page_record("a breadcrumb outside the breadcrumbs", made(body_of.format(a)).replace(
            '<div class="p-breadcrumbs"><a href="/forums/jazz.6/">Jazz</a></div>',
            '<a href="/forums/jazz.6/">Jazz</a>')),
        page_record("the title's markup and entities", made(body_of.format(a)).replace(
            ">Misty</h1>", "> Misty <b>&amp;</b> Co&nbsp;</h1>")),
        page_record("two titles: the first", made(body_of.format(a), extra='<h1 class="p-title-value">Second</h1>')),
        page_record("bytes that aren't UTF-8", made(body_of.format(a)).encode("utf-8").replace(
            b"Misty</h1>", b"Mis\xffty\xc3</h1>").replace(b"Misty%3D", b"Misty\xfe%3D")),
    ]
    return records


# --- links ---------------------------------------------------------------------------------------------------------


def _quoted(text: str) -> str:
    return urllib.parse.quote(text, safe="")


def link_records() -> list[dict[str, Any]]:
    whole = link([("Long", "Someone", "Swing", "C", "[*AT44" + "C^7   |A-7   |D-7   |G7   |" * 6 + "C^7   Z ")])
    cut = whole[:len(whole) - 40]
    fields = "=".join(["Title", "Composer Name", "", "Swing", "Bb", "", encode("[T44C7   |F7   Z ")])
    rec = [
        link_record("no tune", "irealb://"),
        link_record("a name alone", "irealb://just%20a%20name"),
        link_record("no chart link", "https://forums.irealpro.com/"),
        link_record("nothing", ""),
        link_record("one slash", "irealb:/Title=C==S=K==" + encode("C7   Z")),
        link_record("no scheme", "://" + _quoted(fields)),
        link_record("another scheme", "ireal://" + _quoted(fields)),
        link_record("a scheme in capitals", "IREALB://" + _quoted(fields)),
        link_record("a scheme mixed", "iRealBook://" + _quoted("T=C=S=K=n=C7   |F7   Z")),
        link_record("a link of one tune and its tempo", "irealb://" + _quoted(fields + "=Swing Two=140=3")),
        link_record("a tempo's forms", "irealb://" + "===".join(_quoted(fields + "=x=" + t) for t in (
            "", "0", "abc", "1234", "12345", "-1", "+5", " 9", "１２", "²", "0140", "9999"))),
        link_record("a comp style alone, no tempo", "irealb://" + _quoted(fields + "=Swing Two")),
        link_record("fields too few: none", "irealb://" + _quoted("A=B=C=D=E=" + encode("C7   Z"))),
        link_record("the old scheme's fields too few: none", "irealbook://" + _quoted("A=B=C=D=C7   Z")),
        link_record("the old scheme", "irealbook://" + _quoted("Old=Name Some=Ballad=Eb-=n=[T34Eb-7   |Ab7   Z ")),
        link_record("the old scheme with more fields", "irealbook://" + _quoted("Old=N S=B=F=n=C7   Z=more=140")),
        link_record("the old scheme with the magic", "irealbook://" + _quoted("O=N=S=C=n=" + MAGIC + "C7   Z")),
        link_record("the new scheme without the magic", "irealb://" + _quoted("N=C==S=K==C7   |F7   Z")),
        link_record("an empty title, spaces alone, and empty music", "irealb://" + "===".join(_quoted(f) for f in (
            "=C==S=K==" + encode("C7   Z"), " \t =C==S=K==" + encode("C7   Z"), "T=C==S=K==",
            "  Two   Words  = A  B ==  S   s =  Bb ==" + encode("C7   Z")))),
        link_record("a playlist's name", link([("A", "B C", "S", "C", "C7   |F7   Z "),
                                              ("D", "E", "S", "F", "F7   Z ")], playlist="  My   List ")),
        link_record("a last part of five '=' is a tune, not a name", "irealb://" + _quoted(
            fields + "===a=b=c=d=e")),
        link_record("a last part of four '=' is the name", "irealb://" + _quoted(fields + "===a=b=c=d")),
        link_record("a playlist's name alone", "irealb://" + _quoted("===Name")),
        link_record("separators alone", "irealb://======"),
        link_record("escapes that aren't UTF-8, and one that is no escape", "irealb://" + _quoted(fields).replace(
            "Title", "T%FFi%C3t%zzle%")),
        link_record("an escaped and a raw '=' alike", "irealb://Title%3DC=%3DS%3DK==" + encode("C7   Z")),
        link_record("a key with spaces around it, and minor", "irealb://" + _quoted(
            "T=C== S = G- ==" + encode("G-7   Z"))),
        link_record("a key of '-' alone, and empty", "irealb://" + "===".join(_quoted(f) for f in (
            "T=C==S=-==" + encode("C7   Z"), "T=C==S===" + encode("C7   Z")))),
        link_record("a link whole", whole),
        link_record("a link cut short inside a block", cut),
        link_record("non-BMP text", "irealb://" + _quoted("\U0001f3b7 Sax=Ba\U0001d400d==S=C==" + encode(
            "C7   |\U0001f3b7   Z"))),
    ]
    return rec


# --- musics read ---------------------------------------------------------------------------------------------------


def chart_records() -> list[dict[str, Any]]:
    records = [
        chart_record("another time", "{*AT34F^7   |G-7   |T44C7   |F   Z ", title="Waltz", composer="Someone",
                     style="Waltz", key="F"),
        chart_record("a time of one digit is no time", MAGIC + "[T44C7 |F7   T4", "irealb", title="Cut",
                     composer="", style="", key="C"),
        chart_record("an empty bar held on", "[T44Bb7 F7 |   |C7   Z"),
        chart_record("an empty bar after a section's opening bar line", "[T44C7   |F7   ][*B   |G^7   Z"),
        chart_record("an empty bar before a closing one", "{C7   |   } [D-7   |   Z"),
        chart_record("two bars repeated", "[T44C7   |F7   |r|   |G7   |   Z"),
        chart_record("two bars repeated with fewer before", "[C7   |r|   |G7   Z"),
        chart_record("a bar repeated with none before", "x|C7   Z"),
        chart_record("Q after a chord, at the start, after ||, else", "C7 Q |F7   [QC7   |Q   C7   Z"),
        chart_record("Q at the music's start", "Q[C7   Z"),
        chart_record("Q after a repeat's start", "{C7   }{QF7   Z"),
        chart_record("Q after a bar line", "C7   |QF7   Z"),
        chart_record("an empty bar at the start", "|   |C7   Z"),
        chart_record("an empty bar after one of N.C.", "n   |   |C7   Z"),
        chart_record("times back and forth", "T44C7   |T34F7   |T44G7   |T34C7   |T34D7   Z"),
        chart_record("a section's label on an empty bar goes to the next", "[*A   |C7   Z"),
        chart_record("notes said once a line", "C7<Fine> |F7<Fine> |G7<D.C.>   Z"),
        chart_record("a bass alone under the chord before", "C^7 W/E |D-7/F W/A Z"),
        chart_record("a bass alone with no chord before", "W/E C7   Z"),
        chart_record("a bass alone with no bass", "C7 W   Z"),
        chart_record("an alternative never closed", "C7 (F7   Z"),
        chart_record("a comment never closed", "C7 <never closed"),
        chart_record("more than three read as nothing", "C7 HHHH Z"),
        chart_record("three read as nothing", "C7 HHH Z"),
        chart_record("an ending 0", "C7   |N0F7   Z"),
        chart_record("an ending's number other than a digit", "C7   |N٣F7   Z"),
        chart_record("a section of a letter beyond the BMP", "*\U0001d400C7   Z"),
        chart_record("a section of a letter that lowers to two", "*İC7   Z"),
        chart_record("the abbreviations", "C7XyQ|F7LZG7Kcl   Z"),
        chart_record("the app's quality and two asterisks", "C*-^* F** |G*7b9*/B   Z"),
    ]
    for scheme in ("irealb", "irealbook"):
        for music in ("[T44   |   Z", "n   |n   Z", " ", "<only words>"):
            records.append(chart_record(f"no chord, {scheme}", music, scheme))
        for music in ("T4", "[T4", "C7 T4", "| T4", "T", "TT44", "N", "*", "<abc", "(C7", "W/C", "r|",
                      "1XGS*|58TyUBbfl911x7/[)S9F)B#^Y{F9[cGUY{]DZ}xXG2 DCc)Y3T7"):
            records.append(chart_record(f"test_ireal's music, {scheme}", (MAGIC + music) if scheme == "irealb" else music,
                                        scheme, composer="Y Z", style="Swing"))
    long = "[*AT44" + "C^7   |A-7   |D-7   |G7   |" * 6 + "C^7   Z "
    full = encode(long)
    records += [chart_record("a long tune whole", full, "irealb", title="Long", composer="Someone", style="Swing"),
                chart_record("a long tune cut inside a block", MAGIC + full[len(MAGIC):][:145], "irealb",
                             title="Long", composer="Someone", style="Swing")]
    # The token tour: each token in each context, both schemes.
    for token in TOKENS:
        for n, context in enumerate(CONTEXTS):
            music = context.format(tok=token)
            records.append(chart_record(f"token {token!r} in context {n}", music))
            records.append(chart_record(f"token {token!r} in context {n}, scrambled", encode(music), "irealb"))
    for root in ROOTS:
        music = " |".join(f"{root}{q}" for q in QUALITIES) + " Z"
        records.append(chart_record(f"every quality on {root}", music))
    rnd = random.Random(SEED)
    for n in range(RANDOM_TUNES):
        music = "".join(rnd.choice(TOKENS) for _ in range(rnd.randint(4, 40)))
        scheme = rnd.choice(("irealb", "irealbook"))
        records.append(chart_record(f"random tune {n}", encode(music) if scheme == "irealb" else music, scheme))
    return records


# --- the names -----------------------------------------------------------------------------------------------------


TITLES = [
    "Girl From Ipanema, The", "The Girl from Ipanema", "Night In Tunisia, A", "A Night in Tunisia", "Night in Tunisia",
    "Autumn Leaves (Remastered 2008)", "A", "The", "An", ", The", "x ,the ", "Thing,An", "Misty", "Groove Merchant",
    "Misty Roses", "Smile", "Take The A Train", "All The Things You Are", "500 Miles High",
    "A Wonderful Day Like Today", "Blue Bossa", "Girl From Ipanema, THE", "Days,\nThe", "Ça Va, Le", "Árbol, El",
    "The The", "A, The", "Concert by the Sea", "Minor Swing", "19 Días y 500 Noches", "斑马，斑马", "Wave", "",
    "  ", "Autumn Leaves - Live", "Misty (feat. Someone)", "Hello,  the  ", "An Affair to Remember",
]
SLUGS = ["groove-merchant-thad-jones", "jazz-1460-standards", "truman_clark-charts", "the-girl-from-ipanema-jobim",
         "a-night-in-tunisia-dizzy-gillepsie", "an-affair", "the-", "a", "the", "misty", "_", "___the_x", "1-2-3",
         "an-", "a-b", "théâtre"]
URLS = [f"{BASE}/threads/groove-merchant-thad-jones.9518/", f"{BASE}/threads/truman_clark-charts.35241/",
        f"{BASE}/threads/the-girl-from-ipanema-garota-de-ipanema-jobim-de-moraes-gimbel.8724/", f"{BASE}/",
        f"{BASE}/forums/jazz.6/", f"{BASE}/tags/terms/", f"{BASE}/members/orrpa.8006/",
        f"{BASE}/threads/groove-merchant-thad-jones.9518/page-2", "https://example.com/threads/a.1/",
        f"{BASE}/threads/a.1/", f"{BASE}/threads/the-.1/", f"{BASE}/threads/_.2/", f"{BASE}/threads/x.0/",
        f"{BASE}/threads/x.01/", f"{BASE}/threads/x.1234567890/", f"{BASE}/threads/x.12345678901/",
        f"{BASE}/threads/X.1/", f"{BASE}/threads/x.1", f"http://{BASE[8:]}/threads/x.1/",
        f"{BASE}/threads/{'a' * 250}.3/", f"{BASE}/threads/{'a' * 251}.3/", f"{BASE}/threads/-.4/"]
PATHS = ["threads/groove-merchant-thad-jones.9518/", "threads/x.1/", "threads/x.1", "forums/jazz.6/", "",
         "threads/x.9999999999/", "/threads/x.1/", "threads/x.0/"]
COMPOSERS = ["Jones Thad", "Jobim Antonio-Carlos", "Herbie Hancock - Stevie Wonder", "Fain-Webster", "",
             "Pat Metheny - Lyle Mays", "Kosma Joseph", "Garner Erroll", "Hancock Herbie - Wonder Stevie", "Simon Paul",
             "Brubeck Dave, Desmond Paul", "Rodgers and Hart", "  Jones   Thad  ", "Jones\tThad", "A B C", "Jones, Thad",
             "Jobim A", "Gimbel Norman", "Reinhardt Django", "Hardin Tim", "Lennon/McCartney", "Lennon / McCartney",
             "Rollins Sonny & Hall Jim", "Ellington Duke AND Strayhorn Billy", "Müller Jörg", "Ørsted Ånd",
             "宋冬野", "Young Victor", "Cain Jonathan", "Corea Chick"]
CHORDS = ["C", "C^7", "C^", "D-7", "D-", "Bh7", "Bh", "Eo7", "Eo", "C+", "C-^7", "F#h9", "Ab-6", "G7b9", "C69",
          "D7sus", "Bb^7#11", "Eb-7b5", "Bb/Ab", "Eb-^9", "C13#11", "Co^7", "C-^", "C*-^*", "F*7b9*/A", "", "H7", "C*",
          "Cxyz", "W/C", "W", "Wh7/B", "C/H", "C^7/", "c7", "Cb", "C#", "Cbb", "C##", "C/Bb", "C**", "C*h*", "C*^*",
          "Ch", "Ch7b9", "C-^9#11", "C+7", "C+^", "Co^"] + ["C" + q for q in QUALITIES]
ARTISTS = [
    [[], "Thad Jones"], [[], "Antonio Carlos Jobim"], [[], "Jobim"], [[], "Simon & Garfunkel"],
    [[], "Thad Jones / Count Basie"], [[], "Thad Jones & Mel Lewis"], [[], "Harry Connick, Jr."],
    [[], "Count Basie, Thad Jones"], [[], "Peter, Paul and Mary"], [[], "Sam & Dave"], [[], "Ella Fitzgerald"],
    [[], "Erroll Garner"], [[], "Tim Hardin"], [[], "Bill Evans"], [[], "宋冬野"], [[], "Song Dongye (宋冬野)"],
    [["Stan Getz", "João Gilberto"], "Stan Getz"], [[], "Duke Ellington with Billy Strayhorn"],
    [[], "Daft Punk feat. Pharrell Williams"], [[], "X ft. Y Z"], [[], "Earth, Wind & Fire"], [[], ""],
    [[], "The Beatles"], [[], "Joaquín Sabina"], [[], "A AND B"], [[], "Sonny & Cher"], [[], "Ii & Sr"],
]


def name_records() -> list[dict[str, Any]]:
    def song(artists: list[str], artist: str):
        return SimpleNamespace(artists=artists, artist=artist)

    def names(x):
        found = artist_names(song(*x))
        return {"whole": [sorted(w) for w in found.whole], "surnames": sorted(found.surnames)}

    fits = [[a, b, c] for a, b in ARTISTS[:16] for c in COMPOSERS[:12]]
    fits += [[[], "Antonio Carlos Jobim", "Jobim Antonio-Carlos"], [[], "Jobim", "Jobim A"],
             [[], "Antonio Carlos Jobim", "Gimbel Norman"], [[], "Antonio Carlos Jobim", ""],
             [[], "Simon & Garfunkel", "Simon Paul"], [[], "Simon & Garfunkel", "Paul Simon"],
             [[], "Harry Connick, Jr.", "Jr Someone"], [[], "Sam & Dave", "Sam Cooke"]]
    named = [[[], "Thad Jones", ["thad", "jones"], []], [[], "Thad Jones", ["jones"], []],
             [[], "Simon & Garfunkel", ["paul"], ["simon"]], [[], "Simon & Garfunkel", [], ["simon"]],
             [[], "Thad Jones", [], []], [[], "Thad Jones", ["jones", "thad", "mel"], ["x"]],
             [["Stan Getz", "João Gilberto"], "x", ["joao", "gilberto"], []],
             [[], "Song Dongye (宋冬野)", ["song", "dongye"], []], [[], "Erroll Garner", ["garner"], ["garner"]]]
    return [
        batch("ireal.unscramble", ["", "a", "".join(chr(ord("a") + n % 26) for n in range(130)),
                                   "x" * 50, "x" * 51, "".join(chr(ord("a") + n % 26) for n in range(52)),
                                   "".join(chr(0x1F300 + n) for n in range(103)), "é" * 160 + "\U0001d400" * 3],
              unscramble),
        batch("ireal.decoded", [[MAGIC + "XyQLZKcl", "irealb"], [MAGIC + "XyQLZKcl", "irealbook"],
                                ["XyQLZKclXyQ", "irealbook"], [MAGIC, "irealb"], ["", "irealb"],
                                [MAGIC + "a" * 120, "irealb"], ["1r34LbKcu", "irealb"]],
              lambda x: decoded(*x)),
        batch("ireal.chord_name", CHORDS, chord_name),
        batch("ireal.title_key", TITLES, title_key),
        batch("ireal.begins_with", [["misty-erroll-garner", "misty"], ["misty", "misty"], ["mistyc-dreams", "misty"],
                                    ["on-a-misty-night", "misty"], ["groove-merchant", ""], ["", "misty"], ["", ""],
                                    ["misty-", "misty"], ["misty-roses-tim-hardin", "misty-roses"]],
              lambda x: begins_with(*x)),
        batch("ireal.slug_key_of", SLUGS, slug_key_of),
        batch("ireal.parse_page_url", URLS, lambda u: plain(parse_page_url(u))),
        batch("ireal.thread_of", PATHS, thread_of),
        batch("ireal.page_url", PATHS, page_url),
        batch("ireal.composer_name", COMPOSERS, composer_name),
        batch("ireal.composer_words", COMPOSERS, lambda c: sorted(composer_words(c))),
        batch("ireal_fetch.artist_names", ARTISTS, names),
        batch("ireal_fetch.composer_surnames", COMPOSERS, lambda c: sorted(composer_surnames(c))),
        batch("ireal_fetch.composer_fits", fits, lambda x: composer_fits(song(x[0], x[1]), x[2])),
        batch("ireal_fetch.names_an_artist", named, lambda x: names_an_artist(song(x[0], x[1]), x[2], x[3])),
    ]


# --- hostile input -------------------------------------------------------------------------------------------------

ALPHABET = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 |[]{}*<>()=/#^+-%:,.\n\t"
            "é 　İ٣\U0001d400\U0001f3b7�")


def _random_text(rnd: random.Random, most: int) -> str:
    return "".join(rnd.choice(ALPHABET) for _ in range(rnd.randint(0, most)))


def hostile_records() -> list[dict[str, Any]]:
    rnd = random.Random(SEED)
    records = []
    hrefs = []
    for name in THREADS:
        page = fixture(name)
        start = 0
        while (at := page.find('href="ireal', start)) >= 0:
            end = page.index('"', at + 6)
            hrefs.append(page[at + 6:end].replace("&amp;", "&"))
            start = end
    for n, href in enumerate(hrefs):
        step = CUT_STEP_LONG if len(href) > 1000 else CUT_STEP
        for cut in range(len("irealb://"), len(href), step):
            records.append(link_record(f"fixture link {n} cut at {cut}", href[:cut]))
    for n in range(150):
        scheme = rnd.choice(("irealb", "irealbook", "IREALB"))
        fields = [_random_text(rnd, 12) for _ in range(rnd.randint(0, 12))]
        if fields and rnd.random() < 0.5:
            fields[min(6, len(fields) - 1)] = MAGIC + _random_text(rnd, 120)
        raw = "=".join(fields)
        href = f"{scheme}://" + (_quoted(raw) if rnd.random() < 0.5 else raw)
        records.append(link_record(f"random href {n}", href))
    for n in range(300):
        scheme = rnd.choice(("irealb", "irealbook"))
        music = _random_text(rnd, 160)
        if scheme == "irealb" and rnd.random() < 0.7:
            music = MAGIC + music
        records.append(chart_record(f"random music {n}", music or " ", scheme))
    for n in range(30):
        noise = _random_text(rnd, 300)
        page = thread_page("Random", [(n + 1, [f"irealb://{_quoted(noise)}", noise])]) if n % 2 else noise
        records.append(page_record(f"random page {n}", page))
    for n in range(10):
        raw = bytes(rnd.randrange(256) for _ in range(rnd.randint(0, 400)))
        records.append(page_record(f"random bytes {n}", raw))
    return records


# --- the vectors ---------------------------------------------------------------------------------------------------


def test_reader_vectors():
    records = page_records() + link_records() + chart_records() + name_records()
    check(READER, jsonl(records, corpus="ireal/reader", made_by=MADE_BY))


def test_hostile_vectors():
    check(HOSTILE, jsonl(hostile_records(), corpus="ireal/hostile", made_by=MADE_BY))
