"""Parallel part bodies: on a cold build, the parts whose bodies the build cache lacks are spread over spawned part
workers, each of which records the same tree and builds its share of the bodies into the cache, while the parent
evaluates the tree as before. When the parent reaches a part a worker took, it waits for that worker to finish it and
loads it from the cache; a part a worker could not finish (it failed, its key differs, its body did not store) the
parent builds itself, as a serial build would.

- `start`: the plan, made before `evaluate` (`_build`), from the recorded tree: each part body the cache lacks, keyed
  as `evaluate._cached_body` keys it, one per key, its cost its last measured seconds (`TIMES`, by path) or its
  features' default (`DEFAULTS`); the heaviest onto the workers by `check_pool.plan`, the parent's own share built
  into the cache while they build theirs (`Fetch.build_own`). None (serial) under `MIN_PARALLEL` seconds of
  bodies, or with one process.
- `Fetch.wait` and `Fetch.claim`: the parent's side, read in `_cached_body`.
- `worker_main`: a worker's side: `build_file` with `ORDER` set; `_build` hands the recorded tree to `work`, which
  builds each task's body (`evaluate._cached_body` stores it) and writes a `Done` for it, then ends.

What a worker builds is what the parent would: a part's own body reads nothing but the part (`_own_body`), and its
cache key covers its sources, params, profile and kit sources, so a body loaded from a worker's entry is the one a
warm build loads. The results' hits and misses are the serial build's (a part a worker built is still a miss).

A worker is spawned, never forked (`check_pool`'s reasons), and ends when its stdin closes; the spread follows the
check workers' setting (`AICAD_CHECK_WORKERS`, `auto` up to `check_pool.AUTO_MAX`)."""
import json
import os
import pickle
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from aicad.kernel import check_pool

# read as `part_pool.<NAME>` by the build and the workers (`aicad.run_context` says what each holds)
from aicad.run_context import part_order as ORDER  # noqa: F401
from aicad.run_context import part_pending as PENDING  # noqa: F401
from aicad.run_context import part_timed as TIMED  # noqa: F401
from aicad.run_context import part_work as WORK  # noqa: F401

MIN_ENV = "AICAD_PART_MIN_SECONDS"  # MIN_PARALLEL's override (tests set 0)
MIN_PARALLEL = 30.0  # s: the estimated bodies to build below which a build stays serial
DEFAULTS = {"Grow": 120.0}  # s: a part's estimate by its slowest feature's type, never measured
DEFAULT = 0.3  # s: any other part's
TIMES = "part-times.json"  # under the project's .aicad: the last seconds of each part body built, by path
POLL = 0.05  # s: how often the parent reads a worker's file while it waits


@dataclass(frozen=True)
class PartTask:
    """One body to build: its part's `path` (the first part with that key in the tree's order) and its `key`."""

    path: str
    key: str


@dataclass(frozen=True)
class Done:
    """A task's outcome from a worker: its key and path, stored in the cache (`ok`) or not, and the seconds it took."""

    key: str
    path: str
    ok: bool
    seconds: float


def minimum() -> float:
    try:
        return float(os.environ.get(MIN_ENV, MIN_PARALLEL))
    except ValueError:
        return MIN_PARALLEL


def estimate(part, times: dict) -> float:
    """A body's seconds: its last measured (`times`, by path), else its slowest feature type's default."""
    got = times.get(part.path)
    if isinstance(got, (int, float)) and not isinstance(got, bool) and got >= 0:
        return float(got)
    return max((DEFAULTS.get(type(f).__name__, DEFAULT) for f in part.features), default=DEFAULT)


def read_times(root) -> dict:
    try:
        got = json.loads((Path(root) / ".aicad" / TIMES).read_text())
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def write_times(root, measured: dict) -> None:
    """`measured` (path -> seconds) laid over the project's record, written atomically; a failed write is ignored."""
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


def _walk(part):
    yield part
    for child in part.children.values():
        yield from _walk(child)


def _keyed(part, cache, memo: dict) -> str | None:
    """`part`'s cache key as `evaluate._cached_body` reads it, or None where it would not cache the part."""
    from aicad.profile import active_profile

    recorded = part.__dict__.get("_profile")
    if part.inputs_changed() or recorded != active_profile() or cache.unkeyable(part, memo) is not None:
        return None
    return cache.key(part, recorded, memo)


