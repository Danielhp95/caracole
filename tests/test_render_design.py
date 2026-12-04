"""render.py while the library's pages are in an older design than this caracole draws (pages_design.py): a pass
keeps a page whose song hasn't changed as it is, and makes one whose song changed, or that is new, in this design; once
Redraw is answered, every page is drawn again (docs/superpowers/specs/2026-12-04-sheet-design-version.md)."""

from __future__ import annotations

import json

import pytest
from helpers.rendered import fake_chordpro, rendered_song

from caracole import pages_design, render
from caracole.db import kv_get, kv_set
from caracole.library import song_dir
from caracole.overrides import Overrides
from caracole.viewer import page


@pytest.fixture
def newer_design(monkeypatch):
    """Called once the library is rendered: this caracole draws its pages otherwise than the one that made them from
    then on, every page it builds ending in a comment of its own, as a page of a newer design differs from the one
    before."""
    built = render.build_viewer

    def drawn_anew(*args, **kwargs):
        return built(*args, **kwargs) + "<!-- the new design -->\n"

    return lambda: monkeypatch.setattr(render, "build_viewer", drawn_anew)


def _page(cfg, song) -> str:
    return (song_dir(cfg.library_dir, song) / "sheet.html").read_text(encoding="utf-8")


def test_a_fresh_library_takes_this_design_at_its_first_pass(conn, cfg):
    rendered_song(conn, cfg)
    assert kv_get(conn, pages_design.DESIGN_KEY) == str(page.PAGES_VERSION)
    assert not pages_design.pending(conn)


def test_while_the_question_waits_a_page_whose_song_did_not_change_is_left_as_it_is(conn, cfg, newer_design):
    song = rendered_song(conn, cfg)
    newer_design()
    before = _page(cfg, song)
    kv_set(conn, pages_design.DESIGN_KEY, "1")  # the library's pages are older than this caracole's design
    stats = render.render_all(conn, cfg, Overrides(), runner=fake_chordpro)
    assert stats.failed == 0
    assert _page(cfg, song) == before


def test_while_the_question_waits_a_page_whose_song_changed_is_made_in_this_design(conn, cfg, newer_design):
    song = rendered_song(conn, cfg)
    newer_design()
    kv_set(conn, pages_design.DESIGN_KEY, "1")
    render.render_all(conn, cfg, Overrides(transpose={song.key: 2}), runner=fake_chordpro)
    assert _page(cfg, song).endswith("<!-- the new design -->\n")


def test_a_page_written_before_its_inputs_were_noted_is_kept_while_the_question_waits(conn, cfg, newer_design):
    song = rendered_song(conn, cfg)
    newer_design()
    before = _page(cfg, song)
    conn.execute("DELETE FROM kv WHERE key = ?", (f"render:{song.id}:pages",))  # an older caracole noted none
    conn.execute("DELETE FROM kv WHERE key = ?", (pages_design.DESIGN_KEY,))
    render.render_all(conn, cfg, Overrides(), runner=fake_chordpro)
    assert kv_get(conn, pages_design.DESIGN_KEY) == "1"  # a library with pages, noted at the pass's start
    assert _page(cfg, song) == before
    assert "sheet.html" in json.loads(kv_get(conn, f"render:{song.id}:pages"))


def test_a_page_changed_on_disk_is_written_again_in_this_design(conn, cfg, newer_design):
    song = rendered_song(conn, cfg)
    newer_design()
    kv_set(conn, pages_design.DESIGN_KEY, "1")
    (song_dir(cfg.library_dir, song) / "sheet.html").write_text("mine", encoding="utf-8")
    render.render_all(conn, cfg, Overrides(), runner=fake_chordpro)
    assert _page(cfg, song).endswith("<!-- the new design -->\n")


def test_once_redraw_is_answered_every_page_is_drawn_again(conn, cfg, newer_design):
    song = rendered_song(conn, cfg)
    newer_design()
    kv_set(conn, pages_design.DESIGN_KEY, "1")
    pages_design.accept(conn)
    render.render_all(conn, cfg, Overrides(), runner=fake_chordpro)
    assert _page(cfg, song).endswith("<!-- the new design -->\n")


def test_a_redraw_asks_no_site(conn, cfg, newer_design, monkeypatch):
    # The question says "no data used": the pass reads the library and the cache alone.
    import httpx

    from caracole import http

    song = rendered_song(conn, cfg)
    newer_design()
    kv_set(conn, pages_design.DESIGN_KEY, "1")

    def no_client(*args, **kwargs):
        raise AssertionError("a redraw made a client")

    monkeypatch.setattr(http.PoliteClient, "__init__", no_client)
    monkeypatch.setattr(httpx.Client, "send", no_client)
    pages_design.accept(conn)
    assert render.render_all(conn, cfg, Overrides(), runner=fake_chordpro).failed == 0
    assert _page(cfg, song).endswith("<!-- the new design -->\n")


def test_a_library_in_this_design_redraws_silently_as_ever(conn, cfg, newer_design):
    song = rendered_song(conn, cfg)
    newer_design()
    render.render_all(conn, cfg, Overrides(), runner=fake_chordpro)
    assert _page(cfg, song).endswith("<!-- the new design -->\n")
