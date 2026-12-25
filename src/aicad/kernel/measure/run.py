"""The check runner (`aicad.kernel.measure`): `run_checks` calls `checks()` on every part of an evaluated tree,
declares and spreads the declarations (over the check pool when it runs), measures each through its `run_*` function
(`aicad.checks`' `Measured`), and keeps each part's errors to its own results."""

import dataclasses
import functools
import time
from collections.abc import Callable
from dataclasses import dataclass

from OCP.BRepExtrema import BRepExtrema_DistShapeShape

from aicad.analysis.cases import in_cases
from aicad.analysis.kernel.compose import solve
from aicad.analysis.kernel.stored import facet_store_for
from aicad.analysis.kits import read_through, requested
from aicad.check_run import Above, CheckRun, covering, current, memo, running, solved_near
from aicad.checks import (_CHECKING, FAIL, PASS, Check, CheckResult, Declaration, Fits, MaxOverhang, MinWall,
                          NoInterference, PartDistance, Refused, RigidSweep, Smooth, StackCheck, Swept, ThreadsMate,
                          short_name)
from aicad.core.foretold import Foretold
from aicad.core.graph import EncapsulationError, ModelError
from aicad.timing import span
from aicad.core.part import Assembly, Part, PartPattern, _stage
from aicad.core.units import Bound, mm
from aicad.kit import finders, function
from aicad.levels import DEFAULT, Level, above as forms_above, form_at, lowest, parse
from aicad.errors import AicadError, _text
from aicad.kernel.evaluate import Built
from aicad.kernel.units import rel, resolve
from aicad.kernel.mass import MassReader, nodes as _walk
from aicad.profile import Profile, active_profile
from aicad.run_context import facet_doubts, facet_inputs
from aicad.kernel.measure.base import (aicad_errors_only, local_text, OnError, _own_message,
                                       placed_bodies, check_result, unit_of)
from aicad.kernel.measure.distance import _part_distance, _xyz, solution_pairs
from aicad.kernel.measure.static import _fits, _max_overhang, _min_wall, _no_interference, _smooth, _stack_check
from aicad.kernel.measure.grid import _rigid_sweep, _swept
from aicad.traits import capable


def _held_flat(declared) -> None:
    """The parts `declared`'s checks hold flat (`Declaration.held_flat`: the boards `wood.movement_ok` names), added
    to the run's `flat` (when it keeps one)."""
    flat = memo("flat")
    if flat is not None:
        flat += [part for d in declared if isinstance(d, Declaration) for part in d.held_flat()]
    ported = memo("ported")  # the ports the checks read, which `unused-port` then counts used
    if ported is not None:
        ported += [p for d in declared if isinstance(d, Declaration) for p in d.ports_read()]


def run_checks(built: Built, profile: Profile, on_error: OnError = aicad_errors_only,
               select: Callable[[list[str], list], Callable[..., bool]] | None = None, store=None,
               level=DEFAULT, named: Callable[[str], bool] | None = None,
               above: list | None = None, overlap_checks: list | None = None, flat: list | None = None,
               mates: list | None = None, fail_fast: bool = False, stopped: list | None = None,
               ported: list | None = None) -> list[CheckResult]:
    """Every part's `checks()`, parent before children, in tree order. The
    checks of one run share their measured units (`unit_of`).

    `select` (a build's `--only`/`--skip`/`--on`, `aicad._build._verdicts`):
    every part's `checks()` declares first, then `select` is called once with
    the names of all the declared checks, in order, their functions
    (`Declaration.function`, None for none), their checking parts' paths and
    whether the run's level has a form of each, and returns which run (by
    name, function and path);
    the others are not measured. It may raise to refuse them all (none runs).
    A failed `checks()` is reported whatever it keeps.

    With `store` (an `aicad.check_cache.CheckStore`) a check whose key it holds
    is replayed, and every other keyed one is stored as it is measured: a check
    `select` keeps is keyed as in a full run (every check is still declared).

    Check levels (`aicad.levels`): the run is at `level` (fast, medium or
    heavy), and measures each check at its heaviest form at or below it
    (`form_at`); a declaration with none there is declared and not run, unless
    `named(label)` (`CheckFilter.names`: `--only build_order`) names it or the
    function that declared it, which runs it at its lightest form. Each form of
    a kept check that a heavier level would measure is added to `above` (when
    given), a `check_run.Above` with its keys. Every assembly with more than
    one child that is not a cable and no `build_order` of its own declares a
    default one (the plan's Decision 3), heavy alone like any.

    `overlap_checks` (when given) is where its `no_interference` and `threads_mate` declarations are added, declared
    whether run or not (`parts-overlap` reads its findings again by them, `kernel.overlaps.measured_by_checks`); `mates` (when given) the pairs its `threads_mate` checks measure (their
    `thread-engagement` is theirs), likewise; `flat` (when given) the boards its `wood.movement_ok` checks name (held flat:
    `aicad.kits.wood.kernel.wood_lints.held_flat`), likewise; `ported` (when given) the ports its checks read
    (`Declaration.ports_read`: an event's point and plane), which `unused-port` then counts used, likewise. The run's
    memos are one `aicad.check_run.CheckRun`.

    `fail_fast` (`aicad build --fail-fast`, #62): the checks to measure run cheapest first (their last measured
    seconds, `check_pool.estimate`), the short ones in this process one by one, and stop at the first that fails (a
    replayed failure stops them before any is measured); the long ones left (`check_pool.SPLIT_MIN` or more) then
    spread as usual, those most likely to refuse first (`Declaration.refuses_first`: the build orders, #18) and the
    rest only once they passed. Where it stops, `(label, not_run)` is added to `stopped` (when given): the failed check's label
    and how many checks it left unmeasured, which are not in the results."""
    # one run's memos (`aicad.check_run`), and what it reports back: the forms above its level, the overlap checks
    # P4: the facet store beside the check cache (`.aicad/facets`), its views keyed by the check cache's identities
    facets = None if store is None else facet_store_for(store.cache, store.facet_base,
                                                        functools.partial(type(store.ids), profile=profile))
    level = parse(level)
    check_run = CheckRun(mass=MassReader(built, profile), level=str(level), named=named, above=above,
                         overlap_checks=overlap_checks, mates=mates, flat=flat, facets=facets, ported=ported)
    run = check_run
    from aicad.kernel import check_pool

    work, parallel = check_pool.WORK.get(), check_pool.PARALLEL.get()
    # taken by this run alone: a build inside a check measures serially, in this process
    tokens = check_pool.WORK.set(None), check_pool.PARALLEL.set(None)
    try:
        return _run_checks(built, profile, on_error, select, store, check_run, run, work, parallel, fail_fast,
                           stopped)
    finally:
        check_pool.WORK.reset(tokens[0])
        check_pool.PARALLEL.reset(tokens[1])
        if facets is not None:
            facets.after_run()


