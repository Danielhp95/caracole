"""The sheets' design version (docs/superpowers/specs/2026-12-04-sheet-design-version.md): ``page.PAGES_VERSION``
stamped into every page caracole writes, and pages_design.py, the design a library's pages were last drawn in (kv
``pages:design``), the question a newer design asks, and the redraw it answers."""

from __future__ import annotations

import pytest

from caracole import pages_design
from caracole.db import kv_get, kv_set
from caracole.viewer import build_viewer, page
from caracole.viewer.book import BookSong, build_songbook
from caracole.viewer.harptab_page import build_harmonica_viewer

CHO = "{title: Synthetic Test Song}\n{artist: The Placeholders}\n[C]One line [G]of it\n"
TAG = f'<meta name="caracole-pages" content="{page.PAGES_VERSION}">\n'


def test_the_design_version_starts_at_two_every_page_before_it_being_one():
    assert page.PAGES_VERSION == 10
    assert page.pages_version(b"<!doctype html>\n<html><head><title>old</title></head></html>") == 1


@pytest.mark.parametrize("kind", ["sheet", "songbook", "harmonica"])
def test_every_page_caracole_writes_carries_the_design_in_its_head(kind):
    html = {
        "sheet": lambda: build_viewer(CHO),
        "songbook": lambda: build_songbook("Campfire", [BookSong("Synthetic Test Song", "The Placeholders", cho=CHO,
                                                                 id="aaaa")]),
        "harmonica": lambda: build_harmonica_viewer("4 -4 5 -5 6", title="Synthetic Song", tab_file="harmonica-1.txt"),
    }[kind]()
    head = html.split("</head>", 1)[0]
    assert head.count(TAG) == 1
    # after the referrer, before the policy: the same place on the phone (PageFrame.kt)
    assert '<meta name="referrer" content="same-origin">\n' + TAG + '<meta http-equiv="Content-Security-Policy"' in head
    assert page.pages_version(html.encode("utf-8")) == page.PAGES_VERSION


@pytest.mark.parametrize("head, version", [
    ('<meta name="caracole-pages" content="7">', 7),
    ('<meta name="caracole-pages" content="x">', 1),
    ('<meta name="caracole-pages" content="-3">', 1),
    ('<meta name="caracole-pages" content="0">', 1),
    ("", 1),
])
def test_a_pages_design_is_read_from_its_tag_and_a_page_without_one_is_one(head, version):
    assert page.pages_version(f"<!doctype html>\n<html>\n<head>\n{head}\n</head>".encode()) == version


def test_a_tag_past_the_head_is_not_the_pages():
    body = "<p>" + "x" * 10_000 + '</p><meta name="caracole-pages" content="9">'
    assert page.pages_version(f"<!doctype html><html><head></head><body>{body}".encode()) == 1


# --- the design a library's pages were last drawn in ---------------------------------------------------------------


def _pages(conn, song_id: int = 1) -> None:
    kv_set(conn, f"render:files:{song_id}", '{"sheet.html": {"sha256": "' + "0" * 64 + '", "size": 3}}')


def test_a_library_with_no_page_takes_this_design_silently(conn):
    assert pages_design.design(conn) == page.PAGES_VERSION
    pages_design.settle(conn)
    assert kv_get(conn, pages_design.DESIGN_KEY) == str(page.PAGES_VERSION)
    assert not pages_design.pending(conn)
    assert pages_design.question(conn) is None


def test_a_library_whose_pages_came_before_the_tag_is_in_the_first_design_and_asked(conn):
    _pages(conn)
    _pages(conn, 2)
    assert pages_design.design(conn) == 1
    pages_design.settle(conn)
    assert kv_get(conn, pages_design.DESIGN_KEY) == "1"
    assert pages_design.pending(conn)
    assert pages_design.question(conn) == {"sheets": 2, "version": page.PAGES_VERSION, "here": "computer"}


def test_settling_twice_keeps_what_it_noted(conn):
    pages_design.settle(conn)  # no page yet: this design
    _pages(conn)
    pages_design.settle(conn)
    assert pages_design.design(conn) == page.PAGES_VERSION and not pages_design.pending(conn)


def test_not_now_notes_the_version_declined_and_the_question_goes_until_a_newer_one(conn, monkeypatch):
    _pages(conn)
    pages_design.settle(conn)
    pages_design.decline(conn)
    assert kv_get(conn, pages_design.DECLINED_KEY) == str(page.PAGES_VERSION)
    assert pages_design.pending(conn)  # still older: nothing redraws by itself
    assert pages_design.question(conn) is None
    monkeypatch.setattr(page, "PAGES_VERSION", page.PAGES_VERSION + 1)
    assert pages_design.question(conn) == {"sheets": 1, "version": page.PAGES_VERSION, "here": "computer"}


def test_redraw_takes_this_design(conn):
    _pages(conn)
    pages_design.settle(conn)
    pages_design.decline(conn)
    pages_design.accept(conn)
    assert pages_design.design(conn) == page.PAGES_VERSION
    assert not pages_design.pending(conn) and pages_design.question(conn) is None


def test_a_design_noted_unreadable_is_the_first(conn):
    _pages(conn)
    kv_set(conn, pages_design.DESIGN_KEY, "two")
    assert pages_design.design(conn) == 1 and pages_design.pending(conn)
