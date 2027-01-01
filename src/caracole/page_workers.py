"""Pure calls made by a few processes of caracole's own, for a pass that builds many pages (render.py ``render_all``).

A page is a tenth of a second of computing (its chords read in every mode, in every key), which one process does one at
a time whatever its threads. A worker is this same Python started again on this module (``main``), with this process's
import path. It reads a call, a function and its arguments, makes it, and answers what it gave, both pickled, through
its pipes (``_write``, ``_read``); they close as this process ends, however it ends, and it ends with them. It opens no
database, holds no lock and writes nothing: a call is given all it reads, and its answer is all it does.

``Workers(count)`` has that many, each started at its first call; as a context manager, they end with it.
``begin(work)`` does ``work(call)`` in a thread of its own, ``call(fn, *args, **kwargs)`` made by that thread's worker,
and hands back a ``Work``, whose ``result()`` waits for what ``work`` gave. A call its worker can't make is made in this
process, where ``result()`` is asked for it, by doing its ``work`` again: one that raises (so that the error, and its
traceback, is this process's), one that can't be pickled, or one whose worker died or never started, and then every
call that worker would have made. So work is done the same with workers, with fewer or with none (``here``)."""

from __future__ import annotations

import os
import pickle
import subprocess
import sys
import threading
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor, wait
from typing import IO, Any

MOST = 6  # workers a pass has: each comes to hold 200 MB of what it has worked out, and two more save little time
FEWEST = 16  # songs a pass must have for any: fewer are drawn by the time workers have started

Call = Callable[..., Any]  # call(fn, *args, **kwargs): what fn gives


def cores() -> int:
    """The cores this process may use."""
    return getattr(os, "process_cpu_count", os.cpu_count)() or 1  # the first is Python 3.13's


def count(songs: int) -> int:
    """How many workers a pass over ``songs`` songs has: one a core, ``MOST`` at most, as the pass itself mostly waits
    for them; none for fewer than ``FEWEST`` songs, or on one core."""
    return 0 if songs < FEWEST or cores() == 1 else min(MOST, cores())


def here(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """The call made in this process."""
    return fn(*args, **kwargs)


class _Unmade(Exception):
    """A call this thread's worker can't make."""


class Work:
    """Work begun in a thread (``Workers.begin``); with no workers (``future`` None), done as ``result`` is asked for
    it."""

    def __init__(self, work: Callable[[Call], Any], future: Future | None):
        self._work, self._future = work, future

    def done(self) -> bool:
        """Whether ``result`` has no worker to wait for."""
        return self._future is None or self._future.done()

    def wait(self) -> None:
        """Wait until it is ``done``."""
        if self._future is not None and not self._future.cancelled():
            wait([self._future])

    def result(self) -> Any:
        """What the work gave, once it has; done in this thread where its worker couldn't make its call."""
        if self._future is not None:
            try:
                return self._future.result()
            except _Unmade:
                pass  # and out of this handler, so that an error the work raises here is its own alone
        return self._work(here)

    def let_go(self) -> None:
        """Never begin it, if it isn't begun yet."""
        if self._future is not None:
            self._future.cancel()

    def there(self) -> bool:
        """Whether a worker made its call, and ``result`` is only to be taken."""
        return (self._future is not None and self._future.done() and not self._future.cancelled()
                and self._future.exception() is None)


class Workers:
    """``count`` workers, each a process started at its first call, and the thread that hands it its calls; with 0,
    work is done where its ``result`` is asked for."""

    def __init__(self, count: int):
        self._threads = ThreadPoolExecutor(count, thread_name_prefix="caracole-page") if count else None
        self._mine = threading.local()  # each thread's own worker: ``process``, None once it can't be had
        self._started: list[subprocess.Popen] = []

    def begin(self, work: Callable[[Call], Any]) -> Work:
        """Do ``work(call)`` in the next thread free."""
        return Work(work, self._threads.submit(work, self._call) if self._threads is not None else None)

    def __enter__(self) -> Workers:
        return self

    def __exit__(self, *_: Any) -> None:
        """Every process ended: work not begun never is, and work under way is waited for."""
        if self._threads is not None:
            self._threads.shutdown(wait=True, cancel_futures=True)
        for process in self._started:
            for pipe in (process.stdin, process.stdout):
                try:
                    pipe.close()
                except OSError:  # a call half written to a worker that died
                    pass
        for process in self._started:
            process.wait()

    def _call(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """``fn``'s answer, made by this thread's worker."""
        try:
            call = pickle.dumps((fn, args, kwargs), pickle.HIGHEST_PROTOCOL)
        except Exception as e:  # a function with no name to import it by, an argument that can't be written down
            raise _Unmade from e
        if not hasattr(self._mine, "process"):
            self._mine.process = self._start()
        process = self._mine.process
        if process is None:
            raise _Unmade
        try:
            _write(process.stdin, call)
            made, answer = pickle.loads(_read(process.stdout))
        except (OSError, EOFError) as e:  # it died
            self._mine.process = None
            raise _Unmade from e
        if not made:
            raise _Unmade
        return answer

    def _start(self) -> subprocess.Popen | None:
        """This thread's worker, started; None when it can't be."""
        try:
            process = subprocess.Popen(
                [sys.executable, "-P", "-c", "from caracole.page_workers import main; main()"],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                process_group=0,  # Ctrl-C at the terminal is the pass's to hear: it closes the pipes
                env={**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, sys.path))})
        except (OSError, ValueError):
            return None
        self._started.append(process)
        return process


def _write(pipe: IO[bytes], message: bytes) -> None:
    """Send a message whole: its length, then itself."""
    pipe.write(len(message).to_bytes(8, "big") + message)
    pipe.flush()


def _read(pipe: IO[bytes]) -> bytes:
    """The next message; EOFError once the other end is closed, in the middle of one too."""
    size = pipe.read(8)
    message = pipe.read(int.from_bytes(size, "big")) if len(size) == 8 else b""
    if len(size) < 8 or len(message) < int.from_bytes(size, "big"):
        raise EOFError
    return message


def main() -> None:
    """A worker: each call read is made and answered, until the pipes close."""
    import gc

    gc.disable()  # a page's making leaves no cycles, and looking for them took a sixth of its time
    calls, answers = sys.stdin.buffer, open(os.dup(1), "wb")
    os.dup2(2, 1)  # what a call prints goes to the log, never among the answers
    try:
        while True:
            call = _read(calls)
            try:
                fn, args, kwargs = pickle.loads(call)
                answer = pickle.dumps((True, fn(*args, **kwargs)), pickle.HIGHEST_PROTOCOL)
            except Exception:  # the pass makes it again, and says why
                answer = pickle.dumps((False, None))
            _write(answers, answer)
    except (EOFError, OSError):  # the pass is over
        sys.stdout.flush()
        os._exit(0)  # at once: giving back all it remembers, piece by piece, takes a quarter of a second