def missing(root_part, cache) -> list:
    """`[(part, key)]`: the bodies of the recorded tree under `root_part` that the cache lacks, one per key, in the
    tree's order (an assembly's own body is its datums alone: never spread)."""
    from aicad.core.part import Assembly

    memo: dict = {}
    seen: set = set()
    out = []
    for part in _walk(root_part):
        if isinstance(part, Assembly) or not part.features:
            continue
        key = _keyed(part, cache, memo)
        if key is None or key in seen:
            continue
        seen.add(key)
        if not cache.has(key):
            out.append((part, key))
    return out


def plan(costs: list, processes: int) -> list:
    """The bodies (indices into `costs`) of each process, the parent's first (`check_pool.plan`)."""
    return check_pool.plan(costs, processes)


def start(root_part, cache, recipe) -> "Fetch | None":
    """The workers of this build's cold bodies, started, and then the parent's own share built into the cache,
    heaviest first (None: serial, as for a build with no recipe, one process wanted, or bodies estimated under the
    minimum)."""
    if recipe is None or cache is None or getattr(cache, "dir", None) is None:
        return None
    processes = check_pool.wanted()
    if processes < 2:
        return None
    todo = missing(root_part, cache)
    times = read_times(recipe.root_dir)
    costs = [estimate(part, times) for part, _ in todo]
    if sum(costs) < minimum():
        return None
    shares = plan(costs, processes)
    tasks = [[PartTask(todo[i][0].path, todo[i][1]) for i in share] for share in shares[1:]]
    tasks = [share for share in tasks if share]
    if not tasks:
        return None
    fetch = Fetch(recipe, tasks)
    fetch.build_own([todo[i] for i in shares[0]], cache)
    return fetch


class Fetch:
    """The workers of one build, each spawned with the recipe and its tasks and writing a `Done` per task to a file of
    its own; `wait` reads them as the parent needs them."""

    def __init__(self, recipe, shares: list[list[PartTask]]):
        self.workers: list = []  # [process, out file, its keys, the read offset]
        self.owner: dict = {}  # key -> its worker's index
        self.done: dict = {}  # key -> Done
        self.own: dict = {}  # key -> True: the parent built it ahead (`build_own`), till `evaluate` `claim`s it
        self._built: list = []  # (path, seconds) of each body the parent built ahead
        self._claimed: set = set()  # the workers' keys `evaluate` has met
        self._dir = None
        try:
            self._dir = tempfile.mkdtemp(prefix="aicad-parts-")
        except OSError:
            return
        env = dict(os.environ)
        env[check_pool.ENV] = "1"  # a worker never spreads again
        env[check_pool.PARENT_ENV] = str(os.getpid())
        for k, tasks in enumerate(shares):
            out = Path(self._dir) / f"worker-{k}.pickle"
            log = os.environ.get(check_pool.LOG_ENV)
            proc = None
            try:
                with open(f"{log}.parts.{k}", "wb") if log else open(os.devnull, "wb") as err:
                    proc = subprocess.Popen([sys.executable, "-m", "aicad.kernel.part_pool"], stdin=subprocess.PIPE,
                                            stdout=subprocess.DEVNULL, stderr=err, env=env, cwd=recipe.cwd)
                pickle.dump((recipe, tasks, str(out)), proc.stdin)
                proc.stdin.flush()  # kept open: the worker ends when it closes
            except Exception:  # builtin-ok: no worker (no process, a recipe that does not pickle): the parent's
                if proc is not None:
                    check_pool._end(proc)
                continue
            index = len(self.workers)
            self.workers.append([proc, out, {t.key for t in tasks}, 0])
            self.owner.update({t.key: index for t in tasks})

    def build_own(self, todo: list, cache) -> None:
        """The parent's share (`[(part, key)]`) built into the cache while the workers build theirs, so the parent's
        `evaluate` finds them as it finds the workers'. A body that fails is left to `evaluate`, which builds it again
        and reports it where a serial build would."""
        from aicad.kernel.evaluate import _cached_body

        memo: dict = {}
        for part, _ in todo:
            started = time.process_time()
            try:
                _, used = _cached_body(part, cache, None, memo)  # the key it stored under: `evaluate`'s
            except Exception:  # builtin-ok: a modelling error, or a bug: `evaluate` meets it again and reports it
                continue
            if used is not None and cache.has(used):
                self.own[used] = True
                self._built.append((part.path, time.process_time() - started))

    def claim(self, key: str) -> bool:
        """`key`'s body is built ahead for this build, by the parent (`build_own`) or a worker (one that may have
        stored it before `evaluate` reached it), and this is its first part to load it: a miss."""
        if self.own.pop(key, None) is not None:
            return True
        if key in self.owner and key not in self._claimed:
            self._claimed.add(key)
            return True
        return False

    def waits(self, key: str) -> bool:
        """A worker took `key`'s body."""
        return key in self.owner

    def wait(self, key: str) -> bool:
        """Wait for the worker that took `key` to finish it: whether it stored it (False: the parent builds it)."""
        if key in self.done:
            return self.done[key].ok
        worker = self.workers[self.owner[key]]
        while True:
            ended = worker[0].poll() is not None  # read after: a worker that ended has written all it will
            self._read(worker)
            if key in self.done:
                return self.done[key].ok
            if ended:
                return False
            time.sleep(POLL)

    def _read(self, worker: list) -> None:
        try:
            with open(worker[1], "rb") as f:
                f.seek(worker[3])
                while True:
                    at = f.tell()
                    try:
                        d = pickle.load(f)
                    except (EOFError, pickle.UnpicklingError, ValueError):  # the end, or a record half written
                        f.seek(at)
                        break
                    self.done[d.key] = d
                worker[3] = f.tell()
        except OSError:
            pass

    def seconds(self) -> dict:
        """path -> the seconds each body built ahead took, by a worker or by the parent."""
        return {**{d.path: d.seconds for d in self.done.values() if d.ok}, **dict(self._built)}

    def finish(self) -> None:
        """End every worker (one still building a body the parent no longer needs: it stopped at an error)."""
        for proc, *_ in self.workers:
            check_pool._end(proc)
        if self._dir is not None:
            import shutil

            shutil.rmtree(self._dir, ignore_errors=True)


