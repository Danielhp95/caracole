"""``render_all`` with workers (render.py ``workers``, page_workers.py): several songs in hand at once, and all it
writes, records, counts and says as it is with none, whatever fails, waits for the lock or stops it on the way."""

from __future__ import annotations

import json
import logging
import re
import subprocess
from pathlib import Path

import pytest

from caracole import db, render as render_module
from caracole.config import load_config
from caracole.library import holds, song_dir
from caracole.overrides import load_overrides
from caracole.render import render_all
from caracole.sheet_versions import version_names
from caracole.songs import list_songs
from caracole.viewer import build_viewer

from conftest import add_song
from helpers.rendered import fake_chordpro
from test_render_all import NOW, VIDEO, ZH_SHEET, auto_sheet, human_sheet, lacuerda_sheet, overrides
from test_render_harmonica import keep_tab
from test_render_kinds import keep_everything
from test_render_versions import keep_text, sheet, ug_version

pytestmark = pytest.mark.slow  # each starts the workers' processes

LONG = "longer than a folder's name may be, so that two songs' folders are one " * 4
PAGES = 18  # ``a_library``'s: four of its first song's, two in the folder of two songs, and one of each other
SOLFEGE = "Intro:\n\n<A>Lam</A>-<A>Fa</A>-<A>Do</A>-<A>Sol</A>\n"


def unless_cursed(text: str, **given) -> str:
    """``build_viewer``, but for a sheet no page can be built of: a worker and the pass raise the same."""
    if "Cursed" in text:
        raise ValueError("no page of this")
    return build_viewer(text, **given)


def chordpro(cmd, **kwargs) -> subprocess.CompletedProcess:
    """A chordpro that prints every sheet but one."""
    if "Unprinted" in Path(cmd[-1]).read_text(encoding="utf-8"):
        return subprocess.CompletedProcess(list(cmd), 2, stdout="", stderr="Unhandled fonts detected\n")
    return fake_chordpro(cmd, **kwargs)


def a_library(root: Path):
    """A library of every kind of page and of what can go wrong with one, its songs' turns in the order added here:
    versions kept beside a sheet, a harmonica tab, an auto sheet from a video, LaCuerda's; a sheet waiting for a
    font, one chordpro fails on, one no page can be built of; an ignored song; and two songs of one folder."""
    cfg = load_config(None, env={"HOME": str(root / "home"), "STATE_DIRECTORY": str(root / "state"),
                                 "CACHE_DIRECTORY": str(root / "cache")})
    cfg.state_dir.mkdir(parents=True)
    conn = db.connect(cfg.db_path)
    day = iter(range(28, 0, -1))  # the newest song's turn is first

    def song(title: str):
        return add_song(conn, "Artist", title, added_at=f"2026-10-{next(day):02}T00:00:00Z")

    everything = song("Everything")
    human_sheet(conn, cfg, everything)
    for rank, tab in enumerate((39144, 2205118), start=2):
        vid, raw = ug_version(conn, everything, tab, rating=4.0, votes=10, number=rank)
        keep_text(conn, cfg, everything, vid, raw, sheet(str(tab), ("A", "E")), version_names(str(tab))[:2], rank)
    keep_everything(conn, cfg, everything)
    auto_sheet(conn, cfg, song("Heard"), video=VIDEO, key="C")
    human_sheet(conn, cfg, song("Unprinted"), tab_id=3)
    human_sheet(conn, cfg, song("Cursed"), tab_id=4)
    human_sheet(conn, cfg, song("中文歌"), ZH_SHEET, tab_id=5, tonality="C")
    human_sheet(conn, cfg, song("Ignored"), tab_id=6)
    human_sheet(conn, cfg, song(f"{LONG}uno"), sheet("uno"), tab_id=7, tonality="G")
    auto_sheet(conn, cfg, song(f"{LONG}dos"))
    lacuerda_sheet(conn, cfg, song("Canción"), SOLFEGE)
    alone = song("A tab alone")
    keep_tab(conn, cfg, alone)
    for n in range(10, 16):
        human_sheet(conn, cfg, song(f"Plain {n}"), sheet(str(n)), tab_id=n, tonality="G")
    for n, title in enumerate(("Cursed too", "Unprinted too"), start=16):  # in hand as the pass ends
        human_sheet(conn, cfg, song(title), tab_id=n)
    overrides(cfg, '[ignore]\nsongs = ["Artist - Ignored"]\n')
    return conn, cfg


def a_pass(conn, cfg, workers: int, **kwargs):
    return render_all(conn, cfg, load_overrides(cfg.overrides_file), runner=chordpro, now=NOW, workers=workers,
                      **kwargs)


