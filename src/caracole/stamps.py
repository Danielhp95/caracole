"""How caracole stores and shows a time: ISO 8601 UTC to the second ("2026-10-18T03:30:00Z"); shown in UTC where a
command says it (the to-do page, a command's output, logs: ``shown``), and as a person reads it in a sentence the server
makes for a page (the Journal, the Sites tab, a song's marks, a refusal): "3 Dec, 14:05" in this machine's own zone,
the year only when it isn't now's (``said``, ``said_day``), the pages' one form (library_assets/rows.js caracoleSaid).

A naive time is UTC. The standard library alone, so any module may import it.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

FORMAT = "%Y-%m-%dT%H:%M:%SZ"
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def utc(dt: datetime) -> datetime:
    """``dt`` in UTC; a naive time is UTC already."""
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def stamp(dt: datetime) -> str:
    """``dt`` as stored: "2026-10-18T03:30:00Z"."""
    return utc(dt).strftime(FORMAT)


def parse(value: str | None) -> datetime | None:
    """A stored time in UTC; None when it is missing or unreadable."""
    try:
        return utc(datetime.fromisoformat(value)) if value else None
    except ValueError:
        return None


def before(value: str | None, cutoff: datetime) -> bool:
    """Whether a stored time is older than ``cutoff``; a missing or unreadable one is."""
    when = parse(value)
    return when is None or when < cutoff


def shown(dt: datetime | None, none: str = "?") -> str:
    """A time as the to-do page and a command show it, in UTC ("2026-10-17 23:30 UTC"); ``none`` for no time."""
    if dt is None:
        return none
    return utc(dt).strftime("%Y-%m-%d %H:%M UTC")


def said(dt: datetime | None, now: datetime, none: str = "") -> str:
    """A time as a person reads it, in this machine's zone: "3 Dec, 14:05", "3 Dec 2025, 14:05" when its year isn't
    ``now``'s there; ``none`` for no time."""
    if dt is None:
        return none
    at = utc(dt).astimezone()
    return f"{_day(at, now)}, {at:%H:%M}"


def said_soon(dt: datetime | None, none: str = "") -> str:
    """A time near now (a cooldown's end, the end of an hour's wait) as a person reads it: ``said`` with its own year
    for now's, so with none: "4 Dec, 13:00". Its twin (Dates.saidSoon) needs no clock: the two say it alike."""
    return none if dt is None else said(dt, dt)


def said_day(dt: datetime | date | None, now: datetime, none: str = "") -> str:
    """A day as a person reads it: a time's day in this machine's zone, a date as it is: "16 Oct", "16 Oct 2025"
    when its year isn't ``now``'s; ``none`` for none."""
    if dt is None:
        return none
    return _day(utc(dt).astimezone() if isinstance(dt, datetime) else dt, now)


def _day(at: date, now: datetime) -> str:
    year = "" if at.year == utc(now).astimezone().year else f" {at.year}"
    return f"{at.day} {MONTHS[at.month - 1]}{year}"
