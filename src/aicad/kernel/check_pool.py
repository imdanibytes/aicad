"""Parallel checks (perf track C, `docs/superpowers/specs/2026-10-27-aicad-parallel-checks-design.md`): the checks a
run measures (those the check cache does not replay) spread over this process and spawned check workers, each of
which rebuilds the same tree from the build cache and measures its share.

- `Recipe`: how to build the tree again in another process (`project.build_file` sets `RECIPE` around its build;
  `_build` takes it, for its own run alone, when every part was cached).
- `plan`: the shares, longest first onto the least loaded process (LPT), the parent first.
- `Pool`: the workers (`python -m aicad.kernel.check_pool`), their results read back from a file each.
- `worker_main`: a worker's side: it builds with `WORK` set, so `kernel.measure.run_checks` declares every check as
  the parent did and measures its tasks alone (`measure._work`), writing each result as it is made.

A worker is spawned, never forked: OCCT's native state does not survive a fork on macOS (`supervise.fork_hazard`).
It ends when its stdin closes, so a parent killed by a timeout takes its workers with it."""
import json
import os
import pickle
import subprocess
import sys
import tempfile
import threading
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path

ENV = "AICAD_CHECK_WORKERS"  # an integer (1: serial), else `auto`
MIN_ENV = "AICAD_CHECK_MIN_SECONDS"  # MIN_PARALLEL's override (tests set 0)
PARENT_ENV = "AICAD_CHECK_PARENT"  # a worker's parent's pid, set by `Pool`
LOG_ENV = "AICAD_CHECK_WORKER_LOG"  # a path: each worker's stderr to <path>.<k> (else discarded), for debugging
AUTO_MAX = 4  # `auto`'s most processes: each holds its own tree
MIN_PARALLEL = 20.0  # s: the estimated checks to measure below which a run stays serial
STARTUP = 5.0  # s: a worker's planned start (Python, aicad, the warm rebuild), on another core
DEFAULTS = {"Swept": 30.0, "TipOk": 20.0, "Reach": 3.0}  # s: a check's estimate by type, never measured
DEFAULT = 0.2  # s: any other type's
TIMES = "check-times.json"  # under the project's .aicad: the last seconds of each check, by label


@dataclass(frozen=True)
class Recipe:
    """What `project.build_file` was given, to build the same tree again: the target and root as given, the working
    directory they resolve from, the root's overrides, the profile, the build cache's directory and cap, and the
    deferred flag."""

    target: str
    root: str | None
    cwd: str
    overrides: dict | None
    profile: object
    cache_dir: str
    max_size: int | None
    deferred: bool
    root_dir: str  # the project root as resolved: its .aicad holds the check times


@dataclass(frozen=True)
class Task:
    """One declaration to measure: the node's index in `run_checks`' walk, its index in that node's declared list,
    and its label (a worker's own declaration must give the same)."""

    node: int
    index: int
    label: str


@dataclass
class Done:
    """A task's outcome from a worker: `entry` (`verdicts.dump_check`'s bytes) or `pickled` (the result, where it has
    no exact JSON form); `reads`, the project files it read; `clean`, no user code ran inside it (`_Watch`)."""

    task: int
    seconds: float
    reads: list
    clean: bool
    entry: bytes | None = None
    pickled: bytes | None = None


RECIPE: ContextVar = ContextVar("aicad_check_recipe", default=None)  # set by build_file, taken by _build
PARALLEL: ContextVar = ContextVar("aicad_check_parallel", default=None)  # the Recipe this run may spread over
WORK: ContextVar = ContextVar("aicad_check_work", default=None)  # in a worker: `(tasks, out file)`


def wanted() -> int:
    """The processes a run may use: `$AICAD_CHECK_WORKERS` (1 or less: serial), else min(AUTO_MAX, the cores)."""
    given = os.environ.get(ENV, "auto").strip().lower()
    if given in ("", "auto"):
        return max(1, min(AUTO_MAX, cores()))
    try:
        return max(1, int(given))
    except ValueError:
        return 1


def cores() -> int:
    from aicad.structure.frame import _cores

    return _cores()


def minimum() -> float:
    try:
        return float(os.environ.get(MIN_ENV, MIN_PARALLEL))
    except ValueError:
        return MIN_PARALLEL


def estimate(label: str, kind: str, times: dict) -> float:
    """A check's seconds: its last measured (`times`, by label), else its type's default."""
    got = times.get(label)
    return float(got) if isinstance(got, (int, float)) and got >= 0 else DEFAULTS.get(kind, DEFAULT)


def plan(costs: list[float], processes: int, startup: float | None = None) -> list[list[int]]:
    """The tasks (indices into `costs`) of each process, the parent's first: longest first onto the least loaded,
    each worker loaded with `startup` before its first task (the parent with none); within a share, longest first.
    Ties go to the lower process. `startup` defaults to `STARTUP`."""
    startup = STARTUP if startup is None else startup
    loads = [0.0] + [startup] * (processes - 1)
    shares: list[list[int]] = [[] for _ in range(processes)]
    for i in sorted(range(len(costs)), key=lambda i: (-costs[i], i)):
        p = min(range(processes), key=lambda p: (loads[p], p))
        shares[p].append(i)
        loads[p] += costs[i]
    return shares


def read_times(root) -> dict:
    try:
        got = json.loads((Path(root) / ".aicad" / TIMES).read_text())
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def write_times(root, measured: dict) -> None:
    """`measured` (label -> seconds) laid over the project's record, written atomically; a failed write is ignored."""
    if not measured:
        return
    path = Path(root) / ".aicad" / TIMES
    times = read_times(root)
    times.update({k: round(v, 3) for k, v in measured.items()})
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp = tempfile.mkstemp(dir=path.parent, prefix=f".{TIMES}.", suffix=".tmp")
        with os.fdopen(fd, "w") as out:
            json.dump(times, out, sort_keys=True)
        os.replace(temp, path)
    except OSError:
        pass


