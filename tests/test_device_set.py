"""android/scripts/device-set.py: the app's device set, declared once and run over the pool of emulators, against the
stand-ins of test_device_scripts.py (no device, emulator or Gradle is reached)."""

from __future__ import annotations

import fcntl
import importlib.util
import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from test_device_scripts import SCRIPTS, Rig, alive, computers, left_running, until

APP_TESTS = SCRIPTS.parent / "app" / "src"
NS = "io.github.danielhp95.caracole"


def load():
    spec = importlib.util.spec_from_file_location("device_set", SCRIPTS / "device-set.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["device_set"] = module
    spec.loader.exec_module(module)
    return module


device_set = load()


# The set, as data


def test_every_class_of_the_apps_device_tests_is_in_the_set_or_left_out_with_its_reason():
    found = {path.stem for folder in ("androidTest", "androidTestMl")
             for path in (APP_TESTS / folder).rglob("*Test.kt")}
    named = set(device_set.SET) | set(device_set.LEFT_OUT)
    assert sorted(found - named) == [], "a device test neither in device-set.py's SET nor in its LEFT_OUT"
    assert sorted(named - found) == [], "named in device-set.py, but no such class"
    assert set(device_set.SET).isdisjoint(device_set.LEFT_OUT)
    assert all(reason.strip() for reason in device_set.LEFT_OUT.values())
    ml_only = {path.stem for path in (APP_TESTS / "androidTestMl").rglob("*Test.kt")}
    assert ml_only <= set(device_set.LEFT_OUT), "the set runs in the default shell's build: :ml's classes aren't in it"


def test_each_class_needs_only_what_the_runner_knows():
    for name, (needs, seconds) in device_set.SET.items():
        assert set(needs) <= {device_set.COMPUTER, device_set.SITES}, name
        assert seconds is None or seconds >= 0, name


# The sharing-out


def test_the_classes_are_shared_out_longest_first_to_the_least_loaded_emulator():
    seconds = {"A": 10, "B": 9, "C": 8, "D": 1}
    assert device_set.share(["D", "C", "B", "A"], seconds, 2) == [["A", "D"], ["B", "C"]]


def test_one_emulator_takes_every_class_longest_first():
    assert device_set.share(["B", "A", "C"], {"A": 3, "B": 2, "C": 1}, 1) == [["A", "B", "C"]]


def test_a_class_with_no_known_duration_counts_as_the_median():
    # The median of 100, 40 and 10 is 40: X goes beside the 40, the lighter one, never beside the 100.
    assert device_set.share(["A", "B", "C", "X"], {"A": 100, "B": 40, "C": 10, "X": None}, 2) == [
        ["A"], ["B", "X", "C"]]


def test_no_emulator_is_given_nothing():
    assert device_set.share(["A", "B"], {"A": 1, "B": 1}, 3) == [["A"], ["B"]]


# The run, over the stand-ins


@pytest.fixture
def pool_rig(tmp_path):
    """Three emulators, a stand-in `python` for the computers and the fake sites (an HTTP answer to any request)."""
    made = Rig(tmp_path)
    tool = made.bin / "python"
    tool.write_text(f"#!{sys.executable}\n{SERVER}", encoding="utf-8")
    tool.chmod(0o755)
    yield made
    for pids in computers(made).values():
        for pid in pids:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
    made.close()


# `python -m … serve [SCENARIO] DIR-or-SCENARIO PORT …`: a parent that waits for a child answering HTTP on
# 127.0.0.1:PORT, its pids and argv in computers/<port>.json (the fake sites' too).
SERVER = r'''
import json, os, socket, sys
from pathlib import Path
here = Path(__file__).resolve().parent
argv = sys.argv[1:]
port = int(argv[argv.index("serve") + 2])
(here / "computers").mkdir(exist_ok=True)
child = os.fork()
if child:
    (here / "computers" / f"{port}.json").write_text(json.dumps({"pid": os.getpid(), "child": child, "argv": argv}))
    os.waitpid(child, 0)
    sys.exit(0)
s = socket.create_server(("127.0.0.1", port))
while True:
    c, _ = s.accept()
    try:
        c.recv(1024)
        c.sendall(b"HTTP/1.0 200 OK\r\nContent-Length: 0\r\n\r\n")
    finally:
        c.close()
'''


def run_set(rig: Rig, *args: str, **env: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(rig.android / "scripts" / "device-set.py"), *args],
                          env=rig.env(CARACOLE_EMULATORS="3", TMPDIR=str(tmp_of(rig)), **env), capture_output=True,
                          text=True, timeout=300)


def tmp_of(rig: Rig) -> Path:
    tmp = rig.tmp / "tmp"
    tmp.mkdir(exist_ok=True)
    return tmp


def instrumented(rig: Rig) -> dict[str, str]:
    """Each class instrumented, and the emulator it ran on."""
    out = {}
    for call in rig.calls("adb"):
        if call[2:5] == ["shell", "am", "instrument"]:
            name = call[call.index("class") + 1].removeprefix(NS + ".")
            assert name not in out, f"{name} ran twice"
            out[name] = call[1]
    return out


SMALL = ["SyncSheetTest", "PhoneEndToEndTest", "PullToSyncDeviceTest", "LookupOnDeviceTest", "NoSitesTest",
         "BackupsTest"]


