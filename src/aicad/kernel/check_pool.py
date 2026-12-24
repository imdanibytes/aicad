"""Parallel checks: the checks a
run measures (those the check cache does not replay) spread over this process and spawned check workers, each of
which rebuilds the same tree from the build cache and measures its share.

- `Recipe`: how to build the tree again in another process (`project.build_file` sets `RECIPE` around its build;
  `_build` takes it, for its own run alone, when every part was cached).
- `units`: the tasks in the order they are taken, longest first, those that share a reading as one; `plan`: shares
  fixed ahead, the part bodies' (`part_pool`).
- `Pool`: the workers (`kernel.workers`) and their results. Each process, the parent among them, takes the next unit
  no other has (`aicad.board.WorkBoard`). A worker builds with `WORK` set, so `kernel.measure.run_checks` declares
  every check as the parent did and measures the tasks it takes alone (`measure._work`)."""
import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from aicad.board import WorkBoard
# read as `check_pool.<NAME>` by the build and the workers (`aicad.run_context` says what each holds)
from aicad.run_context import check_order as ORDER  # noqa: F401
from aicad.run_context import check_parallel as PARALLEL  # noqa: F401
from aicad.run_context import check_recipe as RECIPE  # noqa: F401
from aicad.run_context import check_split as SPLIT  # noqa: F401
from aicad.run_context import check_work as WORK  # noqa: F401
from aicad.kernel.workers import ENV, Workers, serve

MIN_ENV = "AICAD_CHECK_MIN_SECONDS"  # MIN_PARALLEL's override (tests set 0)
AUTO_MAX = 4  # `auto`'s most processes: each holds its own tree
MIN_PARALLEL = 20.0  # s: the estimated checks to measure below which a run stays serial
STARTUP = 5.0  # s: a worker's planned start (Python, aicad, the warm rebuild), on another core
DEFAULTS = {"Swept": 30.0, "TipOk": 20.0, "StiffnessOk": 20.0, "Reach": 3.0}  # s: a check's estimate by type, never measured
DEFAULT = 0.2  # s: any other type's
SPLIT_MIN = 10.0  # s: a `Swept` estimated at this or more is spread one task per sweep (spec §7)
TIMES = "check-times.json"  # under the project's .aicad: the last seconds of each check, by label


@dataclass(frozen=True)
class Recipe:
    """What `project.build_file` was given, to build the same tree again: the target and root as given, the working
    directory they resolve from, the root's overrides, the profile, the build cache's directory and cap, and the
    check level (`aicad.levels`: a worker measures each check at the form the parent does)."""

    target: str
    root: str | None
    cwd: str
    overrides: dict | None
    profile: object
    cache_dir: str
    max_size: int | None
    level: str
    root_dir: str  # the project root as resolved: its .aicad holds the check times
    only: object = None  # `--only`, `--skip` and whether an unknown name refuses: a worker declares as the parent did
    skip: object = None
    refuse_unknown: bool = True
    call_source: str | None = None  # the line that made the root part (its `_call_source`, which a result may name)
    on: object = None  # `--on`: the parts whose checks run


@dataclass(frozen=True)
class CheckTask:
    """One declaration to measure: the node's index in `run_checks`' walk, its index in that node's declared list,
    and its label (a worker's own declaration must give the same)."""

    node: int
    index: int
    label: str
    part: int | None = None  # a piece of it (`SplitCheck`): sweep `part` of a `Swept`
    key: str | None = None  # its check-cache key in the parent: a worker's own must be the same (the same tree)
    form: object = None  # the form the run measures it at (`aicad.levels`): a held check's is lighter than its level's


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


@dataclass
class SplitCheck:
    """A check measured in pieces (spec §7, C2): a `Swept`'s sweeps, each its own task. `only` set: measure sweep
    `only` alone, into `got`, and stop (`PieceMeasured`); `only` None: the whole check, each sweep in `got` taken as
    measured. `label`: the check's (only its own sweeps are pieces)."""

    label: str
    only: int | None = None
    got: dict = field(default_factory=dict)


class PieceMeasured(BaseException):
    """A piece measured (`SplitCheck.only`): not an error, so no measurer's guard catches it."""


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
    from aicad.structure.frame import usable_cores

    return usable_cores()


def minimum(env: str = MIN_ENV, default: float = MIN_PARALLEL) -> float:
    """The seconds of work below which a run stays serial: `$<env>`, else `default` (the checks'; the part bodies
    pass their own, `part_pool`)."""
    try:
        return float(os.environ.get(env, default))
    except ValueError:
        return default