def _run_checks(built: Built, profile: Profile, on_error: OnError, select, store, check_run: CheckRun, run,
                work, parallel, fail_fast: bool = False, stopped: list | None = None) -> list[CheckResult]:
    fail_fast = fail_fast and work is None  # a check worker measures its share whole
    with running(check_run):
        declared = _with_cases([(node, *_declared(node, on_error)) for node in _walk(built)], on_error)
        for d in (d for _, (found, _), _ in declared for d in found if isinstance(d, Declaration)):
            for part, sizing in d.meshes():
                check_run.meshes.setdefault(part.path, []).append(sizing)
        # each check's function beside its name (`--only tip_ok` keeps `tip_ok(..., name="wood")`)
        # and the checking part's path (`--on engine.lubrication` keeps the checks declared there and below)
        wants = None if select is None else select([label for _, _, labels in declared for label in labels],
                                                   [d.function for _, (found, _), _ in declared for d in found],
                                                   [n.part.path for n, (found, _), _ in declared for _ in found],
                                                   [form_at(d, run.level) is not None
                                                    for _, (found, _), _ in declared for d in found])
        # P4: the analyses the selected checks read, solved by `_spread` (and stored) as their stage starts, before its
        # checks are measured; a check worker registers them alone (its readers hit the facet store)
        check_run.solves = _requested_solves(declared, wants, run, profile)
        if work is not None:  # a check worker (`workers.serve`): its tasks alone, then it ends
            _work(declared, profile, on_error, store, run, *work)
        return _spread(declared, profile, on_error, wants, store, run, parallel, fail_fast, stopped)


def _with_cases(declared: list, on_error: OnError) -> list:
    """`declared` (`run_checks`' rows) with what the design's sims and limits add to each part's (`analysis.cases`), a
    sims() that failed reported as a checks() that does."""
    out = []
    for (node, (found, error), names), (more, refused) in zip(declared, in_cases([(n.part, f) for n, (f, _), _ in declared])):
        if refused is not None:
            error = error or _handled(on_error, refused, node.part.path)
        token = _CHECKING.set(node.part)
        try:
            out.append((node, ([*found, *more], error), [*names, *(d.label for d in more)]))
        finally:
            _CHECKING.reset(token)
    return out


def _requested_solves(declared: list, wants, run, profile: Profile) -> list:
    """`(node, declaration, solve)` of each analysis a selected analysis of `declared` (`run_checks`' rows) solves: a
    declaration an analysis kit solves (its `Solver`), itself or one it depends on, transitively (P4, spec §2.8),
    each once, in tree order; `solve()` gives its facets (`analysis.kernel.compose.solve`, kept for the run)."""
    out, seen = [], set()
    for node, (found, _), names in declared:
        for i, decl in enumerate(found):
            if not decl.analysis:
                continue
            if wants is not None and not wants(names[i], decl.function, node.part.path):
                continue
            if _form(decl, names[i], run) is None:
                continue
            for read in requested(decl, found):
                if id(read) not in seen:
                    seen.add(id(read))
                    out.append((node, read, functools.partial(solve, node, read, profile, found)))
    return out


def _solve_first(solves: list) -> None:
    """Each of `solves` solved in this process before the checks spread (spec §2.5): stored in the facet store, kept
    for the run; an analysis that refuses is left to its own line (and its readers') to report."""
    for node, _, solve_one in solves:
        token = _CHECKING.set(node.part)
        try:
            with span("check.facets"):
                solve_one()
        except (Exception, SystemExit):  # builtin-ok: its line, measured next, reports it
            pass
        finally:
            _CHECKING.reset(token)


def _named(decl: Declaration, label: str, run: CheckRun) -> bool:
    """Whether `--only` names `decl`, by its label or the function that declared it."""
    named = run.named
    return named is not None and (named(label) or (decl.function is not None and named(decl.function)))


def _form(decl, label: str, run: CheckRun):
    """The form this run measures `decl` (labelled `label`) at (`aicad.levels.form_at` at the run's level), or None
    when it has none there and `--only` names neither it nor the function that declared it (`--only vibration`
    runs an analysis kit's declarations); named, its lightest form."""
    form = form_at(decl, run.level)
    if form is None and _named(decl, label, run):
        form = lowest(decl)
    return form


def _kept(node: Built, decl, label: str, run: CheckRun, store, declared: list) -> bool:
    """Whether the run measures `decl` (declared in `node`'s checks() beside `declared`, kept by the build's filter):
    its form chosen (`_form`, kept for `CheckRun.form_of`), and each form a heavier level would measure added to the
    run's `above` with its keys, the same check's heavier forms' after its own (`CheckStore.load`'s stand-ins)."""
    form = _form(decl, label, run)
    if form is not None:
        run.forms[id(decl)] = form
    if run.above is not None:
        own: tuple | None = None  # the run's own form's keys, then its heavier forms' (`Above.own`), read once
        for level, higher in forms_above(decl, run.level, form):
            keys = _form_keys(node, decl, declared, store, higher)
            if own is None:
                own = _form_keys(node, decl, declared, store, form) if form is not None else ()
            run.above.append(Above(str(level), str(higher), node.part.path, label, keys, own or (),
                                   unkeyed=store is not None and not keys, analysis=bool(decl.analysis)))
    return form is not None


def _watched(node: Built, run: Callable[[], object]) -> tuple[object, list, bool]:
    """`(run(), reads, clean)`: a measurement of a check of `node`, as `CheckStore.measure` watches a keyed one (the
    project files it read; whether no user code ran inside it), under `_CHECKING` as `_declared` sets it, stored
    nowhere."""
    from aicad import verdicts
    from aicad.check_cache import _WATCH

    reads: list = []
    token, checking = verdicts._reads.set(reads), _CHECKING.set(node.part)
    try:
        result, clean = _WATCH.watch(run)
    finally:
        _CHECKING.reset(checking)
        verdicts._reads.reset(token)
    return result, reads, clean


def _label(node: Built, decl: Declaration, own: bool = False) -> str:
    """`label_of(node, decl)` (`own`: `decl.label`) read under `_CHECKING` as the serial run reads it (A1: a default
    label names a part below a direct child by its path from `node`)."""
    from aicad.check_cache import label_of

    token = _CHECKING.set(node.part)
    try:
        return decl.label if own else label_of(node, decl)
    finally:
        _CHECKING.reset(token)


def _measure_split(node: Built, decl: Declaration, profile: Profile, on_error: OnError, declared: list, mates: dict,
                   split) -> CheckResult:
    """`decl` measured as `_run_declared` measures it, `split` (a `check_pool.SplitCheck`) installed: one piece of it
    (`split.only`; `check_pool.PieceMeasured` raised once measured), or the whole, its pieces measured taken as they are."""
    from aicad.kernel.check_pool import SPLIT

    narrow = [d for d in declared if isinstance(d, MinWall) and d.on is not None]
    token = SPLIT.set(split)
    try:
        return _run_declared(node, decl, profile, on_error, narrow, mates, declared)
    finally:
        SPLIT.reset(token)


