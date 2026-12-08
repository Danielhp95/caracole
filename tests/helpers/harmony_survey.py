"""The harmony survey: the owner's library read from caracole serve, to measure the key readers (and, later, the
harmonic colours) against it before anything is built on them (docs/superpowers/specs/2026-12-08-harmonic-sections.md,
"Measure before building").

A developer tool, never a ``caracole`` command: ``python -m tests.helpers.harmony_survey`` from the repository's root,
in ``nix develop``. It reads, and writes nothing but the report it is asked for (``--json``):

- ``GET /api/offline``, the manifest (offline_routes.py), and of its entries those of a song's unit (``unit``
  ``song/<identity key>``) named ``info.json``, ``sheet.cho`` or ``sheet (auto).cho``, each by its ``url``;
- ``GET /api/peer/unit?id=<unit>`` for a song with an auto sheet: its auto version's ``raw`` gives what was heard
  (``raw["heard"]``, autochords/sheet.py ``heard_record``), None where the sheet kept none.

Only GETs, only to loopback (``serve_fetch``: a ``ValueError`` for any other host, a redirect refused, no proxy). A
song whose file answers an error, isn't UTF-8 or JSON, or whose entry names no unit, is skipped and said with why
(``library_songs``' second list); the run goes on.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

Fetch = Callable[[str], bytes]  # a path on caracole serve ("/api/offline") to the bytes a GET of it answers

LOOPBACK = frozenset({"127.0.0.1", "::1", "localhost"})
TIMEOUT = 10  # seconds a request may take
NAMES = {"info.json": "info", "sheet.cho": "human", "sheet (auto).cho": "auto"}


class FetchError(Exception):
    """A GET that answered no file: its HTTP status ("404"), or why ("redirect")."""


class _Skip(Exception):
    def __init__(self, path: str, why: str):
        super().__init__(path, why)
        self.path, self.why = path, why


@dataclass(frozen=True)
class SurveySong:
    """A song of the library as the survey reads it: its identity key, its key and where that came from (info.json),
    the provider of its human sheet (info.json's ``sheet.txt``), its human and auto sheets' ChordPro, and what was
    heard of its audio (the auto version's ``raw["heard"]``)."""

    identity: str
    key: str | None
    key_source: str | None
    provider: str | None
    human: str | None
    auto: str | None
    heard: dict | None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001, ANN201
        raise FetchError(f"redirect to {newurl}")


def serve_fetch(base: str) -> Fetch:
    """A fetch of caracole serve at ``base`` ("http://127.0.0.1:8737"): a GET of each path, nothing else, with no
    proxy and no redirect followed. A ``ValueError`` for a ``base`` that isn't http(s) on loopback."""
    parts = urllib.parse.urlsplit(base)
    if parts.scheme not in ("http", "https") or parts.hostname not in LOOPBACK:
        raise ValueError(f"the survey reads caracole serve on loopback alone, not {base!r}")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    root = base.rstrip("/")

    def fetch(path: str) -> bytes:
        request = urllib.request.Request(root + path, method="GET")
        try:
            with opener.open(request, timeout=TIMEOUT) as answer:
                return answer.read()
        except urllib.error.HTTPError as error:
            raise FetchError(str(error.code)) from None

    return fetch


def _text(fetch: Fetch, path: str) -> str:
    try:
        return fetch(path).decode("utf-8")
    except UnicodeDecodeError:
        raise FetchError("not UTF-8") from None


def _json(fetch: Fetch, path: str) -> object:
    try:
        return json.loads(_text(fetch, path))
    except json.JSONDecodeError:
        raise FetchError("not JSON") from None


def _heard(unit: object) -> dict | None:
    """What was heard, of a unit's first auto version that kept it."""
    versions = unit.get("unit", {}).get("versions") if isinstance(unit, dict) else None
    for version in versions if isinstance(versions, list) else []:
        if not isinstance(version, dict) or version.get("kind") != "auto" or not isinstance(version.get("raw"), str):
            continue
        try:
            raw = json.loads(version["raw"])
        except json.JSONDecodeError:
            continue
        if isinstance(raw, dict) and isinstance(raw.get("heard"), dict):
            return raw["heard"]
    return None


def _provider(info: dict) -> str | None:
    files = info.get("files")
    for entry in files if isinstance(files, list) else []:
        if isinstance(entry, dict) and entry.get("name") == "sheet.txt":
            provider = entry.get("provider")
            return provider if isinstance(provider, str) else None
    return None


def _str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def library_songs(fetch: Fetch) -> tuple[list[SurveySong], list[tuple[str, str]]]:
    """Every song of the library caracole serve lists that has an info.json, in the manifest's order, and what was
    skipped, ``(path, why)``: an entry with no unit, a file that answered an error or isn't UTF-8 (or JSON), a song
    with no info.json."""
    manifest = _json(fetch, "/api/offline")
    entries = manifest.get("files") if isinstance(manifest, dict) else None
    skipped: list[tuple[str, str]] = []
    units: dict[str, dict[str, tuple[str, str]]] = {}  # unit -> {"info"|"human"|"auto": (path, url)}
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            continue
        path = entry["path"]
        role = NAMES.get(path.rsplit("/", 1)[-1])
        if role is None:
            continue
        unit, url = entry.get("unit"), entry.get("url")
        if not isinstance(unit, str):
            skipped.append((path, "no unit"))
            continue
        if not unit.startswith("song/"):
            continue
        if not isinstance(url, str):
            skipped.append((path, "no url"))
            continue
        units.setdefault(unit, {}).setdefault(role, (path, url))
    songs = []
    for unit, files in units.items():
        if "info" not in files:
            skipped.append((unit, "no info.json"))
            continue
        read: dict[str, str] = {}
        info: object = None
        heard = None
        try:
            for role in ("info", "human", "auto"):
                if role in files:
                    path, url = files[role]
                    try:
                        read[role] = _text(fetch, url)
                        if role == "info":
                            info = json.loads(read[role])
                    except FetchError as why:
                        raise _Skip(path, str(why)) from None
                    except json.JSONDecodeError:
                        raise _Skip(path, "not JSON") from None
            if "auto" in read:
                at = "/api/peer/unit?" + urllib.parse.urlencode({"id": unit})
                try:
                    heard = _heard(_json(fetch, at))
                except FetchError as why:
                    raise _Skip(at, str(why)) from None
        except _Skip as skip:
            skipped.append((skip.path, skip.why))
            continue
        if not isinstance(info, dict) or not isinstance(info.get("identity_key"), str):
            skipped.append((files["info"][0], "no identity_key"))
            continue
        songs.append(SurveySong(identity=info["identity_key"], key=_str(info.get("key")),
                                key_source=_str(info.get("key_source")), provider=_provider(info),
                                human=read.get("human"), auto=read.get("auto"), heard=heard))
    return songs, skipped
