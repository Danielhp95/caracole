"""``caracole icons``: fetch the sites' icons that index.html lacks, now, then rewrite the pages.

The nightly run does this as its icons step, with its own clients; this command
asks each site that has no icon kept, even one whose last try was less than a
week ago, with a client of its own (``make_client``: caracole's lock, the
provider's budget and pauses, its cooldown). What a site answered less than a
week ago still comes from the cache (``icons._look``), so asking again sooner
retries an error, never an answer. A site with no provider of its own gets
``ICON_POLICY``; YouTube has one (yt-dlp's, for the nightly run's youtube step),
whose budget and pauses its icon keeps to, and which ``[providers.youtube]
enabled = false`` turns off. A block cools that provider down and sends its
one ntfy alert, as any block does (``_common.alert_block``), and the other
sites are still asked; a block or an error exits 0. A site that answered a
request of this command's had a good run (``record_ok``), as the nightly run
counts one; an answer from the cache alone leaves its health as it was.
"""

from __future__ import annotations

from contextlib import closing
from typing import TYPE_CHECKING

import typer

from caracole.commands import _common
from caracole.commands._common import (
    alert_block,
    exclusive,
    load_cfg,
    load_ovr,
    make_client,
    open_db,
    run_id_for,
    utcnow,
    write_pages,
)
from caracole.config import ProviderPolicy

if TYPE_CHECKING:
    from caracole.icons import IconRun

# For a site caracole.toml has no provider for: a request or two, ever, at the usual pace.
ICON_POLICY = ProviderPolicy(budget=4, delay=(2.5, 5.0))


def register(app: typer.Typer) -> None:
    @app.command("icons")
    def icons_cmd(ctx: typer.Context) -> None:
        """Fetch the sites' icons that index.html shows where files came from, then rewrite the pages."""
        from caracole.health import get_state, is_cooling, record_block, record_ok
        from caracole.http import ProviderBlocked
        from caracole.icons import SOURCES, fetch_icons, has_icon

        cfg = load_cfg(ctx)
        overrides = load_ovr(cfg)
        with exclusive(cfg, "icons"), closing(open_db(cfg)) as conn:
            now = utcnow()
            handed = _common.handoffs()  # its clients' pauses may let a lookup go first
            for key, source in SOURCES.items():
                if source.glyph:
                    continue
                policy = cfg.providers.get(key)
                if has_icon(cfg.cache_dir, key):
                    typer.echo(f"{source.name}: kept already")
                elif policy is not None and not policy.enabled:
                    typer.echo(f"{source.name}: turned off ([providers.{key}] enabled = false)")
                elif is_cooling(conn, key, now):
                    until = get_state(conn, key).cooldown_until
                    typer.echo(f"{source.name}: cooling down until {until:%Y-%m-%d %H:%M UTC}; asked after that")
                else:
                    client = make_client(cfg, conn, key, run_id_for(now), policy=policy or ICON_POLICY)
                    try:
                        run = fetch_icons(conn, cfg.cache_dir, {key: client}, now, wait=None)
                    except ProviderBlocked as e:
                        state = record_block(conn, key, now, str(e))
                        message = (f"{source.name} blocked caracole ({e.message}); no more requests to it until "
                                   f"{state.cooldown_until:%Y-%m-%d %H:%M UTC}, and its badge stands in")
                        alert_block(cfg, key, message, conn=conn, state=state)
                        typer.echo(message)
                        continue
                    finally:
                        client.close()
                    if client.requests_made and (run.fetched or run.missing):
                        # The site answered this run: a good run, as the nightly run records one. An
                        # answer from the cache alone says nothing of it, and leaves its strikes.
                        record_ok(conn, key, now)
                    typer.echo(f"{source.name}: {_outcome(key, run)}")
            todo, page = write_pages(conn, cfg, _common.overrides_since(cfg, overrides, handed), utcnow())
        typer.echo(f"Wrote {todo} and {page}")


def _outcome(key: str, run: IconRun) -> str:
    if key in run.fetched:
        return "icon fetched"
    if key in run.missing:
        return "no icon there; its badge stands in, and the site is asked again in a week"
    if key in run.errors:
        return "couldn't be asked (the log says why, at -v); its badge stands in until the next try"
    return "its request budget is spent; asked on the next run"