def _measure_piece(node: Built, decl: Declaration, profile: Profile, on_error: OnError, declared: list, mates: dict,
                   k: int) -> tuple[CheckResult | None, list, bool, float]:
    """`(result, reads, clean, seconds)` of piece `k` of `decl` (`check_pool.SplitCheck`): None when it has no such piece,
    or stopped before it (a refusal: the whole check measures that)."""
    from aicad.kernel.check_pool import PieceMeasured, SplitCheck

    split = SplitCheck(_label(node, decl, own=True), k)

    def run():
        try:
            _measure_split(node, decl, profile, on_error, declared, mates, split)
        except PieceMeasured:
            pass
        return split.got.get(k)

    started = time.perf_counter()
    result, reads, clean = _watched(node, run)
    return result, reads, clean, time.perf_counter() - started


def _work(declared: list, profile: Profile, on_error: OnError, store, run, shared: tuple, writer) -> None:
    """A check worker's part of the run (`check_pool`; `shared`: its tasks and the board it takes them from): each
    task's declaration found as the parent found it (the same label
    at the same place and, keyed, the same check-cache key: the same tree, declaration and siblings; else the worker
    ends and the parent measures what it took), measured (a piece of it, for a task that names one), and written as a
    `check_pool.Done`; then the worker ends (nothing after the checks is its to do)."""
    import pickle

    from aicad import verdicts
    from aicad.kernel.check_pool import Done
    from aicad.kernel.workers import leave

    mates: dict = {}
    tasks, board = shared
    for k in board.tasks():
        task = tasks[k]
        node, (found, _), _ = declared[task.node] if task.node < len(declared) else (None, ([], None), [])
        if node is None or task.index >= len(found) or _label(node, found[task.index]) != task.label:
            leave(6, f"{task.label}: this worker's tree does not declare it (was a source saved during the build?)")
        decl = found[task.index]
        run.forms[id(decl)] = task.form
        if task.key is not None and (store is None or store.key(node, decl, found) != task.key):
            leave(6, f"{task.label}: this worker's tree differs (was a source saved during the build?)")
        node_mates = mates.setdefault(task.node, {d: None for d in found if isinstance(d, ThreadsMate)})
        if task.part is not None:
            piece, reads, clean, seconds = _measure_piece(node, decl, profile, on_error, found, node_mates, task.part)
            writer.write(Done(k, seconds, reads, clean, None, pickle.dumps(piece)))
            continue
        result, reads, clean = _watched(node, lambda: _run_declared(
            node, decl, profile, on_error, [d for d in found if isinstance(d, MinWall) and d.on is not None],
            node_mates, found))
        entry = verdicts.dump_check(result, reads)
        writer.write(Done(k, result.seconds or 0.0, reads, clean, entry,
                          None if entry is not None else pickle.dumps(result)))
    leave(0)


def _stage_of(node: Built, decl: Declaration, run: CheckRun) -> Level:
    """The stage of a run that measures `decl` (`_spread`): its `runs_at`, else the level of the form it is
    measured at; or the stage of an analysis it reads a facet of (`Declaration.facet_reads`, `read_through`), if heavier."""
    read = [covering(part.path, facet) if part is not None else solved_near(node.part.path, facet)
            for facet, part in read_through(decl.facet_reads())]
    return max([parse(d.runs_at if d.runs_at is not None else run.form_of(d)) for d in (decl, *(found[1] for found in read if found is not None))],
               key=lambda level: level.rank)


def _hold(node: Built, decl: Declaration, label: str, declared: list, run: CheckRun, store, waits: str,
          reached: Level) -> bool:
    """`decl`, held by the failure of `waits` in the stage `reached`: each form a heavier stage would have measured is
    added to the run's `above`, and the run's form of it becomes the one a run at `reached` measures. False where it has
    none there, or it is held for an analysis it reads: then it is not measured."""
    form = run.form_of(decl)
    light = form_at(decl, reached)
    if light == form:
        light = None
    levels = [(x, f) for x, f in forms_above(decl, reached, light) if x <= run.level] or [(form, form)]
    if run.above is not None:
        own = _form_keys(node, decl, declared, store, light) if light is not None else ()
        for level, higher in levels:
            keys = _form_keys(node, decl, declared, store, higher)
            run.above.append(Above(str(level), str(higher), node.part.path, label, keys, own, store is not None and not keys,
                                   bool(decl.analysis), waits))
    if light is not None:
        run.forms[id(decl)] = light
    return light is not None


def _form_keys(node: Built, decl: Declaration, declared: list, store, form) -> tuple:
    """`decl`'s check-cache key at `form` and at each heavier form (`Above.keys`); () where the cache keys none."""
    if store is None:
        return ()
    token = _CHECKING.set(node.part)
    try:
        key = store.key(node, decl, declared, form, note=False)
    finally:
        _CHECKING.reset(token)
    return () if key is None else (key, *store.heavier(key))


