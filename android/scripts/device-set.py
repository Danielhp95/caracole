#!/usr/bin/env python3
"""The app's device set, a release's, run over the pool of emulators:

    android/scripts/device-set.py [--jobs N] [--out DIR] [--list] [CLASS...]

- ``SET`` is every class of app/src/androidTest the default shell's debug build runs, with what each needs (a computer
  of its own, in a fresh folder; the fake sites of scenario ``lookups``) and its test time at the last measure, in
  seconds; ``LEFT_OUT`` every other class there and in androidTestMl, with its reason and the command that runs it.
  tests/test_device_set.py fails when a class is in neither, so a new class is never forgotten.
- It builds once (assembleDebug assembleDebugAndroidTest, as device-test.sh does), then shares the classes out over
  as many emulators of the pool as are free (CARACOLE_EMULATORS, 3 by default), at most ``--jobs`` (the pool's size by
  default; 1 is one emulator, as one device-test.sh run): longest first, each to the emulator with the least to do, a
  class with no known time counted as the median. Each share is one ``device-test.sh --no-build`` run, which takes a
  free emulator of the pool and its lock, starts it if it isn't up, and stops what it started as it ends (its header);
  its output goes to OUT/job-<k>.log. CLASS... runs those of the set alone.
- The end says one line a class, PASS or FAIL (a failure with the emulator and the log that hold it), and the wall
  time, and exits 1 when any failed.
- It leaves nothing running (the owner's rule of 2026-11-27): the adb server is started here, before the runs, so that
  it is this script's to stop, once every run has ended, no device is listed and no other caller holds an emulator of
  the pool; the computers' folders are removed; an interrupt (Ctrl-C, SIGTERM, SIGHUP) is passed to every run as a
  Ctrl-C, and each run stops its emulator and its servers as it does on its own.

The standard library alone; no nix shell (each run enters its own).
"""

from __future__ import annotations

import argparse
import fcntl
import os
import re
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
COMPUTER, SITES = "computer", "sites"
SITES_SCENARIO = "lookups"

# Each class: what it needs, and its test time (`am instrument`'s Time:) in seconds as last measured (most at caracole
# 1.0.0, 2026-12-04, .superpowers/sdd/release-1.0.0/device-*.log; BackForwardCacheTest on 2026-12-11, as the page
# transitions came), None where it wasn't measured. The classes that pinned the look or timing of the WebView (the
# load bar, the logo, a pinch, pull to sync, the page transitions) and the older end-to-end and cold-search checks
# were deleted on 2026-12-18 (the test prune): the JVM's tests hold their rules.
SET: dict[str, tuple[tuple[str, ...], float | None]] = {
    "SyncSheetTest": ((COMPUTER,), 226),
    "BackForwardCacheTest": ((COMPUTER,), 129),
    "PhoneEndToEndTest": ((COMPUTER,), 197),
    "ExportImportTest": ((COMPUTER,), 189),
    "VersionsPageTest": ((COMPUTER,), 121),
    "PagesOnDeviceTest": ((COMPUTER, SITES), 107),
    "AlertsTest": ((), 55),
    "ShareTest": ((), 49),
    "ShareLinkTest": ((), 16),
    "CataloguesTest": ((), 16),
    "GuitarPageTest": ((), 15),
    "LookupOfflineTest": ((), 12),
    "SettingsCardsTest": ((), 9),
    "TunerPageTest": ((), 8),
    "TunerWidgetTest": ((), 17),
    "SongbooksOnDeviceTest": ((), 7),
    "PrintTest": ((), 7),
    "BackupsTest": ((), 6),
    "LookupOnDeviceTest": ((SITES,), 4),
    "LyricsSearchTest": ((SITES,), 4),
    "PagesServedTest": ((), 4),
    "LocalServerTest": ((), 2),
    "YouTubeWorkerTest": ((), 2),
    "NoNetworkTest": ((), 1),
    "BundledSqliteTest": ((), 0.2),
    "OpeningStepsWalTest": ((), 0.04),
    "StartupTest": ((), None),
    "NoSitesTest": ((), 0.01),
    "RealTransportOnDeviceTest": ((), None),
}