def test_the_set_is_built_once_and_run_over_three_emulators_each_class_once(pool_rig):
    rig = pool_rig
    done = run_set(rig, "--out", str(rig.tmp / "out"))
    assert done.returncode == 0, done.stdout + done.stderr
    gradle = [call for call in rig.calls("nix") if "gradle" in call]
    assert len(gradle) == 1 and "assembleDebug" in gradle[0] and "assembleDebugAndroidTest" in gradle[0], gradle
    ran = instrumented(rig)
    assert sorted(ran) == sorted(device_set.SET)
    assert set(ran.values()) == {"emulator-5554", "emulator-5556", "emulator-5558"}
    for name in device_set.SET:
        assert f"PASS {name}" in done.stdout, name
    assert "wall" in done.stdout
    assert rig.emulators() == {}, "every emulator it started is stopped"
    assert left_running(computers(rig)) == {}, "every computer and the fake sites stopped"
    assert list(tmp_of(rig).iterdir()) == [], "the computers' folders are gone"
    assert not rig.server, "the adb server it started is stopped"
    assert rig.calls("adb").count(["kill-server"]) == 1


def test_a_class_gets_a_computer_of_its_own_and_the_fake_sites_only_where_it_needs_them(pool_rig):
    rig = pool_rig
    done = run_set(rig, "--jobs", "1", "--out", str(rig.tmp / "out"), *SMALL)
    assert done.returncode == 0, done.stdout + done.stderr
    calls = [call for call in rig.calls("adb") if call[2:5] == ["shell", "am", "instrument"]]
    by_name = {call[call.index("class") + 1].removeprefix(NS + "."): call for call in calls}
    servers = {call[call.index("server") + 1] for name, call in by_name.items() if "server" in call}
    for name in SMALL:
        needs = device_set.SET[name][0]
        assert ("server" in by_name[name]) == (device_set.COMPUTER in needs), name
    assert len(servers) == 3, "each its own computer"
    assert any("sites" in call for call in calls), "the fake sites, as LookupOnDeviceTest needs them"


def test_one_job_is_one_emulator_and_no_sites_server_without_a_class_that_needs_it(pool_rig):
    rig = pool_rig
    done = run_set(rig, "--jobs", "1", "--out", str(rig.tmp / "out"), "NoSitesTest", "BackupsTest")
    assert done.returncode == 0, done.stdout + done.stderr
    assert set(instrumented(rig).values()) == {"emulator-5554"}
    assert computers(rig) == {}, "no computer, no fake sites"


def test_a_failing_class_fails_the_run_and_says_which_log_holds_it(pool_rig):
    rig = pool_rig
    out = rig.tmp / "out"
    done = run_set(rig, "--out", str(out), *SMALL, FAKE_FAIL_CLASS="BackupsTest")
    assert done.returncode == 1, done.stdout + done.stderr
    line = next(line for line in done.stdout.splitlines() if line.startswith("FAIL BackupsTest"))
    log = Path(line.split("its log: ", 1)[1])
    assert log.parent == out and "FAILURES!!!" in log.read_text()
    assert "PASS NoSitesTest" in done.stdout
    assert rig.emulators() == {}


def test_only_the_free_emulators_of_the_pool_are_used_and_another_callers_never_taken(pool_rig):
    rig = pool_rig
    lock = rig.lock.parent / "caracole-emulator-5556.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    with open(lock, "w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        done = run_set(rig, "--out", str(rig.tmp / "out"), *SMALL)
    assert done.returncode == 0, done.stdout + done.stderr
    assert set(instrumented(rig).values()) == {"emulator-5554", "emulator-5558"}
    assert not any(call[-1:] == ["5556"] for call in rig.calls("emulator"))
    assert "2 emulator(s)" in done.stdout


def test_list_shows_the_plan_and_runs_nothing(pool_rig):
    rig = pool_rig
    done = run_set(rig, "--list")
    assert done.returncode == 0, done.stderr
    for name in device_set.SET:
        assert name in done.stdout
    assert rig.calls() == []


def test_an_unknown_class_is_refused_before_anything_runs(pool_rig):
    rig = pool_rig
    done = run_set(rig, "NoSuchTest")
    assert done.returncode == 2
    assert "NoSuchTest" in done.stderr
    assert rig.calls() == []


@pytest.mark.parametrize("sig", [signal.SIGINT, signal.SIGTERM])
def test_an_interrupt_leaves_nothing_running(pool_rig, sig):
    rig = pool_rig
    proc = subprocess.Popen([sys.executable, str(rig.android / "scripts" / "device-set.py"), "--out",
                             str(rig.tmp / "out"), *SMALL],
                            env=rig.env(CARACOLE_EMULATORS="3", TMPDIR=str(tmp_of(rig)), FAKE_INSTRUMENT="hang"),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        until(lambda: len(rig.emulators()) == 3 and (rig.bin / "instrumenting").exists(), timeout=120)
        started = computers(rig)
        os.kill(proc.pid, sig)  # the runner alone: it stops its workers
        out, err = proc.communicate(timeout=120)
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
    assert proc.returncode != 0
    assert rig.emulators() == {}, out + err
    assert started and left_running(started) == {}, out + err
    assert list(tmp_of(rig).iterdir()) == [], "the computers' folders are gone"
    assert not rig.server, "the adb server it started is stopped"
    assert not [pid for pid in worker_pids(rig) if alive(pid)], "no worker left"


def worker_pids(rig: Rig) -> list[int]:
    out = []
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit():
            continue
        try:
            cmdline = (proc / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue
        if any(str(rig.android).encode() in word for word in cmdline):
            out.append(int(proc.name))
    return out