def _spread(declared: list, profile: Profile, on_error: OnError, wants, store, run, recipe,
            fail_fast: bool = False, stopped: list | None = None) -> list[CheckResult]:
    """`run_checks` over this process and check workers (`check_pool`, spec §2): every check the run keeps
    (`_kept`), replayed where `store` holds it, and the rest taken longest first by whichever process is free, a long
    `Swept` as one task per sweep (`check_pool.SplitCheck`, spec §7); this process measures beside the workers, then
    takes their results (stored as `store.measure` stores them), measures what no worker finished, and
    measures each split check whole over its pieces. The results in declared order (`_assembled`). Serial (each node's
    checks measured in turn) when the checks left are estimated under `check_pool.minimum()`, or with no `recipe` (no
    workers: a serial run). `fail_fast`: see `run_checks`.

    The checks go in stages, lightest first (`_stage_of`): a stage starts once every check before it passed, so an
    analysis never runs on a model a cheaper check has already failed. What a failure holds is added to the run's
    `above` (but a check `--only` names, which runs all the same), naming the check it waits for (`Above.held`), and measured at the form a run at the failed check's level
    measures, where it has one: a heavy run stopped at fast says all that a fast one does (`_hold`)."""
    import pickle

    from aicad import verdicts
    from aicad.kernel import check_pool

    slots: list[list] = []  # per node: (index, replayed result or None), in order
    errors: list = []
    todo: list[tuple[int, int, str]] = []  # (node, index, label) to measure
    stages: dict[tuple[int, int], Level] = {}
    keys: dict[tuple[int, int], str | None] = {}

    def replayed(n: int, i: int, label: str) -> CheckResult | None:
        """The stored result of the check at the run's form of it (its key kept in `keys`), None for none."""
        if store is None:
            return None
        node, (found, _), _ = declared[n]
        with span("check.key"):
            keys[n, i] = key = store.key(node, found[i], found)
        if key is None:
            return None
        with span("check.replay"):
            return store.load(key, label)

    for n, (node, (found, error), names) in enumerate(declared):
        part = node.part
        _stage("checks", part)
        overlap_checks = memo("overlap_checks")
        if overlap_checks is not None:
            overlap_checks += [d for d in found if isinstance(d, (NoInterference, ThreadsMate))]
        mated = memo("mates")
        if mated is not None:
            mated += [(d.screw.owner, d.nut.owner) for d in found if isinstance(d, ThreadsMate)]
        _held_flat(found)
        row: list = []
        for i, decl in enumerate(found):
            name = names[i]  # as `_declared` read it, under `_CHECKING` as the serial run reads it (A1)
            if wants is not None and not wants(name, decl.function, part.path):
                continue
            if not _kept(node, decl, name, run, store, found):
                continue
            label = _label(node, decl)
            hit = replayed(n, i, label)
            row.append((i, hit))
            stages[n, i] = _stage_of(node, decl, run)
            if hit is None:
                todo.append((n, i, label))
        slots.append(row)
        errors.append(error)

    def decl_of(n: int, i: int) -> Declaration:
        return declared[n][1][0][i]

    measured: dict[tuple[int, int], CheckResult] = {}
    seconds: dict[str, float] = {}
    mates_of: dict[int, dict] = {}

    def mates(n: int) -> dict:
        return mates_of.setdefault(n, {d: None for d in declared[n][1][0] if isinstance(d, ThreadsMate)})

    def narrow(n: int) -> list:
        return [d for d in declared[n][1][0] if isinstance(d, MinWall) and d.on is not None]

    def whole(n: int, i: int, label: str, board: str | None = None) -> None:
        node, (found, _), _ = declared[n]
        decl = found[i]
        _stage("checks", node.part, label, board)
        if store is None:
            result, reads, _ = _watched(node, lambda: _run_declared(node, decl, profile, on_error, narrow(n),
                                                                    mates(n), found))
            outer = verdicts._reads.get()
            if outer is not None:
                outer.extend(reads)
        else:
            token = _CHECKING.set(node.part)
            try:
                result = store.measure(keys.get((n, i)), label, lambda: _run_declared(
                    node, decl, profile, on_error, narrow(n), mates(n), found))
            finally:
                _CHECKING.reset(token)
        measured[n, i] = result
        seconds[check_pool.time_key(label)] = result.seconds or 0.0

    def take(todo: list) -> str | None:
        """Measure `todo` over this process and the workers; the label of the failure `fail_fast` stopped at, if any."""
        times = check_pool.read_times(recipe.root_dir) if recipe is not None else {}
        costs = [check_pool.estimate(check_pool.time_key(label), type(decl_of(n, i)).__name__, times, decl_of(n, i).typical_seconds)
                 for n, i, label in todo]
        serial = recipe is None or check_pool.wanted() < 2 or not todo or sum(costs) < check_pool.minimum()
        if fail_fast:  # cheapest first, one by one here, to the first failure (a replayed one stops them at once)
            failed = (failed_before(None) or (None,))[0]
            late = [not decl_of(n, i).refuses_first for n, i, _ in todo]
            order = sorted(range(len(todo)), key=lambda k: (costs[k] >= check_pool.SPLIT_MIN and late[k], costs[k], late[k], k))
            for k in order:
                if failed is not None or (not serial and costs[k] >= check_pool.SPLIT_MIN):
                    break
                n, i, label = todo[k]
                whole(n, i, label)
                if measured[n, i].status == FAIL:
                    failed = label
            if failed is not None:
                if recipe is not None:
                    check_pool.write_times(recipe.root_dir, seconds, set(seconds))
                return failed
            rest = [k for k in order if (todo[k][0], todo[k][1]) not in measured]
            todo, costs = [todo[k] for k in rest], [costs[k] for k in rest]
            first = [t for t in todo if decl_of(*t[:2]).refuses_first]
            if 0 < len(first) < len(todo):
                return take(first) or take([t for t in todo if t not in first])
            serial = serial or not todo or sum(costs) < check_pool.minimum()
        if serial:
            for n, i, label in todo:
                whole(n, i, label)
            if recipe is not None and fail_fast:
                check_pool.write_times(recipe.root_dir, seconds, set(seconds))
            return None

        # a long `Swept`, one task per sweep (C2): its pieces planned as tasks of their own, measured whole at the end
        tasks: list = []
        task_costs: list[float] = []
        together: list = []  # each task's shared reading's key (`Declaration.shares`), measured in one process
        for (n, i, label), cost in zip(todo, costs):
            decl = decl_of(n, i)
            shared = decl.shares()
            count = len(getattr(decl, "sweeps", ())) if type(decl).__name__ == "Swept" else 0
            if count > 1 and cost >= check_pool.SPLIT_MIN:
                for k in range(count):
                    tasks.append(check_pool.CheckTask(n, i, label, k, keys.get((n, i)), run.form_of(decl)))
                    task_costs.append(check_pool.estimate(check_pool.piece_label(check_pool.time_key(label), k), "", times, cost / count))
                    together.append(None)
            else:
                tasks.append(check_pool.CheckTask(n, i, label, None, keys.get((n, i)), run.form_of(decl)))
                task_costs.append(cost)
                together.append(shared)
        processes = min(check_pool.wanted(), len({k if k is not None else ("task", t) for t, k in enumerate(together)}))
        pieces: dict[tuple[int, int], dict] = {}  # (node, index) -> {piece: (result, reads, clean, seconds)}

        def own(task, board: str | None = None) -> None:
            if task.part is None:
                whole(task.node, task.index, task.label, board)
                return
            node, (found, _), _ = declared[task.node]
            _stage("checks", node.part, task.label, board)
            pieces.setdefault((task.node, task.index), {})[task.part] = _measure_piece(
                node, found[task.index], profile, on_error, found, mates(task.node), task.part)

        pool = check_pool.Pool(recipe, tasks, check_pool.units(task_costs, together), processes - 1)
        try:
            for k in pool.board.tasks():
                own(tasks[k], pool.board.path)
            done, left = pool.collect()
        except BaseException:
            pool.kill()
            raise
        outer = verdicts._reads.get()
        for task, d in done.items():
            try:
                if task.part is not None:
                    piece = (pickle.loads(d.pickled), d.reads, d.clean, d.seconds)
                else:
                    got = verdicts.load_check(d.entry) if d.entry is not None else (pickle.loads(d.pickled), d.reads)
            except Exception:  # builtin-ok: an outcome that does not read back: measured here
                left.append(task)
                continue
            if task.part is not None:
                pieces.setdefault((task.node, task.index), {})[task.part] = piece
                continue
            if got is None:  # its entry does not read back: measured here
                left.append(task)
                continue
            result = dataclasses.replace(got[0], seconds=d.seconds)
            if outer is not None:
                outer.extend(d.reads)
            if store is not None:
                store.record(keys.get((task.node, task.index)), task.label, result, d.reads, d.clean)
            measured[task.node, task.index] = result
            seconds[check_pool.time_key(task.label)] = d.seconds
        for task in left:  # a worker that failed: what it took measured here
            own(task)
        for (n, i), got in pieces.items():  # each split check whole, over its pieces
            node, (found, _), _ = declared[n]
            decl, label = found[i], _label(node, found[i])
            split = check_pool.SplitCheck(_label(node, decl, own=True), None, {k: r for k, (r, _, _, _) in got.items() if r is not None})
            _stage("checks", node.part, label)
            started = time.perf_counter()
            result, reads, clean = _watched(node, lambda: _measure_split(node, decl, profile, on_error, found, mates(n),
                                                                         split))
            reads = [*reads, *(r for _, (_, rs, _, _) in sorted(got.items()) for r in rs)]
            clean = clean and all(c for _, _, c, _ in got.values())
            spent = time.perf_counter() - started + sum(s for _, _, _, s in got.values())
            result = dataclasses.replace(result, seconds=spent)
            if outer is not None:
                outer.extend(reads)
            if store is not None:
                store.record(keys.get((n, i)), label, result, reads, clean)
            measured[n, i] = result
            seconds[check_pool.time_key(label)] = spent
            seconds.update({check_pool.piece_label(check_pool.time_key(label), k): s for k, (_, _, _, s) in got.items()})
        check_pool.write_times(recipe.root_dir, seconds, {check_pool.time_key(_label(declared[n][0], declared[n][1][0][i]))
                                                          for n, row in enumerate(slots) for i, _ in row})
        return None

    def failed_before(level: Level | None) -> tuple[str, Level] | None:
        """The first check of a stage lighter than `level` (None: of any) that failed, replayed or measured, and its
        stage, else None."""
        for n, row in enumerate(slots):
            for i, hit in row:
                got = hit if hit is not None else measured.get((n, i))
                if (level is None or stages[n, i] < level) and got is not None and got.status == FAIL:
                    return _label(declared[n][0], decl_of(n, i)), stages[n, i]
        return None

    for level in sorted({stages[n, i] for n, i, _ in todo}, key=lambda x: x.rank):
        waits = failed_before(level)
        held = [] if waits is None else [(n, i, label) for n, i, label in todo if stages[n, i] >= level
                                         and not _named(decl_of(n, i), declared[n][2][i], run)]
        if held:
            lighter = []
            hits: dict = {(n, i): None for n, i, _ in held}
            for n, i, label in held:
                node, (found, _), names = declared[n]
                if _hold(node, found[i], names[i], found, run, store, *waits):
                    hits[n, i] = replayed(n, i, label)
                    lighter.append((n, i, label))
            gone = hits.keys() - {(n, i) for n, i, _ in lighter}
            slots = [[(i, hit or hits.get((n, i))) for i, hit in row if (n, i) not in gone] for n, row in enumerate(slots)]
            batch = [t for t in lighter if hits[t[0], t[1]] is None]
        else:
            _solve_first([x for x in run.solves if _stage_of(x[0], x[1], run) == level])
            batch = [t for t in todo if stages[t[0], t[1]] == level]
        failed = take(batch) if batch else None
        if failed is not None:
            gone = {(n, i) for n, row in enumerate(slots) for i, hit in row if hit is None and (n, i) not in measured}
            if stopped is not None:
                stopped.append((failed, len(gone - {(n, i) for n, i, _ in held})))  # the held are counted in `above`
            slots = [[(i, hit) for i, hit in row if (n, i) not in gone] for n, row in enumerate(slots)]
        if held or failed is not None:
            break
    return _assembled(declared, slots, errors, measured)