LEFT_OUT: dict[str, str] = {
    "CorpusOnDeviceTest": "the corpus's areas: device-test.sh --area NAMES (autochords in the ml shell)",
    "RecordingTest": "a computer whose library has a recording, the demo one: nix develop -c python -m "
                     "tests.helpers.demo_library DIR, then device-test.sh RecordingTest=DIR",
    "YouTubeBenchTest": ":youtube's APK and the clip's server: device-test.sh --youtube",
    "YtDlpEngineTest": ":youtube's APK and the clip's server: device-test.sh --youtube",
    "ModelsTest": "the ml shell's build, whose :ml carries the real pins (it fails in the default build, 2026-12-04): "
                  "device-test.sh --models ModelsTest",
    # androidTestMl: the ml shell's debug build alone.
    "ChordsBenchTest": "the ml shell's build and :ml's models: device-test.sh --ml",
    "MlProcessTest": "the ml shell's build: device-test.sh --ml",
    "NoTelemetryTest": "the ml shell's build (ONNX Runtime in the app): device-test.sh --models NoTelemetryTest",
    "AudioRoutesOnDeviceTest": "the ml shell's build and the models: device-test.sh --models AudioRoutesOnDeviceTest",
    "PhoneSoundsTest": "the ml shell's build: device-test.sh --models PhoneSoundsTest",
    "SettingsChordsTest": "the ml shell's build and the models: device-test.sh --models SettingsChordsTest",
    "ShareAudioTest": "the ml shell's build and the models: device-test.sh --models ShareAudioTest",
    "ChordsEndToEndTest": "the ml shell's build, the models and the chords' sites: "
                          "device-test.sh --models --sites chords ChordsEndToEndTest",
    "YouTubeEndToEndTest": "the ml shell's build, the models and the chords' sites: "
                           "device-test.sh --models --sites chords YouTubeEndToEndTest",
}


def share(classes: list[str], seconds: dict[str, float | None], jobs: int) -> list[list[str]]:
    """The classes in at most ``jobs`` shares, longest first, each to the share with the least to do (the first of
    those tied); a class with no known time counts as the median of those known. No share is empty."""
    known = [s for s in seconds.values() if s is not None]
    median = statistics.median(known) if known else 0.0
    cost = {name: seconds[name] if seconds.get(name) is not None else median for name in classes}
    order = sorted(classes, key=lambda name: -cost[name])  # stable: ties keep the order given
    shares: list[list[str]] = [[] for _ in range(max(1, min(jobs, len(classes))))]
    loads = [0.0] * len(shares)
    for name in order:
        k = loads.index(min(loads))
        shares[k].append(name)
        loads[k] += cost[name]
    return [s for s in shares if s]


# The pool, as device-test.sh names its locks.
def pool_size() -> int:
    return int(os.environ.get("CARACOLE_EMULATORS") or 3)


def lock_of(port: int) -> Path:
    first = Path(os.environ.get("CARACOLE_EMULATOR_LOCK")
                 or f"{os.environ.get('XDG_RUNTIME_DIR') or '/tmp'}/caracole-emulator.lock")
    return first if port == 5554 else first.with_name(first.name.removesuffix(".lock") + f"-{port}.lock")


def held(port: int) -> bool:
    """Whether another caller holds that emulator's lock (tried, and let go at once)."""
    path = lock_of(port)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        fcntl.flock(lock, fcntl.LOCK_UN)
    return False


def free_emulators() -> int:
    return sum(not held(5554 + 2 * i) for i in range(pool_size()))


def adb_path() -> str:
    found = os.environ.get("ADB") or shutil.which("adb")
    if found:
        return found
    return subprocess.run(["nix", "develop", "./android#emulator", "-c", "sh", "-c", "command -v adb"], cwd=REPO,
                          capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1]


def adb(adb_bin: str, *args: str) -> subprocess.CompletedProcess | None:
    """adb, bounded as device-test.sh bounds its stop's: None when it answers nothing in time."""
    try:
        return subprocess.run([adb_bin, *args], capture_output=True, text=True, stdin=subprocess.DEVNULL,
                              timeout=float(os.environ.get("CARACOLE_ADB_TIMEOUT") or 10))
    except subprocess.TimeoutExpired:
        return None


def say(*words: str) -> None:
    try:
        print(*words, flush=True)
    except (BrokenPipeError, OSError):  # a reader gone: the work goes on, quietly
        pass


class Stop:
    """The first interrupt passed on to every run as a Ctrl-C; the rest ignored while they stop."""

    def __init__(self) -> None:
        self.code = 0
        self.runs: list[subprocess.Popen] = []
        for sig, code in ((signal.SIGINT, 130), (signal.SIGTERM, 143), (signal.SIGHUP, 129)):
            signal.signal(sig, self._on(code))

    def _on(self, code: int):
        def handler(_sig, _frame) -> None:
            if not self.code:
                self.code = code
                self.forward()
        return handler

    def forward(self) -> None:
        """A Ctrl-C to each run still running: its process group, the script and its foreground command."""
        for run in self.runs:
            if run.poll() is None:
                try:
                    os.killpg(run.pid, signal.SIGINT)
                except ProcessLookupError:
                    pass


def wait_all(runs: list[subprocess.Popen]) -> None:
    while any(run.poll() is None for run in runs):
        time.sleep(0.2)


RESULT = re.compile(r"^(PASS|FAIL) (\S+)")
ON = re.compile(r"^device-test\.sh: on (emulator-\d+)")


def results_of(log: Path) -> tuple[dict[str, str], str]:
    """Each class's PASS or FAIL as the run's summary says it, and the emulator it ran on."""
    said: dict[str, str] = {}
    emulator = "an emulator"
    for line in log.read_text(errors="replace").splitlines():
        if m := RESULT.match(line):
            said[m.group(2)] = m.group(1)
        elif m := ON.match(line):
            emulator = m.group(1)
    return said, emulator


