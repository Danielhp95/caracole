"""The ``caracole`` command line.

Commands live in ``caracole.commands.<area>`` modules, each exposing
``register(app)``. ``build_app`` discovers them, so areas of the program can be
added without editing this file.

The root callback sets the log up for every command (``caracole.logs``): what a
command reports goes to stdout, its log to stderr, at the verbosity of ``-v``,
``-vv`` or ``-q``. ``--home`` tells a caracole with no ``--config`` that its home
folders are meant even on a machine that runs caracole as a service (service.py,
``commands._common.load_cfg``). ``main`` turns a bug into one line that says so, then its
traceback, and exit status 1.
"""

from __future__ import annotations

import importlib
import logging
import pkgutil
import signal
import sys
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import typer

from caracole import __version__, logs


@dataclass
class AppState:
    """Options from the root callback, available to commands as ``ctx.obj``."""

    config_path: Path | None = None
    verbosity: int = logs.NORMAL  # logs.QUIET, NORMAL, VERBOSE or DEBUG
    home: bool = False  # --home: caracole's home defaults, meant, beside caracole's service (service.py)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"caracole {__version__}")
        raise typer.Exit()


def _command_modules() -> list[str]:
    import caracole.commands as pkg

    names = sorted(m.name for m in pkgutil.iter_modules(pkg.__path__) if not m.name.startswith("_"))
    return [f"caracole.commands.{name}" for name in names]


def build_app(extra_modules: Iterable[str] = ()) -> typer.Typer:
    app = typer.Typer(
        name="caracole",
        help="Build a private library of chord sheets, lyrics and guitar parts.",
        no_args_is_help=True,
        add_completion=False,
        # A traceback goes to the log as plain text (``main``), never as rich's, which would print its local
        # variables.
        pretty_exceptions_enable=False,
    )

    @app.callback()
    def root(
        ctx: typer.Context,
        config: Path | None = typer.Option(
            None, "--config", "-c", envvar="CARACOLE_CONFIG", help="Path to caracole.toml."
        ),
        verbose: int = typer.Option(
            0, "--verbose", "-v", count=True,
            help="Say more on stderr: -v adds a line per request, -vv debugging and other libraries' logs.",
        ),
        quiet: bool = typer.Option(False, "--quiet", "-q", help="Say only what went wrong, or needs you."),
        home: bool = typer.Option(
            False, "--home",
            help="With no --config on a machine that runs caracole as a service: use the home folders all the "
                 "same, an index build included, with no warning.",
        ),
        version: bool = typer.Option(
            False, "--version", callback=_version_callback, is_eager=True, help="Show the version."
        ),
    ) -> None:
        level = logs.verbosity(verbose, quiet)
        ctx.obj = AppState(config_path=config, verbosity=level, home=home)
        logs.setup(level)
        ctx.call_on_close(logs.teardown)

    for name in [*_command_modules(), *extra_modules]:
        importlib.import_module(name).register(app)
    return app


app = build_app()


def _stopped(signum: int, frame: object) -> None:
    """SIGTERM heard as Ctrl-C: once (a second one ends the process as before)."""
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    raise KeyboardInterrupt


def stop_as_ctrl_c() -> object | None:
    """SIGTERM, how caracole serve's runner and systemd stop a command, raises KeyboardInterrupt as Ctrl-C does, so
    every command's cleanup runs: yt-dlp, which runs in a session of its own, and demucs-rs are stopped with it
    (youtube.py ``_stop``, separate.py) rather than left running. Only from the main thread, over the default: the
    handler it replaced, for ``main`` to put back as it returns (None where it set none)."""
    if threading.current_thread() is threading.main_thread() and signal.getsignal(signal.SIGTERM) == signal.SIG_DFL:
        return signal.signal(signal.SIGTERM, _stopped)
    return None


def main() -> None:
    was = stop_as_ctrl_c()
    try:
        _main()
    finally:
        if was is not None and threading.current_thread() is threading.main_thread():
            signal.signal(signal.SIGTERM, was)  # in-process callers (the tests) keep theirs


def _main() -> None:
    try:
        app()
    except Exception as e:  # a bug: one line for people, then the traceback, for whoever fixes it
        logs.say(logging.ERROR, f"caracole stopped on an unexpected error: {type(e).__name__}: {e}. That's a bug "
                 "in caracole; its traceback follows.", exc_info=e)
        sys.exit(1)