def files(cfg) -> dict[str, bytes]:
    return {str(p.relative_to(cfg.library_dir)): p.read_bytes()
            for p in sorted(cfg.library_dir.rglob("*")) if p.is_file()}


def pages(cfg) -> set[str]:
    return {name for name in files(cfg) if name.endswith(".html")}


def records(conn) -> dict[str, str]:
    """Every kv row as its text is, but the library's own random name."""
    return dict(tuple(row) for row in conn.execute("SELECT key, value FROM kv WHERE key != 'sync:id'"))


def unrecorded(conn, cfg) -> list[str]:
    """The pages on the disk that aren't what their songs' records say caracole wrote."""
    written = {song_dir(cfg.library_dir, song) / name: entry for song in list_songs(conn)
               for name, entry in json.loads(db.kv_get(conn, f"render:files:{song.id}") or "{}").items()}
    return [str(page) for page in sorted(cfg.library_dir.rglob("*.html"))
            if page not in written or not holds(page, written[page]["sha256"], written[page]["size"])]


@pytest.fixture(autouse=True)
def cursed(monkeypatch):
    monkeypatch.setattr(render_module, "build_viewer", unless_cursed)


def test_with_workers_a_pass_writes_records_counts_and_says_what_it_does_with_none(tmp_path, caplog):
    caplog.set_level(logging.INFO, logger="caracole")
    came = {}
    for workers in (0, 3):
        conn, cfg = a_library(tmp_path / str(workers))
        passes = []
        for page in ("first", "again", "redrawn"):
            if page == "redrawn":  # every page another design's: each is written again
                for old in cfg.library_dir.rglob("*.html"):
                    old.write_bytes(b"old" + old.read_bytes())
            caplog.clear()
            turns: list[str] = []
            stats = a_pass(conn, cfg, workers, on_song=lambda n, total, song: turns.append(f"{n}/{total} {song.title}"))
            said = [(r.levelname, re.sub(r"/\S*/sheet\.cho", "sheet.cho", r.getMessage()),
                     r.exc_info and str(r.exc_info[1])) for r in caplog.records]
            passes.append({"stats": stats, "said": said, "turns": turns, "files": files(cfg), "records": records(conn)})
        conn.close()
        came[workers] = passes
    for alone, many in zip(came[0], came[3], strict=True):
        for what in alone:
            assert many[what] == alone[what], what
    first, again, redrawn = came[3]
    assert first["stats"].failed == 4 and first["stats"].font_error  # those not printed and those with no page
    assert [said for said in first["said"] if said[0] == "WARNING"][:2] == [
        ("WARNING", "no PDF for Artist - Unprinted: chordpro failed on sheet.cho (exit 2): Unhandled fonts detected",
         None),
        ("WARNING", "no viewer for Artist - Cursed: cannot build sheet.html", "no page of this")]
    assert len(pages(cfg)) == PAGES and redrawn["files"] == again["files"] == first["files"]


def test_a_pass_has_no_song_in_hand_as_it_hands_the_lock_over_and_asks_only_when_one_waits(tmp_path):
    conn, cfg = a_library(tmp_path)
    begun: list[int] = []
    handed: list[list[str]] = []

    def between() -> bool:
        assert not conn.in_transaction
        assert unrecorded(conn, cfg) == [] and not list(cfg.library_dir.rglob("*.tmp"))
        handed.append(sorted({name.split("/")[1] for name in pages(cfg)}))
        return False

    a_pass(conn, cfg, 3, on_song=lambda n, total, song: begun.append(n), between=between,
           waiting=lambda: len(begun) in (2, 5))
    assert handed == [["Everything", "Heard"], ["Everything", "Heard", "Unprinted", "中文歌"]]
    conn.close()


@pytest.mark.parametrize("turn", (2, 9, 14))
def test_a_pass_stopped_on_the_way_records_every_page_it_put_and_leaves_nothing_half_written(tmp_path, turn, caplog):
    conn, cfg = a_library(tmp_path)

    def stopped(n: int, total: int, song) -> None:
        if n == turn:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        a_pass(conn, cfg, 3, on_song=stopped)
    assert unrecorded(conn, cfg) == [] and not list(cfg.library_dir.rglob("*.tmp"))
    failed = [r.getMessage() for r in caplog.records if r.getMessage().startswith("no viewer")]
    assert set(failed) <= {"no viewer for Artist - Cursed: cannot build sheet.html"}  # a page not begun is no failure
    a_pass(conn, cfg, 3)  # and the next pass has the rest to do
    assert len(pages(cfg)) == PAGES and unrecorded(conn, cfg) == []
    conn.close()