def stop_adb(adb_bin: str) -> None:
    """The adb server this script started, once no device is listed and no other caller holds a pool emulator."""
    listed = adb(adb_bin, "devices")
    if listed is None:
        say("device-set.py: left the adb server it started: adb devices got no answer")
        return
    lines = listed.stdout.split("List of devices attached", 1)[-1].splitlines()
    if any(len(line.split()) >= 2 for line in lines):
        say("device-set.py: left the adb server it started: a device is still listed")
        return
    busy = [f"emulator-{5554 + 2 * i}" for i in range(pool_size()) if held(5554 + 2 * i)]
    if busy:
        say(f"device-set.py: left the adb server it started: another caller holds {busy[0]}")
        return
    adb(adb_bin, "kill-server")
    say("device-set.py: stopped the adb server it started (no device left)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="android/scripts/device-set.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--jobs", type=int, default=pool_size(),
                        help="at most this many emulators at once (default: the pool's size, CARACOLE_EMULATORS)")
    parser.add_argument("--out", type=Path, help="the folder for each run's log (default: a new one)")
    parser.add_argument("--list", action="store_true", help="say how the classes would be shared out, and stop")
    parser.add_argument("classes", nargs="*", metavar="CLASS", help="these classes of the set alone")
    args = parser.parse_args(argv)
    for name in args.classes:
        if name not in SET:
            why = f"left out of the set: {LEFT_OUT[name]}" if name in LEFT_OUT else "no class of the set"
            print(f"device-set.py: {name}: {why}", file=sys.stderr)
            return 2
    if args.jobs < 1:
        parser.error("--jobs must be 1 or more")
    classes = args.classes or list(SET)
    free = free_emulators()
    jobs = max(1, min(args.jobs, free))
    shares = share(classes, {name: SET[name][1] for name in classes}, jobs)
    say(f"device-set.py: {len(classes)} classes on {len(shares)} emulator(s) "
        f"({free} of the pool's {pool_size()} free, --jobs {args.jobs})")
    if args.list:
        for k, names in enumerate(shares, 1):
            total = sum(SET[name][1] or 0 for name in names)
            say(f"  job {k} (about {total:.0f} s known): {' '.join(names)}")
        return 0

    stop = Stop()
    started = time.monotonic()
    build = subprocess.Popen(["nix", "develop", "./android", "-c", "gradle", "-p", "android", "assembleDebug",
                              "assembleDebugAndroidTest", "--console=plain", "-q"], cwd=REPO,
                             stdin=subprocess.DEVNULL)
    stop.runs.append(build)
    wait_all([build])
    stop.runs.remove(build)
    if stop.code:
        return stop.code
    if build.returncode != 0:
        say(f"device-set.py: the build failed (exit {build.returncode})")
        return 1

    out = args.out or Path(tempfile.mkdtemp(prefix="caracole-device-set-",
                                            dir=os.environ.get("XDG_RUNTIME_DIR") or None))
    out.mkdir(parents=True, exist_ok=True)
    adb_bin = adb_path()
    first = adb(adb_bin, "devices")
    adb_started = first is not None and "daemon started" in first.stdout + first.stderr
    computers = Path(tempfile.mkdtemp(prefix="caracole-device-set-"))
    logs: list[Path] = []
    try:
        env = {**os.environ, "ADB": adb_bin}
        for k, names in enumerate(shares, 1):
            command = ["bash", str(HERE / "device-test.sh"), "--no-build"]
            if any(SITES in SET[name][0] for name in names):
                command += ["--sites", SITES_SCENARIO]
            command += [f"{name}={computers / name}" if COMPUTER in SET[name][0] else name for name in names]
            if stop.code:
                break
            log = out / f"job-{k}.log"
            logs.append(log)
            with log.open("w") as sink:
                stop.runs.append(subprocess.Popen(command, cwd=REPO, env=env, stdout=sink, stderr=subprocess.STDOUT,
                                                  stdin=subprocess.DEVNULL, start_new_session=True))
            say(f"device-set.py: job {k}: {' '.join(names)} (log: {log})")
        if stop.code:  # one that came while a run was starting
            stop.forward()
        wait_all(stop.runs)
    finally:
        wait_all(stop.runs)
        shutil.rmtree(computers, ignore_errors=True)
        if adb_started:
            stop_adb(adb_bin)

    failed = 0
    say("")
    for log, names in zip(logs, shares):
        said, emulator = results_of(log) if log.exists() else ({}, "no emulator")
        for name in names:
            if said.get(name) == "PASS":
                say(f"PASS {name}")
            else:
                failed += 1
                how = "" if name in said else " (no result: its run ended first)"
                say(f"FAIL {name}{how} on {emulator}, its log: {log}")
    say(f"device-set.py: wall {time.monotonic() - started:.0f} s, {len(classes)} classes on {len(shares)} "
        f"emulator(s), {failed} failed (logs: {out})")
    if stop.code:
        return stop.code
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