def _assembled(declared: list, slots: list, errors: list, measured: dict) -> list[CheckResult]:
    """`_spread`'s results in declared order: each node's kept checks (replayed or measured), flagged, then
    its `checks()`' failure."""
    results: list[CheckResult] = []
    for n, (row, error) in enumerate(zip(slots, errors)):
        node, (found, _), _ = declared[n]
        for i, hit in row:
            results.append(_flagged(found[i], hit if hit is not None else measured[n, i]))
        if error is not None:
            results.append(refused_checks(node.part, error))
    return results


def refused_checks(part: Part, error: tuple) -> CheckResult:
    """The failure of `part`'s checks() itself (`_declare`'s error)."""
    message, source, code = error
    return CheckResult("checks", part.path, FAIL, message, source=source or part._source, code=code)


def _default_order(node: Built, declared: list) -> list:
    """F1 (Decision 3): a default `build_order` for `node` when it is an assembly with more than one child that is
    not a cable and declares no `build_order` of its own (`declared`), else none. Where none is declared anywhere
    that is every such assembly; where some are (the root's alone), the rest still get theirs, so no sub-assembly's
    section is dropped from the pack. Heavy alone, like any `build_order`: a lighter run lists it above its level."""
    from aicad.fab.declare import BuildOrder

    if any(isinstance(d, BuildOrder) for d in declared):
        return []
    if node.part.kind == "assembly" and sum(not capable(c.part, "wiring") for c in node.children.values()) > 1:
        return [BuildOrder(default=True, function="build_order")]
    return []


def _handled(on_error: OnError, err: BaseException, check_path: str) -> tuple[str, str | None, str | None]:
    """`(message, source, code)` for a failed result, or re-raise `err` if
    `on_error` does not handle it."""
    handled = on_error(err)
    if handled is None:
        raise err
    message, source, *rest = handled
    code = rest[0] if rest else (err.code if isinstance(err, AicadError) else None)
    if isinstance(err, AicadError):
        message = _own_message(err, check_path)
    return message, source, code


def _declared(node: Built, on_error: OnError) -> tuple[tuple[list[Declaration], tuple | None], list[str]]:
    """`(_declare's (declared, error), their labels)`, under `_CHECKING` as the checks run (A1: a label names a part
    below a direct child by its path from here, `short_name`, as the result's row does), after the `checks` stage (a
    crash in `checks()` is worded by it; `run_checks` reports the stage again as the kept checks are measured)."""
    _stage("checks", node.part)
    token = _CHECKING.set(node.part)
    try:
        found = _declare(node, on_error)
        return found, [d.label for d in found[0]]
    finally:
        _CHECKING.reset(token)


def records_of(node: Built) -> list:
    """F1: the records (`aicad.fab.declare.PackRecord`: buy, step_note) `node`'s checks() yields, in order; its checks are
    not run. A failing checks() is the build's to report, so its records before the failure are kept; but a record
    that refuses (`buy("PSU", 1, why="")`, `bad-check-args`) is raised here, at its line, naming the fix."""
    from aicad.fab.declare import PackRecord

    items, refused = _yielded(node)
    if refused is not None:
        raise refused
    return [r for r in items if isinstance(r, PackRecord)]


def declared_of(node: Built, kind: type) -> list:
    """The declarations of `kind` (a `Declaration` class: `ThreadsMate`) `node`'s checks() yielded in this run, in
    order, as declared (not expanded): read from the run's `memo("records")` (`_declare`), [] outside a run or before
    its checks() is read. Never runs checks() itself: a part's checks() is user code, which may measure (the router's
    turns_ok sweeps as it declares). W1: the relations its `threads_mate`s declare (`kernel.related`)."""
    seen = (memo("records") or {}).get(id(node.part))
    if seen is None or seen[0] is not node.part:
        return []
    return [d for d in seen[1] if isinstance(d, kind)]


