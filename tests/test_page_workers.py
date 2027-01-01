"""page_workers.py: pure calls made by a few processes of caracole's own, for a pass that builds many pages."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from functools import partial

import pytest

from caracole import page_workers
from caracole.page_workers import Workers

pytestmark = pytest.mark.slow  # each starts processes


# What the workers are asked for: functions of this module, which they import by its name as they do caracole's.

def whose(label: str) -> tuple[str, int]:
    return label, os.getpid()


def chatty(words: str) -> str:
    print("a library that prints", words)
    os.write(1, b"and one that writes to the descriptor\n")
    return words


def broken(words: str) -> str:
    raise ValueError(words)


def only_in(pid: int) -> int:
    """A call that kills any process but ``pid``, as the kernel does one short of memory."""
    if os.getpid() != pid:
        os.kill(os.getpid(), signal.SIGKILL)
    return os.getpid()


def slow(words: str) -> str:
    time.sleep(0.2)
    return words


def touched(path) -> int:
    path.touch()
    return os.getpid()


def unwritten() -> object:
    """An answer no process can hand to another."""
    return lambda: None


def asked(fn, *args, **kwargs):
    """Work that is one call."""
    return lambda call: call(fn, *args, **kwargs)


def test_calls_are_made_by_processes_of_their_own_and_answered_in_any_order():
    with Workers(2) as workers:
        made = [workers.begin(asked(whose, str(n))) for n in range(12)]
        answers = [work.result() for work in reversed(made)]
    assert [label for label, _ in answers] == [str(n) for n in reversed(range(12))]
    pids = {pid for _, pid in answers}
    assert os.getpid() not in pids and 1 <= len(pids) <= 2


def test_work_goes_on_with_what_its_call_answered_and_says_when_it_is_done():
    with Workers(1) as workers:
        work = workers.begin(lambda call: (call(whose, "page")[0].upper(), os.getpid()))
        assert work.result() == ("PAGE", os.getpid())  # only the call is made elsewhere
        assert work.done()


def test_what_a_call_prints_is_never_taken_for_its_answer():
    with Workers(1) as workers:
        assert [workers.begin(asked(chatty, w)).result() for w in ("one", "two")] == ["one", "two"]


@pytest.mark.parametrize("raises", [broken, partial(broken)], ids=["by-name", "pickled-whole"])
def test_a_call_that_fails_fails_here_with_its_own_traceback(raises):
    with Workers(1) as workers:
        with pytest.raises(ValueError, match="a bug") as failed:
            workers.begin(asked(raises, "a bug")).result()
        assert any(entry.name == "broken" for entry in failed.traceback)  # made here again: the log shows where
        assert workers.begin(asked(whose, "next")).result()[1] != os.getpid()  # and its worker goes on


def test_a_call_no_process_can_be_handed_is_made_here():
    with Workers(1) as workers:
        assert workers.begin(asked(lambda: os.getpid())).result() == os.getpid()  # a function with no name to import
        assert callable(workers.begin(asked(unwritten)).result())
        assert workers.begin(asked(whose, "next")).result()[1] != os.getpid()


def test_a_function_the_worker_cant_import_is_called_here(monkeypatch):
    module = type(sys)("only_here")  # a module of this process alone
    exec("def named(words):\n    return words.upper()", module.__dict__)
    monkeypatch.setitem(sys.modules, "only_here", module)
    with Workers(1) as workers:
        assert workers.begin(asked(module.named, "x" * 100_000)).result() == "X" * 100_000
        assert workers.begin(asked(whose, "next")).result()[1] != os.getpid()  # and its worker reads the next one


def test_the_work_of_a_worker_that_died_is_done_here_and_so_is_the_rest():
    with Workers(1) as workers:
        assert workers.begin(asked(only_in, os.getpid())).result() == os.getpid()
        assert workers.begin(asked(whose, "next")).result()[1] == os.getpid()  # none is started in its place


def test_without_a_python_to_start_everything_is_done_here(monkeypatch):
    monkeypatch.setattr(sys, "executable", "/nowhere/python3")
    with Workers(2) as workers:
        assert [workers.begin(asked(whose, str(n))).result()[1] for n in range(4)] == [os.getpid()] * 4


def test_work_let_go_is_never_begun_and_work_under_way_comes_to_something(tmp_path):
    with Workers(1) as workers:
        begun = workers.begin(asked(slow, "what it came to"))
        waiting = [workers.begin(asked(touched, tmp_path / str(n))) for n in range(5)]
        for work in (*waiting, begun):
            work.let_go()
            work.wait()
        assert begun.there() and begun.result() == "what it came to"
        assert not any(work.there() for work in waiting)
    assert list(tmp_path.iterdir()) == []


def test_work_whose_call_failed_is_not_there():
    with Workers(1) as workers:
        work = workers.begin(asked(broken, "a bug"))
        work.wait()
        assert work.done() and not work.there()


def test_with_no_workers_work_is_done_as_its_result_is_asked_for(tmp_path):
    with Workers(0) as workers:
        work = workers.begin(asked(touched, tmp_path / "page"))
        work.wait()
        assert work.done() and not work.there() and not (tmp_path / "page").exists()
        assert work.result() == os.getpid() and (tmp_path / "page").exists()


def _gone(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    return False


def test_no_worker_outlives_the_pass():
    with Workers(3) as workers:
        pids = {workers.begin(asked(whose, str(n))).result()[1] for n in range(9)}
    assert pids and all(_gone(pid) for pid in pids)


def test_no_worker_outlives_a_process_that_was_killed(tmp_path):
    script = ("import os, signal\n"
              "from caracole.page_workers import Workers\n"
              "workers = Workers(2)\n"
              "pids = {workers.begin(lambda call: call(os.getpid)).result() for _ in range(6)}\n"
              "print(*pids, flush=True)\n"
              "os.kill(os.getpid(), signal.SIGKILL)\n")
    ran = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=60,
                         env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)})
    pids = [int(pid) for pid in ran.stdout.split()]
    assert pids, ran.stderr
    until = time.monotonic() + 10
    while not all(_gone(pid) for pid in pids):
        assert time.monotonic() < until, "a worker stayed"
        time.sleep(0.05)
    assert ran.stderr == ""


def test_a_pass_has_a_worker_a_core_once_it_is_long_and_none_on_one_core(monkeypatch):
    monkeypatch.setattr(page_workers, "cores", lambda: 24)
    assert page_workers.count(page_workers.FEWEST - 1) == 0
    assert page_workers.count(page_workers.FEWEST) == page_workers.MOST
    for cores, workers in ((1, 0), (2, 2), (4, 4), (page_workers.MOST + 1, page_workers.MOST)):
        monkeypatch.setattr(page_workers, "cores", lambda cores=cores: cores)
        assert page_workers.count(1000) == workers, cores
