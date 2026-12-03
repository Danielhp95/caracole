"""The process in another time zone, as caracole serve runs under one: ``local_zone(name)`` sets ``TZ`` (and
``TZDIR``, at the tzdata Python's zoneinfo reads, ``tzdata_folder``) for a ``with`` block, then puts them back."""

from __future__ import annotations

import os
import time
import zoneinfo
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest


def tzdata_folder() -> str | None:
    """The tzdata Python's zoneinfo reads, which the C library is pointed at too (TZDIR), so a zone reads the same
    files in a shell and in the package's sandbox, where /etc/zoneinfo isn't."""
    return next((path for path in zoneinfo.TZPATH if Path(path, "Europe", "Madrid").is_file()), None)


@contextmanager
def local_zone(name: str) -> Iterator[None]:
    """The process in time zone ``name`` (``TZ``), as caracole serve runs under it; then as it was. Skips the test
    where there is no tzdata."""
    folder = tzdata_folder()
    if folder is None:
        pytest.skip("no tzdata where zoneinfo looks")
    saved = {key: os.environ.get(key) for key in ("TZ", "TZDIR")}
    os.environ["TZDIR"], os.environ["TZ"] = folder, name
    time.tzset()
    try:
        yield
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        time.tzset()