def _yielded(node: Built) -> tuple[list, AicadError | None]:
    """`(items, refused)`: what `node`'s checks() yields, in order (records and declarations, as yielded: kept by
    `_declare` in this run's `memo("records")`, else read again), and a record's own refusal (`bad-check-args` of a
    buy or step_note, for `records_of` to raise), else None."""
    seen = (memo("records") or {}).get(id(node.part))
    if seen is not None and seen[0] is node.part:  # declared in this run: as it read them
        return list(seen[1]), None
    run = current()
    if run is None or run.mass is None:  # read outside a run (the fab pack from a cached build): a checks() that
        # reads the model (centre_of_mass, mass) before its buy rows must not lose them (the blower probe)
        with running(CheckRun(mass=MassReader(node, active_profile()))):
            return _yielded(node)
    token = _CHECKING.set(node.part)
    out: list = []
    try:
        try:
            declared_by = node.part.checks()
            if isinstance(declared_by, Declaration):
                declared_by = [declared_by]
            for d in () if declared_by is None else _flat(declared_by):
                out.append(d)  # noqa: PERF402 - one by one: what it yielded before a failure is kept
        except AicadError as err:
            if getattr(err, "code", None) == "bad-check-args" and str(err).startswith(("buy", "step_note")):
                return out, err
        except (Exception, SystemExit):  # noqa: BLE001 - the build reported it
            pass
        return out, None
    finally:
        _CHECKING.reset(token)


def _flat(declared_by):
    """What a checks() yields, a tuple of declarations yielded as one (`yield no_interference(a, b, c)`, a declared
    check of several) taken one by one."""
    for d in declared_by:
        if isinstance(d, tuple) and d and all(isinstance(x, Declaration) for x in d):
            yield from d
        else:
            yield d


def _declare(node: Built, on_error: OnError) -> tuple[list[Declaration], tuple | None]:
    """`(declared, error)`: every check `node`'s part declares (its `checks()`, expanded, and the checks its specs
    and seams bring), and `(message, source, code)` when its `checks()` failed (what it declared before kept)."""
    part = node.part
    declared: list[Declaration] = []
    error: tuple[str, str | None, str | None] | None = None
    try:
        declared_by = part.checks()
        if isinstance(declared_by, Declaration):
            declared_by = [declared_by]  # `return min_wall()` instead of `yield`
        elif declared_by is None:
            declared_by = []
        elif not hasattr(declared_by, "__iter__"):
            raise ModelError(
                f"checks() must yield check declarations like min_wall(), got {declared_by!r}", code="not-a-check",
                source=part._source,
            )
        from aicad.fab.declare import PackRecord

        items: list = []
        store = memo("records")  # F1: what it yields, by the part's id, so build_order's step notes and the relations
        # its threads_mates declare are read without running checks() again (user code, `_Watch`; `_yielded`)
        if store is not None:
            store[id(part)] = (part, items)  # the part kept: its id is not reused while the run lasts
        for decl in _flat(declared_by):
            items.append(decl)
            if isinstance(decl, PackRecord):
                continue  # F1: a record (buy, step_note) is the pack's, never a check (`records_of`)
            if not isinstance(decl, Declaration):
                raise ModelError(
                    f"checks() must yield check declarations like min_wall(), got {decl!r}", code="not-a-check",
                    source=part._source,
                )
            declared.append(decl)
    except (Exception, SystemExit) as err:  # sys.exit() in checks(): for `on_error` to judge
        error = _handled(on_error, err, part.path)
    # R1: a declaration that gives several results (a screw drive's speed, thrust and holding) stands for them
    declared = [x for d in declared for x in (d.expanded() if hasattr(d, "expanded") else (d,))]
    from aicad.hole.checks import auto_checks  # M6a: a spec-made Holes brings its own checks

    declared += auto_checks(part)
    for brings in finders("part_checks"):  # a kit's (an fdm.split's seams bring their screw_fits, a Grow its grown_ok)
        declared += brings(part)
    declared += _default_order(node, declared)
    return declared, error


def _flagged(decl: Declaration, result: CheckResult) -> CheckResult:
    """`result` with what its warning flags (`CheckResult.flags`, from `decl.warn_flags()`: a screw_fits' into=
    holes), so `allow(code, on=)` narrows it; set here, after a run or a replay, since the check cache stores none."""
    if result.warns is None or not hasattr(decl, "warn_flags"):
        return result
    from dataclasses import replace

    return replace(result, flags=decl.warn_flags())


def _run_declared(node: Built, decl: Declaration, profile: Profile, on_error: OnError,
                  narrow: list | None = None, mates: dict | None = None, declared: list | None = None) -> CheckResult:
    started = time.perf_counter()  # its `seconds`: a slow build names its slowest check groups (`slowest_of`)
    read: list = []  # P4: the assumptions of the solved facets it reads (`backbone_reader`), added to its inputs
    doubts: list = []
    token, doubting = facet_inputs.set(read), facet_doubts.set(doubts)
    try:
        with span(f"check.{type(decl).__name__}"):
            result = _run_one(node, decl, profile, narrow or [], mates, declared or [])
    except (Exception, SystemExit) as err:
        message, source, code = _handled(on_error, err, node.part.path)
        result = CheckResult(decl.label, node.part.path, FAIL, message, source=source or decl.source, code=code)
    finally:
        facet_inputs.reset(token)
        facet_doubts.reset(doubting)
    if doubts and result.status == PASS:
        key, why = doubts[0]
        result = dataclasses.replace(result, status=FAIL, code="not-shown", warns=None,
                                     message=f"{result.message}; not shown: it rests on {key.path}, and {why}")
    if read:
        have = list(result.inputs or ())
        for i in read:
            if i not in have:
                have.append(i)
        result = dataclasses.replace(result, inputs=tuple(have))
    return dataclasses.replace(result, seconds=time.perf_counter() - started, level=str(_form_now(decl)))


def _form_now(decl: Declaration):
    """The form the current run measures `decl` at (`CheckRun.form_of`); outside a run, its form at fast, else its
    lightest."""
    run = current()
    return run.form_of(decl) if run is not None else form_at(decl, DEFAULT) or lowest(decl)


def _mate(node: Built, decl, mates: dict | None):
    """`decl`'s (a `ThreadsMate`) outcome, measured once per checks() (`mates`: decl -> Outcome or None)."""
    from aicad.thread.kernel.thread_checks import measure_threads_mate

    if mates is None:
        return measure_threads_mate(node, decl)
    if mates.get(decl) is None:
        mates[decl] = measure_threads_mate(node, decl)
    return mates[decl]