# --- the worker's side ----------------------------------------------------------------------------------------------


def work(root_part, cache, tasks: list, writer) -> None:
    """A worker's share: each task's part found by its path in the recorded tree, keyed as the parent keyed it (else
    another tree than the parent's: left to the parent), its body built and stored (`_cached_body`), and a `Done`
    written; then the worker ends."""
    from aicad.kernel.evaluate import _cached_body

    parts = {p.path: p for p in _walk(root_part)}
    memo: dict = {}
    for task in tasks:
        part = parts.get(task.path)
        if part is None or _keyed(part, cache, memo) != task.key:
            writer.write(Done(task.key, task.path, False, 0.0))
            continue
        started = time.process_time()
        try:
            _cached_body(part, cache, None, memo)
            ok = cache.has(task.key)
        except Exception:  # builtin-ok: a modelling error, or a bug: the parent builds it, and reports it as its own
            ok = False
        writer.write(Done(task.key, task.path, ok, time.process_time() - started))
    writer.close()
    os._exit(0)


def worker_main() -> None:
    check_pool._die_with_parent()
    recipe, tasks, out = pickle.load(sys.stdin.buffer)
    threading.Thread(target=check_pool._orphaned, daemon=True).start()
    from aicad.cache import BuildCache
    from aicad.project import build_file
    from aicad.worker import quiet_fatal_signals

    quiet_fatal_signals()
    writer = check_pool.Writer(out)
    token = ORDER.set((tasks, writer, recipe.call_source))
    try:
        cache = BuildCache(recipe.cache_dir, max_size=recipe.max_size)
        result = build_file(recipe.target, overrides=recipe.overrides, profile=recipe.profile, root=recipe.root,
                            cache=cache, level=recipe.level, only=recipe.only, skip=recipe.skip,
                            refuse_unknown=recipe.refuse_unknown, on=recipe.on)
        print(result, file=sys.stderr, flush=True)
    except BaseException:  # noqa: BLE001 - any fault of the worker's: the parent builds its share
        import traceback

        traceback.print_exc()
        sys.stderr.flush()
        os._exit(5)
    os._exit(7)  # the build never reached its bodies (`work` ends the worker there)


if __name__ == "__main__":  # run as `-m`: this file is `__main__`, so the module the build reads is imported anew
    from aicad.kernel.part_pool import worker_main as _main

    _main()