def estimate(label: str, kind: str, times: dict, default: float | None = None) -> float:
    """A check's seconds: its last measured (`times`, by label), else `default`, else its type's."""
    got = times.get(label)
    if isinstance(got, (int, float)) and not isinstance(got, bool) and got >= 0:
        return float(got)
    return DEFAULTS.get(kind, DEFAULT) if default is None else default


def piece_label(label: str, k: int) -> str:
    """A piece's label in the check times: its check's and its index."""
    return f"{label} #{k}"


def units(costs: list[float], together: list) -> list[list[int]]:
    """The tasks (indices into `costs`) in the order a run's processes take them: longest first, ties in their order.
    `together` (one per task, a key or None): the tasks of one key are one unit, their costs summed, one after
    another in their order (#62: the fluid kit's checks that read one chambers model, made once there)."""
    found: dict = {}
    for i, key in enumerate(together):
        found.setdefault(("task", i) if key is None else ("key", key), []).append(i)
    return sorted(found.values(), key=lambda unit: (-sum(costs[i] for i in unit), unit[0]))


def plan(costs: list[float], processes: int, startup: float | None = None) -> list[list[int]]:
    """The tasks (indices into `costs`) of each process, the parent's first: longest first onto the least loaded,
    each worker loaded with `startup` before its first task (the parent with none); within a share, longest first.
    Ties go to the lower process. `startup` defaults to `STARTUP`."""
    startup = STARTUP if startup is None else startup
    loads = [0.0] + [startup] * (processes - 1)
    shares: list[list[int]] = [[] for _ in range(processes)]
    for (i,) in units(costs, [None] * len(costs)):
        p = min(range(processes), key=lambda p: (loads[p], p))
        shares[p].append(i)
        loads[p] += costs[i]
    return shares


def read_times(root, name: str = TIMES) -> dict:
    """The project's record of seconds by label, `.aicad/<name>` (the checks', else the part bodies', `part_pool`)."""
    try:
        got = json.loads((Path(root) / ".aicad" / name).read_text())
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def time_key(label: str) -> str:
    """A check's key in the times: its label with its part's own name for the path (`fan.head.fan_unit: turns(rotor)`
    is `fan_unit: turns(rotor)`), so a sub-assembly built alone plans by what its whole machine measured, and back."""
    path, sep, name = label.partition(": ")
    return f"{path.rsplit('.', 1)[-1]}{sep}{name}"


def write_times(root, measured: dict, declared: set | None, name: str = TIMES) -> None:
    """`measured` (key -> seconds) laid over the project's record `.aicad/<name>`, less the checks (and their pieces)
    no longer `declared` (keys; None: every one kept) by a part that declares any, another target's kept; written
    atomically; a failed write is ignored."""
    if not measured:
        return
    path = Path(root) / ".aicad" / name
    parts = {k.partition(": ")[0] for k in declared or ()}
    times = {k: v for k, v in read_times(root, name).items() if declared is None
             or k.partition(": ")[0] not in parts or k.rsplit(" #", 1)[0] in declared or k in declared}
    times.update({k: round(v, 3) for k, v in measured.items()})
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp = tempfile.mkstemp(dir=path.parent, prefix=f".{name}.", suffix=".tmp")
        with os.fdopen(fd, "w") as out:
            json.dump(times, out, sort_keys=True)
        os.replace(temp, path)
    except OSError:
        pass


class Pool:
    """The workers of one run (`workers.Workers`), each given the run's tasks and its `board`."""

    def __init__(self, recipe: Recipe, tasks: list[CheckTask], order: list[list[int]], workers: int):
        self.tasks = tasks
        self.workers = Workers("check")
        folder = self.workers.folder  # None: no board to take from, so every task is left to the parent
        self.board = WorkBoard(folder, order if folder is not None else [], [t.label for t in tasks])
        for _ in range(workers):
            self.workers.start("aicad.kernel.check_pool", recipe, (tasks, self.board))

    def collect(self) -> tuple[dict[CheckTask, Done], list[CheckTask]]:
        """`(done, left)`: each worker waited for (it ends itself once no unit is left), its results read; the tasks
        neither it nor the parent finished."""
        done: dict[CheckTask, Done] = {}
        for worker in self.workers.running:
            worker.proc.wait()
            done.update({self.tasks[d.task]: d for d in worker.results()})
        self.workers.close()
        return done, [t for k, t in enumerate(self.tasks) if t not in done and k not in self.board.taken]

    def kill(self) -> None:
        self.workers.close()


if __name__ == "__main__":  # run as `-m`: this file is `__main__`, so the module the kernel reads is imported anew
    from aicad.kernel import check_pool

    serve(check_pool.ORDER)