def _phase_hint(node: Built, decl: NoInterference, result: CheckResult, mates: dict | None) -> CheckResult:
    """A failing `no_interference` of a screw and its nut whose `threads_mate` (declared in the same checks())
    passes: the thread is built at a phase where it overlaps, so the message names the turn to build it at (G2a
    the after-probe's 29mm³)."""
    if result.status != FAIL or not mates:
        return result
    pair = {decl.a, decl.b}
    for mate in mates:
        if {mate.screw.owner, mate.nut.owner} != pair:
            continue
        try:
            o = _mate(node, mate, mates)
        except Exception:  # builtin-ok: the hint is a courtesy; threads_mate reports its own failure
            continue
        if o.status == PASS and o.turn is not None:
            hint = (f"; {mate.label} passes, so the thread is built at a phase where it overlaps the nut: build it "
                    f"at Thread(...).on(face, turn={o.turn:g}deg), the middle of its clear window")
            return dataclasses.replace(result, message=result.message + hint)
    return result


@dataclass
class MeasureCall:
    """What one measurement is handed (`Measured`'s functions' third argument): what the checks of one `checks()`
    share (the profile; `declared`, every declaration of it; `narrow`, its narrowed `min_wall`s; `mates`, each
    `threads_mate` outcome measured once) and `named`, what the declaration type's `names` returned. `level` (check
    levels, `aicad.levels`) is the form the run measures this declaration at, `"fast"`, `"medium"` or `"heavy"`: a
    graduated check's measurer reads it to choose its fidelity."""

    profile: Profile
    declared: list
    narrow: list
    mates: dict | None
    named: object = None
    level: str = "fast"

    def again(self, node: Built, decl: Declaration) -> CheckResult:
        """Another declaration of the same `checks()` measured as the run measures it (a `turns`' pressed pairs
        measure their sweep through it, `kernel.trips.sweep_pressed`), at this call's form."""
        return _run_one(node, decl, self.profile, self.narrow, self.mates, self.declared, level=self.level)


def _run_one(node: Built, decl: Declaration, profile: Profile, narrow: list | None = None,
             mates: dict | None = None, declared: list | None = None, level: str | None = None) -> CheckResult:
    """`decl` measured by its type's `measured_by` (`aicad.checks.Measured`): its `names` unguarded, then its
    `measure`, guarded unless the type says not; at form `level` (None: the run's form of it, `_form_now`)."""
    how = type(decl).measured_by
    if how is None:
        raise ModelError(f"unsupported check {type(decl).__name__}", path=node.part.path, code="unsupported-check",
                         source=decl.source)
    call = MeasureCall(profile, declared or [], narrow or [], mates,
                       level=str(_form_now(decl)) if level is None else str(level))
    if how.names is not None:
        call.named = function(how.names)(node, decl, call)
    measure = function(how.measure)
    if not how.guarded:
        return measure(node, decl, call)
    try:
        return measure(node, decl, call)
    except AicadError as err:
        return check_result(node, decl, FAIL, f"{decl.label}: {_own_message(err, node.part.path)}", code=err.code)
    except Exception as err:
        return dataclasses.replace(
            check_result(node, decl, FAIL, f"{decl.label}: the kernel failed to measure this check ({err})"), broke=True)


# --- the measurers of `aicad.checks`' own declarations (`Measured`) ---------------------------------------------


def run_refused(node: Built, decl: Refused, call: MeasureCall) -> CheckResult:
    """Refused at its line in checks(): this check's failure alone."""
    raise decl.error


def run_check(node: Built, decl: Check, call: MeasureCall) -> CheckResult:
    return _check(node, decl)


def name_pair(node: Built, decl: "NoInterference | PartDistance", call: MeasureCall) -> list:
    """The two parts the check names, each placed (a direct child, or exported up to one)."""
    return [named_child(node, p, decl) for p in (decl.a, decl.b)]


def name_fits(node: Built, decl: Fits, call: MeasureCall) -> list:
    placed = [named_child(node, p, decl) for p in (decl.x, decl.inside)]
    if decl.inside is node.part and isinstance(node.part, Assembly):
        raise ModelError("an Assembly has no body; name the part to fit inside", path=node.part.path,
                         code="needs-body", source=decl.source)
    return placed


def name_stack(node: Built, decl: StackCheck, call: MeasureCall) -> list:
    return [named_child(node, decl.part, decl)]


def run_no_interference(node: Built, decl: NoInterference, call: MeasureCall) -> CheckResult:
    return _phase_hint(node, decl, _no_interference(node, decl, *call.named), call.mates)


def run_fits(node: Built, decl: Fits, call: MeasureCall) -> CheckResult:
    return _fits(node, decl, *call.named)


def run_part_distance(node: Built, decl: PartDistance, call: MeasureCall) -> CheckResult:
    return _part_distance(node, decl, *call.named)


