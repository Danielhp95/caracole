"""One version of caracole on both sides (docs/superpowers/specs/2026-12-04-one-version-shown.md): pyproject.toml's
``version``, ``caracole.__version__`` and the app's ``versionName`` are the same text, raised together at a release
(android/README.md's Release)."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

import caracole

ROOT = Path(__file__).resolve().parent.parent
GRADLE = ROOT / "android" / "app" / "build.gradle.kts"
ENGINE = ROOT / "android" / "core" / "src" / "main" / "kotlin" / "io" / "github" / "danielhp95" / "caracole" / "core" / "sync" \
    / "SyncEngine.kt"


def test_the_package_says_pyprojects_version():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert caracole.__version__ == project["version"]


def test_the_app_says_the_same_version():
    if not GRADLE.is_file():  # the package build's tree holds no android/
        pytest.skip("no android/ in this tree")
    found = re.findall(r'^\s*versionName = "([^"]+)"', GRADLE.read_text(encoding="utf-8"), re.MULTILINE)
    assert found == [caracole.__version__]


def test_the_phones_core_says_the_same_version():
    # SyncEngine.CARACOLE: the version :core's exports and pushes name unless the app gives its own (the corpus's
    # replays compare them with Python's).
    if not ENGINE.is_file():
        pytest.skip("no android/ in this tree")
    found = re.findall(r'const val CARACOLE = "([^"]+)"', ENGINE.read_text(encoding="utf-8"))
    assert found == [caracole.__version__]