class Pool:
    """The workers of one run: each spawned with the recipe and its tasks, writing its `Done`s to a file of its own
    (never a pipe the parent would have to drain while it measures its own share)."""

    def __init__(self, recipe: Recipe, shares: list[list[Task]]):
        self.workers: list[tuple[subprocess.Popen, Path, list[Task]]] = []
        self._dir = tempfile.mkdtemp(prefix="aicad-checks-")
        env = dict(os.environ)  # BLAS as this process runs it: a reading's rounding is a serial run's
        env[ENV] = "1"  # a worker never spreads again
        env[PARENT_ENV] = str(os.getpid())
        for k, tasks in enumerate(shares):
            out = Path(self._dir) / f"worker-{k}.pickle"
            log = os.environ.get(LOG_ENV)
            err = open(f"{log}.{k}", "wb") if log else subprocess.DEVNULL
            proc = subprocess.Popen([sys.executable, "-m", "aicad.kernel.check_pool"], stdin=subprocess.PIPE,
                                    stdout=subprocess.DEVNULL, stderr=err, env=env, cwd=recipe.cwd)
            if log:
                err.close()
            try:
                pickle.dump((recipe, tasks, str(out)), proc.stdin)
                proc.stdin.flush()  # kept open: the worker ends when it closes
            except (OSError, pickle.PicklingError):
                proc.kill()
            self.workers.append((proc, out, tasks))

    def collect(self) -> tuple[dict[Task, Done], list[Task]]:
        """`(done, left)`: each worker waited for, its file read; the tasks no worker finished."""
        done: dict[Task, Done] = {}
        left: list[Task] = []
        for proc, out, tasks in self.workers:
            proc.wait()  # it ends itself once its share is written; its stdin stays open till then
            try:
                proc.stdin.close()
            except OSError:
                pass
            got = _read(out)
            ok = proc.returncode == 0
            for k, task in enumerate(tasks):
                if ok and k in got:
                    done[task] = got[k]
                else:
                    left.append(task)
        _remove(self._dir)
        return done, left

    def kill(self) -> None:
        for proc, _, _ in self.workers:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        _remove(self._dir)


def _read(out: Path) -> dict[int, Done]:
    """A worker's `Done`s by task (its file: one pickle each, appended as made; a truncated tail is dropped)."""
    got: dict[int, Done] = {}
    try:
        with open(out, "rb") as f:
            while True:
                try:
                    d = pickle.load(f)
                except EOFError:
                    break
                got[d.task] = d
    except (OSError, pickle.UnpicklingError, AttributeError, ValueError):
        pass
    return got


def _remove(path: str) -> None:
    import shutil

    shutil.rmtree(path, ignore_errors=True)


# --- the worker's side ----------------------------------------------------------------------------------------------


@dataclass
class Writer:
    """A worker's out file: each `Done` appended and flushed as it is made."""

    path: str
    _f: object = field(default=None, repr=False)

    def write(self, done: Done) -> None:
        if self._f is None:
            self._f = open(self.path, "wb")
        pickle.dump(done, self._f)
        self._f.flush()

    def close(self) -> None:
        if self._f is not None:
            self._f.close()


def _die_with_parent() -> None:
    """On Linux the kernel kills the worker as its parent dies (PR_SET_PDEATHSIG), even while it spins in native code
    holding the GIL, where `_orphaned`'s thread cannot run; elsewhere `_orphaned` alone ends it."""
    if not sys.platform.startswith("linux"):
        return
    import ctypes
    import signal

    try:
        ctypes.CDLL(None, use_errno=True).prctl(1, signal.SIGKILL)  # PR_SET_PDEATHSIG
    except (OSError, AttributeError):
        return
    if str(os.getppid()) != os.environ.get(PARENT_ENV):  # it died before that: no one will read the results
        os._exit(3)


def _orphaned() -> None:
    """Ends the worker once its stdin closes (the parent finished, or died)."""
    try:
        while sys.stdin.buffer.read(65536):
            pass
    finally:
        os._exit(3)


def worker_main() -> None:
    _die_with_parent()
    recipe, tasks, out = pickle.load(sys.stdin.buffer)
    threading.Thread(target=_orphaned, daemon=True).start()
    from aicad.cache import BuildCache
    from aicad.project import build_file
    from aicad.worker import quiet_fatal_signals

    quiet_fatal_signals()
    writer = Writer(out)
    token = WORK.set((tasks, writer))
    try:
        cache = BuildCache(recipe.cache_dir, max_size=recipe.max_size)
        result = build_file(recipe.target, overrides=recipe.overrides, profile=recipe.profile, root=recipe.root,
                            cache=cache, deferred=recipe.deferred)
        if result.built is None:
            print(result, file=sys.stderr, flush=True)
            os._exit(4)
    except BaseException:  # noqa: BLE001 - any fault of the worker's: the parent measures its share
        import traceback

        traceback.print_exc()
        sys.stderr.flush()
        os._exit(5)
    finally:
        WORK.reset(token)
    print(result, file=sys.stderr, flush=True)
    os._exit(7)  # the build never reached its checks (`measure._work` ends the worker there)


if __name__ == "__main__":  # run as `-m`: this file is `__main__`, so the module the kernel reads is imported anew
    from aicad.kernel.check_pool import worker_main as _main

    _main()