def run_apart(node: Built, decl, call: MeasureCall) -> CheckResult:
    """`apart(a, b, at_least)`: the smallest distance between every body of `a` and every body of `b`, as
    placed, against `at_least`, located at the nearest points. The pairs are read nearest box first, and a pair
    whose boxes lie further apart than the nearest distance found so far is not measured (its bodies can't be
    nearer than their boxes): a frame of many bodies (a bicycle's tubes and weld beads) costs its near ones."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    a, b = call.named

    def boxed(bodies):
        out = []
        for _, x in bodies:
            box = Bnd_Box()
            BRepBndLib.Add_s(x.shape, box)
            out.append((x, box))
        return out

    xs, ys = boxed(placed_bodies(a)), boxed(placed_bodies(b))
    pairs = sorted(((bx.Distance(by), i, j, x, y) for i, (x, bx) in enumerate(xs) for j, (y, by) in enumerate(ys)),
                   key=lambda t: t[:3])
    best = None
    for gap, _, _, x, y in pairs:
        if best is not None and gap > best[0]:
            break
        d = BRepExtrema_DistShapeShape(x.shape, y.shape)
        d.Perform()
        if d.IsDone() and d.NbSolution() and (best is None or d.Value() < best[0]):
            found = solution_pairs(d)  # the same tied pair on every machine
            p, q = found[0] if found else (_xyz(d.PointOnShape1(1)), _xyz(d.PointOnShape2(1)))
            best = (d.Value(), p, q)
    if best is None:
        return check_result(node, decl, FAIL, f"{decl.label}: no bodies to measure", code="not-measurable")
    value, p, q = best
    limit = float(decl.at_least.value)
    where = f"nearest at {local_text(node, p)} on {a.part.path} and {local_text(node, q)} on {b.part.path}"
    if value < limit - 1e-9:
        return check_result(node, decl, FAIL, f"{decl.label}: {value:.3g}mm apart, under {limit:g}mm: {where}",
                       value * mm, Bound(">=", decl.at_least), location=p, said=True)
    return check_result(node, decl, PASS, f"{decl.label}: {value:.3g}mm apart (at least {limit:g}mm), {where}",
                   value * mm, Bound(">=", decl.at_least), location=p, said=True,
                   foretells=[Foretold(decl.label, f"a feeler gauge or a caliper, {where}", "mm", "together", float(value),
                                       at_least=float(limit), parts=(a.part.path, b.part.path))])


def run_stack_check(node: Built, decl: StackCheck, call: MeasureCall) -> CheckResult:
    return _stack_check(node, decl, *call.named)


def run_min_wall(node: Built, decl: MinWall, call: MeasureCall) -> CheckResult:
    return _min_wall(node, decl, call.profile, call.narrow)


def run_max_overhang(node: Built, decl: MaxOverhang, call: MeasureCall) -> CheckResult:
    return _max_overhang(node, decl, call.profile)


def run_smooth(node: Built, decl: Smooth, call: MeasureCall) -> CheckResult:
    return _smooth(node, decl)


def run_threads_mate(node: Built, decl: ThreadsMate, call: MeasureCall) -> CheckResult:
    o = _mate(node, decl, call.mates)
    return check_result(node, decl, o.status, o.message, o.measured, o.expected, code=o.code, location=o.location)


def name_sweep(node: Built, decl: "RigidSweep | Swept", call: MeasureCall) -> None:
    """The parts the user named (a pair, also=), exported."""
    for p in decl.named:
        named_child(node, p, decl)


def _swept_through(node: Built, decl: "RigidSweep | Swept", call: MeasureCall, measure) -> CheckResult:
    """`measure()`, a sweep's own reading, with its actuators' pairs (W3, Decision 24: a switch's `pressed`) set apart
    first, and, where it passes, what its motions are joined by held as built (`RigidSweep.joints`)."""
    if getattr(decl, "pressed", ()) or any(w.pressed for w in getattr(decl, "sweeps", ())):
        settle = next((d.settles_pressed for d in call.declared if d.settles_pressed), "")
        if not settle:
            return call.again(node, decl.unpressed())
        return function(settle)(node, decl, call.declared, lambda d: call.again(node, d))
    result = measure()
    for reading, motion in decl.joints if result.passed else ():
        fault, said = function(reading)(node, motion)
        if fault is not None:
            return check_result(node, decl, FAIL, f"{decl.label}: {fault}")
        if said:
            result = dataclasses.replace(result, message=f"{result.message}; {said}")
    return result


def run_rigid_sweep(node: Built, decl: RigidSweep, call: MeasureCall) -> CheckResult:
    return _swept_through(node, decl, call, lambda: _tied_note(
        _allow_note(_rigid_sweep(node, decl, form=call.level), decl.allow), decl.tied))


def _tied_note(result: CheckResult, tied: str) -> CheckResult:
    """A passing sweep of a tied family (W2) names its ties once: "; with intake cams at 0.5x + -20deg"."""
    if not tied or not result.passed:
        return result
    return dataclasses.replace(result, message=f"{result.message}; {tied}")


def run_swept(node: Built, decl: Swept, call: MeasureCall) -> CheckResult:
    """G2b: two slides, each pair along its own relative motion."""
    return _swept_through(node, decl, call,
                          lambda: _allow_note(_swept(node, decl, form=call.level), decl.allow))


def check_exported(node: Built, motion, decl: Declaration) -> None:
    """Refuse a `mech` motion a check names (a slide, a follower, a drives' train) that a sub-assembly below `node`
    holds but does not export (A1 spec §2), naming the export to add (`mechanism.moving.unexported`)."""
    from aicad.errors import ADDRESSING
    from aicad.mechanism.moving import unexported
    from aicad.mechanism.moving import Exported

    fix = unexported(node.part, motion) if isinstance(motion, Exported) else None
    if fix is not None:
        raise EncapsulationError(f"{motion!r} moves parts of {rel(node, motion.part.owner)}, which does not export it: "
                                 f"{fix}" + ADDRESSING, path=node.part.path, source=decl.source)


def home_of(node: Built, part, decl: Declaration, motion=None, links=()) -> Built:
    """Where a mechanism's check is measured (A1): the lowest assembly holding both `part` (a motor, a rod, a servo, a
    belt, named directly or through its export: `named_child` refuses an unexported one) and `motion` (the slide, swing or
    follower it measures, when it names one), so the motion's axes, belt and moves are read there. That is the
    motion's own assembly when `part` lives deeper (a motor exported from its mount: reached from there through its
    export), `part`'s when the motion is its or has none, and the assembly holding both when the motion is the deeper
    (its parts then below the measuring assembly, keyed by `rel`); `node` itself when that is the checking part.
    `links` (a drives' belt and pulley) are held there too, so the band is solved where it lives."""
    named_child(node, part, decl)
    chain, p = [], part.owner
    while p is not None and p is not node.part:
        chain.append(p)
        p = p.owner
    chain.append(node.part)
    k = 0
    for q in (motion.frame if motion is not None else None, *(getattr(x, "owner", None) for x in links)):
        if q is None:
            continue
        while q is not None and not any(q is c for c in chain):
            q = q.owner
        k = max(k, len(chain) - 1 if q is None else next(i for i, c in enumerate(chain) if c is q))
    holder = chain[k]
    return node if holder is node.part else unit_of(node, holder, decl)


def reported_at(node: Built, result: CheckResult) -> CheckResult:
    """A result measured in a sub-assembly (`home_of`) reported at the checking part, its location in its frame."""
    if result.path == node.part.path:
        return result
    local = None if result.location is None or result.local_location is None else node.to_local(result.location)
    return dataclasses.replace(result, path=node.part.path, local_location=local)


def named_child(node: Built, part: "Part | PartPattern", decl: Declaration) -> Built:
    """The placed, evaluated subtree of `part`, a part the check names: the checking part itself (its own body only),
    a direct child, or a part exported up to one (A1, `kernel.units.resolve`). A part pattern is a group: a `Built`
    whose `part` is the pattern and whose children are its instances (`units_of`)."""
    return resolve(node, part, decl)


def _allow_note(result: CheckResult, allow) -> CheckResult:
    """A passing sweep with `allow=` (R1) says what it let through: "; z.cutter may enter y.spoilboard up to 2mm
    (allow=)"."""
    if not allow or not result.passed:
        return result
    note = "; ".join(f"{short_name(c)} may enter {short_name(p)} up to {depth * mm} (allow=)" for c, p, depth in allow)
    return dataclasses.replace(result, message=f"{result.message}; {note}")


# --- check ----------------------------------------------------------------------------------


def _check(node: Built, decl: Check) -> CheckResult:
    if decl.ok:  # with no note, its numbers (the valve's gland stretch and fill, and spring index, said "passed")
        shown = (lambda v: f"{v:.3g}" if isinstance(v, float) else _text(v))  # a kit's raw ratio to 3 figures
        said = [f"measured {shown(decl.measured)}"] if decl.measured is not None else []
        if said and decl.expected is not None:
            said.append(f"expected {shown(decl.expected)}")
        return check_result(node, decl, PASS, decl.note or ", ".join(said) or "passed", decl.measured, decl.expected)
    parts = []
    if decl.measured is not None:
        parts.append(f"measured {_text(decl.measured)}")
    if decl.expected is not None:
        parts.append(f"expected {_text(decl.expected)}")
    message = ", ".join(parts) or "failed"
    return check_result(node, decl, FAIL, f"{message}: {decl.fix}" if decl.fix else message, decl.measured,
                   decl.expected)
