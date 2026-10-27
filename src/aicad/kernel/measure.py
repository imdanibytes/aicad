"""Run part tests (spec §4.2): call `checks()` on every part of an evaluated
tree and measure each declaration from `aicad.checks` on the placed solids.

A kernel failure while measuring is reported as a failed `CheckResult`
naming the check, never a raw OCCT exception.

Errors are isolated per part and per declaration. A `checks()` method that
raises becomes one failed result named `checks` for that part, after
whatever it had already yielded; a declaration that fails (e.g. it names a
part that is not a direct child: `EncapsulationError`) becomes a failed
result for that check. Every other result, and every other part, still runs.

Which exceptions count is decided by `on_error(err) -> (message, source) |
(message, source, code) | None`: None means "not handled", and the
exception propagates. The default handles `AicadError`s only. `aicad.build()`
passes one that also handles exceptions raised by the user's own code,
which the kernel cannot tell apart from aicad bugs. A failed result carries
the error's `code`; its message names the error's path only when the
check's own path or the message does not already.

Printed as modelled: `min_wall` and `max_overhang` measure each body as its
part modelled it (`Built.local_body`), before any mate moved it, like the
lints. `no_interference`, `fits` and `gap` measure the placed assembly.

Two declarations are kits' (G1, not exported from `aicad`): `PartDistance`
(`mech.meshes`) holds each pair's smallest distance, as placed, to an
expected value within a tolerance; `RigidSweep` (`mech.turns`) moves the
evaluated solids rigidly through a list of steps, never rebuilding, and
fails at the first step where a pair touches or overlaps. Both measure
distances only: no boolean runs per sample (OCCT-039, and cost).

A spec-made `Holes` adds its own checks (`HoleCheck`, M6a: insert wall,
pilot wall, under seat, panel) to its part's, after the part's own; they
read its body as modelled, along rays (`kernel.hole_checks`).
`no_interference(allow=)` (M6a) passes an overlap up to the declared volume; `screw_fits` (`ScrewFits`) reads the
screw stack from the placed holes (`kernel.hole_checks`).
`threads_mate` (`ThreadsMate`, G2a) turns the evaluated screw about its thread's axis at 36 phases and reads the
distance between the two threads' faces (`kernel.thread_checks`).

`StackCheck` (L1, `levels.check`) reads a child's span along a stack's axis in the checking part's frame.

Failures say where (L1): a `gap` end may be a datum or frame port, or a datum of the checking part (its infinite
plane: `plane_distance`, `frame_separation`), and a failing gap names its nearest points and the face each lies on
(`face_at`, which `aicad measure`'s `distance()` names them with too); a failing `no_interference` gives the overlap's
box and centre in the checking part's frame (each piece's, largest first, when it is in pieces) and the faces of
each part that bound it, and puts a world point on each of those faces in `CheckResult.marks` for `render
--highlight diagnostics`. A failed result's location is also given
in the checking part's frame (`CheckResult.local_location`) for the text form.

All lengths are in mm; `location` and `marks` are world points, and the points a message names are in the checking
part's frame."""
import dataclasses
import functools
import itertools
import math
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeVertex
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.Bnd import Bnd_Box
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_SurfaceOfExtrusion
from OCP.gp import gp_Ax1, gp_Dir, gp_Pln, gp_Pnt, gp_Trsf, gp_Vec
from OCP.ShapeUpgrade import ShapeUpgrade_ShapeDivideArea
from OCP.TopAbs import TopAbs_FACE, TopAbs_IN, TopAbs_WIRE
from OCP.TopExp import TopExp, TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS_Compound

from aicad.kernel.nondestructive import nd_common
from aicad.check_run import CheckRun, memo, running
from aicad.checks import (FAIL, PASS, Check, CheckResult, Composed, Declaration, Fits, Gap, MaxOverhang, MinWall,
                          NoInterference, PartDistance, Refused, RigidSweep, Roll, Rotate, Shift, Smooth, Spin,
                          StackCheck, Swept, ThreadsMate, short_name)
from aicad.core.datums import Datum, DatumRef
from aicad.core.graph import EncapsulationError, ModelError, Ref
from aicad.timing import span, timed
from aicad.core.part import Assembly, Part, PartPattern, Port, _stage
from aicad.core.units import Bound, Quantity, mm
from aicad.diagnostics import coord_text, point_text
from aicad.errors import AicadError, _text
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.units import frame_of, fresh, memoised, rel, resolve
from aicad.kernel.history import shapes_of
from aicad.kernel.mass import nodes as _walk  # every node, parent first (kernel.cards walks it too)
from aicad.kernel.faces import (FaceKey, centroid, edges_of, faces_of, is_planar, plane_normal, solids_of,
                                vertices_of, volume, volume_props)
from aicad.kernel.lint import (OVERHANG_MARGIN, _face_sources, _is_bridge_layer, _is_clamp_tooth, _is_clip_face,
                               _tight_bounds, overhangs, thin_walls)
from aicad.process import print_direction_of
from aicad.profile import Profile
from aicad.refs.tags import face_label

_EPS = 1e-6  # mm and mm³: overlaps, gaps and bounding-box excess below this are zero


OnError = Callable[[Exception], "tuple[str, str | None] | tuple[str, str | None, str | None] | None"]




def circuits_for(root):
    """`root`'s `Circuits` (W3, Decision 8): walked once per run (`run_checks` keeps them), fresh outside one."""
    from aicad.parts.circuits import circuits

    store = memo("circuits")  # W3 (Decision 8): by the root's id
    if store is None:
        return circuits(root)
    found = store.get(id(root))
    if found is None or found[0] is not root:
        found = store[id(root)] = (root, circuits(root))
    return found[1]


class _KernelFailure(Exception):
    """An OCCT call failed or did not finish; caught and turned into a result."""


def aicad_errors_only(err: Exception) -> tuple[str, str | None, str | None] | None:
    """The default `on_error`: an `AicadError` fails its check with its own
    message, source and code; anything else propagates."""
    return (str(err), err.source, err.code) if isinstance(err, AicadError) else None


def run_checks(built: Built, profile: Profile, on_error: OnError = aicad_errors_only,
               select: Callable[[list[str], list], Callable[..., bool]] | None = None, store=None,
               deferred: bool = False, named: Callable[[str], bool] | None = None,
               skipped: list | None = None, pairs: list | None = None) -> list[CheckResult]:
    """Every part's `checks()`, parent before children, in tree order. The
    checks of one run share their measured units (`_unit`).

    `select` (a build's `--only`/`--skip`, `aicad._build._verdicts`): every
    part's `checks()` declares first, then `select` is called once with the
    names of all the declared checks, in order, and their functions (R2 fix
    H1: `Declaration.function`, None for none), and returns which run (by name
    and function);
    the others are not measured. It may raise to refuse them all (none runs).
    A failed `checks()` is reported whatever it keeps.

    With `store` (an `aicad.check_cache.CheckStore`) a check whose key it holds
    is replayed, and every other keyed one is stored as it is measured: a check
    `select` keeps is keyed as in a full run (every check is still declared).

    F1: a deferred declaration (`deferred = True` on its class: `build_order`)
    is declared and not run, its `"<part>: <label>"` added to `skipped`, unless
    `deferred` (the fab pack's run) or `named(label)` (`CheckFilter.names`:
    `--only build_order`) says to run it. Such a run declares a default one
    on every assembly with more than one child that is not a cable and no
    `build_order` of its own (the plan's Decision 3).

    `pairs` (when given) is where the pairs of parts its `no_interference` and `threads_mate` checks measure are
    added, declared whether run or not. The run's memos are one `aicad.check_run.CheckRun`."""
    from aicad.kernel.mass import MassReader  # here: kernel.mass imports nothing of this module, but keeps it light

    # one run's memos (`aicad.check_run`), and what it reports back: the deferred checks skipped, the pairs measured
    check_run = CheckRun(mass=MassReader(built, profile), skipped=skipped, pairs=pairs)
    run = (deferred, named, skipped)
    defaults = deferred or (named is not None and named("build_order"))
    from aicad.kernel import check_pool

    work, parallel = check_pool.WORK.get(), check_pool.PARALLEL.get()
    # taken by this run alone: a build inside a check measures serially, in this process
    tokens = check_pool.WORK.set(None), check_pool.PARALLEL.set(None)
    try:
        return _run_checks(built, profile, on_error, select, store, check_run, run, defaults, work, parallel)
    finally:
        check_pool.WORK.reset(tokens[0])
        check_pool.PARALLEL.reset(tokens[1])


def _run_checks(built: Built, profile: Profile, on_error: OnError, select, store, check_run: CheckRun, run,
                defaults: bool, work, parallel) -> list[CheckResult]:
    results: list[CheckResult] = []
    with running(check_run):
        if select is None and not defaults and work is None and parallel is None:
            for node in _walk(built):
                _stage("checks", node.part)
                results += _run_part(node, profile, on_error, store=store, run=run)
        else:
            declared = [(node, *_declared(node, on_error)) for node in _walk(built)]
            if defaults:
                _default_orders(declared)
            # R2 fix H1: each check's function beside its name (`--only tip_ok` keeps `tip_ok(..., name="wood")`)
            wants = None if select is None else select([label for _, _, labels in declared for label in labels],
                                                       [d.function for _, (found, _), _ in declared for d in found])
            if work is not None:  # a check worker (`check_pool.worker_main`): its tasks alone, then it ends
                _work(declared, profile, on_error, store, *work)
            if parallel is not None:
                return _spread(declared, profile, on_error, wants, store, run, parallel)
            for node, found, _ in declared:
                _stage("checks", node.part)
                results += _run_part(node, profile, on_error, found, wants, store, run=run)
    return results


def _watched(node: Built, run: Callable[[], object]) -> tuple[object, list, bool]:
    """`(run(), reads, clean)`: a measurement of a check of `node`, as `CheckStore.measure` watches a keyed one (the
    project files it read; whether no user code ran inside it), under `_CHECKING` as `_run_part` sets it, stored
    nowhere."""
    from aicad import verdicts
    from aicad.check_cache import _WATCH
    from aicad.checks import _CHECKING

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
    from aicad.checks import _CHECKING

    token = _CHECKING.set(node.part)
    try:
        return decl.label if own else label_of(node, decl)
    finally:
        _CHECKING.reset(token)


def _measure_split(node: Built, decl: Declaration, profile: Profile, on_error: OnError, declared: list, mates: dict,
                   split) -> CheckResult:
    """`decl` measured as `_run_declared` measures it, `split` (a `check_pool.Split`) installed: one piece of it
    (`split.only`; `check_pool.Piece` raised once measured), or the whole, its pieces measured taken as they are."""
    from aicad.kernel.check_pool import SPLIT

    narrow = [d for d in declared if isinstance(d, MinWall) and d.on is not None]
    token = SPLIT.set(split)
    try:
        return _run_declared(node, decl, profile, on_error, narrow, mates, declared)
    finally:
        SPLIT.reset(token)


def _measure_piece(node: Built, decl: Declaration, profile: Profile, on_error: OnError, declared: list, mates: dict,
                   k: int) -> tuple[CheckResult | None, list, bool, float]:
    """`(result, reads, clean, seconds)` of piece `k` of `decl` (`check_pool.Split`): None when it has no such piece,
    or stopped before it (a refusal: the whole check measures that)."""
    from aicad.kernel.check_pool import Piece, Split

    split = Split(_label(node, decl, own=True), k)

    def run():
        try:
            _measure_split(node, decl, profile, on_error, declared, mates, split)
        except Piece:
            pass
        return split.got.get(k)

    started = time.perf_counter()
    result, reads, clean = _watched(node, run)
    return result, reads, clean, time.perf_counter() - started


def _work(declared: list, profile: Profile, on_error: OnError, store, tasks: list, writer) -> None:
    """A check worker's share (`check_pool`): each task's declaration found as the parent found it (the same label
    at the same place and, keyed, the same check-cache key: the same tree, declaration and siblings; else the worker
    ends and the parent measures its share), measured (a piece of it, for a task that names one), and written as a
    `check_pool.Done`; then the worker ends (nothing after the checks is its to do)."""
    import os
    import pickle

    from aicad import verdicts
    from aicad.kernel.check_pool import Done

    mates: dict = {}
    for k, task in enumerate(tasks):
        node, (found, _), _ = declared[task.node] if task.node < len(declared) else (None, ([], None), [])
        if node is None or task.index >= len(found) or _label(node, found[task.index]) != task.label:
            writer.close()
            os._exit(6)
        decl = found[task.index]
        if task.key is not None and (store is None or store.key(node, decl, found) != task.key):
            writer.close()  # another tree than the parent's (a source saved since it loaded): not this worker's
            os._exit(6)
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
    writer.close()
    os._exit(0)


def _spread(declared: list, profile: Profile, on_error: OnError, wants, store, run, recipe) -> list[CheckResult]:
    """`run_checks` over this process and check workers (`check_pool`, spec §2): every check kept as `_run_part_checks`
    keeps it, replayed where `store` holds it, and the rest planned longest first over the processes, a long `Swept`
    as one task per sweep (`check_pool.Split`, spec §7); this process measures its share while the workers measure
    theirs, then takes their results (stored as `store.measure` stores them), measures what no worker finished, and
    measures each split check whole over its pieces. The results in `_run_part_checks`' order. Serial (each node's
    checks measured in turn) when the checks left are estimated under `check_pool.minimum()`."""
    import pickle

    from aicad import verdicts
    from aicad.kernel import check_pool

    deferred, named, skipped = run
    slots: list[list] = []  # per node: (index, replayed result or None), in order
    errors: list = []
    todo: list[tuple[int, int, str]] = []  # (node, index, label) to measure
    keys: dict[tuple[int, int], str | None] = {}
    for n, (node, (found, error), names) in enumerate(declared):
        part = node.part
        pairs = memo("pairs")
        if pairs is not None:
            pairs += [(d.a, d.b) for d in found if isinstance(d, NoInterference)]
            pairs += [(d.screw.owner, d.nut.owner) for d in found if isinstance(d, ThreadsMate)]
        row: list = []
        for i, decl in enumerate(found):
            name = names[i]  # as `_declared` read it, under `_CHECKING` as the serial run reads it (A1)
            if wants is not None and not wants(name, decl.function):
                continue
            if getattr(decl, "deferred", False) and not (deferred or (named is not None and named(name))):
                if skipped is not None:
                    skipped.append(f"{part.path}: {name}")
                continue
            label, hit = _label(node, decl), None
            if store is not None:
                with span("check.key"):
                    keys[n, i] = key = store.key(node, decl, found)
                if key is not None:
                    with span("check.replay"):
                        hit = store.load(key, label)
            row.append((i, hit))
            if hit is None:
                todo.append((n, i, label))
        slots.append(row)
        errors.append(error)

    def decl_of(n: int, i: int) -> Declaration:
        return declared[n][1][0][i]

    times = check_pool.read_times(recipe.root_dir)
    costs = [check_pool.estimate(label, type(decl_of(n, i)).__name__, times) for n, i, label in todo]
    measured: dict[tuple[int, int], CheckResult] = {}
    seconds: dict[str, float] = {}
    mates_of: dict[int, dict] = {}

    def mates(n: int) -> dict:
        return mates_of.setdefault(n, {d: None for d in declared[n][1][0] if isinstance(d, ThreadsMate)})

    def narrow(n: int) -> list:
        return [d for d in declared[n][1][0] if isinstance(d, MinWall) and d.on is not None]

    def whole(n: int, i: int, label: str) -> None:
        node, (found, _), _ = declared[n]
        decl = found[i]
        _stage("checks", node.part)
        if store is None:
            result, reads, _ = _watched(node, lambda: _run_declared(node, decl, profile, on_error, narrow(n),
                                                                    mates(n), found))
            outer = verdicts._reads.get()
            if outer is not None:
                outer.extend(reads)
        else:
            from aicad.checks import _CHECKING

            token = _CHECKING.set(node.part)
            try:
                result = store.measure(keys.get((n, i)), label, lambda: _run_declared(
                    node, decl, profile, on_error, narrow(n), mates(n), found))
            finally:
                _CHECKING.reset(token)
        measured[n, i] = result
        seconds[label] = result.seconds or 0.0

    if check_pool.wanted() < 2 or not todo or sum(costs) < check_pool.minimum():
        for n, i, label in todo:
            whole(n, i, label)
        return _assembled(declared, slots, errors, measured)

    # a long `Swept`, one task per sweep (C2): its pieces planned as tasks of their own, measured whole at the end
    tasks: list = []
    task_costs: list[float] = []
    for (n, i, label), cost in zip(todo, costs):
        decl = decl_of(n, i)
        count = len(getattr(decl, "sweeps", ())) if type(decl).__name__ == "Swept" else 0
        if count > 1 and cost >= check_pool.SPLIT_MIN:
            for k in range(count):
                tasks.append(check_pool.Task(n, i, label, k, keys.get((n, i))))
                task_costs.append(check_pool.estimate(check_pool.piece_label(label, k), "", times, cost / count))
        else:
            tasks.append(check_pool.Task(n, i, label, None, keys.get((n, i))))
            task_costs.append(cost)
    processes = min(check_pool.wanted(), len(tasks))
    pieces: dict[tuple[int, int], dict] = {}  # (node, index) -> {piece: (result, reads, clean, seconds)}

    def own(task) -> None:
        if task.part is None:
            whole(task.node, task.index, task.label)
            return
        node, (found, _), _ = declared[task.node]
        _stage("checks", node.part)
        pieces.setdefault((task.node, task.index), {})[task.part] = _measure_piece(
            node, found[task.index], profile, on_error, found, mates(task.node), task.part)

    shares = check_pool.plan(task_costs, processes)
    pool = check_pool.Pool(recipe, [[tasks[k] for k in share] for share in shares[1:] if share])
    try:
        for k in shares[0]:
            own(tasks[k])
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
        seconds[task.label] = d.seconds
    for task in left:  # a worker that failed: its share measured here
        own(task)
    for (n, i), got in pieces.items():  # each split check whole, over its pieces
        node, (found, _), _ = declared[n]
        decl, label = found[i], _label(node, found[i])
        split = check_pool.Split(_label(node, decl, own=True), None, {k: r for k, (r, _, _, _) in got.items() if r is not None})
        _stage("checks", node.part)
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
        seconds[label] = spent
        seconds.update({check_pool.piece_label(label, k): s for k, (_, _, _, s) in got.items()})
    check_pool.write_times(recipe.root_dir, seconds, {_label(declared[n][0], declared[n][1][0][i])
                                                      for n, row in enumerate(slots) for i, _ in row})
    return _assembled(declared, slots, errors, measured)


def _assembled(declared: list, slots: list, errors: list, measured: dict) -> list[CheckResult]:
    """`_spread`'s results in `_run_part_checks`' order: each node's kept checks (replayed or measured), flagged, then
    its `checks()`' failure."""
    results: list[CheckResult] = []
    for n, (row, error) in enumerate(zip(slots, errors)):
        node, (found, _), _ = declared[n]
        for i, hit in row:
            results.append(_flagged(found[i], hit if hit is not None else measured[n, i]))
        if error is not None:
            message, source, code = error
            results.append(CheckResult("checks", node.part.path, FAIL, message, source=source or node.part._source,
                                       code=code))
    return results


def _default_orders(declared: list) -> None:
    """F1 (Decision 3): a default `build_order` on every assembly with more than one child that is not a cable and
    no `build_order` of its own, its label added (`declared`: `run_checks`' `(node, (found, error), labels)` rows).
    Where none is declared anywhere that is every such assembly; where some are (the root's alone), the rest still
    get theirs, so no sub-assembly's section is dropped from the pack."""
    from aicad.fab.declare import BuildOrder

    for node, (found, _), labels in declared:
        if any(isinstance(d, BuildOrder) for d in found):
            continue
        if node.part.kind == "assembly" and sum(not _is_wiring(c.part) for c in node.children.values()) > 1:
            decl = BuildOrder(default=True, function="build_order")
            found.append(decl)
            labels.append(decl.label)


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


def _run_part(node: Built, profile: Profile, on_error: OnError, found=None, wants=None,
              store=None, run=(False, None, None)) -> list[CheckResult]:
    """`node`'s checks: those its `checks()` declares, or `found` (`_declared`'s, made earlier), each that `wants`
    keeps (all without it), through the check cache's `store` (when given); and its `checks()`' failure. `run`:
    `run_checks`' `(deferred, named, skipped)`."""
    from aicad.checks import _CHECKING

    token = _CHECKING.set(node.part)  # A1: names below a direct child read as paths from here (`short_name`)
    try:
        declared, error = found if found is not None else _declare(node, on_error)
        return _run_part_checks(node, profile, on_error, declared, error, wants, store, run)
    finally:
        _CHECKING.reset(token)


def _declared(node: Built, on_error: OnError) -> tuple[tuple[list[Declaration], tuple | None], list[str]]:
    """`(_declare's (declared, error), their labels)`, under `_CHECKING` as the checks run (A1: a label names a part
    below a direct child by its path from here, `short_name`, as the result's row does), after the `checks` stage (a
    crash in `checks()` is worded by it; `run_checks` reports the stage again as the kept checks are measured)."""
    from aicad.checks import _CHECKING

    _stage("checks", node.part)
    token = _CHECKING.set(node.part)
    try:
        found = _declare(node, on_error)
        return found, [d.label for d in found[0]]
    finally:
        _CHECKING.reset(token)


def records_of(node: Built) -> list:
    """F1: the records (`aicad.fab.declare.Record`: buy, step_note) `node`'s checks() yields, in order; its checks are
    not run. A failing checks() is the build's to report, so its records before the failure are kept; but a record
    that refuses (`buy("PSU", 1, why="")`, `bad-check-args`) is raised here, at its line, naming the fix."""
    from aicad.checks import _CHECKING
    from aicad.fab.declare import Record

    seen = (memo("records") or {}).get(id(node.part))
    if seen is not None and seen[0] is node.part:  # declared in this run: as it read them
        return list(seen[1])
    token = _CHECKING.set(node.part)
    try:
        out = []
        try:
            declared_by = node.part.checks()
            for d in () if declared_by is None or isinstance(declared_by, Declaration) else declared_by:
                if isinstance(d, Record):
                    out.append(d)
        except AicadError as err:
            if getattr(err, "code", None) == "bad-check-args" and str(err).startswith(("buy", "step_note")):
                raise
        except (Exception, SystemExit):  # noqa: BLE001 - the build reported it
            pass
        return out
    finally:
        _CHECKING.reset(token)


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
        from aicad.fab.declare import Record

        records = []
        store = memo("records")  # F1: by the part's id, so build_order's step notes are read without running
        # checks() again (user code, `_Watch`)
        if store is not None:
            store[id(part)] = (part, records)  # the part kept: its id is not reused while the run lasts
        for decl in declared_by:
            if isinstance(decl, Record):
                records.append(decl)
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
    from aicad.kits.fdm import seam_checks  # E1: an fdm.split's seams bring their screw_fits

    declared += seam_checks(part)
    return declared, error


def _run_part_checks(node: Built, profile: Profile, on_error: OnError, declared: list[Declaration],
                     error: tuple | None, wants=None, store=None, run=(False, None, None)) -> list[CheckResult]:
    part = node.part
    narrow = [d for d in declared if isinstance(d, MinWall) and d.on is not None]
    mates = {d: None for d in declared if isinstance(d, ThreadsMate)}  # each measured once, a failing pair's hint
    deferred, named, skipped = run

    def kept(decl) -> bool:
        if wants is not None and not wants(decl.label, decl.function):
            return False
        if getattr(decl, "deferred", False) and not (deferred or (named is not None and named(decl.label))):
            if skipped is not None:  # F1: declared, run only by the pack or --only (`BuildResult.deferred`)
                skipped.append(f"{part.path}: {decl.label}")
            return False
        return True

    pairs = memo("pairs")  # `parts-overlap` leaves the pairs these measure to them (`overlaps.measured_by_checks`)
    if pairs is not None:
        pairs += [(d.a, d.b) for d in declared if isinstance(d, NoInterference)]
        pairs += [(d.screw.owner, d.nut.owner) for d in declared if isinstance(d, ThreadsMate)]
    # what is not run is still declared: a min_wall's narrower ones, holds' joints and belt_ok's moves read them all
    results = [_flagged(decl, _run_cached(node, decl, profile, on_error, narrow, mates, declared, store))
               for decl in declared if kept(decl)]
    if error is not None:
        message, source, code = error
        results.append(CheckResult("checks", part.path, FAIL, message, source=source or part._source, code=code))
    return results


def _flagged(decl: Declaration, result: CheckResult) -> CheckResult:
    """`result` with what its warning flags (`CheckResult.flags`, from `decl.warn_flags()`: a screw_fits' into=
    holes), so `allow(code, on=)` narrows it; set here, after a run or a replay, since the check cache stores none."""
    if result.warns is None or not hasattr(decl, "warn_flags"):
        return result
    from dataclasses import replace

    return replace(result, flags=decl.warn_flags())


def _run_cached(node: Built, decl: Declaration, profile: Profile, on_error: OnError, narrow: list,
                mates: dict, declared: list, store) -> CheckResult:
    """`decl`'s result: replayed from `store` (the check cache) when it holds its key, else measured
    (`_run_declared`) and stored."""
    if store is None:
        return _run_declared(node, decl, profile, on_error, narrow, mates, declared)
    from aicad.check_cache import label_of

    label = label_of(node, decl)
    with span("check.key"):
        key = store.key(node, decl, declared)
    if key is not None:
        with span("check.replay"):
            hit = store.load(key, label)
        if hit is not None:
            return hit
    return store.measure(key, label, lambda: _run_declared(node, decl, profile, on_error, narrow, mates, declared))


def _run_declared(node: Built, decl: Declaration, profile: Profile, on_error: OnError,
                  narrow: list | None = None, mates: dict | None = None, declared: list | None = None) -> CheckResult:
    started = time.perf_counter()  # its `seconds`: a slow build names its slowest check groups (`slowest_of`)
    try:
        with span(f"check.{type(decl).__name__}"):
            result = _run_one(node, decl, profile, narrow or [], mates, declared or [])
    except (Exception, SystemExit) as err:
        message, source, code = _handled(on_error, err, node.part.path)
        result = CheckResult(decl.label, node.part.path, FAIL, message, source=source or decl.source, code=code)
    return dataclasses.replace(result, seconds=time.perf_counter() - started)


def _mate(node: Built, decl, mates: dict | None):
    """`decl`'s (a `ThreadsMate`) outcome, measured once per checks() (`mates`: decl -> Outcome or None)."""
    from aicad.kernel.thread_checks import measure_threads_mate

    if mates is None:
        return measure_threads_mate(node, decl)
    if mates.get(decl) is None:
        mates[decl] = measure_threads_mate(node, decl)
    return mates[decl]


def _phase_hint(node: Built, decl: NoInterference, result: CheckResult, mates: dict | None) -> CheckResult:
    """A failing `no_interference` of a screw and its nut whose `threads_mate` (declared in the same checks())
    passes: the thread is built at a phase where it overlaps, so the message names the turn to build it at (G2a
    final fixes P2: the after-probe's 29mm³)."""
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
class Call:
    """What one measurement is handed (`Measured`'s functions' third argument): what the checks of one `checks()`
    share (the profile; `declared`, every declaration of it; `narrow`, its narrowed `min_wall`s; `mates`, each
    `threads_mate` outcome measured once) and `named`, what the declaration type's `names` returned."""

    profile: Profile
    declared: list
    narrow: list
    mates: dict | None
    named: object = None

    def again(self, node: Built, decl: Declaration) -> CheckResult:
        """Another declaration of the same `checks()` measured as the run measures it (a `turns`' pressed pairs
        measure their sweep through it, `kernel.trips.sweep_pressed`)."""
        return _run_one(node, decl, self.profile, self.narrow, self.mates, self.declared)


@functools.cache
def _resolved(where: str) -> Callable:
    """A `Measured` function, `"module:function"`, imported on first use."""
    from importlib import import_module

    module, name = where.split(":")
    return getattr(import_module(module), name)


def _run_one(node: Built, decl: Declaration, profile: Profile, narrow: list | None = None,
             mates: dict | None = None, declared: list | None = None) -> CheckResult:
    """`decl` measured by its type's `measured_by` (`aicad.checks.Measured`): its `names` unguarded, then its
    `measure`, guarded unless the type says not."""
    how = type(decl).measured_by
    if how is None:
        raise ModelError(f"unsupported check {type(decl).__name__}", path=node.part.path, code="unsupported-check",
                         source=decl.source)
    call = Call(profile, declared or [], narrow or [], mates)
    if how.names is not None:
        call.named = _resolved(how.names)(node, decl, call)
    measure = _resolved(how.measure)
    if not how.guarded:
        return measure(node, decl, call)
    try:
        return measure(node, decl, call)
    except AicadError as err:
        return _result(node, decl, FAIL, f"{decl.label}: {_own_message(err, node.part.path)}", code=err.code)
    except Exception as err:
        return _result(node, decl, FAIL, f"{decl.label}: the kernel failed to measure this check ({err})")


# --- the measurers of `aicad.checks`' own declarations (`Measured`) ---------------------------------------------


def run_refused(node: Built, decl: Refused, call: Call) -> CheckResult:
    """R1 batch 9: refused at its line in checks(): this check's failure alone."""
    raise decl.error


def run_check(node: Built, decl: Check, call: Call) -> CheckResult:
    return _check(node, decl)


def name_pair(node: Built, decl: "NoInterference | PartDistance", call: Call) -> list:
    """The two parts the check names, each placed (a direct child, or exported up to one)."""
    return [_child(node, p, decl) for p in (decl.a, decl.b)]


def name_fits(node: Built, decl: Fits, call: Call) -> list:
    placed = [_child(node, p, decl) for p in (decl.x, decl.inside)]
    if decl.inside is node.part and isinstance(node.part, Assembly):
        raise ModelError("an Assembly has no body; name the part to fit inside", path=node.part.path,
                         code="needs-body", source=decl.source)
    return placed


def name_stack(node: Built, decl: StackCheck, call: Call) -> list:
    return [_child(node, decl.part, decl)]


def run_no_interference(node: Built, decl: NoInterference, call: Call) -> CheckResult:
    return _phase_hint(node, decl, _no_interference(node, decl, *call.named), call.mates)


def run_fits(node: Built, decl: Fits, call: Call) -> CheckResult:
    return _fits(node, decl, *call.named)


def run_part_distance(node: Built, decl: PartDistance, call: Call) -> CheckResult:
    return _part_distance(node, decl, *call.named)


def run_apart(node: Built, decl, call: Call) -> CheckResult:
    """`apart(a, b, at_least)`: the smallest distance between every body of `a` and every body of `b`, as
    placed, against `at_least`, located at the nearest points."""
    a, b = call.named
    best = None
    for _, x in _placed_bodies(a):
        for _, y in _placed_bodies(b):
            d = BRepExtrema_DistShapeShape(x.shape, y.shape)
            d.Perform()
            if d.IsDone() and (best is None or d.Value() < best[0]):
                p, q = d.PointOnShape1(1), d.PointOnShape2(1)
                best = (d.Value(), (p.X(), p.Y(), p.Z()), (q.X(), q.Y(), q.Z()))
    if best is None:
        return _result(node, decl, FAIL, f"{decl.label}: no bodies to measure", code="not-measurable")
    value, p, q = best
    limit = float(decl.at_least.value)
    where = f"nearest at {_local_text(node, p)} on {a.part.path} and {_local_text(node, q)} on {b.part.path}"
    if value < limit - 1e-9:
        return _result(node, decl, FAIL, f"{decl.label}: {value:.3g}mm apart, under {limit:g}mm: {where}",
                       value * mm, Bound(">=", decl.at_least), location=p, said=True)
    return _result(node, decl, PASS, f"{decl.label}: {value:.3g}mm apart (at least {limit:g}mm), {where}",
                   value * mm, Bound(">=", decl.at_least), location=p, said=True)


def run_stack_check(node: Built, decl: StackCheck, call: Call) -> CheckResult:
    return _stack_check(node, decl, *call.named)


def run_min_wall(node: Built, decl: MinWall, call: Call) -> CheckResult:
    return _min_wall(node, decl, call.profile, call.narrow)


def run_max_overhang(node: Built, decl: MaxOverhang, call: Call) -> CheckResult:
    return _max_overhang(node, decl, call.profile)


def run_gap(node: Built, decl: Gap, call: Call) -> CheckResult:
    return _gap(node, decl)


def run_smooth(node: Built, decl: Smooth, call: Call) -> CheckResult:
    return _smooth(node, decl)


def run_threads_mate(node: Built, decl: ThreadsMate, call: Call) -> CheckResult:
    o = _mate(node, decl, call.mates)
    return _result(node, decl, o.status, o.message, o.measured, o.expected, code=o.code, location=o.location)


def name_sweep(node: Built, decl: "RigidSweep | Swept", call: Call) -> None:
    """A1 final fixes: the parts the user named (a pair, also=), exported."""
    for p in decl.named:
        _child(node, p, decl)


def _pressed(decl: "RigidSweep | Swept") -> bool:
    """W3: whether the sweep carries a switch's actuator's pairs (Decision 24)."""
    return bool(getattr(decl, "pressed", ())) or any(w.pressed for w in getattr(decl, "sweeps", ()))


def run_rigid_sweep(node: Built, decl: RigidSweep, call: Call) -> CheckResult:
    if _pressed(decl):
        from aicad.kernel.trips import sweep_pressed

        return sweep_pressed(node, decl, call.declared, lambda d: call.again(node, d))
    return _allow_note(_rigid_sweep(node, decl), decl.allow)


def run_swept(node: Built, decl: Swept, call: Call) -> CheckResult:
    """G2b: two slides, each pair along its own relative motion."""
    if _pressed(decl):
        from aicad.kernel.trips import sweep_pressed

        return sweep_pressed(node, decl, call.declared, lambda d: call.again(node, d))
    return _allow_note(_swept(node, decl), decl.allow)


def _exported(node: Built, motion, decl: Declaration) -> None:
    """Refuse a `mech` motion a check names (a slide, a follower, a drives' train) that a sub-assembly below `node`
    holds but does not export (A1 spec §2), naming the export to add (`mech.checks.unexported`)."""
    from aicad.errors import ADDRESSING
    from aicad.kits.mech.checks import unexported
    from aicad.kits.mech.slide import Exported

    fix = unexported(node.part, motion) if isinstance(motion, Exported) else None
    if fix is not None:
        raise EncapsulationError(f"{motion!r} moves parts of {rel(node, motion.part.owner)}, which does not export it: "
                                 f"{fix}" + ADDRESSING, path=node.part.path, source=decl.source)


def _home(node: Built, part, decl: Declaration, motion=None, links=()) -> Built:
    """Where a mechanism's check is measured (A1): the lowest assembly holding both `part` (a motor, a rod, a servo, a
    belt, named directly or through its export: `_child` refuses an unexported one) and `motion` (the slide, swing or
    follower it measures, when it names one), so the motion's axes, belt and moves are read there. That is the
    motion's own assembly when `part` lives deeper (a motor exported from its mount: reached from there through its
    export), `part`'s when the motion is its or has none, and the assembly holding both when the motion is the deeper
    (its parts then below the measuring assembly, keyed by `rel`); `node` itself when that is the checking part.
    `links` (a drives' belt and pulley, A1 batch) are held there too, so the band is solved where it lives."""
    _child(node, part, decl)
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
    return node if holder is node.part else _unit_of(node, holder, decl)


def _reported(node: Built, result: CheckResult) -> CheckResult:
    """A result measured in a sub-assembly (`_home`) reported at the checking part, its location in its frame."""
    if result.path == node.part.path:
        return result
    local = None if result.location is None or result.local_location is None else node.to_local(result.location)
    return dataclasses.replace(result, path=node.part.path, local_location=local)


def _names(message: str, path: str) -> bool:
    """Whether `message` names `path` as whole path components: `holder.a`
    is named in "holder.a has no body" and "see holder.a.", not in
    "holder.ab ...", "xholder.a ..." or "holder.a.b ..."."""
    return re.search(rf"(?<![\w.]){re.escape(path)}(?!\w|\.\w)", message) is not None


def _own_message(err: AicadError, check_path: str) -> str:
    """The error's message without its `path: ` prefix when that path is
    the check's own (`check_path`, already a column of the result) or the
    message already names it (`holder.a has no body to measure`), so a check
    result never repeats it; otherwise the full `path: message`."""
    if err.path is None or err.path == check_path or _names(err.message, err.path):
        return err.message
    return str(err)


def _child(node: Built, part: "Part | PartPattern", decl: Declaration) -> Built:
    """The placed, evaluated subtree of `part`, a part the check names: the checking part itself (its own body only),
    a direct child, or a part exported up to one (A1, `kernel.units.resolve`). A part pattern is a group: a `Built`
    whose `part` is the pattern and whose children are its instances (`_units`)."""
    return resolve(node, part, decl)


def _unit_of(node: Built, part, decl: Declaration) -> Built:
    """A sweep's unit (A1): any part below `node`, as the kit's declaration vouched for it (`resolve(named=False)`).
    Kept for the run (W3 speed pass: a sweep asks at every pose); a refusal is raised each time."""
    return memoised("unit_of", node, part, lambda: resolve(node, part, decl, named=False))


def _units(built: Built) -> list[Built]:
    """What a check measures one by one: a pattern group's instances, else
    `built` itself (a part or an assembly, with all its bodies); a drag chain
    its closed envelope (`_measured`)."""
    return [_measured(u) for u in (built.children.values() if isinstance(built.part, PartPattern) else [built])]


def _measured(unit: Built) -> Built:
    """`unit` as a check measures it (W1 review fix, soundness 3): a `DragChain` its closed envelope where it is built
    (`kernel.chains.envelope_of`: R1's solid, which its crossbars and cables fill; it is drawn as its open channel),
    an assembly holding one (at any depth) with each such chain so (fix batch 2: measured whole, it read the open
    channel), made once for the placed unit and kept on it (one object, so a sweep's pairs keyed by it stay one); any
    other unit itself."""
    from aicad.kernel.chains import envelope_of, is_chain

    found = unit.__dict__.get("_measured_envelope")
    if found is not None:
        return found
    if is_chain(unit.part):
        found = envelope_of(unit, {})
    else:
        children = {k: c if c.part.kind == "tool" else _measured(c) for k, c in unit.children.items()}
        same = all(children[k] is c for k, c in unit.children.items())
        found = unit if same else dataclasses.replace(unit, children=children)
    unit.__dict__["_measured_envelope"] = found  # itself too: a tree is walked once
    return found


def _result(node: Built, decl: Declaration, status: str, message: str, measured=None, expected=None, *,
            code: str | None = None, location=None, marks=(), said: bool = False, warns: str | None = None,
            inputs=()) -> CheckResult:
    """A check's result. `said`: the message already says where (a gap's nearest points), so the text form adds
    no location line (`local_location` is left unset). `warns`: a passing check's allowable warning code, `inputs`
    an engineering check's record (G2b)."""
    ports = tuple(p for p in (decl.a, decl.b) if isinstance(p, Port)) if isinstance(decl, Gap) else ()
    return CheckResult(decl.label, node.part.path, status, message, measured, expected, decl.source,
                       code=code, location=location, ports=ports, marks=tuple(marks),
                       local_location=None if location is None or said else node.to_local(location),
                       warns=warns, inputs=tuple(inputs))


def _local_text(node: Built, point) -> str:
    """`(x, y, z)mm`: a world point in `node`'s own frame, rounded to 0.01mm (L1: what a failure names)."""
    return point_text(node.to_local(point))


def _placed_bodies(node: Built):
    """`(built, body)` for every body in `node`'s subtree, as placed (a
    `Tool` child left out: it only cuts)."""
    if node.body is not None:
        yield node, node.body
    for child in node.children.values():
        if child.part.kind != "tool":
            yield from _placed_bodies(child)


def _local_bodies(node: Built):
    """`(built, shape)` for every body in `node`'s subtree, as modelled (a
    `Tool` child left out: it only cuts)."""
    if node.local_body is not None:
        yield node, node.local_body.shape
    for child in node.children.values():
        if child.part.kind != "tool":
            yield from _local_bodies(child)


def _shape(built: Built):
    solids = built.solids()
    if not solids:
        raise ModelError(f"{built.part.path} has no body to measure", path=built.part.path, code="needs-body")
    return built.shape


def _in_frame_of(node: Built, shape):
    """`shape` (placed, in the world) in `node`'s own frame: what its part's levels and offsets are in."""
    return shape if node.placement is None else shape.Moved(TopLoc_Location(node.placement.Inverted()))


def _mm_text(value: float) -> str:
    """A length in mm as `Stack.explain` shows it (to 6 places, no trailing zeros): a real miss is never rounded
    to 0."""
    return f"{round(value, 6) + 0.0:g}"


def _stack_check(node: Built, decl: StackCheck, placed: Built) -> CheckResult:
    """Each unit of `placed` (a pattern's instances) spans its level along the stack's axis within `tol` (or,
    `within`, lies inside it), its tight bounds read in the checking part's frame; a failure names both ends of the first unit off its level,
    located at the middle of its failing end."""
    i = "xyz".index(decl.stack.axis)
    bottom, top = decl.stack[decl.layer]
    want_lo, want_hi, tol = bottom.value, top.value, decl.tol.value
    level = f"{_mm_text(want_lo)}..{_mm_text(want_hi)}mm"
    spans = []
    for unit in _units(placed):
        b = _tight_bounds(_in_frame_of(node, _shape(unit)))
        lo, hi = b[i], b[i + 3]
        problems = []
        miss_lo, miss_hi = lo - want_lo, hi - want_hi
        if lo < want_lo - tol - _EPS:
            problems.append(f"{_mm_text(want_lo - lo)}mm below its bottom")
        elif lo > want_lo + tol + _EPS and not decl.within:
            problems.append(f"{_mm_text(lo - want_lo)}mm above its bottom")
        if hi > want_hi + tol + _EPS:
            problems.append(f"{_mm_text(hi - want_hi)}mm proud of its top")
        elif hi < want_hi - tol - _EPS and not decl.within:
            problems.append(f"{_mm_text(want_hi - hi)}mm short of its top")
        centre = [(b[k] + b[k + 3]) / 2 for k in range(3)]
        if problems:
            centre[i] = hi if problems[-1].endswith("top") else lo
        name = unit.part.path.removeprefix(f"{node.part.path}.")
        fix = ""
        if problems and decl.within:
            thick, room = hi - lo, want_hi - want_lo
            if thick <= room + tol + _EPS:  # it fits: move it in
                fix = f"; move {name} by {_mm_text(want_lo - lo if lo < want_lo else want_hi - hi)}mm along " \
                      f"{decl.stack.axis}"
            else:
                fix = (f"; its thickness is {_mm_text(thick)}mm, more than the level's {_mm_text(room)}mm: change "
                       f"the level (levels.with_({decl.layer}={_mm_text(thick)}*mm)) or the part")
        elif problems:
            if abs(miss_lo - miss_hi) <= tol + _EPS:  # as thick as its level, only offset: move it
                fix = f"; move {name} by {_mm_text((miss_lo + miss_hi) / -2)}mm along {decl.stack.axis}"
            else:
                thick = _mm_text(hi - lo)
                fix = (f"; its thickness is {thick}mm, the level's {_mm_text(want_hi - want_lo)}mm: change the "
                       f"level (levels.with_({decl.layer}={thick}*mm)) or the part")
        span = f"{name} spans {decl.stack.axis} {_mm_text(lo)}..{_mm_text(hi)}mm"
        spans.append((span, problems, fix, (lo * mm, hi * mm), node.to_world(tuple(centre))))
    failing = next((s for s in spans if s[1]), None)
    span, problems, fix, measured, location = failing if failing is not None else spans[-1]
    if failing is not None:
        must = ", and it must lie within it" if decl.within else ""
        return _result(node, decl, FAIL, f"{span}, its level is {level}{must}: {' and '.join(problems)}{fix}",
                       measured, (bottom, top), location=location)
    passed = f"within its level {level}" if decl.within else "its level"
    return _result(node, decl, PASS, f"{span}, {passed}", measured, (bottom, top), location=location)


# --- min_wall / max_overhang ---------------------------------------------------------


def _covered(flags, faces, on) -> bool:
    """Whether the wall between `faces` belongs to `on` (a `min_wall(on=)`
    target): every face's flag (the tag of the feature latest in the
    timeline among its tags, `_face_sources`' `flags`; for a face a cut
    made, the cut's too, either covering, `FlagSets`) is `on` or inside
    it. It is the reading `allow("thin-wall", on=)` gives the same wall, so
    the two agree. Both faces must be `on`'s: a lip stood flush on a wall's
    inner face merges with it, and the wall under it (the body's outer face
    to that merged face) stays with the plain `min_wall()`."""
    from aicad.core.part import allow_covers

    found = flags(*faces)
    return bool(found) and all(allow_covers(on, tag) for tag in found)


def _min_wall(node: Built, decl: MinWall, profile: Profile, narrow: list | None = None) -> CheckResult:
    """The thinnest wall of every body in the subtree, as modelled (any
    thickness, so a passing check still reports it). No wall found (no
    opposite flat faces) passes with nothing measured; with `on`, it fails
    (nothing was measured on it, final review B-M3). With `on`, only the
    walls both of whose faces are its (`_covered`); without, the walls a
    sibling `min_wall(on=)` covers are left to it (M2d Task 8)."""
    limit = decl.t if decl.t is not None else profile.min_wall
    expected = Bound(">=", limit)
    thinnest: tuple[float, Built, tuple] | None = None
    others = [] if decl.on is not None else [d.on for d in narrow or ()]
    for built, shape in _local_bodies(node):
        source = _face_sources(built)
        flags = source.flags
        for thickness, a, b, mid in thin_walls(shape, math.inf):
            if _is_bridge_layer(source, a, b) or _is_clamp_tooth(source, a, b):
                continue  # D1: a nut trap's sacrificial bridge is one layer on purpose; G2b: a belt clamp's ridge
            if decl.on is not None and not _covered(flags, (a, b), decl.on):
                continue
            if any(_covered(flags, (a, b), on) for on in others):
                continue
            if thinnest is None or thickness < thinnest[0]:
                thinnest = (thickness, built, mid)
    if thinnest is None:
        if decl.on is not None:  # a check that measured nothing proves nothing (final review B-M3)
            return _result(node, decl, FAIL,
                           f"nothing was measured on {decl.on}: no wall of its own between opposite flat faces "
                           f"(both faces must be {decl.on}'s; a wall it only stands on is its base's); name the "
                           f"feature that makes the wall", None, expected)
        return _result(node, decl, PASS, "no opposite flat faces to measure a wall between", None, expected)
    thickness, built, mid = thinnest
    measured, location = thickness * mm, built.to_world(mid)
    if thickness < limit.value - _EPS:
        return _result(node, decl, FAIL, f"thinnest wall is {measured} (in {built.part.path}), expected {expected}",
                       measured, expected, location=location)
    return _result(node, decl, PASS, f"thinnest wall is {measured}", measured, expected, location=location)


def _max_overhang(node: Built, decl: MaxOverhang, profile: Profile) -> CheckResult:
    """The steepest downward face off the plate, over every body in the
    subtree, each as modelled and on its own plate, leaving out a round that
    prints (`max_round_top`): the lint's own `overhangs` reading against the
    check's limit, so the two agree face for face (a teardrop's clip, a
    short bridge, left out by both, M6a). No downward face measures 0deg.
    Each body is read along its own part's print direction (L1:
    `print_direction_of`)."""
    limit = decl.a if decl.a is not None else profile.max_overhang
    expected = Bound("<=", limit)
    steepest, where, location = 0.0, None, None
    for built, shape in _local_bodies(node):
        source = _face_sources(built)
        direction = print_direction_of(built.part, profile).value
        for found in overhangs(shape, direction, limit.value, profile.max_round_top.value,
                               everything=True, plate=profile.layer_height.value):
            if _is_clip_face(source, found.face):
                continue  # M6a: a teardrop's clip is a short bridge (Decision 13), as the lint reads it
            if found.angle > steepest:
                steepest, where, location = found.angle, built.part.path, built.to_world(found.location)
    measured = Quantity(steepest, "angle")
    if steepest > limit.value + OVERHANG_MARGIN:
        return _result(node, decl, FAIL, f"a face in {where} overhangs {measured} from vertical, expected {expected} "
                       "(heuristic: ignores bridges/supports)", measured, expected, location=location)
    return _result(node, decl, PASS, f"steepest overhang is {measured}", measured, expected, location=location)


# --- no_interference / fits ------------------------------------------------------------


def _common(a, b) -> tuple[float, tuple | None]:
    """`(volume, centroid)` of the overlap of `a` and `b`; centroid None
    when there is no overlap."""
    op = nd_common(a, b)
    if not op.IsDone():
        raise _KernelFailure("boolean common did not finish")
    props = volume_props(op.Shape())  # exact on a freeform overlap
    v = max(props.Mass(), 0.0)
    if v <= _EPS:
        return 0.0, None
    c = props.CentreOfMass()
    return v, (c.X(), c.Y(), c.Z())


_FACES_SHOWN = 4  # an overlap names at most this many faces of each part, then "and N more"


def _bounding(op, unit: Built, result) -> tuple[list[str], list[tuple]]:
    """The faces of `unit`'s placed bodies that bound the overlap `result` of `op` (a `BRepAlgoAPI_Common`): each
    one the boolean split into faces of the result (`Modified`) or kept whole, named by its tags; and a world
    point on each of its images (its centroid: every piece of an overlap in pieces), for `render --highlight
    diagnostics`."""
    kept = ShapeMap()
    TopExp.MapShapes_s(result, TopAbs_FACE, kept)
    names, marks = [], []
    for built, body in _placed_bodies(unit):
        for face, name in _named_faces(built, body):
            images = shapes_of(op.Modified(face))
            if images or kept.Contains(face):
                if name not in names:
                    names.append(name)
                marks += [centroid(image) for image in images or [face]]
    return names, marks


_PIECES_SHOWN = 3  # an overlap in pieces names at most this many, largest first, then "and N more pieces"


def _faces_text(names: list[str]) -> str:
    shown = ", ".join(names[:_FACES_SHOWN])
    return shown + (f" and {len(names) - _FACES_SHOWN} more" if len(names) > _FACES_SHOWN else "")


def _box_text(node: Built, shape) -> str:
    """`x 2..5, y -2..5, z 4..10mm`: `shape`'s tight box in `node`'s frame, to 0.01mm."""
    b = _tight_bounds(_in_frame_of(node, shape))
    return ", ".join(f"{axis} {coord_text(b[i])}..{coord_text(b[i + 3])}" for i, axis in enumerate("xyz")) + "mm"


class PlacedPairs:
    """A memo of what a pair of placed shapes measures, keyed by what makes it the same pair: each shape's own
    geometry (its `TShape`, shared within a build by every part of one cache key, M6c Task 3b) and where the second
    sits relative to the first. A rigid placement keeps a volume or a distance, so a pair met again in the same
    relative place (a 1 x 4 brick on another, two studs on: the Lego example's hundreds of them) is read from the
    memo, not measured again. Shapes that are not one shape placed (compounds made per unit) never share a key with
    another pair, so the memo changes no reading."""

    _ROUND = 1e6  # the relative placement's entries to 1e-6 (mm, and unitless for the rotation)

    def __init__(self):
        self._kinds: dict = {}  # hash of the unlocated shape -> [(unlocated shape, kind)]
        self.values: dict = {}

    def _kind(self, shape) -> int:
        bare = shape.Located(TopLoc_Location())
        bucket = self._kinds.setdefault(hash(bare), [])
        for other, kind in bucket:
            if other.IsPartner(bare) and other.Orientation() == bare.Orientation():
                return kind
        kind = sum(len(b) for b in self._kinds.values())
        bucket.append((bare, kind))
        return kind

    def key(self, a, b) -> tuple | None:
        """The pair's key, or None when either placement is not rigid."""
        ta, tb = a.Location().Transformation(), b.Location().Transformation()
        if abs(ta.ScaleFactor() - 1.0) > 1e-12 or abs(tb.ScaleFactor() - 1.0) > 1e-12:
            return None
        rel = ta.Inverted().Multiplied(tb)
        place = tuple(round(rel.Value(r, c) * self._ROUND) for r in (1, 2, 3) for c in (1, 2, 3, 4))
        return (self._kind(a), self._kind(b), place)


def _overlap(node: Built, x: Built, y: Built, sx, sy) -> tuple[float, tuple | None, str, tuple]:
    """`(volume, world point, where, marks)` of the overlap of units `x` and `y` (their shapes `sx`, `sy`): `where`
    its box and centre in `node`'s frame and the faces of each that bound it (L1 spec §4). An overlap in several
    pieces (separate solids) names each piece's volume, box and centre, largest first, and its point is the
    largest piece's centre: one box round them all would span clear space, its centre perhaps in none."""
    op = nd_common(sx, sy)
    if not op.IsDone():
        raise _KernelFailure("boolean common did not finish")
    shape = op.Shape()
    props = volume_props(shape)  # exact on a freeform overlap
    v = max(props.Mass(), 0.0)
    if v <= _EPS:
        return 0.0, None, "", ()
    pieces = []
    for solid in solids_of(shape):
        p = volume_props(solid)
        if p.Mass() > _EPS:
            c = p.CentreOfMass()
            pieces.append((p.Mass(), (c.X(), c.Y(), c.Z()), solid))
    pieces.sort(key=lambda piece: -piece[0])
    if len(pieces) > 1:
        shown = [f"{_volume(pv)} in {_box_text(node, solid)} (centre {_local_text(node, pc)})"
                 for pv, pc, solid in pieces[:_PIECES_SHOWN]]
        rest = len(pieces) - _PIECES_SHOWN
        more = f", and {rest} more piece{'' if rest == 1 else 's'}" if rest > 0 else ""
        point = pieces[0][1]
        box = f"in {len(pieces)} pieces: {', and '.join(shown)}{more}"
    else:
        c = props.CentreOfMass()
        point = (c.X(), c.Y(), c.Z())
        box = f"in {_box_text(node, shape)} (centre {_local_text(node, point)})"
    names_x, marks_x = _bounding(op, x, shape)
    names_y, marks_y = _bounding(op, y, shape)
    centred = _centred_holes(op, x, shape) + _centred_holes(op, y, shape)
    said = (f" ({', '.join(centred)} has no at=, so it sits at its face's centroid: place it with at=[(u, v)] or "
            f"at=[xyz(...)])" if centred else "")  # the orrery probe: a D-bore mid-slot showed only as an overlap
    where = (f"{said} {box}, bounded by {_unit_name(node, x)}: {_faces_text(names_x)}; {_unit_name(node, y)}: "
             f"{_faces_text(names_y)}")
    return v, point, where, tuple(marks_x + marks_y)


def _centred_holes(op, unit: Built, result) -> list[str]:
    """The paths of the user's `Holes` placed without `at=` (at their face's centroid) whose faces in `unit`'s placed
    bodies bound the overlap `result` of `op`, once each; a ready-made part's (aicad's own: a T-nut's thread) are
    centred by design."""
    from aicad.core.features import Holes

    def centred(feature) -> bool:
        owner = getattr(feature, "_owner", None)
        return (isinstance(feature, Holes) and not getattr(feature, "at_given", True)
                and not type(owner).__module__.startswith("aicad."))

    kept = ShapeMap()
    TopExp.MapShapes_s(result, TopAbs_FACE, kept)
    out = []
    for _, body in _placed_bodies(unit):
        for key, tags in body.table.faces.items():
            holes = [t.feature for t in tags if centred(t.feature)]
            if holes and (kept.Contains(key.face) or shapes_of(op.Modified(key.face))):
                out += [h.path for h in holes if h.path not in out]
    return out


def _unit_name(node: Built, unit: Built) -> str:
    """A unit as an overlap's face lists head it: its path below `node` (`a`, `pegs[2]`), else its full path."""
    path = unit.part.path
    return path.removeprefix(f"{node.part.path}.") if path.startswith(f"{node.part.path}.") else path


def _extrema(a, b) -> BRepExtrema_DistShapeShape:
    """`BRepExtrema_DistShapeShape` of `a` and `b`, performed over OCCT's threads (B2, sweep speed), for a reader of
    its value alone (`IsDone`, `Value`): the same sub-shape pairs measured, so the same value as a single thread's
    (`tests/kernel/test_fuzz_b_sweep_speed.py`). Its solutions are not: where the shapes touch, the threads can
    report more of them than one thread does, so `_solutions`, whose pairs a check reads, stays single-threaded."""
    dist = BRepExtrema_DistShapeShape()
    dist.SetMultiThread(True)
    dist.LoadS1(a)
    dist.LoadS2(b)
    dist.Perform()
    return dist


@timed("check.distance")
def _solutions(a, b) -> tuple[float, list[tuple[tuple, tuple]]]:
    """`(distance, [(point on a, point on b), ...])` for every closest pair.
    OCCT sometimes reports an on-edge solution's point as the origin; pairs
    whose points are not `distance` apart are dropped as bogus."""
    dist = BRepExtrema_DistShapeShape(a, b)
    if not dist.IsDone() or dist.NbSolution() < 1:
        raise _KernelFailure("distance computation did not finish")
    value, pairs = dist.Value(), []
    for i in range(1, dist.NbSolution() + 1):
        p, q = dist.PointOnShape1(i), dist.PointOnShape2(i)
        if abs(p.Distance(q) - value) <= _EPS:
            pairs.append(((p.X(), p.Y(), p.Z()), (q.X(), q.Y(), q.Z())))
    if not pairs:
        raise _KernelFailure("distance computation gave no consistent closest points")
    return value, pairs


def _closest(a, b) -> tuple[float, tuple]:
    """`(distance, point on b closest to a)`."""
    value, pairs = _solutions(a, b)
    return value, pairs[0][1]


def _clearance(shape, faces, mated=()) -> tuple[float, str, tuple] | None:
    """The smallest distance from `shape` to one of `faces` (`(face, name)`
    pairs): `(distance, name, closest point on that face)`, or None when
    every face is a mate face.

    `mated` are the faces `shape` is mated to (the standoff top it rests
    on): they are skipped. So is a face that `shape` touches only within the
    plane of a mated face: the tops of other, coplanar supports (a board on
    four standoffs is mated to one), and their sides, which meet the board
    along their top edges. Any other contact is 0mm, e.g. a wall the board
    also touches above that plane. "Only" is judged from OCCT's
    closest-point solutions."""
    mated = list(mated)
    keys = {FaceKey(f) for f in mated}
    planes = [(centroid(f), plane_normal(f)) for f in mated if is_planar(f)]
    best = None
    for face, name in faces:
        if FaceKey(face) in keys:
            continue
        gap, pairs = _solutions(shape, face)
        if gap <= _EPS and planes and all(_in_plane(p, planes) for p, _ in pairs):
            continue
        if best is None or gap < best[0] - _EPS:
            best = (gap, name, pairs[0][1])
    return best


def _in_plane(point, planes) -> bool:
    """Whether `point` lies within `_EPS` of one of `planes` (`(origin, normal)`)."""
    return any(abs(sum((p - o) * n for p, o, n in zip(point, origin, normal))) <= _EPS for origin, normal in planes)


def _jointed_faces(node: Built, x: Built, inside: Built) -> list:
    """The faces of `inside` (placed) that `x` is jointed to: the port face,
    on `inside`'s side, of every joint (or mate) in `node`'s subtree joining
    a part of `x`'s subtree to a part of `inside`'s; for a hole-pattern
    port, every face of its drilled face ref (all the standoff tops), or of
    its `face=`. Empty when no joint joins them; a datum or frame port has
    no face."""
    faces = []
    for built in _walk(node):
        for j in built.part.joints:
            for mine, other in ((j.anchor, j.moving), (j.moving, j.anchor)):
                if not (isinstance(mine, Port) and isinstance(other, Port)):
                    continue  # an assembly datum as the anchor: no face of either part
                mine_refs, other_refs = _port_faces(mine), _port_faces(other)
                if not (mine_refs and other_refs):
                    continue
                if inside._find_owner(mine_refs[0]) is not None and x._find_owner(other_refs[0]) is not None:
                    try:
                        faces += [key.face for ref in mine_refs for key in inside.faces(ref)]
                    except AicadError:
                        continue  # the joint already evaluated, so this does not happen
    return faces


def _port_faces(port: Port) -> list[Ref]:
    """The face refs a port sits on: a face port's face; a hole-pattern
    port's `face=`, else every face its holes are drilled through; none
    for a datum or frame port."""
    if port.kind == "pattern":
        return [port.face] if port.face is not None else list(port.ref.faces)
    return [port.ref] if isinstance(port.ref, Ref) else []


def _named_faces(built: Built, body):
    """`(face, name)` for each face of a placed body: its tags
    (`enc.case.cavity.inner[enc.case.base.left]`), or the part's path."""
    table = body.table.faces
    for face in faces_of(body.shape):
        yield face, face_label(table.get(FaceKey(face), ())) or built.part.path


def _volume(v: float) -> Quantity:
    """An overlap volume in mm³, 0 below `_EPS`."""
    return Quantity(0.0 if v <= _EPS else float(v), "volume")


def _no_interference(node: Built, decl: NoInterference, a: Built, b: Built) -> CheckResult:
    """Every unit of `a` against every unit of `b` (`_units`: a pattern's
    instances; the pairs of one pattern against itself). The measured
    volume is the total overlap, the location the first overlap's centroid,
    else the closest point. Each clash names its overlap's box, centre and
    bounding faces (`_overlap`, L1); a failure marks the first's faces. A drag chain and a cable it carries (W1) pass
    unmeasured: the cable's body is idealised on the neutral line, and their fit is `cables_ok`'s slot and width."""
    from aicad.kernel.chains import is_chain

    for chain, cable in ((a.part, b.part), (b.part, a.part)):
        if is_chain(chain) and _is_cable(cable) and any(chain is c for c in cable.chains):
            return _result(node, decl, PASS, f"{chain.path} carries {cable.path}: their fit is cables_ok's slot and "
                           f"width, not a clearance (the cable is drawn on the chain's neutral line)")
        if _is_cable(cable) and any(chain is c for c in cable.clips):  # W2
            return _result(node, decl, PASS, f"{chain.path} holds {cable.path}: their fit is cables_ok's fits rule, "
                           f"not a clearance (the cable is drawn on the clip's axis)")
    ua, ub = _units(a), _units(b)
    pairs = _pairs(a, b)
    if a.part is b.part and not isinstance(a.part, PartPattern):
        # an assembly against itself: each pair of the parts in it, at any depth (it was one unit, no pair: a pass
        # that read nothing; the Lego example)
        ua = ub = [_measured(n) for n, _ in a.bodies()]
        pairs = [(x, y) for i, x in enumerate(ua) for y in ua[i + 1:]]
    shapes = {id(u): _shape(u) if u.children or u.body is None else u.body.shape for u in ua + ub}
    boxes = {key: _loose_box(shape) for key, shape in shapes.items()}
    meets, lower = _pair_boxes(a.part is b.part, [boxes[id(u)] for u in ua], [boxes[id(u)] for u in ub])
    clear = PlacedPairs()  # pairs found clear, by shape and relative place: a pattern's like pairs measured once
    total, clashes, where, closest, first_marks = 0.0, [], None, None, ()
    # M6c §6: the pairs visited are those the old loop over every pair did work on, in its order: each pair whose
    # boxes meet (`meets`: the sweep's, exactly `not IsOut`) gets its boolean; until a clash, each pair whose box
    # distance may be under the closest gap yet gets that test (`lower`, the numpy box distance, picks them with a
    # slack over its float error from `Bnd_Box.Distance`, which still decides). A pair passed over did nothing.
    nxt_meet, meet_at, queue, queued_for, k = (meets[0] if meets else len(pairs)), 0, None, None, 0
    while True:
        nxt = nxt_meet
        if not clashes:
            bound = math.inf if closest is None else closest[0]
            if bound != queued_for:
                queue, queued_for = (np.flatnonzero(lower[k:] < bound + _BOX_SLACK) + k).tolist(), bound
                at = 0
            while at < len(queue) and queue[at] < k:
                at += 1
            if at < len(queue):
                nxt = min(nxt, queue[at])
        if nxt >= len(pairs):
            break
        k = nxt + 1
        x, y = pairs[nxt]
        sx, sy = shapes[id(x)], shapes[id(y)]
        bx, by = boxes[id(x)], boxes[id(y)]
        # boxes that hold the shapes and do not meet: no overlap, no boolean (the slat bed's 173 checks)
        if nxt == nxt_meet:
            key = clear.key(sx, sy)
            if key is not None and key in clear.values:
                overlap, centre, box, marks = 0.0, None, "", ()
            else:
                overlap, centre, box, marks = _overlap(node, x, y, sx, sy)
                if key is not None and overlap <= _EPS:
                    clear.values[key] = overlap
            meet_at += 1
            nxt_meet = meets[meet_at] if meet_at < len(meets) else len(pairs)
        else:
            overlap, centre, box, marks = 0.0, None, "", ()
        if overlap > _EPS:
            total += overlap
            clashes.append(f"{x.part.path} and {y.part.path} overlap by {_volume(overlap)}{box}")
            if where is None:  # the first overlap locates the failure; its faces are the ones marked
                where, first_marks = centre, marks
        elif not clashes and (closest is None or bx.Distance(by) < closest[0]):
            # a pair whose boxes are no nearer than the closest gap yet cannot be strictly closer
            gap = _closest(sx, sy)
            closest = gap if closest is None or gap[0] < closest[0] else closest
    measured = _volume(total)
    if decl.allow is not None:  # M6a: a declared overlap
        expected = Bound("<=", decl.allow)
        pair = f"{a.part.path} and {b.part.path}"
        if total > decl.allow.value + _EPS:
            message = clashes[0] if len(pairs) == 1 else f"{'; '.join(clashes)} ({measured} in all)"
            return _result(node, decl, FAIL, f"{message}, over the allowed {decl.allow}", measured, expected,
                           location=where, marks=first_marks)
        message = (f"{pair} overlap by {measured}, within the allowed {decl.allow}" if clashes
                   else f"{pair} do not overlap (allowed {decl.allow})")
        return _result(node, decl, PASS, message, measured, expected,
                       location=where or (closest[1] if closest is not None else None))
    expected = Quantity(0.0, "volume")
    if clashes:
        message = clashes[0] if len(pairs) == 1 else f"{'; '.join(clashes)} ({measured} in all)"
        return _result(node, decl, FAIL, message, measured, expected, location=where, marks=first_marks)
    return _result(node, decl, PASS, f"{a.part.path} and {b.part.path} do not overlap", measured, expected,
                   location=closest[1] if closest is not None else None)


_BOX_SLACK = 1e-6  # mm: the numpy box distance's margin over `Bnd_Box.Distance`'s float error (far more than it)


def _pair_boxes(same: bool, xs: list, ys: list) -> tuple[list[int], np.ndarray]:
    """For `_pairs`' list over units with boxes `xs` and `ys` (`same`: one pattern against itself, `i < j`): the
    indices into it of the pairs whose boxes meet (`not IsOut`, by `kernel.boxes`' sweep), ascending, and each
    pair's box distance as `Bnd_Box.Distance` reads it (the boxes with their gaps), by numpy."""
    from aicad.kernel.boxes import bnd_meeting

    n, m = len(xs), len(ys)
    if same:
        meeting = bnd_meeting(xs)
        meets = [i * (2 * n - i - 1) // 2 + (j - i - 1) for i, j in meeting]
        ii, jj = np.triu_indices(n, 1)
    else:
        meeting = bnd_meeting(xs, ys)
        meets = [i * m + j for i, j in meeting]
        ii, jj = np.repeat(np.arange(n), m), np.tile(np.arange(m), n)

    def corners(boxes):
        out = np.empty((len(boxes), 6))
        for r, box in enumerate(boxes):
            if box.IsVoid():
                out[r] = np.nan
                continue
            lo, hi = box.CornerMin(), box.CornerMax()
            out[r] = (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())
        return out

    cx = corners(xs)
    cy = cx if same else corners(ys)
    a, b = cx[ii], cy[jj]
    apart = np.maximum(np.maximum(a[:, :3] - b[:, 3:], b[:, :3] - a[:, 3:]), 0.0)
    lower = np.sqrt((apart * apart).sum(axis=1))
    return meets, np.where(np.isnan(lower), -np.inf, lower)  # a box OCCT cannot place: always tested, as before


def _loose_box(shape) -> Bnd_Box:
    """`shape`'s bounds from its geometry (never a mesh, which can lie inside
    a curved face) and tolerances: they hold the shape."""
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box, False)
    return box


def _compound(shapes) -> TopoDS_Compound:
    builder, out = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(out)
    for shape in shapes:
        builder.Add(out, shape)
    return out


def _gap_faces(node: Built, face: "Port | Ref", decl: Gap) -> list:
    """The placed faces of one end of a gap: a face port of `node`'s part or
    of a direct child (forwarded ports included), or a face ref of `node`'s
    own part. Anything else is `encapsulation`; a face that is gone is
    `not-measurable` with its cause."""
    owner = node.part
    if isinstance(face, Port):
        ok = face.owner is owner or _reachable(node, face.owner, decl)
        ref, what = face.ref, f"port {face}"
    else:
        ok = face.node.owner is owner
        ref, what = face, str(face)
    if not ok:
        raise EncapsulationError(
            f"{decl.label} uses {what}; a check names its own faces or a direct child's ports "
            f"({', '.join(node.children) or 'no children'}), so declare a port on the child for this face",
            path=owner.path, source=decl.source,
        )
    faces = [key.face for key in node.faces(ref)]
    if not faces:
        raise ModelError(node.no_face_message(ref), path=owner.path, code="not-measurable", source=decl.source)
    return faces


def _reachable(node: Built, part, decl) -> bool:
    """Whether a check may name `part`'s ports (A1): True for a direct child with a node, or a part exported up to
    one; False only for a direct child without one. An unexported or unrelated part raises its `encapsulation`
    (`resolve`, naming the port to add) rather than returning False."""
    if part.owner is node.part:
        return node.children.get(part.name) is not None
    resolve(node, part, decl)
    return True


class FramesMeet(Exception):
    """Two frames that are not parallel: their planes meet, so there is no distance between them."""


def plane_distance(frame, shape) -> tuple[float, tuple]:
    """The distance from `frame`'s unbounded plane to `shape` (0 when the shape crosses it), and the two closest
    points (on the plane, on the shape): measured against a square of the plane large enough that every point of
    the shape projects inside it (moved here from `measure_expr`, L1, so gap() reads it too)."""
    b = _tight_bounds(shape)
    lo, hi = b[:3], b[3:]
    centre = [(l + h) / 2 for l, h in zip(lo, hi)]
    reach = math.dist(lo, hi) + math.dist(centre, frame.origin) + 1.0
    plane = BRepBuilderAPI_MakeFace(gp_Pln(frame.ax3()), -reach, reach, -reach, reach).Face()
    value, pairs = _solutions(plane, shape)
    return value, pairs[0]


def frame_separation(a, b) -> tuple[float, tuple]:
    """The distance between two parallel frames' planes, along `a`'s n, and the two closest points: `a`'s origin
    and its projection on `b`'s plane. `FramesMeet` when they are not parallel."""
    n = a.n
    if abs(abs(sum(x * y for x, y in zip(n, b.n))) - 1) > 1e-6:
        raise FramesMeet()
    d = sum((q - p) * c for p, q, c in zip(a.origin, b.origin, n))
    return abs(d), (tuple(a.origin), tuple(p + d * c for p, c in zip(a.origin, n)))


_ON_FACE = 1e-6  # mm: a point this close to a face lies on it


def face_at(point, faces, name_of, fallback: str) -> str:
    """Where `point` lies on `faces` (L1): the face holding it (within 1e-6mm), `the edge between A and B`, or
    `the corner of A, B and C`, each face named by `name_of(face)` (two pieces of one face are one name), else
    `fallback`. What a failing gap() and `aicad measure`'s distance() name each nearest point by."""
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
    labels = []
    for face in faces:
        dist = BRepExtrema_DistShapeShape(vertex, face)
        if dist.IsDone() and dist.Value() <= _ON_FACE:
            label = name_of(face) or fallback
            if label not in labels:
                labels.append(label)
    if len(labels) <= 1:
        return labels[0] if labels else fallback
    if len(labels) == 2:
        return f"the edge between {labels[0]} and {labels[1]}"
    return f"the corner of {', '.join(labels[:-1])} and {labels[-1]}"


def _gap_end(node: Built, end, decl: Gap) -> tuple:
    """One end of a gap: `("plane", frame, text)` for a datum or frame port, or a datum of `node`'s part (its
    infinite plane, placed), else `("faces", (faces, name_of), text)`; anything not `node`'s own nor a direct
    child's port is `encapsulation`."""
    owner = node.part
    if isinstance(end, Port) and end.kind in ("datum", "frame"):
        if not (end.owner is owner or _reachable(node, end.owner, decl)):
            raise EncapsulationError(
                f"{decl.label} uses port {end}; a check names its own faces or a direct child's ports "
                f"({', '.join(node.children) or 'no children'})", path=owner.path, source=decl.source)
        return "plane", port_frame(node, end).frame, f"the plane of {end}"
    if isinstance(end, (Datum, DatumRef)):
        datum = end.datum if isinstance(end, DatumRef) else end
        if datum.owner is not owner:
            raise EncapsulationError(f"{decl.label} uses {end}, a datum of {datum.owner.path}; name a port of it "
                                     "instead", path=owner.path, source=decl.source)
        return "plane", node.frame_of(end), f"the plane of {end}"
    faces = _gap_faces(node, end, decl)
    ref = end.ref if isinstance(end, Port) else end
    table = node.owner_of(ref).body.table.faces
    return "faces", (faces, lambda f: face_label(table.get(FaceKey(f), ()))), str(end)


def _gap(node: Built, decl: Gap) -> CheckResult:
    """The smallest distance between the two ends (faces, or a plane: L1), against the bounds; located at the
    midpoint of the closest pair; a failure names the nearest points and the face each lies on."""
    (ka, a, na), (kb, b, nb) = (_gap_end(node, end, decl) for end in (decl.a, decl.b))
    try:
        if ka == "plane" and kb == "plane":
            value, (p, q) = frame_separation(a, b)
            where_a, where_b = na, nb
        elif ka == "plane":
            value, (p, q) = plane_distance(a, _compound(b[0]))
            where_a, where_b = na, face_at(q, *b, nb)
        elif kb == "plane":
            value, (q, p) = plane_distance(b, _compound(a[0]))
            where_a, where_b = face_at(p, *a, na), nb
        else:
            value, pairs = _solutions(_compound(a[0]), _compound(b[0]))
            p, q = pairs[0]
            where_a, where_b = face_at(p, *a, na), face_at(q, *b, nb)
    except FramesMeet:
        return _result(node, decl, FAIL, f"{decl.label}: {decl.a} and {decl.b} are not parallel planes: they meet, "
                       "so there is no gap between them; gap() to a plane needs a parallel plane or a face: measure "
                       "angle(a, b), or gap two faces", code="not-measurable")
    value = 0.0 if value <= _EPS else value
    location = tuple((i + j) / 2 for i, j in zip(p, q))
    measured = value * mm
    problems = []
    if decl.at_least is not None and value < decl.at_least.value - _EPS:
        problems.append(f"expected >= {decl.at_least}")
    if decl.at_most is not None and value > decl.at_most.value + _EPS:
        problems.append(f"expected <= {decl.at_most}")
    bounds = [Bound(op, v) for op, v in ((">=", decl.at_least), ("<=", decl.at_most)) if v is not None]
    expected = bounds[0] if len(bounds) == 1 else " and ".join(map(str, bounds))
    if problems:
        joint = ", and" if where_a.startswith("the ") and " and " in where_a else " and"  # after an edge's own "and"
        where = f"nearest points {_local_text(node, p)} on {where_a}{joint} {_local_text(node, q)} on {where_b}"
        return _result(node, decl, FAIL, f"{decl.label} is {measured}, {'; '.join(problems)}; {where}", measured,
                       expected, location=location, said=True)
    return _result(node, decl, PASS, f"{decl.label} is {measured}", measured, expected, location=location)


def _smooth(node: Built, decl: Smooth) -> CheckResult:
    """How the two face sets meet along the edges they share (`surfaces.continuity`, the mouse): the largest angle
    between their normals against `angle` and, at G2, the largest curvature jump against `jump`; located at the
    worse reading. Faces that share no edge fail `not-measurable`."""
    from aicad.kernel import surfaces

    a, b = (_gap_faces(node, end, decl) for end in (decl.a, decl.b))
    found = [c for fa in a for fb in b if (c := surfaces.continuity(fa, fb)) is not None]
    if not found:
        return _result(node, decl, FAIL, f"{decl.label}: {decl.a} and {decl.b} share no edge, so there is no seam to "
                       "read; name two faces that meet (aicad measure continuity(a, b))", code="not-measurable")
    angle = max(found, key=lambda c: c.angle[0]).angle
    jumps = [c.jump for c in found if c.jump is not None]
    jump = max(jumps, key=lambda j: j[0]) if jumps else None
    limit = float(decl.angle.value)
    problems, where = [], None
    if not angle[0] <= limit + 1e-9:
        problems.append(f"their normals meet at {angle[0]:.3g}deg (expected <= {limit:g}deg: not tangent) near "
                        f"{_local_text(node, angle[1])}")
        where = angle[1]
    if decl.level == "G2":
        if jump is None:
            problems.append("its curvature could not be read along the seam")
        elif jump[0] > decl.jump + 1e-12:
            radius = f"; radii {_radii(jump[0])}" if jump[0] > 0 else ""
            problems.append(f"the curvature jumps {jump[0]:.3g}/mm across the seam (expected <= {decl.jump:g}/mm{radius}) "
                            f"near {_local_text(node, jump[1])}")
            where = where or jump[1]
    shown = f"{angle[0]:.3g}deg" + (f", jump {jump[0]:.3g}/mm" if decl.level == "G2" and jump is not None else "")
    expected = f"<= {limit:g}deg" + (f", jump <= {decl.jump:g}/mm" if decl.level == "G2" else "")
    if problems:
        return _result(node, decl, FAIL, f"{decl.label}: not {decl.level}: {'; and '.join(problems)}", shown,
                       expected, location=where, said=True)
    return _result(node, decl, PASS, f"{decl.label} is {decl.level}: normals within {angle[0]:.3g}deg"
                   + (f", curvature within {jump[0]:.3g}/mm" if decl.level == "G2" and jump is not None else ""),
                   shown, expected, location=angle[1])


def _radii(jump: float) -> str:
    """A curvature jump in words: the radius a fillet of that curvature has against a flat face (1/jump)."""
    return f"as a {1 / jump:.3g}mm round meets a flat face"


def _fits(node: Built, decl: Fits, x: Built, inside: Built) -> CheckResult:
    """Bounding box, interference, then the clearance to the faces of
    `inside` that `x` does not touch (see `aicad.checks.fits`), for each
    unit of `x` (a pattern's instances): the measured clearance is the
    smallest, and each unit that fails is named."""
    ins = _shape(inside)
    ib = _tight_bounds(ins)
    faces = [named for built, body in _placed_bodies(inside) for named in _named_faces(built, body)]
    expected = Bound(">=", decl.margin)
    clear, location, failures = None, None, []
    for unit in _units(x):
        xs = _shape(unit)
        xb = _tight_bounds(xs)
        outside = [axis for i, axis in enumerate("xyz") if xb[i] < ib[i] - _EPS or xb[i + 3] > ib[i + 3] + _EPS]
        overlap, where = _common(xs, ins)
        own = _clearance(xs, faces, _jointed_faces(node, unit, inside))
        problems = []
        if outside:
            problems.append(f"leaves the bounding box of {inside.part.path} along {', '.join(outside)}")
        if overlap > _EPS:
            problems.append(f"interferes with {inside.part.path} by {_volume(overlap)}")
        if own is not None and own[0] < decl.margin.value - _EPS:
            problems.append(f"is {own[0] * mm} from {own[1]}, expected {expected}")
        here = where if where is not None else own[2] if own is not None else None
        if problems:
            failures.append(f"{unit.part.path} " + "; ".join(problems))
            if len(failures) == 1:  # a failure is located at the first unit that fails
                location = here
        if own is not None and (clear is None or own[0] < clear[0] - _EPS):
            clear = own
            if not failures:  # a pass, at the smallest clearance
                location = here
        elif clear is None and location is None and not failures:
            location = here
    measured = clear[0] * mm if clear is not None else None
    if failures:
        return _result(node, decl, FAIL, "; ".join(failures), measured, expected, location=location)
    if clear is None:
        return _result(node, decl, PASS, f"{x.part.path} fits inside {inside.part.path}, jointed to every face of it",
                       None, expected)
    return _result(node, decl, PASS, f"{x.part.path} fits inside {inside.part.path}, {measured} clear of {clear[1]}",
                   measured, expected, location=location)


# --- the kits' declarations: part distance, rigid sweep (G1) --------------------------------


def _pairs(a: Built, b: Built) -> list[tuple[Built, Built]]:
    """Each unit of `a` against each of `b` (`_units`); one pattern against
    itself, each pair of its instances once."""
    ua, ub = _units(a), _units(b)
    same = a.part is b.part
    return [(x, y) for i, x in enumerate(ua) for j, y in enumerate(ub) if not same or i < j]


def _midpoint(pairs) -> tuple:
    p, q = pairs[0]
    return tuple((i + j) / 2 for i, j in zip(p, q))


_NEAR = 1.0  # mm: `_nearest` first measures only the faces whose boxes lie this close to the other side's
_PARALLEL = 1 - 1e-12  # |cos| at least this: parallel to an axis
_LEVEL = 1e-9  # mm: two heights along an axis this close are one


@dataclass(frozen=True)
class _Prism:
    """A unit swept along an axis between two ends: its heights along the
    axis (`low`, `high`, as placed), its top end's edges in short pieces,
    each with its box, and one point on each loop of its top end's boundary
    (`marks`) (`_prism`)."""

    low: float
    high: float
    edges: tuple
    marks: tuple


def _height(p, axis) -> float:
    return p.X() * axis[0] + p.Y() * axis[1] + p.Z() * axis[2]


def _end_height(face, surface, axis) -> float | None:
    """The height along `axis` of `face` (on `surface`, its adaptor) when it
    is a plane square to `axis`, else None."""
    if surface.GetType() != GeomAbs_Plane or abs(sum(n * a for n, a in zip(plane_normal(face), axis))) < _PARALLEL:
        return None
    return _height(surface.Plane().Location(), axis)


def _prism(shape, axis, pieces) -> _Prism | None:
    """`shape` as one prism along `axis`, or None: every face an end (a plane
    square to `axis`) at one of two heights, or swept along it (a plane, a
    cylinder or a surface of extrusion parallel to it), and every vertex at
    one of those heights, so no side stops short of an end. Its sections
    across `axis` are then all one, the top end's. Its edges are those of
    the top end's pieces in `pieces` (`(face, box)`, `shape`'s faces
    divided, `_divided`), so each edge's box is local (a ring gear's outer
    circle, whole, has a box over every planet): the pieces' split edges lie
    inside the end, and a point inside a section is further than its
    boundary from anything outside it, so they change no distance between
    sections apart, and reach it only at their ends, on the boundary: the
    closest points are the boundary's."""
    ends = []
    for face in faces_of(shape):
        surface = BRepAdaptor_Surface(face)
        kind = surface.GetType()
        if kind == GeomAbs_Plane:
            h = _end_height(face, surface, axis)
            if h is not None:
                ends.append((face, h))
                continue
            if abs(sum(n * a for n, a in zip(plane_normal(face), axis))) > 1 - _PARALLEL:
                return None
        elif kind in (GeomAbs_Cylinder, GeomAbs_SurfaceOfExtrusion):
            d = surface.Cylinder().Axis().Direction() if kind == GeomAbs_Cylinder else surface.Direction()
            if abs(d.X() * axis[0] + d.Y() * axis[1] + d.Z() * axis[2]) < _PARALLEL:
                return None
        else:
            return None
    if not ends:
        return None
    low, high = min(h for _, h in ends), max(h for _, h in ends)
    at_end = lambda h: min(abs(h - low), abs(h - high)) <= _LEVEL  # noqa: E731
    if high - low <= _LEVEL or not all(at_end(h) for _, h in ends):
        return None
    if not all(min(abs(_height(BRep_Tool.Pnt_s(v), axis) - low), abs(_height(BRep_Tool.Pnt_s(v), axis) - high))
               <= 1e-6 for v in vertices_of(shape)):
        return None
    marks = []
    for face, h in ends:
        if abs(h - high) <= _LEVEL:
            explorer = TopExp_Explorer(face, TopAbs_WIRE)
            while explorer.More():
                marks.append(BRep_Tool.Pnt_s(vertices_of(explorer.Current())[0]))
                explorer.Next()
    tops = []
    for face, _ in pieces:
        h = _end_height(face, BRepAdaptor_Surface(face), axis)
        if h is not None and abs(h - high) <= _LEVEL:
            tops.append(face)
    edges = []
    for edge in edges_of(_compound(tops)) if tops else ():
        box = Bnd_Box()
        BRepBndLib.Add_s(edge, box, False)
        edges.append((edge, box))
    if not edges or not marks:
        return None
    return _Prism(low, high, tuple(edges), tuple(marks))


def _planar_about(trsf: gp_Trsf | None, axis) -> bool:
    """Whether `trsf` (None: no motion) keeps every point's height along
    `axis`: it turns about an axis parallel to it, never over, and shifts
    across it (a rigid sweep's motions do; a slack shift between origins at
    different heights does not)."""
    if trsf is None:
        return True
    d = gp_Vec(*axis).Transformed(trsf)
    t = trsf.TranslationPart()
    return (d.X() * axis[0] + d.Y() * axis[1] + d.Z() * axis[2] >= _PARALLEL
            and abs(t.X() * axis[0] + t.Y() * axis[1] + t.Z() * axis[2]) <= _LEVEL)


def _moved(items, trsf: gp_Trsf | None) -> list:
    """`(shape, box)` items moved by `trsf` (None: as they are)."""
    if trsf is None:
        return list(items)
    loc = TopLoc_Location(trsf)
    return [(s.Moved(loc), b.Transformed(trsf)) for s, b in items]


def _node_axis(node: Built) -> tuple:
    """The checking part's own z axis in world: what its motions turn about."""
    z = gp_Vec(0, 0, 1) if node.placement is None else gp_Vec(0, 0, 1).Transformed(node.placement)
    return (z.X(), z.Y(), z.Z())


class _Unit:
    """A unit's solids as placed, ready to be measured again and again,
    moved rigidly: each face with its bounding box, and one point on each
    solid. Measured once per check, never per step. `divide` False keeps its
    faces whole (E1: a belt's band, re-solved at each step, whose faces are
    many and local already; dividing them was most of a cold `turns`)."""

    def __init__(self, built: Built, divide: bool = True):
        self.built, self.shape = built, _outward(_shape(built))
        self.faces = []
        for face in faces_of(_divided(self.shape) if divide else self.shape):
            box = Bnd_Box()
            BRepBndLib.Add_s(face, box, False)
            self.faces.append((face, box))
        self.solids = solids_of(self.shape)
        self.points = [BRep_Tool.Pnt_s(vertices_of(solid)[0]) for solid in self.solids]
        self.origin = gp_Pnt(*built.to_world((0.0, 0.0, 0.0)))
        self._classifiers = None  # one per solid as placed, loaded on first use (`holds`)
        self._prisms: dict = {}
        self._box = None  # the faces' boxes' union, made on first use (`box_at`)

    def holds(self, points, trsf: gp_Trsf | None = None) -> bool:
        """Whether any of `points` (world) lies inside one of the unit's
        solids moved by `trsf` (None: as placed), not on it: each point is
        moved back by `trsf`'s inverse and classified against the solids as
        placed, whose classifiers are loaded once."""
        if self._classifiers is None:
            self._classifiers = []
            for solid in self.solids:
                classifier = BRepClass3d_SolidClassifier()
                classifier.Load(solid)
                box = Bnd_Box()
                BRepBndLib.Add_s(solid, box, False)
                box.Enlarge(_EPS)
                self._classifiers.append((classifier, box))
        back = None if trsf is None else trsf.Inverted()
        for p in points:
            q = p if back is None else p.Transformed(back)
            for classifier, box in self._classifiers:
                # OCCT-045 (R1 batch 9): a point off the solid's box is outside it, asked or not. The classifier
                # skips its own box test for a solid it loads as a hole in space, and calls every such point IN
                if box.IsOut(q):
                    continue
                classifier.Perform(q, _EPS)
                if classifier.State() == TopAbs_IN:
                    return True
        return False

    def at(self, trsf: gp_Trsf | None):
        """`([(face, box)], points, origin)` moved by `trsf` (None: as
        placed); a box moved is the box of the moved box, so it still holds
        its face."""
        if trsf is None:
            return self.faces, self.points, self.origin
        loc = TopLoc_Location(trsf)
        return ([(f.Moved(loc), b.Transformed(trsf)) for f, b in self.faces],
                [p.Transformed(trsf) for p in self.points], self.origin.Transformed(trsf))

    def prism(self, axis) -> _Prism | None:
        """`_prism` of the unit as placed, along `axis`, made once per axis."""
        key = tuple(round(c, 12) for c in axis)
        if key not in self._prisms:
            self._prisms[key] = _prism(self.shape, axis, self.faces)
        return self._prisms[key]

    def _across(self, other: "_Unit", mine, theirs, axis):
        """`(distance, pairs, marks_x, marks_y)` of two prisms along `axis`
        moved across it: `_nearest` between their top ends' edges brought
        into one plane (their sections are the same at every height they
        share), with the closest points put halfway up the heights they
        share, and each prism's `marks` moved there and by its own motion.
        Sections whose boundaries do not cross overlap only if a boundary
        loop of one lies inside the other, so past the edges' distance one
        inside test per loop at a shared height decides it (`distance`).
        None when they are not such a pair: not both prisms, a motion that
        changes heights, or no height in common (one above the other)."""
        px, py = self.prism(axis), other.prism(axis)
        if px is None or py is None or not (_planar_about(mine, axis) and _planar_about(theirs, axis)):
            return None
        low, high = max(px.low, py.low), min(px.high, py.high)
        if high - low <= _EPS:
            return None
        lift = gp_Trsf()
        lift.SetTranslation(gp_Vec(*(c * (px.high - py.high) for c in axis)))
        value, pairs = _nearest(_moved(px.edges, mine),
                                _moved(py.edges, lift if theirs is None else lift.Multiplied(theirs)))
        middle = (low + high) / 2
        drop = middle - px.high
        pairs = [tuple(tuple(c + drop * a for c, a in zip(p, axis)) for p in pair) for pair in pairs]
        marks = []
        for prism, trsf in ((px, mine), (py, theirs)):
            down = gp_Vec(*(c * (middle - prism.high) for c in axis))
            moved = [m.Translated(down) for m in prism.marks]
            marks.append(moved if trsf is None else [m.Transformed(trsf) for m in moved])
        return value, pairs, marks[0], marks[1]

    def distance(self, other: "_Unit", mine: gp_Trsf | None = None, theirs: gp_Trsf | None = None, axis=None,
                 held: list | None = None):
        """`_solutions` of the two units, each moved (None: as placed): with
        `axis`, a prism pair moved across it on its ends' edges (`_across`:
        a gear's teeth, about 15 times faster), else between the faces near
        each other (`_nearest`); both exact. A unit wholly inside the other
        (no faces touching, whatever their distance;
        `BRepExtrema_DistShapeShape` reads the gap between their faces) is
        0: one of its points (a vertex per solid; across, a point per loop of
        its section, halfway up the shared heights) lies inside the other. A
        reading set to 0 so (by the classifier, not the faces' distance) puts
        True in `held` when given: OCCT-045's path, which a sweep confirms."""
        if isinstance(other, _Pieces):  # W1: a cable's pieces, measured one by one
            value, pairs = other.distance(self, theirs, mine, axis, held)
            return value, [(q, p) for p, q in pairs]
        found = None if axis is None else self._across(other, mine, theirs, axis)
        if found is None:
            fx, points_x, _ = self.at(mine)
            fy, points_y, _ = other.at(theirs)
            whole = tuple(unit.shape if trsf is None else unit.shape.Moved(TopLoc_Location(trsf))
                          for unit, trsf in ((self, mine), (other, theirs)))
            value, pairs = _nearest(fx, fy, whole)
        else:
            value, pairs, points_x, points_y = found
        if value > _EPS and (other.holds(points_x, theirs) or self.holds(points_y, mine)):
            value = 0.0
            if held is not None:
                held.append(True)
        return value, pairs

    def box_at(self, trsf: gp_Trsf | None) -> Bnd_Box:
        """The unit's box (its faces' boxes, which hold them), moved by `trsf` (None: as placed): the box of the
        moved box, so it still holds the unit."""
        if self._box is None:
            self._box = Bnd_Box()
            for _, box in self.faces:
                self._box.Add(box)
        return self._box if trsf is None else self._box.Transformed(trsf)

    def origin_at(self, trsf: gp_Trsf | None) -> gp_Pnt:
        """The unit's origin (its part's frame's), moved by `trsf`."""
        return self.origin if trsf is None else self.origin.Transformed(trsf)


class _Pieces(_Unit):
    """A cable's free spans at a step (W1): one `_Unit` per piece of its path (an arc's or a line's pipe), so a pair
    is measured against the pieces near it, nearest box first, and a piece whose box lies farther than the best
    distance found is never measured (a long cable's box holds half the machine). Exact: a box's distance is a lower
    bound on its piece's. A piece measured before against the same unit, both where they were or both shifted alike,
    is not measured again (`keys`: each piece's geometry; the memo is the other unit's): a cable is re-solved at every
    step, and most of its spans (the ones on the frame, the ones on one carriage) are where they were. `spans` (a
    sweep's, W1 fix batch 6): each piece's free span's index, so a pair reads only the spans cables_ok's clear doesn't
    read against its other part (`without`, `_Bands.cleared`)."""

    def __init__(self, built: Built, pieces: list | None, keys: list, spans: list | None = None, units=None):
        # `units` (W3 speed pass): the pieces' units, made already (a pipe drawn again: `_Bands.placed`)
        self._made(built, None, [_Unit(p, divide=False) for p in pieces] if units is None else list(units), keys,
                   spans)

    def _made(self, built: Built, shape, parts: list, keys: list, spans: list | None) -> None:
        # `shape` None: the built's own, outward (`_outward`), made on first use (W3 speed pass: a sweep reads the
        # pieces, and the whole cable's solids only for a reading again)
        self.built, self._whole = built, shape
        self.parts = parts
        self.keys = keys  # per piece, its points (start, end, an arc's middle) and the pipe's radius, as solved
        self.spans = spans  # per piece, its free span's index (None: not known, `kernel.cable_common._pipes`')
        self.faces = [fb for u in self.parts for fb in u.faces]
        self.solids = [s for u in self.parts for s in u.solids]
        self.points = [p for u in self.parts for p in u.points]
        self.origin = gp_Pnt(*built.to_world((0.0, 0.0, 0.0)))
        self._classifiers = None
        self._prisms: dict = {}
        self._box = None
        self._views: dict = {}

    def without(self, spans) -> "_Pieces":
        """The cable less the pieces of the free spans `spans` (their indices), as a `_Pieces` of its own (W1 fix
        batch 6: a span is never swept against the parts its own two stops sit on, which cables_ok's clear reads it
        against; the cable's other spans are: `_Bands.cleared`), made once per set; itself when none of its pieces is
        in them."""
        if not spans or self.spans is None:
            return self
        keep = tuple(i for i, s in enumerate(self.spans) if s not in spans)
        if len(keep) == len(self.parts):
            return self
        if keep not in self._views:
            view = _Pieces.__new__(_Pieces)
            parts = [self.parts[i] for i in keep]
            view._made(self.built, _compound([u.shape for u in parts]), parts, [self.keys[i] for i in keep],
                       [self.spans[i] for i in keep])
            self._views[keep] = view
        return self._views[keep]

    @property
    def shape(self):
        if self._whole is None:
            self._whole = _outward(_shape(self.built))
        return self._whole

    def prism(self, axis):
        return None

    def distance(self, other, mine=None, theirs=None, axis=None, held=None):
        if not self.parts:  # every free piece under the drawing floor (ends at a chain's mouths): nothing to meet
            return math.inf, []
        around = other.box_at(theirs)
        a, b = _shift(mine), _shift(theirs)
        memo = None if a is None or b is None else other.__dict__.setdefault("_piece_memo", {})
        best = None
        for gap, i, u in sorted(((u.box_at(mine).Distance(around), i, u) for i, u in enumerate(self.parts)),
                                key=lambda g: g[:2]):
            if best is not None and gap > best[0]:
                break
            key = None if memo is None else (self.keys[i][-1], tuple(
                tuple(round(c + a[k] - b[k], 6) + 0.0 for k, c in enumerate(p)) for p in self.keys[i][:-1]))
            hit = None if key is None else memo.get(key)
            if hit is not None:  # where it was against the other, up to a common shift: the same reading, shifted
                value, pairs, was_held = hit
                found = (value, [(tuple(c + d for c, d in zip(p, b)), tuple(c + d for c, d in zip(q, b)))
                                 for p, q in pairs])
                if was_held and held is not None:
                    held.append(True)
            else:
                mark = [] if held is not None else None
                found = u.distance(other, mine, theirs, None, mark)
                if held is not None and mark:
                    held.append(True)
                if key is not None:
                    memo[key] = (found[0], [(tuple(c - d for c, d in zip(p, b)), tuple(c - d for c, d in zip(q, b)))
                                            for p, q in found[1]], bool(mark))
            if best is None or found[0] < best[0]:
                best = found
        return best


def _shift(trsf) -> tuple | None:
    """`trsf`'s translation when it is one (None: as placed, no shift), else None (it turns: no memo)."""
    if trsf is None:
        return (0.0, 0.0, 0.0)
    for i in (1, 2, 3):
        for j in (1, 2, 3):
            if abs(trsf.Value(i, j) - (1.0 if i == j else 0.0)) > 1e-12:
                return None
    return (trsf.Value(1, 4), trsf.Value(2, 4), trsf.Value(3, 4))


def _box_gap(ux: _Unit, uy: _Unit, tx, ty) -> float:
    """The distance between two units' moved boxes, a lower bound on theirs; a cable's (W1, `_Pieces`) its nearest
    piece's box's, infinite when it has none (every free piece under the drawing floor)."""
    for a, b, ta, tb in ((ux, uy, tx, ty), (uy, ux, ty, tx)):
        if isinstance(a, _Pieces):
            around = b.box_at(tb)
            return min((u.box_at(ta).Distance(around) for u in a.parts), default=math.inf)
    return ux.box_at(tx).Distance(uy.box_at(ty))


def _outward(shape):
    """`shape` with each inside-out solid (a negative volume: its faces turned in) reversed to the solid it bounds
    (OCCT-045, R1 batch 9): a classifier reads an inside-out solid as a hole in space, everything outside it IN, and
    `BRepExtrema_DistShapeShape` reads 0 to anything outside it; a sweep read two solids 168mm apart as touching."""
    solids = solids_of(shape)
    flipped = []
    for solid in solids:
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(solid, props)
        flipped.append(props.Mass() < 0)
    if not any(flipped):
        return shape
    builder, out = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(out)
    for solid, inside_out in zip(solids, flipped):
        builder.Add(out, solid.Reversed() if inside_out else solid)
    return out


_PIECES = 16  # `_divided`: the largest face is cut into about this many pieces


@timed("check.divide-faces")
def _divided(shape):
    """`shape` with its larger faces cut into pieces of at most 1/`_PIECES`
    of its largest face's area (`ShapeUpgrade_ShapeDivideArea`: the same
    surfaces, so every distance is the same). A ring gear's flat ends are
    one face each with 253 edges, whose box holds every planet: measured
    whole, `BRepExtrema_DistShapeShape` takes 1.9s per planet (12/15/42 at
    module 1.5) classifying points against them; in pieces, the pieces
    beside the planet alone are near it, and the distance takes 0.08s
    (`docs/superpowers/occt-issues.md`, "Quirks that are handled"). A
    division that fails leaves `shape` as it was."""
    largest = 0.0
    for face in faces_of(shape):
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        largest = max(largest, props.Mass())
    try:
        divide = ShapeUpgrade_ShapeDivideArea(shape)
        divide.MaxArea = largest / _PIECES
        if largest <= 0 or not divide.Perform():
            return shape
        out = divide.Result()
    except Exception:  # builtin-ok: a division OCCT refuses leaves the faces whole, measured exactly all the same
        return shape
    return out if not out.IsNull() and faces_of(out) else shape


def _union(boxed) -> Bnd_Box:
    out = Bnd_Box()
    for _, box in boxed:
        out.Add(box)
    return out


def _nearest(xs: list, ys: list, whole: tuple | None = None) -> tuple[float, list[tuple[tuple, tuple]]]:
    """`_solutions` between the shapes of `xs` and `ys` (each `(shape, box)`,
    the box holding its shape), measuring only those whose boxes lie within
    a reach of the other side's: first `_NEAR` (a planet against the few ring
    teeth beside it, not all 42). A box's distance is a lower bound on its
    shape's, so a distance found within the reach is exact (every shape left
    out is further); one found beyond it is measured again over the shapes
    within it, which then hold every closer pair; a reach that holds none
    doubles from the boxes' own distance. Once the reach has widened past
    `_NEAR` and the shapes within it are over half of either side's, `whole`
    (the two undivided shapes) is measured instead, when given: exact too,
    and quicker than hundreds of face pieces (a gearbox's shaft against its
    ring: 1.9s over 480 pieces, 0.4s whole). A planet 3mm off a ring is
    2.1s whole, 0.09s over its near teeth."""
    if not xs or not ys:
        raise _KernelFailure("nothing to measure")
    reach = _NEAR
    while True:
        around_x = _union(xs)
        near_y = [(s, b) for s, b in ys if b.Distance(around_x) <= reach]
        around_y = _union(near_y)
        near_x = [(s, b) for s, b in xs if near_y and b.Distance(around_y) <= reach]
        if near_x and near_y:
            if whole is not None and reach > _NEAR and (2 * len(near_x) > len(xs) or 2 * len(near_y) > len(ys)):
                return _solutions(*whole)
            value, pairs = _solutions(_compound(s for s, _ in near_x), _compound(s for s, _ in near_y))
            if value <= reach:
                return value, pairs
            reach = value
        else:
            reach = 2 * max(reach, around_x.Distance(_union(ys)))


def _unit(units: dict, built: Built) -> _Unit:
    """`built`'s `_Unit`, made once per `run_checks` run (each placed body's
    faces divided once, however many checks measure it), else once per
    check (`units`)."""
    shared = memo("units")  # the run's: `id(built) -> (built, _Unit)`, the Built kept so its id is never reused
    store = shared if shared is not None else units
    if id(built) not in store:
        store[id(built)] = (built, _Unit(built))
    return store[id(built)][1]


def _part_distance(node: Built, decl: PartDistance, a: Built, b: Built) -> CheckResult:
    """Each pair's smallest distance (0 when they touch or overlap) against
    `expected` ± `tol`; the measured value and location are the pair
    furthest from `expected`. A pair that touches must part under a shift of
    `slack` along the line of their origins, or along `slack_along` in b's
    own frame (`_parted_by_slack`), else it overlaps: at an expected 0mm
    (gears at zero backlash) a distance cannot tell a touch from a misphased
    tooth."""
    want, tol = decl.expected.value, decl.tol.value
    off, worst, units = [], None, {}
    axis = _node_axis(node)
    for x, y in _pairs(a, b):
        ux, uy = _unit(units, x), _unit(units, y)
        value, pairs = ux.distance(uy, axis=axis)
        value = 0.0 if value <= _EPS else value
        where = _midpoint(pairs)
        if value == 0.0 and not _parted_by_slack(ux, uy, None, None, decl.slack.value, _EPS, axis,
                                                 decl.slack_along):
            line = "their line of centres" if decl.slack_along is None else "the slack's direction"
            off.append(f"{x.part.path} and {y.part.path} touch or overlap, beyond a {decl.slack} shift along {line}")
        elif abs(value - want) > tol + _EPS:
            off.append(f"{x.part.path} and {y.part.path} are {value * mm} apart")
        if worst is None or abs(value - want) > abs(worst[0] - want):
            worst = (value, where)
    expected = f"{decl.expected} ± {decl.tol}"
    if off:
        return _result(node, decl, FAIL, f"{'; '.join(off)}; expected {expected}: {decl.fix}", worst[0] * mm,
                       expected, code=decl.code, location=worst[1])
    return _result(node, decl, PASS, f"{a.part.path} and {b.part.path} are {expected} apart", worst[0] * mm,
                   expected, location=worst[1])


@dataclass(frozen=True)
class Sample:
    """One pair at one step of a `RigidSweep`: its smallest distance (mm)
    and where (world, the midpoint of the closest points). `slack` is True
    when the pair touches but a shift of the sweep's `slack` along the line
    of their origins (or the pair's `slack_along`) parts them
    (`RigidSweep.slack`): not a clash. `limit` is the pair's `engaged`
    bound (mm; None: none): a sample beyond it is apart."""

    label: str
    a: str
    b: str
    distance: float
    location: tuple
    slack: bool = False
    limit: float | None = None
    # a touch's second reading, made only when the sweep would fail on it (`_second_reading`, G2a final fixes P3)
    recheck: Callable | None = field(default=None, compare=False, repr=False)

    @property
    def apart(self) -> bool:
        return self.limit is not None and self.distance > self.limit


def _motion_trsf(node: Built, motion, unit: Built | None = None, memo: dict | None = None) -> gp_Trsf:
    """A motion as a world transform: a planar `(turn_deg, du, dv)` in `node`'s own frame, P·(shift∘turn)·P⁻¹ with
    P the node's placement; a `Spin` in the unit's own frame, U·(shift∘turn)·U⁻¹ with U the unit's (G2a): for a
    carried part, `unit` is its carrier's (`Spin.carrier`); a `Shift` (D1) a translation in its frame's axes,
    F·T·F⁻¹ with F the placement of `Shift.frame` (A1: a `mech` motion's own assembly, `frame_of`; else `node`'s);
    a `Rotate` (G2b) about its port's placed axis; a `Composed` each of its motions in turn. `memo` (W3 speed pass,
    one step's): a `Shift`'s transform by the Shift itself, which no unit changes (a slide's one shift of its parts)."""
    if isinstance(motion, Composed):  # G2b: reach(at=[...]): each motion in turn
        out = gp_Trsf()
        for m in motion.motions:
            out = _motion_trsf(node, m, unit, memo).Multiplied(out)
        return out
    if isinstance(motion, Rotate):  # G2b: a swing, about its port's axis (placed: world)
        frame = port_frame(node, motion.about)
        rot = gp_Trsf()
        rot.SetRotation(gp_Ax1(gp_Pnt(*frame.origin), gp_Dir(*frame.n)), math.radians(motion.degrees))
        return rot
    if isinstance(motion, Shift):  # D1: a straight line in the checking assembly's own axes (A1: or its frame's)
        hit = None if memo is None else memo.get(id(motion))
        if hit is not None and hit[0] is motion:
            return hit[1]
        move = gp_Trsf()
        move.SetTranslation(gp_Vec(*motion.vector))
        frame = frame_of(node, motion)
        place = frame.placement
        if place is not None:
            move = place.Multiplied(move).Multiplied(memoised("inverted", frame, place, place.Inverted))
        if memo is not None:
            memo[id(motion)] = (motion, move)
        return move
    rot, shift = gp_Trsf(), gp_Trsf()
    if isinstance(motion, Spin):
        rot.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.radians(motion.turn))
        shift.SetTranslation(gp_Vec(*motion.shift))
        place = None if unit is None else unit.placement
    else:
        turn, du, dv = motion
        rot.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.radians(turn))
        shift.SetTranslation(gp_Vec(du, dv, 0))
        place = node.placement
    local = shift.Multiplied(rot)  # turn first, then shift
    if place is None:
        return local
    return place.Multiplied(local).Multiplied(place.Inverted())


def _parted_by_slack(ux: _Unit, uy: _Unit, tx: gp_Trsf | None, ty: gp_Trsf | None, slack: float,
                     clear: float, axis=None, along: tuple | None = None) -> bool:
    """Whether shifting `uy` by `slack` (mm), either way along the line from
    `ux`'s origin to its own (each moved by its motion; None: as placed),
    moves it more than `clear` from `ux`; with `along` (G2a), along that
    direction in `uy`'s own frame (as placed, then moved by its motion)
    instead: a rack's pitch-line normal, where the line between the origins
    runs along the rack. False with no slack, or when the origins coincide
    (no line)."""
    if along is not None:
        line = gp_Vec(*along)
        for trsf in (uy.built.placement, ty):
            if trsf is not None:
                line = line.Transformed(trsf)
    else:
        line = gp_Vec(ux.origin_at(tx), uy.origin_at(ty))
    if slack <= 0 or line.Magnitude() <= _EPS:
        return False
    line.Normalize()
    for sign in (1, -1):
        shift = gp_Trsf()
        shift.SetTranslation(line.Multiplied(sign * slack))
        if ux.distance(uy, tx, shift if ty is None else shift.Multiplied(ty), axis)[0] > clear:
            return True
    return False


SWEEP_MARGIN = 1.0  # mm: a pair whose moved boxes stay farther apart than this at every step is not measured
REFINE = 0.1  # mm of stroke: a continuous sweep bisects down to this (D1 Decision 27)


def _turned(was, now) -> float:
    """The angle (deg) between a span's direction as built and at a step (0 for a span under 1e-6mm either time)."""
    if was.length < 1e-6 or now.length < 1e-6:
        return 0.0
    dot = was.direction[0] * now.direction[0] + was.direction[1] * now.direction[1]
    return math.degrees(math.acos(max(-1.0, min(1.0, dot))))


def _turns(motion) -> bool:
    """Whether a step's motion turns its unit (a gear's spin), not only translates it (a Shift, a Spin with no
    turn: a rack's travel, a nut's lift): the continuous refinement's bound holds for translations only."""
    if isinstance(motion, (Shift, Rotate)):
        return False  # a swing's bound is its reach times its turn (`_swing_stroke`)
    if isinstance(motion, Composed):
        return any(_turns(m) for m in motion.motions)
    if isinstance(motion, Spin):
        return abs(motion.turn) > 1e-12
    return abs(motion[0]) > 1e-12


def _is_cable(part) -> bool:
    from aicad.kernel.cables import is_cable

    return is_cable(part)


def _is_wiring(part) -> bool:
    from aicad.kernel.cables import is_wiring

    return is_wiring(part)


class _BandBroken(Exception):
    """A re-solved belt that cannot be where a step puts its clamps and wraps (G2b Task 6 fix round 1 I2), or a drag
    chain whose moving end a step takes past its stroke (R1 batch 7): the stroke fails at `label` with `message`
    (and `code`, `bad-belt` for a path that cannot be solved; `expected`, what was expected)."""

    def __init__(self, label: str, message: str, code: str | None = None, expected: str | None = None):
        super().__init__(message)
        self.label, self.message, self.code, self.expected = label, message, code, expected


STROKE_BELT_FIX = "shorten the stroke (Slide range=, turns over=) or move the pulley"


class _Bands:
    """A sweep's re-solved belts (G2b, `RigidSweep.belts`): each belt's band as a `_Unit` at a step's moves,
    solved and swept once per set of moves (`kernel.belts`), in the world, so its transform is None. Memoised by
    (belt path, step key), never by the band's cache key, which every belt shares (`kernel.belts.band_step`); a
    belt's path is its `rel` below the node (A1: `x.belt`, so two placed copies are two belts). Each
    solve is checked (fix round 1 I2): a path that cannot be solved raises `_BandBroken` at the step's label, worded
    for what moved; while no wrap moves (fix round 2 R1: a carriage's stroke, its clamps moving past still pulleys),
    so does an open belt whose length (path and clamps' engagement) ranges, over the steps and probes solved so far
    and as built, more than `drive_data.stroke_limit` (G2b Task 7 fix round 1 I2: T_min·L/EA, the change that moves
    its tension by Gates' minimum running tension; `belt_ok`'s spans rule judges the whole stroke on the same limit).
    A stroke that moves a wrap (a tensioner, a moving idler) changes the belt's length by design, so its length is
    not held.

    A band is also memoised by its wraps' and clamps' moves up to a common translation (G2b Task 9 fix round 1): when
    every owner only translates, and by the same vector as a set of moves already solved, the belt is that solve
    moved, so its solve and its `_Unit` are reused, the translation its transform (`placed`); a turning wrap (a belt
    train's pulley) is solved afresh. Two slides' lines share one store (`shared`): its solves, and the length held
    over all of them, as one stroke's."""

    def __init__(self, node: Built, decl: RigidSweep, shared: dict | None = None, hold: bool = True):
        # `hold` False (G2b Task 10, `reach(at=)`): a pose, not a stroke, so the open length is not held
        self.node, self.decl, self.belts, self.hold = node, decl, {rel(node, b): b for b in decl.belts}, hold
        store = {} if shared is None else shared
        if "chains" not in store:  # R1 batch 7: every drag chain unit below the node, by path: re-solved too
            from aicad.kernel.chains import is_chain
            from aicad.kernel.units import units

            store["chains"] = {k: b for k, b in units(node).items() if is_chain(b.part)}
        self.chains = store["chains"]
        self._chain_shapes = store.setdefault("chain_shapes", {})  # (chain id, place) -> the chain built there
        self._chain_units = store.setdefault("chain_units", {})  # (path, place) -> its _Unit
        self._memo: dict = {}
        self._solved: dict = {}
        self._plans: dict = {}  # W1: each cable's plan, read once as built
        self._holders: dict = {}  # id(cable) -> (cable, what moves its body: `kernel.crossings.holders`)
        self.allowed: dict = {}  # R1 (`_allowed`): (id(x part), id(y part)) -> (side, shift) or None
        self.trayed: dict = {}  # R1 batch 7 (`_trayed`): the same, for a drag chain and its tray
        self.mount_ends: dict = {}  # W1 fix batch 5 (`_mounted`): (id(chain), id(part)) -> `_mount_end`'s
        self._pipes = store.setdefault("pipes", {})  # W3 speed pass: (piece, radius) -> its pipe (`cable_shape`)
        self._piece_units = store.setdefault("piece_units", {})  # id(pipe) -> (pipe, cable, its _Unit)
        self._shapes = store.setdefault("shapes", {})  # (belt path, owners' moves less the first's) -> [its
        # translation, the Solved, its _Unit or None until asked]
        self._seats = store.setdefault("seats", {})  # W1 fix batch 6 (`cleared`): (cable path, id(part)) -> its
        # spans clear reads against that part; cable path -> each span's stops' parts and its ends' motions
        self._built = store.setdefault("built", {})  # belt path -> its open length as built
        self._range = store.setdefault("range", {})  # belt path -> [shortest, longest] open length so far, as built

    def __contains__(self, name) -> bool:
        return name in self.belts or name in self.chains

    def chain_place(self, name: str, moves: dict, key) -> tuple[float, gp_Trsf | None]:
        """The drag chain `name`'s moving end's place at `moves` (mm from mid-stroke: as built, its `place`, plus its
        slide's travel along its runs, `kernel.chains.travel_of`) and its rigid transform (another slide carrying
        it); a place past its stroke raises `_BandBroken` at `key`'s label (R1 batch 7), naming reverse=True where
        the place's other sign fits."""
        from aicad.kernel.chains import outside, travel_of

        built = self.chains[name]
        rolled = getattr(moves, "rolls", {}).get(name)
        if rolled is None:
            return built.part.place.value, moves.get(name)
        rigid, travel = rolled
        q = built.part.place.value + travel_of(built, travel, self.decl)
        why = outside(built.part, q, flips=True)
        if why is not None:
            label = self._label(key)
            raise _BandBroken(label, f"at {label}, {why}", expected=f"{short_name(built.part)}'s moving end within "
                              f"its stroke at every step")
        return q, rigid

    def tray_envelope(self, name: str, q0: float, q1: float) -> _Unit:
        """The drag chain `name`'s whole sweep with its moving end from `q0` to `q1` (R1 batch 7), as one unit that
        holds it: the chain at each end (its lower run longest at one, its upper run's far end at the other) and a box
        from its bend's nearest place to its farthest place's outside, its full height and width (each place's bend
        lies in it, its ring's hole filled: conservative, for its tray alone, under it)."""
        k = (name, "tray", round(q0, 9), round(q1, 9))
        if k not in self._chain_units:
            from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox

            from aicad.kernel.chains import chain_at
            from aicad.kernel.tagged import TaggedShape, TagTable

            built = self.chains[name]
            chain, s = built.part, built.part.spec
            ends = [chain_at(built, q, self._chain_shapes) for q in (q0, q1)]
            b0, b1 = (chain._bend_at(q) for q in (q0, q1))
            r, h, w = s.r.value, s.outer_h.value, s.outer_w.value
            box = BRepPrimAPI_MakeBox(gp_Pnt(b0, -w / 2, 0.0), gp_Pnt(b1 + r + h / 2, w / 2, 2 * r + h)).Shape()
            if built.placement is not None:
                box = box.Moved(TopLoc_Location(built.placement))
            whole = _compound([e.shape for e in ends] + [box])
            self._chain_units[k] = _Unit(Built(chain, TaggedShape(whole, TagTable({}))), divide=False)
        return self._chain_units[k]

    def bracket_envelope(self, name: str, q0: float, q1: float, end: str) -> _Unit:
        """The drag chain `name`'s whole sweep with its moving end from `q0` to `q1`, as its `end` bracket ("fixed" or
        "moving") sees it (W1 Task 9b: a mount there moves with it), placed where the chain is built: one unit of
        `kernel.chains.bracket_boxes`' boxes (each run's places, the bend's, the ring's hole filled)."""
        k = (name, "mount", end, round(q0, 9), round(q1, 9))
        if k not in self._chain_units:
            from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox

            from aicad.kernel.chains import bracket_boxes
            from aicad.kernel.tagged import TaggedShape, TagTable

            built = self.chains[name]
            whole = _compound([BRepPrimAPI_MakeBox(gp_Pnt(*lo), gp_Pnt(*hi)).Shape()
                               for lo, hi in bracket_boxes(built.part, q0, q1, end)])
            if built.placement is not None:
                whole = whole.Moved(TopLoc_Location(built.placement))
            self._chain_units[k] = _Unit(Built(built.part, TaggedShape(whole, TagTable({}))), divide=False)
        return self._chain_units[k]

    def chain_unit(self, name: str, q: float) -> _Unit:
        """The drag chain `name` built whole with its moving end at `q`, as a `_Unit` (made once per place)."""
        from aicad.kernel.chains import chain_at

        k = (name, round(q, 9))
        if k not in self._chain_units:
            self._chain_units[k] = _Unit(chain_at(self.chains[name], q, self._chain_shapes), divide=False)
        return self._chain_units[k]

    def _label(self, key) -> str:
        kind, at = key
        return self.decl.steps[at][0] if kind == "step" else self.decl.between(at)[0]

    def solved(self, name: str, moves: dict, key):
        """The belt `name` solved at `moves` (`key` names the step or probe), checked. A cable (W1) solved under its
        plan, read once as built (`kernel.cables.cable_plan`): a span that can't turn is drawn as its chord, for
        cables_ok's turn rule to name; a chain's moving end past its stroke is the chain's own failure."""
        if (name, key) not in self._solved and _is_cable(self.belts[name]):
            from aicad.kernel.cables import cable_plan, solve_cable

            cable = self.belts[name]
            if name not in self._plans:
                self._plans[name] = cable_plan(self.node, cable)
            sig = self._signature(cable, moves)
            entry = None if sig is None else self._shapes.get((name, sig[0]))
            solved = entry[1] if entry is not None else solve_cable(self.node, cable, moves, self._plans[name],
                                                                     self.decl)
            if sig is not None and entry is None:
                self._shapes[(name, sig[0])] = [sig[1], solved, None]
            self._solved[(name, key)] = solved
        if (name, key) not in self._solved:
            from aicad.kernel.belts import solve_belt
            from aicad.kits.mech.belt import BeltError

            belt = self.belts[name]
            moved = self._moved_wraps(belt, moves)
            sig = self._signature(belt, moves)
            entry = None if sig is None else self._shapes.get((name, sig[0]))
            try:
                solved = entry[1] if entry is not None else solve_belt(self.node, belt, moves)
            except BeltError as err:
                where = "the stroke" if self.hold else "the position"
                fix = STROKE_BELT_FIX if self.hold else "choose a position (reach at=) where the belt can run"
                if moved:
                    names = ", ".join(moved)
                    raise _BandBroken(self._label(key), f"at {self._label(key)}, the belt cannot be routed: {where} "
                                      f"moves {names}, a wrap of {belt.path}, where {err.message}; "
                                      f"{'shorten the stroke (Slide range=, turns over=)' if self.hold else 'choose a position (reach at=)'} so "
                                      f"{names} stays where the belt can run round it", err.code) from None
                raise _BandBroken(self._label(key), f"at {self._label(key)}, {err.message}: {where} takes the "
                                  f"belt where it cannot run (a clamp runs into or past its pulley); "
                                  f"{fix}", err.code) from None
            if sig is not None and entry is None:
                self._shapes[(name, sig[0])] = [sig[1], solved, None]
            if self.hold and not belt.closed and not moved:
                self._hold_length(name, belt, solved, key)
            self._solved[(name, key)] = solved
        return self._solved[(name, key)]

    def _hold_length(self, name: str, belt, solved, key) -> None:
        """Fail the stroke (`_BandBroken` at `key`'s label) once `belt`'s open length has ranged, over what is solved
        so far and as built, more than `drive_data.stroke_limit`: its tension would change by more than Gates'
        minimum running tension (G2b Task 7 fix round 1 I2)."""
        from aicad.kernel.belts import open_length, solve_belt
        from aicad.parts.drive_data import stroke_limit

        if name not in self._built:
            self._built[name] = solve_belt(self.node, belt)
            self._range[name] = [open_length(self._built[name])] * 2
        built, now = self._built[name], open_length(solved)
        self._held_ahead(belt, built, solved, key)
        seen = self._range[name]
        seen[0], seen[1] = min(seen[0], now), max(seen[1], now)
        was, spec = open_length(built), belt.spec
        limit = stroke_limit(spec, was * mm).value
        if seen[1] - seen[0] > limit + 1e-12:
            change = seen[1] - seen[0]
            turned = max(_turned(a, b) for a, b in ((built.path.spans[0], solved.path.spans[0]),
                                                     (built.path.spans[-1], solved.path.spans[-1])))
            raise _BandBroken(self._label(key), (
                f"at {self._label(key)}, {belt.path}'s length has changed {round(change, 4):g}mm over the stroke "
                f"({now * mm} of belt where {was * mm} was built), so its tension changes "
                f"{spec.ea.value * change / was:.3g}N (EA·ΔL/L), more than Gates' minimum running tension "
                f"{spec.t_min.value:.3g}N (Table 7; {limit:.3g}mm on this belt): an open belt keeps its length, so a "
                f"clamp's span is not parallel to the stroke, or a clamp has passed its wrap's tangent point (a "
                f"clamp's span here turns {round(turned, 2):g}deg from as built): put the clamp on the line of its pulley's "
                f"tangent, parallel to the slide; or {STROKE_BELT_FIX}"))

    def _held_ahead(self, belt, built, solved, key) -> None:
        """Fail the stroke (`_BandBroken`) once a clamp has run past the point where its span met its wrap as built
        (R1 batch 10 B12): the path solver refuses a clamp onto the tangent point ('too close'), but one a millimetre
        or two past it solves, bent round the clamp's mouth, within the length limit, so a longer stroke passed
        where a shorter one failed. The wraps do not move here, so the built tangent point stays where it was."""
        for i, end in enumerate(solved.ends):
            span = built.path.spans[0] if i == 0 else built.path.spans[-1]
            meet = span.end if i == 0 else span.start  # where the built span met its wrap
            ahead = (meet[0] - end.point[0]) * end.direction[0] + (meet[1] - end.point[1]) * end.direction[1]
            if ahead < -1e-6 and span.length > 1e-6:
                wrap = belt.wraps[0 if i == 0 else -1].spec.label
                clamp = f"{end.port.owner.name}.{end.port.name}"
                label = self._label(key)
                raise _BandBroken(label, (
                    f"at {label}, {belt.path}'s clamp {clamp} has run {round(-ahead, 3):g}mm past the tangent "
                    f"point of its wrap, {wrap} (where its span met the wrap as built), so the belt bends round the "
                    f"clamp's mouth: keep each clamp short of its wrap's tangent point over the stroke; "
                    f"{STROKE_BELT_FIX}"))

    def _moved_wraps(self, belt, moves: dict) -> list[str]:
        """The paths (`rel`, A1) of `belt`'s wraps whose belt frame `moves` carries off its place (a turn about its
        own axis moves none)."""
        from aicad.kernel.belts import wrap_frame

        out = []
        for w in belt.wraps:
            if not any(moves.get(rel(self.node, p)) is not None for p in w.parts):
                continue
            here, there = wrap_frame(self.node, w, None, belt.source)[0], wrap_frame(self.node, w, moves,
                                                                                       belt.source)[0]
            if math.dist(here, there) > 1e-6:
                out.append(rel(self.node, w.part))
        return out

    def first_broken(self, steps: list) -> tuple[int, "_BandBroken"] | None:
        """The first step (`(index, _BandBroken)`) at which a belt cannot be, or a drag chain's moving end is past
        its stroke (R1 batch 7), in stroke order, else None."""
        for k, (_, moves) in enumerate(steps):
            try:
                for name in self.belts:
                    self.solved(name, moves, ("step", k))
                for name in getattr(moves, "rolls", {}):
                    if name in self.chains:
                        self.chain_place(name, moves, ("step", k))
            except _BandBroken as broke:
                return k, broke
        return None

    def _signature(self, belt, moves: dict) -> tuple | None:
        """`(each owner's translation less the first's, the first's)` for the belt's wraps and clamps' owners at
        `moves`, rounded to 1e-9mm; None when one of them turns (only a translation moves a solve rigidly). A cable's
        (W1): what holds its ends and clips, and each chain it rides, its moving bracket one more (the chain's own move
        and its slide's travel, `moves.rolls`); and those of each cable it lies over (`kernel.crossings.holders`)."""
        found = []
        if _is_cable(belt):  # crossings spec §2: and what moves each cable it lies over
            from aicad.kernel.crossings import holders as cable_holders

            if id(belt) not in self._holders:
                self._holders[id(belt)] = (belt, cable_holders(belt))
            holders = self._holders[id(belt)][1]
        else:
            holders = (*belt.wrap_parts, *belt.clamp_owners)
        rolls = getattr(moves, "rolls", {})
        for part in holders:  # R1 batch 9: what holds each clamp, as it moves
            key = rel(self.node, part)
            rolled = rolls.get(key)
            trsf = rolled[0] if rolled is not None else moves.get(key)
            if trsf is None:
                found.append((0.0, 0.0, 0.0))
            elif any(abs(trsf.Value(i, j) - (1.0 if i == j else 0.0)) > 1e-12 for i in (1, 2, 3) for j in (1, 2, 3)):
                return None
            else:
                v = trsf.TranslationPart()
                found.append((v.X(), v.Y(), v.Z()))
            if rolled is not None:  # W1: the chain's moving bracket goes with its slide's whole travel
                found.append(tuple(a + b for a, b in zip(found[-1], rolled[1])))
        base = found[0]
        return tuple(round(c - b, 9) for t in found for c, b in zip(t, base)), base

    def shift(self, name: str, moves: dict) -> tuple:
        """How far `moves` puts the belt or cable `name` from the solve `solved` gives it there (W1 review fixes): one
        solved before at the same moves up to a common translation is that solve, unmoved (`placed` moves its unit
        by this); (0, 0, 0) for its own."""
        sig = self._signature(self.belts[name], moves)
        entry = None if sig is None else self._shapes.get((name, sig[0]))
        return (0.0, 0.0, 0.0) if entry is None else tuple(a - b for a, b in zip(sig[1], entry[0]))

    def cleared(self, name: str, part, moves: dict, key) -> frozenset:
        """The indices of the cable `name`'s free spans that cables_ok's clear reads against `part`, a part one of its
        stops sits on (`parts.cable_checks.sits_on`): each span one of whose own two stops sits on it (read less d/2
        at that stop), and each span whose two ends the same motions move as move it (they never move apart: read as
        built, as clear reads a still span against the frame). A sweep leaves those out of the cable's pair with
        `part` (`_pair_units`) and reads the rest (W1 fix batch 6, fix batch 5's concern 1: leaving every stop's parts
        out of the whole cable, a carriage holding the cable's junction ran its skirt through the same cable's span
        along the base, and neither turns nor clear read it). So each span and stop's part is read by one check: the
        router's spindle cable lies along the left upright, its clip's part, from the clip on the base on, and clear
        reads that (lying on a face passes) where a sweep would read it touching. Empty for a belt, and for a part no
        stop of the cable sits on (the whole cable is swept against it, as before). Each span's stops are read off
        the cable's solve at `moves` (`key` names the pose): its spans run between the same stops at every pose (its
        plan is read once, as built); the motions as clear reads them (`kernel.cable_checks._stop_motions`), declared
        in the node's part or below: a stop's part lies below the cable's owner, which a motion declared above moves
        whole, so they move it alike whichever assembly runs the check."""
        belt = self.belts.get(name)
        if belt is None or not _is_cable(belt):
            return frozenset()
        k = (name, id(part))
        if k not in self._seats:
            from aicad.kernel.cable_checks import _motions, _stop_motions

            if name not in self._seats:
                from aicad.parts.cable_checks import sits_on

                frees, on = self.solved(name, moves, key).free, {}
                for f in frees:
                    for kind, what in (f.stop_a, f.stop_b):
                        if kind == "port" and id(what) not in on:
                            on[id(what)] = frozenset(id(p) for p in sits_on(what, self.node.part,
                                                                              lambda p: _motions(self.node, p)))
                sat = tuple(frozenset().union(*(on[id(w)] for kind, w in (f.stop_a, f.stop_b) if kind == "port"))
                            for f in frees)
                ends = [[_stop_motions(self.node, s) for s in (f.stop_a, f.stop_b)] for f in frees]
                rigid = tuple(a if a == b else None for a, b in ends)
                self._seats[name] = (sat, rigid, frozenset().union(*sat))
            sat, rigid, stops = self._seats[name]
            how = _motions(self.node, part) if id(part) in stops else None
            self._seats[k] = frozenset() if how is None else frozenset(
                i for i, ids in enumerate(sat) if id(part) in ids or rigid[i] == how)
        return self._seats[k]

    def placed(self, name: str, moves: dict, key) -> tuple[_Unit, gp_Trsf | None]:
        """The belt `name`'s band at `moves` as `(unit, transform)`: a band solved before at the same moves up to a
        common translation is that unit, moved by it (None: not moved); else its own, in the world. A drag chain
        (R1 batch 7): built whole where its slide puts its moving end, moved by any other slide carrying it."""
        if name in self.chains and name not in self.belts:
            if (name, key) not in self._memo:
                q, rigid = self.chain_place(name, moves, key)
                self._memo[(name, key)] = (self.chain_unit(name, q), rigid)
            return self._memo[(name, key)]
        if (name, key) not in self._memo:
            from aicad.kernel.belts import band_built, band_shape

            def body(belt, solved) -> _Unit:
                if _is_cable(belt):  # W1: its free spans, piece by piece; the in-chain section is never swept
                    from aicad.kernel.cables import PIPE_MEMO, cable_built, cable_shape, drawn
                    from aicad.kernel.tagged import TaggedShape, TagTable

                    shape, tags, pipes = cable_shape(solved, free_only=True, memo=None if fresh() else self._pipes)
                    r = belt.spec.od.value / 2
                    pieces = drawn(solved, free_only=True)  # one per pipe, in its order
                    keys = [(p.start, p.end, *((p.mid,) if hasattr(p, "mid") else ()), r) for _, p in pieces]
                    # W3 speed pass: a pipe drawn again (`cable_shape`'s memo) is measured as the unit made of it
                    made = []
                    for p in pipes:
                        hit = None if fresh() else self._piece_units.get(id(p))
                        if hit is None or hit[0] is not p or hit[1] is not belt:
                            hit = (p, belt, _Unit(Built(belt, TaggedShape(p, TagTable({}))), divide=False))
                            self._piece_units[id(p)] = hit
                            while len(self._piece_units) > 2 * PIPE_MEMO:
                                del self._piece_units[next(iter(self._piece_units))]
                        made.append(hit[2])
                    return _Pieces(cable_built(belt, shape, tags), None, keys,
                                   [int(tag[len("span"):]) for tag, _ in pieces], units=made)
                return _Unit(band_built(belt, band_shape(solved)), divide=False)

            solved = self.solved(name, moves, key)
            sig = self._signature(self.belts[name], moves)
            entry = None if sig is None else self._shapes.get((name, sig[0]))
            if entry is None:
                self._memo[(name, key)] = (body(self.belts[name], solved), None)
            else:
                if entry[2] is None:
                    entry[2] = body(self.belts[name], entry[1])
                shift = tuple(a - b for a, b in zip(sig[1], entry[0]))
                trsf = None
                if any(abs(c) > 1e-12 for c in shift):
                    trsf = gp_Trsf()
                    trsf.SetTranslation(gp_Vec(*shift))
                self._memo[(name, key)] = (entry[2], trsf)
        return self._memo[(name, key)]


def _pair_units(units: dict, bands: "_Bands", x: Built, y: Built, moves: dict, key, whole: bool = False):
    """`(ux, uy, tx, ty)` for a pair at a step: a re-solved belt's band at those moves (`_Bands.placed`: its own,
    or one solved before, moved), any other unit as measured, moved by its own transform. A re-solved cable less its
    spans cables_ok's clear reads against the other (`_Bands.cleared`, W1 fix batch 6: a stop's part, against the
    spans it is a stop of and those that never move apart from it), unless `whole` (`_cable_box`, which reads it span
    by span)."""
    out = []
    for b, o in ((x, y), (y, x)):
        k = rel(bands.node, b.part)
        if k in bands:
            u, t = bands.placed(k, moves, key)
            if not whole and isinstance(u, _Pieces):
                u = u.without(bands.cleared(k, o.part, moves, key))
            out += [u, t]
        else:
            out += [_unit(units, b), moves.get(k)]
    ux, tx, uy, ty = out
    tx, ty = _allowed(bands, x, y, tx, ty)
    tx, ty = _trayed(bands, x, y, tx, ty)
    return ux, uy, tx, ty


TRAY_LIFT = 0.01  # mm: a drag chain is swept against its tray lifted this far off it (its lower run rests on it)


def _trayed(bands: "_Bands", x: Built, y: Built, tx, ty):
    """R1 batch 7 (`DragChain(tray=)`): a drag chain's pair with its tray (or one of its parts: a pattern, a
    sub-assembly) is measured with the chain lifted `TRAY_LIFT` off it along its own +z (as built), so its lower run
    resting on it is no collision, and anything deeper (a run sunk into it, its bend or upper run meeting it) is.
    Memoised per pair on `bands`."""
    from aicad.kernel.chains import is_chain, up_from_tray

    memo = getattr(bands, "trayed", None)
    if memo is None:  # a reach pose's stand-in
        return tx, ty
    key = (id(x.part), id(y.part))
    if key not in memo:
        memo[key] = None
        for side, chain, other in (("x", x, y), ("y", y, x)):
            tray = getattr(chain.part, "tray", None) if is_chain(chain.part) else None
            if tray is not None and _within(other.part.path, tray):
                shift = gp_Trsf()
                shift.SetTranslation(gp_Vec(*(TRAY_LIFT * c for c in up_from_tray(chain))))
                memo[key] = (side, shift)
                break
    found = memo[key]
    if found is None:
        return tx, ty
    side, shift = found
    if side == "x":
        return (shift if tx is None else shift.Multiplied(tx)), ty
    return tx, (shift if ty is None else shift.Multiplied(ty))


def _within(path: str, part) -> bool:
    """Whether the sweep unit at `path` is `part` or one of its parts: a part pattern's instance (`board[0]`), a
    sub-assembly's part (`bed.left`) (R1 batch 4: `turns(..., allow=)` may name a spoilboard as either)."""
    return path == part.path or path.startswith((part.path + ".", part.path + "["))


def _allowed(bands: "_Bands", x: Built, y: Built, tx, ty):
    """R1 (`turns(..., allow=)`): a cutter's pair with the part it may enter is measured with that part moved `depth`
    along the cutter's tip direction (away from it), so the cutter clashes only past that depth; any other pair as
    given. Memoised per pair on `bands` (one sweep's)."""
    allow = getattr(bands.decl, "allow", ())  # a reach pose's stand-in (`kernel.access`) has none
    if not allow:
        return tx, ty
    memo = bands.allowed
    key = (id(x.part), id(y.part))
    if key not in memo:
        memo[key] = None
        xp, yp = x.part.path, y.part.path
        for cutter, part, depth in allow:
            if _within(xp, cutter) and _within(yp, part):
                side = "y"
            elif _within(yp, cutter) and _within(xp, part):
                side = "x"
            else:
                continue
            n = port_frame(bands.node, cutter.ports["tip"]).n
            shift = gp_Trsf()
            shift.SetTranslation(gp_Vec(*(depth * c for c in n)))
            memo[key] = (side, shift)
    found = memo[key]
    if found is None:
        return tx, ty
    side, shift = found
    if side == "y":
        return tx, (shift if ty is None else shift.Multiplied(ty))
    return (shift if tx is None else shift.Multiplied(tx)), ty


def _probe(node: Built, decl: RigidSweep, ux: _Unit | None, uy: _Unit | None, x: Built, y: Built, axis,
           bands: _Bands | None = None, units: dict | None = None):
    """A continuous sweep's pair at any t in [0, 1] (D1): `t -> (distance, Sample or None)`, the sample when they
    touch (a touch the sweep's `slack` parts is none: the solids' own error). Both units are moved by their own
    world transforms at t (`_step_moves`), as a step's are, so a unit's motion is never compared in another's
    frame (D1 Task 6's frame bug). A re-solved belt's band (G2b, `bands`; its `ux` or `uy` None) is solved at t's
    moves instead. A pair with a follower (G2b) solves the followers at t's moves too, so a touch found at a step is
    bisected back to where they first meet."""
    clear = decl.clear.value
    kx, ky = rel(node, x.part), rel(node, y.part)
    follows = {rel(node, p) for f in decl.followers for p in f.moving}
    lifted = units is not None and (kx in follows or ky in follows)

    def rigid(moves) -> tuple:
        # each unit's world transform at a t's moves, both rigid units (no band)
        tx, ty = moves.get(kx), moves.get(ky)
        if bands is not None:
            tx, ty = _allowed(bands, x, y, tx, ty)  # R1: a cutter entering its sacrificial part
        return tx, ty

    def at(t: float):
        label, moves = _between(node, decl, bands, t)
        if lifted:
            moves = _followed(node, decl, moves, units, None, 0)
        if bands is not None and (kx in bands or ky in bands):
            vx, vy, tx, ty = _pair_units(units, bands, x, y, moves, ("t", t))
        else:
            vx, vy, (tx, ty) = ux, uy, rigid(moves)
        held: list = []
        value, pairs = vx.distance(vy, tx, ty, axis, held)
        value = 0.0 if value <= _EPS else value
        if value > clear or _parted_by_slack(vx, vy, tx, ty, decl.slack.value, clear, axis, None):
            return value, None
        recheck = functools.partial(_second_reading, vx, vy, tx, ty, clear) if held else None
        return value, Sample(label, x.part.path, y.part.path, value, _midpoint(pairs), recheck=recheck)

    # B1 (sweep speed): a straight sweep's rigid pair, neither unit a band nor a follower, may be proved apart over
    # an interval by its faces' boxes swept between the interval's ends (`_swept_gap`), where `_refine` would bisect
    if (decl.straight and not lifted and not fresh() and ux is not None and uy is not None
            and not isinstance(ux, _Pieces) and not isinstance(uy, _Pieces)):
        at.swept = lambda t0, t1, d0, d1: _swept_gap(ux, uy, *rigid(_between(node, decl, bands, t0)[1]),
                                                     *rigid(_between(node, decl, bands, t1)[1]), d0, d1)
    return at


SWEPT_MARGIN = 1e-3  # mm: a swept bound (`_swept_gap`) proves an interval apart only this far past `clear`


def _face_boxes(unit: _Unit) -> tuple | None:
    """`(lo, hi)`, (n, 3) arrays of the corners of a unit's faces' boxes as placed (each holds its face), made once;
    None when it has no faces, or a face with a void box (no box holds it)."""
    if not hasattr(unit, "_face_boxes"):
        boxes = [b for _, b in unit.faces]
        if not boxes or any(b.IsVoid() for b in boxes):  # a void box has no corners (OCCT raises)
            unit._face_boxes = None
        else:
            corners = [(b.CornerMin(), b.CornerMax()) for b in boxes]
            unit._face_boxes = (np.array([[p.X(), p.Y(), p.Z()] for p, _ in corners]),
                                np.array([[q.X(), q.Y(), q.Z()] for _, q in corners]))
    return unit._face_boxes


def _swept_gap(ux: _Unit, uy: _Unit, tx0, ty0, tx1, ty1, d0: float, d1: float) -> float | None:
    """A lower bound on two units' distance over a straight sweep's interval (B1, sweep speed), `d0` and `d1` its
    readings (or lower bounds) at the ends: each unit moved by a translation at either end (`tx0`, `ty0` at the start,
    `tx1`, `ty1` at the end; None: as placed) and, the motion being affine in t (`RigidSweep.straight`), by the
    translation between them in between. The larger of two bounds:

    - by the pair's own motion: their distance is 1-Lipschitz in the one's shift relative to the other, which moves
      no farther than the difference of their shifts between the ends;
    - by the faces' boxes: each face lies inside its box swept between the two ends' (their union, a box too)
      throughout, so the least distance between two such boxes, one of each unit's, bounds every face reading in the
      interval from below; and neither unit's points (on its faces) then cross the other's faces, so whether one lies
      inside the other (`_Unit.holds`) stays as at the interval's ends, where the pair is apart.

    Each less `SWEPT_MARGIN` (OCCT's own error, and the motion's rounding off affine): `_refine` takes it as proof that
    no reading in the interval touches when it is past `clear`, so its walk finds the touch it found without it. Unless
    OCCT misread a probe the bound skips as touching (OCCT-045's classifier, or a distance short by over the margin):
    the walk then went on past that false touch to a real one, if any, where it used to stop there. None when either unit turns at an end (a transform not
    a translation); the first bound alone when a unit has a face no box holds."""
    moves = [_shift(t) for t in (tx0, ty0, tx1, ty1)]
    if any(m is None for m in moves):
        return None
    a0, b0, a1, b1 = (np.array(m) for m in moves)
    # the pair's own motion: one moved relative to the other no farther than this over the interval, so their
    # distance, at least d0 and d1 at its ends, is at least their mean less half of it anywhere in it (two parts
    # carried alike: never closer than at the ends)
    least = (d0 + d1 - float(np.linalg.norm((a1 - a0) - (b1 - b0)))) / 2 - SWEPT_MARGIN
    fx, fy = _face_boxes(ux), _face_boxes(uy)
    if fx is None or fy is None:
        return least
    (lx, hx), (ly, hy) = fx, fy
    lx, hx = lx + np.minimum(a0, a1), hx + np.maximum(a0, a1)
    ly, hy = ly + np.minimum(b0, b1), hy + np.maximum(b0, b1)
    # the faces of each near the other's whole swept box first (most of a long rail's are far from a carriage): a face
    # left out is farther than `reach` from every face of the other, so the bound is at most `reach`
    near_x = _box_gaps(lx, hx, ly.min(axis=0), hy.max(axis=0))
    near_y = _box_gaps(ly, hy, lx.min(axis=0), hx.max(axis=0))
    reach = max(near_x.min(), near_y.min()) + 1.0
    kx, ky = near_x <= reach, near_y <= reach
    lx, hx, ly, hy = lx[kx], hx[kx], ly[ky], hy[ky]
    best = reach
    for i in range(0, len(lx), 256):  # in blocks: a spoilboard's thousands of faces against a cutter's
        gap = np.maximum(np.maximum(ly[None, :, :] - hx[i:i + 256, None, :], lx[i:i + 256, None, :] - hy[None, :, :]),
                         0.0)
        best = min(best, float(np.sqrt((gap * gap).sum(axis=2)).min()))
    return max(least, best - SWEPT_MARGIN)  # past `clear` (and `_EPS`, which a reading under rounds to 0) by the margin


def _box_gaps(lo, hi, low, high):
    """Each box's (`lo`, `hi`: (n, 3)) distance to the box `low`..`high`."""
    gap = np.maximum(np.maximum(low - hi, lo - high), 0.0)
    return np.sqrt((gap * gap).sum(axis=1))


def _between(node: Built, decl: RigidSweep, bands: "_Bands | None", t: float) -> tuple:
    """`(label, moves)` of a continuous sweep at `t` (`decl.between`, `_step_moves`), kept on `bands` (W3 speed pass:
    every pair's probe and a cable's motion read the same t; a function of t alone). The moves are never changed by
    a reader (`_followed` copies them)."""
    memo = None if bands is None or fresh() else bands.__dict__.setdefault("_between", {})
    key = (decl.between, t)
    hit = None if memo is None else memo.get(key)
    if hit is None:
        label, motions = decl.between(t)
        hit = (label, _step_moves(node, decl, motions))
        if memo is not None:
            memo[key] = hit
    return hit


MOTION_SAFETY = 1.5  # a cable's measured motion (`_cable_moved`) is taken this many times over: its points between
# the poses read, and inside a cell, may move a little past what the poses read show (W1 review fixes)
POINT_SPACING = 2.0  # mm: a span's centre line is read at points this far apart at most (`_cable_points`)
SPAN_POINTS = 33  # a span's points read for its motion between two poses (`_cable_points(..., "motion")`)


def _piece_at(piece, f):
    """The points of a cable piece's centre line at the fractions `f` of it, (len(f), 3)."""
    from aicad.parts.cable_path import Line

    f = np.asarray(f, dtype=float)[:, None]
    if isinstance(piece, Line):
        return np.asarray(piece.start) + f * (np.asarray(piece.end) - np.asarray(piece.start))
    centre, start, t = (np.asarray(v, dtype=float) for v in (piece.centre, piece.start, piece.tangent))
    side = (centre - start) / piece.radius
    a = f * piece.angle
    return centre - piece.radius * np.cos(a) * side + piece.radius * np.sin(a) * t


def _piece_points(piece, n: int):
    """`n` points along a cable piece's centre line at even fractions of it, (n, 3)."""
    return _piece_at(piece, np.linspace(0.0, 1.0, n))


def _span_points(free, n: int):
    """`n` points along a free span's centre line (its pieces as solved; its chord when it can't turn) at even
    fractions of its whole length, (n, 3): the same fractions at any pose, so a point is matched across a change of
    its pieces (an arc straightening away under the drawing floor)."""
    pieces = [p for p in free.pieces if p.length > 0]
    if not pieces:
        return np.repeat(np.asarray(free.way_a.point, dtype=float)[None], n, axis=0)
    lengths = np.array([p.length for p in pieces])
    ends = np.cumsum(lengths)
    at = np.linspace(0.0, ends[-1], n)
    which = np.minimum(np.searchsorted(ends, at, side="left"), len(pieces) - 1)
    out = np.empty((n, 3))
    for i, p in enumerate(pieces):
        sel = which == i
        if sel.any():
            out[sel] = _piece_at(p, np.clip((at[sel] - (ends[i] - lengths[i])) / lengths[i], 0.0, 1.0))
    return out


def _cable_points(solved, counts=None, shift=(0.0, 0.0, 0.0)):
    """`(spans, counts, points)` of a solved cable's free spans: their indices, how many points each is read at
    (`counts`; None: at most `POINT_SPACING` apart; "motion": `SPAN_POINTS`, the same at any pose), and those points
    (`_span_points`), moved by `shift`."""
    frees = solved.free
    if counts == "motion":
        counts = tuple(SPAN_POINTS for _ in frees)
    elif counts is None:
        counts = tuple(max(3, min(256, math.ceil(f.length / POINT_SPACING) + 1)) for f in frees)
    move = np.asarray(shift, dtype=float)
    return tuple(f.index for f in frees), counts, [_span_points(f, n) + move for f, n in zip(frees, counts)]


def _placed_points(bands: "_Bands", name: str, moves: dict, key, counts=None):
    """`_cable_points` of the cable `name` re-solved at `moves` (`key` names the pose), where they put it. Kept on
    `bands` by name, key, counts and the moves themselves (W3 speed pass: each pair of the cable reads them at the
    same moves; a key is one pose's, as `_Bands.solved` keeps its solve, and the shift from a solve kept is fixed once
    that solve is)."""
    if fresh():
        return _cable_points(bands.solved(name, moves, key), counts, bands.shift(name, moves))
    memo = bands.__dict__.setdefault("_points", {})
    k = (name, key, counts, id(moves))
    hit = memo.get(k)
    if hit is None or hit[0] is not moves:
        hit = memo[k] = (moves, _cable_points(bands.solved(name, moves, key), counts, bands.shift(name, moves)))
    return hit[1]


def _cable_moved(a, b) -> list:
    """Each point's displacement between two readings of one cable (`_cable_points`, read at the same counts), per
    span. Its spans are the same at every pose (a span that can't turn is its chord, its points matched by their
    fractions of it), so a change of a span's shape reads as its points' jump: large, never no bound (fix batch 2)."""
    if a[0] != b[0] or a[1] != b[1]:
        raise ValueError(  # builtin-ok: never in a model: the kernel's own readings, matched
            f"two readings of a cable at different spans or counts: {a[:2]} and {b[:2]}")
    return [np.linalg.norm(q - p, axis=1) for p, q in zip(a[2], b[2])]


def _span_moved(a, b, left=frozenset()) -> list:
    """`_cable_moved` of the spans not in `left` (their indices: W1 fix batch 6, the spans a pair leaves out)."""
    return [m for s, m in zip(a[0], _cable_moved(a, b)) if s not in left]


def _cable_motion(node: Built, decl: RigidSweep, bands: "_Bands", x: Built, y: Built, units: dict):
    """`motion(t0, t1)` for `_refine` when `x` or `y` is a re-solved cable (W1 review fixes: soundness 2, Task 3 review
    I1): the farthest any point of its centre line moves between t0 and t1 (`_cable_points`, "motion"), solved as the
    probe solves it, times `MOTION_SAFETY`; None for a pair with no cable. Measured, as a 3D span's half turn swings
    its arc's plane faster than any bound by its ends (a 178deg arc read 2.9 times its swing's (r + 2R)·Δφ), and a
    span that can't turn at one of them jumps to its chord (its points' jump, read: large, so the bisection goes on
    while the pair is near). Only the spans the pair reads (W1 fix batch 6, `_pair_units`: not those clear reads
    against the other), whose motion alone moves the distance measured."""
    names = [(k, o.part) for k, o in ((rel(node, x.part), y), (rel(node, y.part), x))
             if k in bands.belts and _is_cable(bands.belts[k])]
    if not names:
        return None
    follows = {rel(node, p) for f in decl.followers for p in f.moving}
    lifted = rel(node, x.part) in follows or rel(node, y.part) in follows
    read: dict = {}

    def points(t: float) -> list:
        if t not in read:
            moves = _between(node, decl, bands, t)[1]
            if lifted:
                moves = _followed(node, decl, moves, units, None, 0)
            read[t] = [(_placed_points(bands, n, moves, ("t", t), "motion"), bands.cleared(n, o, moves, ("t", t)))
                       for n, o in names]
        return read[t]

    def motion(t0: float, t1: float) -> float:
        most = 0.0
        for (a, left), (b, _) in zip(points(t0), points(t1)):
            most = max([most, *(float(m.max()) for m in _span_moved(a, b, left) if len(m))])
        return MOTION_SAFETY * most

    return motion


def _first_touch(decl: RigidSweep, probe, t0: float, t1: float, sample: Sample | None) -> Sample | None:
    """Bisect from `t0` (apart) to `t1` (touching, `sample` or None for a step's own) down to `REFINE` of stroke:
    the touch nearest `t0`, so a failure names where the parts first meet (D1 fix round 1), else `sample`."""
    while (t1 - t0) * decl.stroke > REFINE:
        tm = (t0 + t1) / 2
        hit = probe(tm)[1]
        if hit is None:
            t0 = tm
        else:
            t1, sample = tm, hit
    return sample


def _refine(decl: RigidSweep, probe, values: list, touching: list, translates: bool,
            both: bool = False, motion=None, apart=None, swept=None) -> tuple[int, Sample] | None:
    """A continuous sweep's pair between its steps (D1): its first touch along the stroke, found after step k,
    as `(k, sample)`, else None. Between two steps it is apart at, where their distances (or their boxes' gaps,
    lower bounds) sum to no more than the stroke moved between them, it may meet there: bisect (`translates`
    only: the 1-Lipschitz bound of a translation; `both`, each unit moving, doubles it) until proved apart or
    touching, down to `REFINE` of stroke. Before a step it touches at, bisect from the step before
    (`_first_touch`). A touch found is moved back to where the parts first meet. `motion(t0, t1)` (W1 review
    fixes: a re-solved cable, `_cable_motion`): how far its points move, measured, which the bound takes in place of
    its share when larger (a span changing shape, an arc to its chord, reads as its points' jump: large, so bisected
    while the pair is near). `apart(t0, t1)` (W1 fix batch 5, a drag chain's pair: `_chain_bound`): the least the
    pair's distance can be over [t0, t1], or None: past `clear`, that interval is proved apart without bisecting it."""
    clear = decl.clear.value
    scale = decl.stroke * (2.0 if both else 1.0)

    def walk(t0: float, d0: float, t1: float, d1: float):
        if (t1 - t0) * decl.stroke <= REFINE:
            return None
        bound = (t1 - t0) * scale
        if motion is not None:
            bound = max(bound, (t1 - t0) * decl.stroke + motion(t0, t1))
        if d0 + d1 > bound + 2 * clear:
            return None
        if apart is not None:
            least = apart(t0, t1)
            if least is not None and least > clear:
                return None
        if swept is not None:  # B1: a straight sweep's rigid pair, by its own motion and its faces' swept boxes
            least = swept(t0, t1, d0, d1)
            if least is not None and least > clear:
                return None
        tm = (t0 + t1) / 2
        dm, hit = probe(tm)
        if hit is not None:
            return t0, tm, hit
        if dm <= clear:
            return None  # a touch the slack parts: not a clash, and no bound through it
        return walk(t0, d0, tm, dm) or walk(tm, dm, t1, d1)

    for k in range(len(decl.ts) - 1):
        if touching[k]:
            return None  # the step reports itself (a touch before it was looked for at the interval before)
        if values[k] <= clear:
            continue  # touching within the slack: not a clash
        if touching[k + 1]:
            first = _first_touch(decl, probe, decl.ts[k], decl.ts[k + 1], None)
            return None if first is None else (k, first)
        if translates and values[k + 1] > clear:
            found = walk(decl.ts[k], values[k], decl.ts[k + 1], values[k + 1])
            if found is not None:
                return k, _first_touch(decl, probe, *found)
    return None


def _chain_bound(node: Built, decl: RigidSweep, bands: "_Bands", x: Built, y: Built, units: dict):
    """W1 fix batch 5 (item 4: cable-probe b's root turns rebuilt X's chain 10,305 times): for a drag chain's pair
    with a part that is no band, `apart(t0, t1)` for `_refine`: where the part moves with one of the chain's brackets
    at both t0 and t1 (a fixed bracket's with the chain's rigid move, a moving one's with that and its slide's travel
    along the runs, as `_mounted` reads a mount; its motion and the bracket's are both affine in t, so alike at the
    two ends is alike between), its distance to the chain's whole sweep over that interval as the bracket sees it
    (`_Bands.bracket_envelope`'s boxes, which hold the chain at every place: `kernel.chains.bracket_boxes`), a lower
    bound on the pair's distance throughout; else None. A part held near the chain was bisected down to `REFINE`, and
    each reading rebuilt the chain where its place put it; a bracket's boxes prove it apart at once wherever it rides
    clear of them. None for any other pair."""
    from aicad.kernel.chains import runs_along

    follows = {rel(node, p) for f in decl.followers for p in f.moving}  # moved past `_step_moves`: not read here
    for chain, other in ((x, y), (y, x)):
        kc, ko = rel(node, chain.part), rel(node, other.part)
        if kc not in bands.chains or kc in bands.belts or ko in bands or ko in follows or kc in follows:
            continue
        run, at = runs_along(bands.chains[kc]), chain.part.place.value
        unit = _unit(units, other)

        def apart(t0: float, t1: float, kc=kc, ko=ko, run=run, at=at, unit=unit):
            ends, qs = None, []
            for t in (t0, t1):
                moves = _step_moves(node, decl, decl.between(t)[1])
                try:
                    q, rigid = bands.chain_place(kc, moves, ("t", t))
                except _BandBroken:
                    return None
                shift = gp_Trsf()
                shift.SetTranslation(gp_Vec(*((q - at) * c for c in run)))
                moving = shift if rigid is None else rigid.Multiplied(shift)
                mine = _rigid_of(bands, moves, ko)
                found = {end for end, want in (("fixed", rigid), ("moving", moving)) if _same_rigid(want, mine)}
                ends = found if ends is None else ends & found
                qs.append(q)
            least = None
            for end in sorted(ends):
                envelope = bands.bracket_envelope(kc, min(qs), max(qs), end)
                value, _ = envelope.distance(unit, None, None, _node_axis(node))
                least = value if least is None else max(least, value)
            return least

        return apart
    return None


def _swing_stroke(node: Built, decl: RigidSweep, units: dict) -> float:
    """A swing's bisection bound (G2b): the farthest corner of its moving parts' boxes from its axis, times its turn
    in radians. A cable re-solved at its steps (W1 fix, soundness review 2): the arc at an end the swing moves turns
    with it, its centre at most R further out and its points 2R (its spans' largest radius), so each such end's
    distance from the axis plus 2R reaches too (`_cable_reach`); its line lies between its arcs."""
    about, span, moving = decl.swing
    frame = port_frame(node, about)
    o, n = frame.origin, frame.n

    def out(c) -> float:
        rel = tuple(a - b for a, b in zip(c, o))
        along = sum(a * b for a, b in zip(rel, n))
        return math.sqrt(max(sum(a * a for a in rel) - along * along, 0.0))

    reach = 0.0
    for part in moving:
        box = _unit(units, _unit_of(node, part, decl)).box_at(None)
        lo, hi = box.CornerMin(), box.CornerMax()
        x0, y0, z0, x1, y1, z1 = lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z()
        for c in ((x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)):
            reach = max(reach, out(c))
    for cable in (b for b in decl.belts if _is_cable(b)):
        reach = max(reach, _cable_reach(node, decl, cable, out))
    return reach * math.radians(span)


def _cable_reach(node: Built, decl: RigidSweep, cable, out) -> float:
    """How far from a swing's axis a cable's points reach (`out`: a point's distance from it): each stop the swing
    moves (its way at a step differs from its way at the first), its distance plus twice the cable's largest span
    radius; 0 when the swing moves none."""
    from aicad.kernel.cables import cable_plan, stop_way

    poses = [_step_moves(node, decl, motions) for _, motions in decl.steps]
    radius = max((r for r, _ in cable_plan(node, cable).radii), default=0.0)
    reach = 0.0
    for port in cable.stops:
        first, *rest = (stop_way(node, port, moves) for moves in poses)
        if any(math.dist(first.point, w.point) > 1e-9 or math.dist(first.direction, w.direction) > 1e-12
               for w in rest):
            reach = max(reach, out(first.point) + 2 * radius)
    return reach


FOLLOW_TOL = 0.01  # mm: a follower's position is bisected to this


def follower_up(node: Built, f) -> tuple[tuple, float]:
    """`(rise, stop)`: the direction a follower rises (whichever of ±`along` points up in the built root, gravity
    its -z; G2b Task 9 fix round 1) and its stop as a position along it; a line square to gravity is `bad-gear`."""
    from aicad.kits.mech.spec import GearError

    up = _motion_trsf(node, Shift(tuple(f.vector), frame=f.part.owner)).TranslationPart().Z()
    if abs(up) < 1e-9:
        raise GearError(f"Follower along {f.along!r} lies square to gravity (the built root's -z), so "
                        f"{f.part.path} would never fall back onto {f.rides_on.path}: along is the line it rises "
                        f"and falls on, up or down in the built root", source=f.source)
    sign = 1.0 if up > 0 else -1.0
    return tuple(sign * c for c in f.vector), sign * f.stop


def _followed(node: Built, decl: RigidSweep, moves: dict, units: dict, travels: dict | None, k: int) -> dict:
    """`moves` with each follower (G2b) at its lowest position at or above its stop at which it clears what it rides
    on (moved by `moves`), found by bisection to `FOLLOW_TOL`; its carried parts with it. Lowest is against gravity,
    the built root's -z (fix round 1): it rises along whichever of ±`along` points up there, and a line square to
    gravity is refused (`bad-gear`: it would never fall back). `travels[name][k]` gets the position, up from where it
    is built."""
    out = moves.copied() if isinstance(moves, _Moves) else dict(moves)
    for f in decl.followers:
        unit = _unit(units, _unit_of(node, f.part, decl))
        base = _unit_of(node, f.rides_on, decl)
        ub, tb = _unit(units, base), moves.get(rel(node, base.part))
        rise, stop = follower_up(node, f)

        def lift(s: float):
            return _motion_trsf(node, Shift(tuple(s * c for c in rise), frame=f.part.owner))

        def clear(s: float) -> bool:
            return unit.distance(ub, lift(s), tb)[0] > decl.clear.value

        lo = stop
        if not clear(lo):
            hi = lo + 1.0
            while not clear(hi):
                hi = lo + 2 * (hi - lo)
                if hi - lo > 1000:
                    raise ModelError(f"{f.part.path} does not clear {f.rides_on.path} within 1m along its direction: "
                                     f"check Follower(along=)", path=node.part.path, code="bad-check-args",
                                     source=decl.source)
            while hi - lo > FOLLOW_TOL:
                mid = (lo + hi) / 2
                lo, hi = (lo, mid) if clear(mid) else (mid, hi)
            position = hi
        else:
            position = lo
        move = lift(position)
        for p in f.moving:
            out[rel(node, p)] = move
        if travels is not None:
            travels.setdefault(f.part.path, {})[k] = position
    return out


def sweep_samples(node: Built, decl: RigidSweep, skipped: list | None = None, *, prune: bool = False,
                  between: list | None = None, bands: "_Bands | None" = None,
                  travels: dict | None = None, rested: list | None = None) -> list[Sample]:
    """Every pair's smallest distance at every step of `decl`, step by
    step: the evaluated solids moved rigidly (`TopoDS_Shape.Moved`), never
    rebuilt, each distance between only the faces near the other unit
    (`_Unit.distance`): every sample, each its real distance. With `prune`
    (the check's pass or fail, `_rigid_sweep`, only), a pair with no
    `engaged` bound is not measured at a step where its boxes, each moved by
    its unit's motion, are more than `SWEEP_MARGIN` apart (it cannot touch
    there: G2a final fixes P6, the after-probe's 24-pair stroke that ran out
    of time), and a pair skipped so at every step has its `(a, b)` paths in
    `skipped`.

    A continuous sweep (D1: `decl.between`, a stroke) also refines each pair
    with no `engaged` bound (`_refine`): between its steps when its units
    only translate, and back from a step it touches at to where it first
    touches; that touch is put after the step before it, so the samples run
    in stroke order. With `prune`, a translating pair is left unrefined only
    when every step's box gap is past `SWEEP_MARGIN` and every two
    neighbouring gaps sum past the stroke moved between them (+
    2·`SWEEP_MARGIN`); a pair refined that no step measured has its paths in
    `between` (when given), not `skipped`.

    A drag chain's pair with its tray (R1 batch 7, `DragChain(tray=)`), moved alike but for the chain's roll (by no
    other motion, or by one slide carrying both: `_same_rigid`), rests at `TRAY_LIFT` throughout, which no bisection
    can prove apart: it is measured once, against the chain's whole sweep (`_Bands.tray_envelope`), and when clear,
    left out of the steps, its `(chain, tray)` paths in `rested` (when given); one that touches the envelope, or that
    another motion moves apart, is swept step by step, to name where. A chain's pair with one of its mounts (W1 Task
    9b, `DragChain.mounts`: a part jointed to a bracket port) likewise, against the chain's whole sweep from that
    bracket (`_mounted`), its `(chain, mount)` paths in `rested`."""
    if not decl.steps or not decl.pairs:
        raise ModelError(f"{decl.label} has no {'steps' if not decl.steps else 'pairs'} to sweep: a check that "
                         f"measures nothing proves nothing", path=node.part.path, code="bad-check-args",
                         source=decl.source)
    groups = [(_unit_of(node, a, decl), _unit_of(node, b, decl)) for a, b in decl.pairs]
    units: dict[int, _Unit] = {}
    bands = _Bands(node, decl) if bands is None else bands  # G2b: belts re-solved at every step and probe
    axis = _node_axis(node)
    if decl.swing is not None:  # G2b: a swing's points move at most its reach x its turn
        decl = dataclasses.replace(decl, stroke=_swing_stroke(node, decl, units))
    stepped = None if fresh() else getattr(bands, "stepped", None)
    steps = list(stepped[1]) if stepped is not None and stepped[0] is decl.steps else \
        [(label, _step_moves(node, decl, motions)) for label, motions in decl.steps]
    if decl.followers:  # G2b: each follower solved at each step on what it rides on
        steps = [(label, _followed(node, decl, moves, units, travels, k)) for k, (label, moves) in enumerate(steps)]
    per_step: list[list[Sample]] = [[] for _ in steps]
    continuous = decl.between is not None and decl.stroke > 0 and len(decl.ts) == len(steps)
    turning = {rel(node, unit) for _, motions in decl.steps for unit, motion in motions if _turns(motion)}
    turning |= {rel(node, p) for f in decl.followers for p in f.moving}  # G2b: a follower is checked at its steps only
    moving = {rel(node, unit) for _, motions in decl.steps for unit, _ in motions}
    values: dict = {}  # (id(x), id(y)) -> each step's distance, or its boxes' gap where it was not measured
    touching: dict = {}  # (id(x), id(y)) -> each step: a touch the slack does not part (a clash)
    whole = set()  # pairs proved apart throughout by their boxes alone
    gaps = {}  # (id(x), id(y)) -> each step's distance between the pair's moved boxes (a pair with no bound)
    resting = set()  # R1 batch 7: a chain and its tray (W1 Task 9b: or a mount), proved clear at once
    for a, b in groups:
        for x, y in _pairs(a, b):
            on = _rests(node, decl, bands, x, y, steps, units) or _mounted(node, decl, bands, x, y, steps, units)
            if on is not None:
                resting.add((id(x), id(y)))
                if rested is not None:
                    rested.append(on)
    for i, (a, b) in enumerate(groups):
        if not prune or (i < len(decl.engaged) and decl.engaged[i] is not None):
            continue  # a meshing pair is measured at every step: its distance may be too far (apart)
        for x, y in _pairs(a, b):
            if (id(x), id(y)) in resting:
                continue
            gap = []
            for k, (_, moves) in enumerate(steps):
                ux, uy, tx, ty = _pair_units(units, bands, x, y, moves, ("step", k))
                gap.append(_box_gap(ux, uy, tx, ty))
            gaps[(id(x), id(y))] = gap
            if min(gap) <= SWEEP_MARGIN:
                continue
            if continuous and _refines(node, x, y, turning):
                scale = decl.stroke * (2.0 if _both_move(node, x, y, moving, bands) else 1.0)
                names = [(n, o.part) for n, o in ((rel(node, x.part), y), (rel(node, y.part), x))
                         if n in bands.belts and _is_cable(bands.belts[n])]
                read = [[(_placed_points(bands, n, moves, ("step", k), "motion"),
                          bands.cleared(n, o, moves, ("step", k))) for n, o in names]
                        for k, (_, moves) in enumerate(steps)]

                def bound(k: int) -> float:  # W1 review fixes: a cable's measured motion, when it outruns its share
                    dt = decl.ts[k + 1] - decl.ts[k]  # W1 fix batch 6: the spans the pair reads
                    moved = [_span_moved(a, b, left) for (a, left), (b, _) in zip(read[k], read[k + 1])]
                    most = max((float(v.max()) for m in moved for v in m if len(v)), default=0.0)
                    return max(dt * scale, dt * decl.stroke + MOTION_SAFETY * most)

                if any(gap[k] + gap[k + 1] <= bound(k) + 2 * SWEEP_MARGIN for k in range(len(gap) - 1)):
                    if between is not None:  # never measured at a step: it may meet between two, refined below
                        between.append((x.part.path, y.part.path))
                    continue
            whole.add((id(x), id(y)))
            if skipped is not None:
                skipped.append((x.part.path, y.part.path))
    for k, (label, moves) in enumerate(steps):
        for i, (a, b) in enumerate(groups):
            along = decl.slack_along[i] if i < len(decl.slack_along) else None
            bound = decl.engaged[i] if i < len(decl.engaged) else None
            limit = None if bound is None else bound.value
            for x, y in _pairs(a, b):
                if (id(x), id(y)) in resting:
                    continue
                gap = gaps.get((id(x), id(y)))
                if gap is not None and gap[k] > SWEEP_MARGIN:
                    values.setdefault((id(x), id(y)), [0.0] * len(steps))[k] = gap[k]  # a lower bound
                    continue  # its boxes this far apart: it cannot touch at this step
                ux, uy, tx, ty = _pair_units(units, bands, x, y, moves, ("step", k))
                held: list = []
                value, pairs = ux.distance(uy, tx, ty, axis, held)
                value = 0.0 if value <= _EPS else value
                slack = value <= decl.clear.value and _parted_by_slack(ux, uy, tx, ty, decl.slack.value,
                                                                       decl.clear.value, axis, along)
                # only a touch the classifier made (OCCT-045's path) is read again: one the faces' distance found
                # stands, as the divided faces measure it more finely than the whole solids would
                recheck = (functools.partial(_second_reading, ux, uy, tx, ty, decl.clear.value)
                           if held and value <= decl.clear.value and not slack else None)
                values.setdefault((id(x), id(y)), [0.0] * len(steps))[k] = value
                touching.setdefault((id(x), id(y)), [False] * len(steps))[k] = (
                    value <= decl.clear.value and not slack)
                per_step[k].append(Sample(label, x.part.path, y.part.path, value, _midpoint(pairs), slack, limit,
                                          recheck))
    later: dict[int, list[Sample]] = {}  # step k -> the touches found between it and step k + 1
    if continuous:
        for i, (a, b) in enumerate(groups):
            if i < len(decl.engaged) and decl.engaged[i] is not None:
                continue  # a meshing pair keeps its sampled steps (G2a)
            for x, y in _pairs(a, b):
                key = (id(x), id(y))
                if key in whole or key not in values:
                    continue
                probe = _probe(node, decl, None if rel(node, x.part) in bands else _unit(units, x),
                               None if rel(node, y.part) in bands else _unit(units, y), x, y, axis, bands, units)
                both = _both_move(node, x, y, moving, bands)
                found = _refine(decl, probe, values[key], touching.get(key, [False] * len(steps)),
                                _refines(node, x, y, turning), both, _cable_motion(node, decl, bands, x, y, units),
                                _chain_bound(node, decl, bands, x, y, units), getattr(probe, "swept", None))
                if found is not None:
                    later.setdefault(found[0], []).append(found[1])
    return [s for k in range(len(steps)) for s in (*per_step[k], *later.get(k, ()))]


def _rests(node: Built, decl: RigidSweep, bands: _Bands, x: Built, y: Built, steps: list,
           units: dict) -> tuple[str, str] | None:
    """`(chain path, tray path)` when `x`, `y` are a drag chain and its tray (R1 batch 7), moved alike at every step
    but for the chain's own slide's roll (`_same_rigid`: a slide carrying both, or none), and the tray clear of the
    chain's whole sweep lifted `TRAY_LIFT` off it (`_Bands.tray_envelope`); else None (swept step by step)."""
    from aicad.kernel.chains import is_chain

    for chain, tray in ((x, y), (y, x)):
        t = getattr(chain.part, "tray", None) if is_chain(chain.part) else None
        if t is None or not _within(tray.part.path, t):
            continue
        kc, kt = rel(node, chain.part), rel(node, tray.part)
        if kc not in bands.chains:
            return None
        qs = []
        for k, (_, moves) in enumerate(steps):
            try:
                q, rigid = bands.chain_place(kc, moves, ("step", k))
            except _BandBroken:
                return None  # past its stroke at a step: the sweep fails there, after the steps before it
            if not _same_rigid(rigid, _rigid_of(bands, moves, kt)):
                return None  # another motion moves one of them apart from the other: swept step by step
            qs.append(q)
        envelope = bands.tray_envelope(kc, min(qs), max(qs))
        lift = gp_Trsf()
        from aicad.kernel.chains import up_from_tray

        lift.SetTranslation(gp_Vec(*(TRAY_LIFT * c for c in up_from_tray(chain))))
        value, _ = envelope.distance(_unit(units, tray), lift, None, _node_axis(node))
        return (chain.part.path, tray.part.path) if value > decl.clear.value else None
    return None


def _mount_of(chain, part) -> str | None:
    """The bracket ("fixed" or "moving") `part` is a mount of when `chain` is a drag chain and the joint graph ties
    `part` to that bracket's port (W1 Task 9b, `DragChain.mounts`), else None."""
    from aicad.kernel.chains import is_chain

    if not is_chain(chain):
        return None
    return next((end for end, p in chain.mounts if p is part), None)


def _touched_end(chain: Built, part: Built) -> str | None:
    """W1 fix batch 5 (cable-probe b: a riser placed by .at() under the moving bracket, 0.01mm from the chain's end,
    cost its sweep 10,350 chain rebuilds): the bracket ("fixed" or "moving") whose box (`kernel.chains.bracket_box`,
    the chain's section at the port, grown `MOUNT_TOUCH`) the placed `part` touches as built, else None."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox

    from aicad.kernel.chains import bracket_box

    shape = part.shape
    if shape is None or shape.IsNull():
        return None
    mine = Bnd_Box()
    BRepBndLib.Add_s(shape, mine)
    for end in ("moving", "fixed"):
        lo, hi = bracket_box(chain.part, end)
        box = BRepPrimAPI_MakeBox(gp_Pnt(*lo), gp_Pnt(*hi)).Shape()
        if chain.placement is not None:
            box = box.Moved(TopLoc_Location(chain.placement))
        near = Bnd_Box()
        BRepBndLib.Add_s(box, near)
        if mine.IsOut(near):
            continue
        # the box (a solid) second: a part reaching into it reads 0; a box wholly inside one of the part's solids
        # does not (OCCT-052: a compound's solids are not read), so that part is swept as any part
        found = BRepExtrema_DistShapeShape(shape, box)
        if found.IsDone() and (found.InnerSolution() or found.Value() <= _EPS):
            return end
    return None


def _mount_end(chain: Built, part: Built) -> tuple[str, str] | None:
    """`(end, how)` when `part` is a mount of the drag chain `chain` (placed units): jointed to its `end` bracket's
    port (`DragChain.mounts`, how "jointed"), else touching that bracket's box as built (`_touched_end`, how
    "touching"); None for any other pair, and for a cable or belt, which bends and is no mount (W1 fix batch 7, the
    fix 5-6 re-review's I1: a cable touching the fixed bracket's box was proved once as built and never swept, so
    turns passed it 943mm3 into the chain; nothing sits on one either, `parts.cable_checks.jointed`). Either is
    proved once from its bracket only while it moves with it at every step (`_mounted`): a mount the bracket does not
    carry is swept as any part, and so is every cable and belt."""
    from aicad.kernel.chains import is_chain
    from aicad.kits.mech.belt import Belt

    if not is_chain(chain.part) or part.part.kind == "assembly" or is_chain(part.part):
        return None
    if isinstance(part.part, Belt) or _is_cable(part.part):
        return None
    end = _mount_of(chain.part, part.part)
    if end is not None:
        return end, "jointed"
    tray = getattr(chain.part, "tray", None)
    if tray is not None and _within(part.part.path, tray):
        return None  # its tray, which it rests on (`_rests`)
    end = _touched_end(chain, part)
    return None if end is None else (end, "touching")


def _built_at(node: Built, path: str) -> Built | None:
    """The unit below `node` at the full `path` (a sample's names), else None."""
    return next((b for b in _walk(node) if b.part.path == path), None)


def _mounted(node: Built, decl: RigidSweep, bands: _Bands, x: Built, y: Built, steps: list,
             units: dict) -> tuple[str, str] | None:
    """`(chain path, mount path)` when `x`, `y` are a drag chain and one of its mounts (W1 Task 9b: a part jointed to
    its bracket port; W1 fix batch 5, `_mount_end`: or touching its bracket's box as built), the mount moved as its
    bracket at every step (a fixed bracket's with the chain's rigid move, a moving one's with that and its slide's
    travel along the runs) and clear of the chain's whole sweep from that bracket (`_Bands.bracket_envelope`):
    proved once, left out of the steps, as a chain's tray is (`_rests`). A riser on its port is 0.01mm from the
    chain's end at every step, which no bisection can prove apart (Decision 30's 223s router; cable-probe b's 10,305
    chain rebuilds, its riser placed by .at()). Else None: swept step by step (a mount that reaches under or over its
    run, or that another motion moves; W1 fix batch 7: a cable or belt, never a mount, and a band the sweep re-solves,
    which `_rigid_of` never moves as its bracket)."""
    from aicad.kernel.chains import runs_along

    for chain, mount in ((x, y), (y, x)):
        key = (id(chain.part), id(mount.part))
        if key not in bands.mount_ends:  # W1 fix batch 5: jointed to a bracket's port, or touching its box
            bands.mount_ends[key] = _mount_end(chain, mount)
        if bands.mount_ends[key] is None:
            continue
        end = bands.mount_ends[key][0]
        kc, km = rel(node, chain.part), rel(node, mount.part)
        if kc not in bands.chains:
            return None
        built = bands.chains[kc]
        run, at = runs_along(built), chain.part.place.value
        qs = []
        for k, (_, moves) in enumerate(steps):
            try:
                q, rigid = bands.chain_place(kc, moves, ("step", k))
            except _BandBroken:
                return None  # past its stroke at a step: the sweep fails there, after the steps before it
            want = rigid
            if end == "moving":  # the moving bracket goes on along the runs as its slide moves it
                shift = gp_Trsf()
                shift.SetTranslation(gp_Vec(*((q - at) * c for c in run)))
                want = shift if rigid is None else rigid.Multiplied(shift)
            if not _same_rigid(want, _rigid_of(bands, moves, km)):
                return None  # the mount is not moved as its bracket: swept step by step
            qs.append(q)
        envelope = bands.bracket_envelope(kc, min(qs), max(qs), end)
        value, _ = envelope.distance(_unit(units, mount), None, None, _node_axis(node))
        return (chain.part.path, mount.part.path) if value > decl.clear.value else None
    return None


def _mount_hint(node: Built, bad) -> str:
    """W1 Task 9b: a failure between a drag chain and one of its mounts says what a mount may be; "" for any other."""
    for c, m in ((bad.a, bad.b), (bad.b, bad.a)):
        chain, mount = _built_at(node, c), _built_at(node, m)
        found = None if chain is None or mount is None else _mount_end(chain, mount)
        if found is not None:
            end, how = found
            why = f"jointed to its {end} bracket" if how == "jointed" else f"touching its {end} bracket as built"
            return (f"; {short_name(mount.part)} is {short_name(chain.part)}'s mount ({why}): a mount stands beyond "
                    f"the bracket's port (the chain stops 0.01mm short of it) and moves with it; one that reaches "
                    f"under or over the chain, or that another motion moves, is swept as any part")
    return ""


def _rest_words(node: Built, chain: str, other: str) -> str:
    """How a pass names a drag chain's pair proved clear at once (`rested`): its tray it rests on (R1 batch 7), or a
    mount (W1 Task 9b) that holds its bracket."""
    c, o = _by_path(node, chain), _by_path(node, other)
    if _on_tray(node, chain, other) is None:
        bc, bo = _built_at(node, chain), _built_at(node, other)
        found = None if bc is None or bo is None else _mount_end(bc, bo)
        if found is not None:
            return (f"; {short_name(o)} holds {short_name(c)}'s {found[0]} bracket, clear of the chain's whole sweep "
                    f"past it (measured once)")
    return f"; {short_name(c)} rests on its tray {short_name(o)}, clear of it but for that (the chain's whole sweep, " \
           f"measured once)"


_RESOLVED = object()  # `_rigid_of`: a band the sweep re-solves, which moves rigidly with nothing


def _rigid_of(bands: _Bands, moves: dict, key: str):
    """The rigid transform a step's `moves` give the unit at `key` (None: where it is built), for `_same_rigid`; but
    `_RESOLVED` for a band the sweep re-solves (a cable or belt in `bands.belts`), whose None in `moves` says it has
    no transform, not that it stays where it is built (W1 fix batch 7, the fix 5-6 re-review's I1: a cable touching a
    still bracket's box was read as moving with it, proved once as built and never swept)."""
    return _RESOLVED if key in bands.belts else moves.get(key)


def _same_rigid(a, b) -> bool:
    """Whether two rigid transforms (None: as built) move alike, within 1e-9 (review of R1 batch 7: a chain and its
    tray carried by one slide, or held where built by a box's other slide's identity `Shift(0)`, keep their distance,
    so the chain's sweep measured against its tray as built holds). A re-solved band (`_rigid_of`'s `_RESOLVED`)
    moves alike with nothing, a still bracket included."""
    if a is _RESOLVED or b is _RESOLVED:
        return False
    a, b = a or gp_Trsf(), b or gp_Trsf()
    return all(abs(a.Value(i, j) - b.Value(i, j)) <= 1e-9 for i in (1, 2, 3) for j in (1, 2, 3, 4))


def _both_move(node: Built, x: Built, y: Built, moving: set, bands: _Bands) -> bool:
    """Whether the refinement's bound doubles for the pair: both units move, or one is a re-solved belt's band
    (G2b: its points move no faster than its fastest end or wrap, and the other may move too). By path (A1)."""
    kx, ky = rel(node, x.part), rel(node, y.part)
    return (kx in moving and ky in moving) or kx in bands or ky in bands


def _refines(node: Built, x: Built, y: Built, turning: set) -> bool:
    """Whether the continuous refinement may bisect the pair: neither unit turns at any step."""
    return rel(node, x.part) not in turning and rel(node, y.part) not in turning


def _second_reading(ux: _Unit, uy: _Unit, tx: gp_Trsf | None, ty: gp_Trsf | None, clear: float) -> float | None:
    """A second, independent reading of a pair the sweep read as touching only because its classifier put a
    vertex inside the other (`_Unit.distance`'s `held`; G2a final fixes P3, OCCT-045): the
    whole moved solids' distance by a fresh, single-threaded `BRepExtrema_DistShapeShape` (not the sweep's faces
    near each other, nor its point classifier), and where one's box holds the other's (one may lie inside the
    other, which a distance between faces does not see) their `Common`'s volume. None when OCCT cannot say (the
    first reading then stands)."""
    sx, sy = (u.shape if t is None else u.shape.Moved(TopLoc_Location(t)) for u, t in ((ux, tx), (uy, ty)))
    try:
        dist = BRepExtrema_DistShapeShape(sx, sy)
        if not dist.IsDone():
            return None
        value = dist.Value()
        if value <= clear:
            return value
        bx, by = ux.box_at(tx), uy.box_at(ty)
        if any(not outer.IsOut(inner.CornerMin()) and not outer.IsOut(inner.CornerMax())
               for outer, inner in ((bx, by), (by, bx))):
            common = nd_common(sx, sy)
            if not common.IsDone():
                return None
            if volume(common.Shape()) > _EPS:
                return 0.0
        return value
    except Exception:  # builtin-ok: OCCT could not say; the first reading stands
        return None


def _leaf_keys(node: Built, part, decl: Declaration) -> list[str]:
    """The keys (`rel`) that `part`, moved by a motion or named in `without=`, stands for among `node`'s units
    (`kernel.units.units`): its own first, then for a sub-assembly each unit below it (A1: D1's `Slide(self.cover)`
    of a cover assembly moves the cover's parts, and `reach(without=[self.cover])` leaves them out)."""
    return list(memoised("leaf_keys", node, part, lambda: tuple(_leaf_keys_of(node, part, decl))))


def _leaf_keys_of(node: Built, part, decl: Declaration) -> list[str]:
    from aicad.kernel.units import units

    key = rel(node, part)
    if getattr(part, "kind", None) != "assembly":
        return [key]
    # R1 batch 9 (W1 feasibility): its sub-assemblies too, so a port one of them owns moves with it
    found = _unit_of(node, part, decl)
    nested = [rel(node, b.part) for b in _walk(found) if b is not found and b.part.kind == "assembly"]
    return [key, *nested, *(rel(node, b.part) for b in units(found).values())]


def _step_moves(node: Built, decl: RigidSweep, motions) -> dict:
    """One step's motions as world transforms, by path below `node` (A1) (`_motion_trsf`; a carried part's in its
    carrier's frame). A sub-assembly's move is its units' too (`_leaf_keys`), but for a unit with a motion of its
    own, the deepest moved sub-assembly's above it (final review M8: `combine` folds each ancestor's motion into a
    sub-assembly's own, so the deepest is complete; the first listed dropped a nested head's shift in one list order).
    Every unit moved is resolved below `node`, a carried one as well as its carrier (A1 final fixes): one that is not
    is refused, never keyed by its full path and left where it is built."""
    moves, inherited, rolls, depth, shifts = {}, {}, {}, {}, {}
    for unit, motion in motions:
        if not isinstance(unit, Part):
            raise EncapsulationError(f"{decl.label} moves {getattr(unit, 'path', unit)}, which is not a part below "
                                     f"{node.part.path}", path=node.part.path, source=decl.source)
        frame = _unit_of(node, unit, decl)
        if isinstance(motion, Spin) and motion.carrier is not None:  # a carried part moves as its carrier
            if not isinstance(motion.carrier, Part):
                raise EncapsulationError(f"{decl.label} moves {unit.path} with "
                                         f"{getattr(motion.carrier, 'path', motion.carrier)}, which is not a part "
                                         f"below {node.part.path}", path=node.part.path, source=decl.source)
            frame = _unit_of(node, motion.carrier, decl)
        trsf = _motion_trsf(node, motion, frame, None if fresh() else shifts)
        key, *below = _leaf_keys(node, unit, decl)
        moves[key] = trsf
        rolled = _rolled(node, motion, frame)
        if rolled is not None:
            rolls[key] = rolled
        level = key.count(".")
        for k in below:
            if level >= depth.get(k, -1):
                inherited[k], depth[k] = trsf, level
    out = _Moves({**inherited, **moves})
    out.rolls = rolls
    return out


class _Moves(dict):
    """A step's moves (`_step_moves`): each unit's world transform by path, and `rolls` (R1 batch 7): each drag
    chain's `(rigid transform or None, its moving end's travel, a world vector)`, which a sweep re-solves the chain
    at (`_Bands.placed`); its transform here moves it rigidly by its bend's (half) motion, for a reader that moves
    units rigidly."""

    rolls: dict = {}

    def copied(self) -> "_Moves":
        out = _Moves(self)
        out.rolls = dict(self.rolls)
        return out


def _rolled(node: Built, motion, frame) -> tuple | None:
    """`(rigid, travel)` of a motion holding a `Roll` (R1 batch 7, a drag chain's): the transform of its other
    motions (None: none), and its moving end's travel, twice the Rolls' (world vector); None for any other motion."""
    parts = motion.motions if isinstance(motion, Composed) else (motion,)
    rolls = [m for m in parts if isinstance(m, Roll)]
    if not rolls:
        return None
    travel = [0.0, 0.0, 0.0]
    for m in rolls:
        v = _motion_trsf(node, m, frame).TranslationPart()
        travel = [t + 2 * c for t, c in zip(travel, (v.X(), v.Y(), v.Z()))]
    rest = [m for m in parts if not isinstance(m, Roll)]
    rigid = None
    if rest:
        rigid = _motion_trsf(node, Composed(tuple(rest)) if len(rest) > 1 else rest[0], frame)
    return rigid, tuple(travel)


RIDES_GAP = 1.0  # mm: a still part whose box is this close to a moving part's, both as built, may ride on it


def rides_hint(still: Built, movers, label: str) -> str:
    """After-probe P2 (D1 final fixes): `still`, a part that did not move at `label`, whose box as built lies within
    `RIDES_GAP` of one of `movers`' (the parts that did; the nearest): it may sit on that part, left out of a
    Slide's `carried=` (only those move), so `"; tube does not move at carriage at 0mm; if it rides on carriage,
    list it in carried="`; else `""` (a part apart where both are built is an obstacle, not a passenger)."""
    box = _loose_box(still.shape)
    near = [(box.Distance(_loose_box(m.shape)), m) for m in movers if m is not still and m.solids()]
    near = [(d, m) for d, m in near if d <= RIDES_GAP]
    if not near or not still.solids():
        return ""
    mover = min(near, key=lambda x: x[0])[1]
    name = short_name(still.part)
    return f"; {name} does not move at {label}; if it rides on {short_name(mover.part)}, list it in carried="


def _still_and_mover(node: Built, decl: RigidSweep, bad):
    """`(still, mover)` of a stroke's failing pair when one moves in the stroke and the other does not, else None. A
    belt or cable the stroke re-solves (`decl.belts`) is no still part (W1 fix batch 6: "cable does not move ...; if it
    rides on carriage, list it in carried=", of a cable the carriage drags)."""
    if decl.between is None:
        return None
    moving = {rel(node, unit) for _, motions in decl.steps for unit, _ in motions}
    units = {b.part.path: b for b in _walk(node)}
    a, b = units.get(bad.a), units.get(bad.b)
    if a is None or b is None or (rel(node, a.part) in moving) == (rel(node, b.part) in moving):
        return None
    if any(u.part is p for u in (a, b) for p in decl.belts):
        return None
    return (b, a) if rel(node, a.part) in moving else (a, b)


def _sweep_rides_hint(node: Built, decl: RigidSweep, bad) -> str:
    """A stroke's failure between a moving part and a still one: `rides_hint` for the still one."""
    pair = _still_and_mover(node, decl, bad)
    return "" if pair is None else rides_hint(pair[0], [pair[1]], bad.label)


def _still_motion(motion) -> bool:
    """Whether a step's motion leaves its unit where it is built (G2b)."""
    if isinstance(motion, Shift):
        return all(abs(c) < 1e-9 for c in motion.vector)
    if isinstance(motion, Rotate):
        return abs(motion.degrees) < 1e-9
    if isinstance(motion, Spin):
        return abs(motion.turn) < 1e-9 and all(abs(c) < 1e-9 for c in motion.shift)
    return False


def _as_built_hint(node: Built, decl: RigidSweep, bad) -> str:
    """G2b (the plotter probe's stuck point 7): a stroke that fails where its parts are built, between a moving part
    and a still one, says that parts touching by design go in `rides=`. A step that moves anything (a part that
    touches only there is an obstacle) says nothing."""
    pair = _still_and_mover(node, decl, bad)
    step = next((motions for label, motions in decl.steps if label == bad.label), None)
    if pair is None or step is None or not all(_still_motion(m) for _, m in step):
        return ""
    return f"; they touch as built: if they touch by design, list {short_name(pair[0].part)} in rides="


def _cable_hint(node: Built, bad, solved_at) -> str:
    """W1 fix batch 4 (the after-probe's smaller frictions): a failing pair with a cable says what to do with the
    cable (`kernel.cable_checks.contact_fix`: the span nearest the contact to route with a clip, the stop to move),
    the cable solved at the failing pose (`solved_at(cable)`, else as built: a still cable), else ""."""
    from aicad.kernel.cable_checks import contact_fix
    from aicad.kernel.cables import solve_cable

    units = {b.part.path: b for b in _walk(node)}
    for mine, other in ((bad.a, bad.b), (bad.b, bad.a)):
        unit = units.get(mine)
        if unit is not None and _is_cable(unit.part):
            solved = solved_at(unit.part)
            if solved is None:
                try:
                    solved = solve_cable(node, unit.part)
                except AicadError:
                    solved = None
            return "; " + contact_fix(mine, solved, bad.location, other)
    return ""


def _band_solved(bands: "_Bands", node: Built, label: str):
    """`solved_at` for `_cable_hint` from a sweep's bands: the cable as solved at the step or probe named `label`."""
    def find(cable):
        name = rel(node, cable)
        return next((s for (n, key), s in bands._solved.items() if n == name and bands._label(key) == label), None)

    return find


def _rigid_sweep(node: Built, decl: RigidSweep, shared: dict | None = None) -> CheckResult:
    """`_sweep_with_bands`, after the kernel resolves a belt train's direction (G2b fix round 1 I1,
    `RigidSweep.resolve`: each link's sign measured, `kernel.belts.belt_direction`, named at the message's end), and
    with each re-solved belt checked at every step first (I2): a step where its path cannot be solved, or (no wrap
    moving) that would stretch an open belt, fails the stroke there, unless a part touches before it (the steps
    before it swept). Two slides' rectangle (`decl.grid`) is `_grid_sweep`'s; `shared` is its lines' store of
    bands (`_Bands`)."""
    if decl.grid is not None:
        return _grid_sweep(node, decl)
    note = ""
    if decl.resolve is not None:
        from aicad.kernel.belts import belt_direction

        signs = {}
        for belt, pulley, moving, along, part in decl.belt_links:
            sign, said = belt_direction(node, belt, pulley, moving, along)
            signs[part], note = sign, note + said
        try:
            decl = decl.resolve(signs)
        except AicadError as err:  # a stroke the measured direction takes off its slide's range: say which way
            return _result(node, decl, FAIL, f"{decl.label}: {_own_message(err, node.part.path)}{note}",
                           code=err.code)
    bands, broken = _Bands(node, decl, shared), None
    if decl.belts or _rolled_chains(decl):  # R1 batch 7: a chain's moving end past its stroke fails there too
        stepped = [(label, _step_moves(node, decl, motions)) for label, motions in decl.steps]
        bands.stepped = (decl.steps, stepped)  # W3 speed pass: the sweep reads the same moves (`sweep_samples`)
        found = bands.first_broken(stepped)
        if found is not None:
            k, broken = found
            if k == 0:
                return _broken(node, decl, broken, note)
            decl = dataclasses.replace(decl, steps=decl.steps[:k], ts=decl.ts[:k])  # the steps before it
    try:
        result = _sweep_with_bands(node, decl, bands)
    except _BandBroken as broke:  # a bisection's probe where the belt cannot be
        return _broken(node, decl, broke, note)
    if broken is not None and result.status == PASS:
        return _broken(node, decl, broken, note)
    return dataclasses.replace(result, message=result.message + note) if note else result


def _by_path(node: Built, path: str):
    """The part of the unit below `node` at the full `path` (a sample's names), else the path itself."""
    return next((b.part for b in _walk(node) if b.part.path == path), path)


def _on_tray(node: Built, a: str, b: str) -> tuple[str, str] | None:
    """`(chain path, tray path)` when a sample's pair (`a`, `b`: full paths) is a drag chain and its tray (or one of
    its parts), else None."""
    from aicad.kernel.chains import is_chain

    for c, t in ((a, b), (b, a)):
        chain = _by_path(node, c)
        tray = getattr(chain, "tray", None) if is_chain(chain) else None
        if tray is not None and _within(t, tray):
            return c, t
    return None


def _tray_hint(node: Built, decl: RigidSweep, bad) -> str:
    """R1 batch 7: a stroke's failure between a drag chain with no tray and a still part, met at the chain's
    underside (within `TRAY_HINT` of it), says that a part its lower run rests on by design is its tray
    (`DragChain(tray=)`), never rides= (the carriage's); "" for any other failure."""
    from aicad.kernel.chains import is_chain

    pair = _still_and_mover(node, decl, bad)
    if pair is None or not is_chain(pair[1].part) or getattr(pair[1].part, "tray", None) is not None:
        return ""
    still, chain = pair
    if chain.to_local(bad.location)[2] > TRAY_HINT:
        return ""
    name = short_name(still.part)
    return (f"; if its lower run rests on {name} by design, give the chain tray=self.{name} (DragChain(..., "
            f"tray=...)): its lower run may touch it, nothing else")


TRAY_HINT = 1.0  # mm: a contact this close to a drag chain's underside may be its lower run on its tray
# a sweep's clash of two parts its `fix` is not for (`RigidSweep.fix_for`: a train's own advice is for its members)
PLAIN_TOUCH = "move one clear of the other there, or reshape one, so they stay apart over the whole sweep"


def _rolled_chains(decl: RigidSweep) -> list:
    """The drag chains a sweep's steps roll (R1 batch 7: a `Roll` among a unit's motions), once each, in order."""
    out = []
    for _, motions in decl.steps:
        for unit, motion in motions:
            parts = motion.motions if isinstance(motion, Composed) else (motion,)
            if any(isinstance(m, Roll) for m in parts) and unit not in out:
                out.append(unit)
    return out


def _broken(node: Built, decl: RigidSweep, broke: _BandBroken, note: str) -> CheckResult:
    expected = broke.expected or f"{', '.join(short_name(b) for b in decl.belts)} at its built length at every step"
    return _result(node, decl, FAIL, broke.message + note, None, expected, code=broke.code)


def _sweep_with_bands(node: Built, decl: RigidSweep, bands: _Bands) -> CheckResult:
    """The first step at which a pair touches or overlaps fails (located at
    its closest points), or one at which a pair with an `engaged` bound is
    farther apart than it (`apart_code`); else a pass at the closest pair
    of all."""
    skipped: list = []
    between: list = []  # a stroke's pairs measured only between its steps (D1)
    travels: dict = {}  # G2b: each follower's position at each step
    rested: list = []  # R1 batch 7: a drag chain and its tray, proved clear at once
    samples = sweep_samples(node, decl, skipped, prune=True, between=between, bands=bands, travels=travels,
                            rested=rested)
    expected = f"> {decl.clear} at every step"
    if decl.slack.value > 0:
        expected += f", or touching within a {decl.slack} shift"
    if any(e is not None for e in decl.engaged):
        expected += ", each meshing pair within its engaged bound"
    bad, disputed = None, {}
    for s in samples:
        if s.apart:
            bad = s
            break
        if s.distance <= decl.clear.value and not s.slack:
            second = s.recheck() if s.recheck is not None else None
            if second is not None and second > decl.clear.value:
                disputed[id(s)] = (s, second)  # the first reading was the kernel's error (OCCT-045)
                continue
            bad = s
            break
    said = ""
    if disputed:
        first, second = next(iter(disputed.values()))
        more = f" (and at {len(disputed) - 1} more samples)" if len(disputed) > 1 else ""
        said = (f"; at {first.label} the sweep read {first.a} and {first.b} touching{more}, but the whole solids "
                f"measure {second * mm} apart: OpenCascade's error in the first reading (OCCT-045), taken as apart")
    if bad is not None and bad.apart:
        return _result(node, decl, FAIL, f"at {bad.label}, {bad.a} and {bad.b} are {bad.distance * mm} apart, more "
                       f"than the {bad.limit * mm} a meshing pair may be (its flank gap + 0.25 x module): "
                       f"{decl.apart_fix}{said}", bad.distance * mm, expected, code=decl.apart_code,
                       location=bad.location)
    entered = next(((c, p, depth) for c, p, depth in decl.allow if bad is not None and (
        (_within(bad.a, c) and _within(bad.b, p)) or (_within(bad.b, c) and _within(bad.a, p)))), None)
    if entered is not None:  # R1: a cutter past its allowed depth in its sacrificial part
        c, p, depth = entered
        return _result(node, decl, FAIL, f"at {bad.label}, {short_name(c)} enters {short_name(p)} deeper than the "
                       f"{depth * mm} allowed (turns allow=): raise the cutter (a shorter stickout, Slide range=), or "
                       f"allow it deeper{said}", bad.distance * mm, expected, location=bad.location)
    if bad is not None:
        # a stroke's failure (no code) is a plain failed check, naming the position (D1)
        hint = _tray_hint(node, decl, bad) or _mount_hint(node, bad)
        if not hint:
            hint = _sweep_rides_hint(node, decl, bad) + _as_built_hint(node, decl, bad)
        hint += _cable_hint(node, bad, _band_solved(bands, node, bad.label))
        fix = decl.fix
        if decl.fix_for and not all(any(_within(p, m) for m in decl.fix_for) for p in (bad.a, bad.b)):
            fix = PLAIN_TOUCH  # the orrery probe: a handle on a flange was told to place the train's members
        return _result(node, decl, FAIL, f"at {bad.label}, {bad.a} and {bad.b} touch or overlap: {fix}{hint}"
                       f"{said}",
                       bad.distance * mm, expected, code=decl.code or None, location=bad.location)
    span = f"{len(decl.steps)} steps, {decl.steps[0][0]} to {decl.steps[-1][0]}"
    # G2b: the bands deformed with the stroke; R1: the chains; W1 fix batch 3: the cables a slide here bends
    bent = getattr(decl, "bent", None)
    deformed = [*(decl.belts if bent is None else bent), *_rolled_chains(decl)]
    if deformed:
        span += f" ({', '.join(short_name(b) for b in deformed)} re-solved at every step)"
    followed = {f.part.path: short_name(f.part) for f in decl.followers}
    for path, at in travels.items():  # G2b: a follower's travel over the swing
        first, last = at[0], at[len(decl.steps) - 1]
        span += (f"; {followed.get(path, path)} travels {_mm3(last - first)}mm ({decl.steps[0][0]}: "
                 f"{_mm3(first)}mm, {decl.steps[-1][0]}: {_mm3(last)}mm), checked at the steps (a touch "
                 f"there bisected back to where it starts)")
    bisected = f"{len(between)} measured only between the steps (bisected, proved apart)" if between else ""
    rests = "".join(_rest_words(node, c, t) for c, t in rested)
    if not samples and decl.between is None:  # every pair skipped: farther apart than the margin throughout
        return _result(node, decl, PASS, f"clear at {len(decl.steps)} steps: all {len(skipped)} pairs stay more than "
                       f"{SWEEP_MARGIN:g}mm apart (their moved boxes), so none was measured{rests}", None, expected)
    if not samples:  # a stroke: no pair within the margin at a step (D1), its ends named
        tail = f"; {len(skipped)} skipped, {bisected}" if between else ", so none was measured"
        if rested:
            return _result(node, decl, PASS, f"clear at {span}: {len(skipped) + len(between)} more pairs stay more "
                           f"than {SWEEP_MARGIN:g}mm apart at every step (their moved boxes){tail}{rests}", None,
                           expected)
        return _result(node, decl, PASS, f"clear at {span}: all {len(skipped) + len(between)} pairs stay more than "
                       f"{SWEEP_MARGIN:g}mm apart at every step (their moved boxes){tail}", None, expected)
    total = len({(s.a, s.b) for s in samples} - set(between)) + len(skipped) + len(between)
    far = (f"; {len(skipped)} of {total} pairs skipped, their moved boxes more than {SWEEP_MARGIN:g}mm apart at "
           f"every step" if skipped else "") + (f"; {bisected}" if between else "")
    # review of batch 7: a chain on its tray swept step by step reads TRAY_LIFT, the lift the check gives it, which
    # is no clearance: it is named resting, and the closest reading is the next pair's
    trays = {pair: _on_tray(node, *pair) for pair in {(s.a, s.b) for s in samples}}
    lying = [s for s in samples if trays[(s.a, s.b)] is not None and id(s) not in disputed
             and s.distance <= TRAY_LIFT + 1e-6]
    for s in lying:
        note = (f"; {short_name(_by_path(node, trays[(s.a, s.b)][0]))} rests on its tray "
                f"{short_name(_by_path(node, trays[(s.a, s.b)][1]))}, clear of it but for that (swept step by step)")
        if note not in rests:
            rests += note
    pool = [s for s in samples if s not in lying]
    if not pool:  # only the chain on its tray came within the margin
        return _result(node, decl, PASS, f"clear at {span}" + far + rests + said, None, expected)
    near = min(pool, key=lambda s: disputed[id(s)][1] if id(s) in disputed else s.distance)
    near_d = disputed[id(near)][1] if id(near) in disputed else near.distance
    if trays[(near.a, near.b)] is not None and id(near) not in disputed:
        near_d = near.distance - TRAY_LIFT  # read with the chain lifted off its tray: at least this apart
    touching = sum(s.slack for s in samples)
    if touching:
        message = (f"touching within the {decl.slack} slack at {span}: {touching} of {len(samples)} pair samples "
                   f"touch, each parted by a {decl.slack} shift (the solids' own error), first {near.a} and "
                   f"{near.b} at {near.label}")
    else:
        message = f"clear at {span}; closest {_closest_text(decl, near, near_d)}"
        if trays[(near.a, near.b)] is not None and id(near) not in disputed:
            message += f" (the chain over its tray: read {TRAY_LIFT * mm} lifted off it, less that)"
    return _result(node, decl, PASS, message + far + rests + said, near_d * mm, expected,
                   location=None if id(near) in disputed else near.location)


def _closest_text(decl: RigidSweep, near: Sample, d: float) -> str:
    """A pass's closest reading, `"a and b, 2mm at <label>"`; an allowed pair's (R1 `allow=`, measured with the part
    moved `depth` away: its margin to the allowed depth) says how deep the cutter enters, or how far it stays off
    (batch 7, T11 (a): "closest y.spoil and z.cutter, 1mm" read as clearance with the cutter 1mm into the board)."""
    entered = next(((c, p, depth) for c, p, depth in decl.allow if (_within(near.a, c) and _within(near.b, p))
                    or (_within(near.b, c) and _within(near.a, p))), None)
    if entered is None:
        return f"{near.a} and {near.b}, {d * mm} at {near.label}"
    c, p, depth = entered
    into = depth - d
    if into > _EPS:
        return (f"{near.a} and {near.b}: {short_name(c)} enters {short_name(p)} {into * mm} of its {depth * mm} "
                f"allowed, at {near.label}")
    return f"{near.a} and {near.b}, {max(-into, 0.0) * mm} at {near.label} (its {depth * mm} allowed into it unused)"


GRID_EPS = 0.01  # mm: a pair's lines lie at least this much less than its combined width apart


def _across(node: Built, decl: RigidSweep, part, units: dict, v: tuple) -> tuple[float, float]:
    """`part`'s extent along `v` (world), as built: its units' boxes' corners projected."""
    lo, hi = math.inf, -math.inf
    for unit in _units(_unit_of(node, part, decl)):
        box = _unit(units, unit).box_at(None)
        a, b = box.CornerMin(), box.CornerMax()
        for c in ((x, y, z) for x in (a.X(), b.X()) for y in (a.Y(), b.Y()) for z in (a.Z(), b.Z())):
            d = sum(p * q for p, q in zip(c, v))
            lo, hi = min(lo, d), max(hi, d)
    return lo, hi


def _listed_names(names) -> str:
    """`x`, `x and y`, `x, y and z`."""
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def grid_band(across, ia: tuple, ib: tuple, s: float) -> tuple[float, float] | None:
    """The positions of `across` (mm along it, within its range) at which a pair's boxes overlap along it, `(p0, p1)`,
    or None where they never do: `ia`, `ib` the pair's extents along `across` as built, `s` how `across` moves a
    relative to b (+1, -1, a half: R1's drag chain loop; 0 neither: None)."""
    if not s:
        return None
    d0, d1 = sorted(((ib[0] - ia[1]) / s, (ib[1] - ia[0]) / s))
    p0, p1 = max(across.lo, across.at + d0), min(across.hi, across.at + d1)
    return (p0, p1) if p0 <= p1 else None


def grid_gap(across, ia: tuple, ib: tuple, s: float) -> float:
    """The least gap between a pair's extents along `across` over its whole range (mm; 0 where they overlap): `ia`,
    `ib` as built, `s` how `across` moves a relative to b. A lower bound on the pair's distance throughout (batch 7,
    B6 (b): a pair that never meets says how near it comes)."""
    gaps = []
    for p in (across.lo, across.hi):
        d = s * (p - across.at)
        gaps.append(max(ib[0] - (ia[1] + d), (ia[0] + d) - ib[1], 0.0))
    return min(gaps)


def grid_lines(across, ia: tuple, ib: tuple, s: float, bends: bool, widen: tuple = (0.0, 0.0)) -> list[float]:
    """A pair's lines along one slide of a box (G2b Task 9 fix round 1; R1): positions of `across` (mm along it) at
    which the kernel sweeps another slide's whole range. `ia`, `ib` the pair's extents along `across` as built, `s` how
    `across` moves a relative to b (+1, -1; 0 neither). Where they can touch, their boxes overlap along `across`
    (`grid_band`): a band of positions at most their combined width wide (the Minkowski difference's extent). `s`
    may be a half (R1: a drag chain's loop, at half its slide's speed): the band is then twice as long. Lines at the
    middles of k equal parts of the band, k odd (one at its middle, where parts centred in their boxes meet) and enough
    that the lines lie under the width less `GRID_EPS` apart; a band cut short by the range adds the range's end (a
    region cut there reaches it). With one slide swept across a band (G2b's rectangle), a region where the pair
    touches that spans the band's width is crossed by a line. A belt `across` bends (`bends`) adds both ends of the
    range: its band is its loop less the gap between its clamps, which moves with the slide, so every point of the
    loop is present at one end or at neither. `widen` (final review c9): how far a's extent reaches further, low and
    high, as other slides along the same line move it (the band only: the lines' spacing is the pair's width)."""
    lines: list[float] = []
    band = grid_band(across, (ia[0] + widen[0], ia[1] + widen[1]), ib, s)
    if band is not None:
        p0, p1 = band
        width = (ia[1] - ia[0]) + (ib[1] - ib[0])
        k = max(1, math.ceil((p1 - p0) / max(width - GRID_EPS, GRID_EPS)))
        k += 1 - k % 2
        lines = [p0 + (j + 0.5) * (p1 - p0) / k for j in range(k)]
        lines += [p for p in (across.lo, across.hi) if abs(p - p0) < 1e-9 or abs(p - p1) < 1e-9]
    if bends:
        lines += [across.lo, across.hi]
    return sorted({round(p, 9) for p in lines})


def _mm3(x: float) -> str:
    """A follower's position (mm) to three decimals, a float's -1e-12 as 0, never "-0" (G2b final fixes)."""
    return f"{round(x, 3) + 0.0:g}"


SQUARE_EPS = 1e-6  # |cos| between two slides of a box taken as square (batch 6, B5 minor: the band filters need it)
PARALLEL_EPS = 1e-9  # 1 - |cos| between two slides of a box taken as along one line (batch 7, B6 (a))


def _grid_vectors(node: Built, grid) -> list[tuple]:
    """Each slide of a box's world direction, as built (A1: in its own assembly's axes, placed)."""
    vs = []
    for slide in grid.slides:
        move = _motion_trsf(node, Shift(tuple(slide.vector), frame=slide.part.owner)).TranslationPart()
        vs.append((move.X(), move.Y(), move.Z()))
    return vs


def _square(node: Built, decl: Swept) -> None:
    """Refuse a box whose slides are neither square to each other nor along one line (batch 6, B5 minor; batch 7,
    B6 (a): two carriages on one rail are swept along their relative travel, `_grouped_sweep`): each pair's lines and
    bands are read across each slide as built, and another slide's travel changes a part's extent across it unless
    the two are square, so the lines would miss where the pair meets."""
    for sweep in decl.sweeps:
        if sweep.grid is None:
            continue
        vs = _grid_vectors(node, sweep.grid)
        for i, j in itertools.combinations(range(len(vs)), 2):
            cos = sum(p * q for p, q in zip(vs[i], vs[j]))
            if SQUARE_EPS < abs(cos) < 1 - PARALLEL_EPS:
                a, b = (short_name(sweep.grid.slides[k].part) for k in (i, j))
                off = math.degrees(math.asin(min(1.0, abs(cos))))  # batch 7: how far off square, not the angle
                raise ModelError(f"turns: {a}'s and {b}'s slides are not square to each other ({off:.3g}deg off "
                                 f"square): a box of slides reads each pair's lines across each slide as built, which "
                                 f"holds for square slides (or slides along one line) alone: give them square "
                                 f"directions (Slide along=), or sweep each on its own, mech.turns(self, slide), which "
                                 f"checks each against the other where it is built, not the two moving together",
                                 path=node.part.path, code="bad-check-args", source=decl.source)


def _once(node: Built, decl: Swept) -> None:
    """Refuse two slides of a box along one line (world) that move one part, neither carrying the other (batch 8,
    after final review M7): `mech.turns` merges them into one axis when both are in one assembly's axes
    (`kits.mech.checks._together`); from two assemblies' axes they would be swept as two, their ranges summed."""
    from aicad.kits.mech.checks import _carries, _leaves
    from aicad.kits.mech.covers import ONCE

    for sweep in decl.sweeps:
        if sweep.grid is None:
            continue
        slides, vs = sweep.grid.slides, _grid_vectors(node, sweep.grid)
        for i, j in itertools.combinations(range(len(vs)), 2):
            a, b = slides[i], slides[j]
            if 1 - abs(sum(p * q for p, q in zip(vs[i], vs[j]))) > PARALLEL_EPS or _carries(a, b) != _carries(b, a):
                continue
            ids = {id(p) for p in _leaves(b.moving)}
            moved = next((p for p in _leaves(a.moving) if id(p) in ids), None)
            if moved is not None:
                raise ModelError(f"turns: {short_name(a.part)} and {short_name(b.part)} move {short_name(moved)} "
                                 f"along the same line, neither carrying the other, declared in two assemblies' axes "
                                 f"(turns takes them as one axis only from one): {ONCE}",
                                 path=node.part.path, code="bad-check-args", source=decl.source)


def _parallel(vs) -> list[list[int]]:
    """A box's slides grouped by line (batch 7, B6 (a)): each group the indices of slides along one line (parallel,
    either way), in order of their first slide."""
    groups: list[list[int]] = []
    for i, v in enumerate(vs):
        home = next((g for g in groups if 1 - abs(sum(p * q for p, q in zip(vs[g[0]], v))) <= PARALLEL_EPS), None)
        if home is None:
            groups.append([i])
        else:
            home.append(i)
    return groups


@dataclass
class _Axis:
    """One line of a pair's box (batch 7, B6 (a)): a slide (`slides` one index, its own positions), or slides along
    one line (two carriages on one rail), its coordinate their relative travel `d` = Σ coef·(p - at) along the
    first's direction, `lo` to `hi` (0 as built); `lines` the pair's positions of it at which others are swept."""

    slides: tuple
    coef: tuple
    lo: float
    hi: float
    at: float
    lines: list
    skip: bool = False
    relative: bool = False  # final review c9: `d`, a pair's travel along a line, even with one slide on it

    def realize(self, x: float, grid) -> dict:
        """Each of its slides' position (mm along it) at the coordinate `x`: a slide's own; along one line, from the
        end of each that gives the least travel, each slide in turn moved to its other end until `x` is reached."""
        if len(self.slides) == 1 and not self.relative:
            return {self.slides[0]: x}
        out, left = {}, x - self.lo
        for i, c in zip(self.slides, self.coef):
            sl = grid.slides[i]
            start, end = (sl.lo, sl.hi) if c * (sl.lo - sl.at) <= c * (sl.hi - sl.at) else (sl.hi, sl.lo)
            full = abs(c) * abs(end - start)
            step = min(max(left, 0.0), full)
            out[i] = start + (step / abs(c) if c else 0.0) * (1 if end >= start else -1)
            left -= step
        return out


CELL_POSES = 20_000  # cells a cable's box (`_cable_box`) reads at most before it gives up, failing (never a pass)
BOX_SOLVES = 4096  # poses whose solves a cable's box keeps at once, the last asked for (fix batch 2)
# mm of each slide: a cell across a jump of the cable's shape (a span that can't turn at some of its poses, drawn as
# its chord) is cut down to this half-width, its centres read, then taken as apart (Decision 3's window narrower
# than a step: cables_ok's turn names the span)
JUMP_FLOOR = 0.25


READINGS = 65536  # W3 speed pass: a cable box's readings kept for reuse (`_cable_box`), the last made


def _trsf_key(t) -> tuple | None:
    """A transform's exact values (its form, scale and 3x4 matrix), a key for readings made under it; None for None."""
    if t is None:
        return None
    return (int(t.Form()), t.ScaleFactor(), *(t.Value(i, j) for i in (1, 2, 3) for j in (1, 2, 3, 4)))


def _bent_cable(grid, a, b) -> bool:
    """Whether `a` or `b` is a cable some slide of the box bends (W1 review fix, soundness 1): its shape at a pose
    inside the box is not one of its shapes on the lines of the others' positions (G2b's argument, every point of a
    belt's loop present at one end of the range or at neither, is a band's), so the pair is proved over the whole box
    (`_cable_box`)."""
    return any(_is_cable(p) and any(p is x for x in grid.bent[i]) for p in (a, b) for i in range(len(grid.slides)))


def _speed(grid, part, i: int) -> float:
    """How far `grid.slides[i]` moves any point of `part`, per mm of its travel, at most: a cable or a belt it bends 2
    (its points no faster than its fastest holder, doubled as a re-solved band's bound is: G2b, `_both_move`), a part
    it moves (a band it moves whole, a drag chain's loop: its moving end goes with the carriage) 1, else 0."""
    if any(part is x for x in grid.bent[i]):
        return 2.0
    return 1.0 if grid.moves(part, i) else 0.0


def _box_distances(points, box) -> "np.ndarray":
    """Each point's distance to an axis-aligned box (`Bnd_Box`), 0 inside it."""
    if box.IsVoid():
        return np.full(len(points), math.inf)
    lo, hi = box.CornerMin(), box.CornerMax()
    low, high = np.array([lo.X(), lo.Y(), lo.Z()]), np.array([hi.X(), hi.Y(), hi.Z()])
    return np.linalg.norm(np.maximum(np.maximum(low - points, points - high), 0.0), axis=1)


def _placement(t) -> tuple:
    """A transform's `(vectorial part, translation)` as arrays; the identity's for None."""
    if t is None:
        return np.eye(3), np.zeros(3)
    m, v = t.VectorialPart(), t.TranslationPart()
    return np.array([[m.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)]), np.array([v.X(), v.Y(), v.Z()])


def _chorded(solved, unread=frozenset()) -> tuple:
    """Whether each free span of a solved cable can't turn (drawn as its chord), in order; but those in `unread` (W1
    fix batch 6: the spans `_cable_box`'s pairs all leave out)."""
    return tuple(f.span is None for f in solved.free if f.index not in unread)


def _cable_box(node: Built, decl: RigidSweep, a, b, units: dict, shared: dict):
    """A pair with a cable some slide of the box bends (`_bent_cable`), proved apart over the whole box of its slides
    (W1 review fix, soundness 1: G2b's lines missed a post the cable meets on a 5mm patch between them). The box is
    cut into cells, each read at its centre: the cable re-solved there (`_Bands`), and each point of its centre line
    (`_cable_points`) taken as far from the other as its span is (its pieces' centre lines' distance less its
    radius, else their boxes' gap) or as the point is from the other's box (a point between two read: the nearer,
    less half their spacing), less how far it moves within the cell. That is measured at the cell's lattice (its
    corners and its edges' and faces' middles) and taken `MOTION_SAFETY` times over: the least of the cable's own
    motion plus the most the other moves (`_speed`), and, when the slides shift the other whole (a part, not a band
    re-solved), the cable's motion less the other's shift, pose by pose (fix batch 2: a part on the head beside the
    cable's moving end barely moves past it, and the sum failed it over the whole box). A cell whose every point
    stays clear so is proved; else it is cut in three across the slide that moves the pair most, down to `REFINE` (a
    continuous sweep's floor), or, across a jump of the cable's shape (a span that can't turn at some of its poses
    and turns at others, drawn as its chord: no bound holds across that), to `JUMP_FLOOR`. `(failure, nearest,
    cells, solved, jumped)`: the first touch found, a `CheckResult` (None: proved); the nearest reading `(distance,
    label, where, a path, b path)`; how many cells were read, and poses solved (a cell's lattice too); how many cells
    were taken as apart across a jump. Past `CELL_POSES` cells, a failure that names the nearest (never a pass). The
    last `BOX_SOLVES` poses' solves are kept (fix batch 2: every one was, 2.3GB on a three-slide box); one dropped is
    solved again if asked (the same solve: a solve is a function of its pose)."""
    import heapq

    grid = decl.grid
    m = len(grid.slides)
    lo, hi = [s.lo for s in grid.slides], [s.hi for s in grid.slides]
    cable, other = (a, b) if _is_cable(a) else (b, a)
    speed = [_speed(grid, a, i) + _speed(grid, b, i) for i in range(m)]
    others = [_speed(grid, other, i) for i in range(m)]
    r = cable.spec.od.value / 2

    def pose(p):
        at, _, _ = grid.line(0, tuple(p[1:]))
        return at((p[0] - lo[0]) / (hi[0] - lo[0]) if hi[0] > lo[0] else 0.0)

    line = RigidSweep(steps=(), pairs=((a, b),), between=pose, belts=tuple(x for x in decl.belts if x is a or x is b),
                      fix=decl.fix, source=decl.source, name=decl.name, allow=decl.allow)
    store = {k: shared.setdefault(k, {}) for k in ("chain_shapes", "chain_units", "pipes", "piece_units")}
    if "chains" in shared:
        store["chains"] = shared["chains"]
    bands = _Bands(node, line, store)
    name = rel(node, cable)
    pairs = _pairs(_unit_of(node, a, decl), _unit_of(node, b, decl))
    # each pair's other unit by its path, when the slides move it whole (`_pair_units`: its own transform), else
    # None (a belt or a drag chain re-solved: its points move as no one transform moves them)
    shifted = [None if k in bands else k for k in (rel(node, (y if x.part is cable else x).part) for x, y in pairs)]
    away = [(y if x.part is cable else x).part for x, y in pairs]
    left: list = []  # W1 fix batch 6: each pair's spans clear reads against its other part (`_Bands.cleared`), and
    # the spans no pair reads; read once, its spans the same at every pose
    clear, axis = decl.clear.value, _node_axis(node)
    solves: dict = {}  # pose -> (the cable solved there, each pair's other's placement there or None), the last
    # `BOX_SOLVES` asked for (oldest first)
    exact: dict = {}  # pose -> {(pair, piece): its distance}, kept with its solve
    read: set = set()  # the poses whose distances were read
    nearest, cells, count, jumped = None, 0, 0, 0
    # W3 speed pass: what a pose gives the cable is the same for every pair of it in this box (a solve is a function
    # of its pose, and so are the moves, the points read off it and the body drawn from it), so the box's pairs of one
    # cable share them: pose -> [its moves, its solve, {counts: its points}, its body or None], the last `BOX_SOLVES`
    # asked for. Each pair still keeps and counts its own `solves` as before: only the work is shared.
    poses = {} if fresh() else shared.setdefault("box_poses", {}).setdefault(name, {})
    # and a piece's readings against the other, by what they read (its centre line's or its pipe's, and the other's
    # unit and both placements), whichever pose or pair asks: the same inputs, the same reading
    gaps, pipes = shared.setdefault("box_gaps", {}), shared.setdefault("box_pipes", {})

    def moves_at(p):
        hit = None if fresh() else poses.get(p)
        return hit[0] if hit is not None else _step_moves(node, line, pose(p)[1])

    def forget() -> None:  # a pose's units are read once: keep a long proof's memory bounded
        bands._memo.clear()
        bands._solved.clear()
        store.get("shapes", {}).clear()

    def solve(ps) -> None:  # the poses not solved yet, at once (`kernel.cables.solve_cables`)
        nonlocal count
        from aicad.kernel.cables import cable_plan, solve_cables

        ps = list(dict.fromkeys(ps))
        for p in ps:
            if p in solves:
                solves[p] = solves.pop(p)  # asked again: the newest
        new = [p for p in ps if p not in solves]
        if new:
            fresh = [p for p in new if p not in poses]
            if fresh:
                ats = [pose(p) for p in fresh]
                moves = [_step_moves(node, line, motions) for _, motions in ats]
                found = solve_cables(node, cable, moves, cable_plan(node, cable), line)
                poses.update((p, [ms, f, {}, None, at[0]]) for p, f, ms, at in zip(fresh, found, moves, ats))
            for p in new:
                ms, f = poses[p][:2]
                poses[p] = poses.pop(p)  # asked again: the newest
                solves[p] = (f, [None if k is None else _placement(ms.get(k)) for k in shifted])
            count += len(new)
        while len(solves) > max(BOX_SOLVES, len(ps)):  # the oldest go (a dict keeps its order of insertion)
            gone = next(iter(solves))
            del solves[gone]
            exact.pop(gone, None)
        while len(poses) > max(BOX_SOLVES, len(ps)):
            del poses[next(iter(poses))]

    def solved(p, counts=None):
        if p not in solves:
            solve([p])
        f = solves[p][0]
        hit = None if fresh() else poses.get(p)
        if hit is None or hit[1] is not f:
            return _cable_points(f, counts)
        if counts not in hit[2]:
            hit[2][counts] = _cable_points(f, counts)
        return hit[2][counts]

    def drawn_at(c) -> None:
        """The body drawn at `c` (`_Bands.placed`'s, which this box's bands keep only until `forget`) from the shared
        pose, when a pair of this cable drew it from the same solve; else drawn as before, and kept."""
        hit = None if fresh() else poses.get(c)
        k = (name, ("p", c))
        if hit is None or hit[1] is not solves[c][0] or k in bands._memo:
            return
        if any(s[0] == name for s in bands._shapes):  # never so in a box (its shapes go with each cell): as placed
            return
        if hit[3] is None:
            hit[3] = bands.placed(name, hit[0], ("p", c))[0]
        bands._memo[k] = (hit[3], None)

    def lefts(c) -> list:
        if not left:
            bands._solved[(name, ("p", c))] = solves[c][0]
            moves = moves_at(c)
            left.extend(bands.cleared(name, o, moves, ("p", c)) for o in away)
            left.append(frozenset.intersection(*left[:len(away)]))
        return left

    def axis_gap(p, i: int, uo, to) -> float:
        """A lower bound on piece `i`'s distance from the other at pose `p`: its centre line's (an edge, a hundred
        times faster than its pipe's faces), less its radius; 0 when a point of it lies inside the other."""
        from aicad.kernel.cables import _edge, drawn

        piece = drawn(solves[p][0], free_only=True)[i][1]
        key = (piece, r, id(uo), _trsf_key(to))  # W3 speed pass: the same piece against the same other, placed alike
        hit = None if fresh() else gaps.get(key)
        if hit is not None and hit[0] is uo:
            return hit[1]
        other = uo.shape if to is None else uo.shape.Moved(TopLoc_Location(to))
        if uo.holds([gp_Pnt(*piece.start)], to):
            value = 0.0
        else:
            found = _extrema(_edge(piece), other)
            value = max(found.Value() - r, 0.0) if found.IsDone() else 0.0
        gaps[key] = (uo, value)
        while len(gaps) > READINGS:
            del gaps[next(iter(gaps))]
        return value

    def around(c, h):  # the cell's corners, its edges' and faces' middles: where its points move to, read (one
        return [tuple(round(ci + si * w, 9) for ci, si, w in zip(c, signs, h))  # pose a key, whichever cell asks)
                for signs in itertools.product((-1, 0, 1), repeat=m) if any(signs)]

    def check(c, h):
        """`(proved, sample, margin, jumps)` of the cell at centre `c`, half-widths `h`: the sample when the pair
        touches at `c`; margin the least clearance read at `c` (the order: the nearest cells first); jumps whether a
        span of its cable can't turn at some of its poses and turns at others (drawn as its chord there:
        `JUMP_FLOOR`)."""
        nonlocal nearest, cells
        from aicad.kernel.cables import drawn

        lattice = around(c, h)
        solve([c, *lattice])
        spans, counts, points = solved(c)
        *skip, unread = lefts(c)
        here = solves[c][1]
        moved, shapes = [np.zeros(n) for n in counts], [points]
        # the cable's motion past each pair's other, where the slides shift it whole: its points less that shift
        past = [None if q is None else [np.zeros(n) for n in counts] for q in here]
        chords = {_chorded(solves[c][0], unread)}
        for k in lattice:
            there = solved(k, counts)[2]
            shapes.append(there)
            chords.add(_chorded(solves[k][0], unread))
            moved = [np.maximum(x, y) for x, y in zip(moved, _cable_moved((spans, counts, points),
                                                                            (spans, counts, there)))]
            for j, q in enumerate(solves[k][1]):
                if past[j] is None:
                    continue
                if not np.allclose(q[0], here[j][0], rtol=0.0, atol=1e-12):
                    past[j] = None  # it turns between them: no shift to take off
                    continue
                v = q[1] - here[j][1]
                past[j] = [np.maximum(x, np.linalg.norm(t - v - p, axis=1)) for x, p, t in zip(past[j], points, there)]
        jumps = len(chords) > 1
        reach = sum(v * w for v, w in zip(speed, h))
        spare = sum(o * w for o, w in zip(others, h))
        hit = None if fresh() else poses.get(c)
        if hit is not None:
            label, moves = hit[4], hit[0]
        else:
            label, motions = pose(c)
            moves = _step_moves(node, line, motions)
        bands._solved[(name, ("p", c))] = solves[c][0]  # its unit drawn from the solve read with the lattice's
        drawn_at(c)
        if c not in read:
            read.add(c)
            cells += 1
        if jumps:  # each pose of the cell is on one side of the jump, near one read there: their boxes' distances
            far = math.inf
            for j, (x, y) in enumerate(pairs):
                ux, uy, tx, ty = _pair_units(units, bands, x, y, moves, ("p", c), whole=True)
                uo, to = (uy, ty) if x.part is cable else (ux, tx)
                box = uo.box_at(to)
                far = min([far, *(float(np.min(_box_distances(pts, box))) for shape in shapes
                                  for s_, pts in zip(spans, shape) if len(pts) and s_ not in skip[j])])
            # a point between two read lies within half their spacing of one of them (fix batch 2: as below)
            half = max((float(np.max(np.linalg.norm(np.diff(pts, axis=0), axis=1))) / 2 for shape in shapes
                        for pts in shape if len(pts) > 1), default=0.0)
            forget()
            if far - half - r - spare - 2 * MOTION_SAFETY * reach > clear:
                return True, None, far - r - clear, jumps
            bands._solved[(name, ("p", c))] = solves[c][0]
            drawn_at(c)
        tags = [tag for tag, _ in drawn(solves[c][0], free_only=True)]  # each pipe's span, as the sweep unit holds
        exact.setdefault(c, {})
        margin, proved = math.inf, True
        for j, (x, y) in enumerate(pairs):
            ux, uy, tx, ty = _pair_units(units, bands, x, y, moves, ("p", c), whole=True)
            uc, uo, tc, to = (ux, uy, tx, ty) if x.part is cable else (uy, ux, ty, tx)
            box = uo.box_at(to)
            for s_, pts in zip(spans, points):
                if s_ in skip[j]:
                    continue  # W1 fix batch 6: a span clear reads against the other (`_Bands.cleared`)
                mine = [i for i, tag in enumerate(tags) if tag == f"span{s_}"]
                if not mine:
                    continue  # under the drawing floor: nothing of it to meet
                k_ = spans.index(s_)
                move = MOTION_SAFETY * moved[k_] + spare
                if past[j] is not None:  # the slides shift the other whole: the cable's motion past it, if less
                    move = np.minimum(move, MOTION_SAFETY * past[j][k_])
                move = np.maximum(move[:-1], move[1:])  # a point between two read moves as far as either at most
                gaps = _box_distances(pts, box) - r
                half = np.linalg.norm(np.diff(pts, axis=0), axis=1) / 2  # ... and lies within this of one of them
                floor = min(uc.parts[i].box_at(tc).Distance(box) for i in mine)
                for d in (0.0, floor, None):
                    if d is None:
                        d = math.inf
                        for i in mine:
                            key = (j, i)
                            if key not in exact[c]:
                                exact[c][key] = (axis_gap(c, i, uo, to), None)
                            if exact[c][key][0] <= clear and exact[c][key][1] is None:  # near: its pipe read, exactly
                                again = (id(uc.parts[i]), id(uo), _trsf_key(tc), _trsf_key(to))  # W3 speed pass
                                hit = None if fresh() else pipes.get(again)
                                if hit is not None and hit[0] is uc.parts[i] and hit[1] is uo:
                                    exact[c][key] = hit[2]
                                else:
                                    held: list = []
                                    value, near = uc.parts[i].distance(uo, tc, to, axis, held)
                                    value = 0.0 if value <= _EPS else value
                                    if value <= clear and held:  # OCCT-045's path: the whole solids read again
                                        second = _second_reading(uc.parts[i], uo, tc, to, clear)
                                        value = second if second is not None and second > clear else value
                                    exact[c][key] = (value, _midpoint(near) if near else (0.0, 0.0, 0.0))
                                    pipes[again] = (uc.parts[i], uo, exact[c][key])
                                    while len(pipes) > READINGS:
                                        del pipes[next(iter(pipes))]
                            value, where = exact[c][key]
                            if nearest is None or value < nearest[0]:
                                nearest = (value, label, where, x.part.path, y.part.path)
                            if value <= clear:
                                forget()
                                return False, Sample(label, x.part.path, y.part.path, value, where), -math.inf, jumps
                            d = min(d, value)
                    apart = np.maximum(np.minimum(gaps[:-1], gaps[1:]) - half, d)  # per stretch between two read
                    least = float(np.min(apart - move))
                    if least > clear:
                        break
                margin = min(margin, float(np.min(apart)) - clear)
                proved = proved and least > clear
        forget()
        return proved, None, margin, jumps

    def failed(sample, solved=None):
        hint = _cable_hint(node, sample, lambda part: solved if part is cable else None)  # fix batch 4
        return _result(node, decl, FAIL, f"at {sample.label}, {sample.a} and {sample.b} touch or overlap: "
                       f"{decl.fix}{hint}", sample.distance * mm, f"> {decl.clear} at every pose of the box",
                       code=decl.code or None, location=sample.location)

    centre = tuple((x + y) / 2 for x, y in zip(lo, hi))
    half = tuple((y - x) / 2 for x, y in zip(lo, hi))
    heap = [(0.0, centre, half)]
    while heap:
        _, c, h = heapq.heappop(heap)
        proved, hit, margin, jumps = check(c, h)
        if hit is not None:
            return failed(hit, solves[c][0] if c in solves else None), nearest, cells, count, jumped
        split = not proved and sum(v * w for v, w in zip(speed, h)) > REFINE  # else proved, or at the floor (a
        # continuous sweep's): taken as apart, as its bisection takes it
        if split and jumps and max(h) <= JUMP_FLOOR:
            jumped += 1  # across a jump of its shape, read every 2·JUMP_FLOOR: as a stroke's step takes a window
            split = False
        if split and cells > CELL_POSES:
            d0, label, _, pa, pb = nearest if nearest is not None else (math.inf, pose(c)[0], None, a.path, b.path)
            return _result(node, decl, FAIL, f"{short_name(a)} and {short_name(b)} come within {d0 * mm} of each "
                           f"other ({pa} and {pb} at {label}) over too much of the box of "
                           f"{_listed_names([short_name(s.part) for s in grid.slides])} to prove them apart in "
                           f"{CELL_POSES} cells: give the cable room from it (a clip, or the part moved)", None,
                           f"> {decl.clear} at every pose of the box", code=decl.code or None), nearest, cells, \
                count, jumped
        if split:
            i = max(range(m), key=lambda k: speed[k] * h[k])
            h2 = tuple(w / 3 if k == i else w for k, w in enumerate(h))
            for off in (-2 * h2[i], 0.0, 2 * h2[i]):
                child = tuple(round(x + off, 9) if k == i else x for k, x in enumerate(c))
                heapq.heappush(heap, (margin, child, h2))
    return None, nearest, cells, count, jumped


def _grid_sweep(node: Built, decl: RigidSweep) -> CheckResult:
    """Several slides' box (G2b Task 9 fix round 1, `RigidSweep.grid`; R1: N slides; batch 5; batch 6: two slides
    too): each pair swept continuously along each slide of its class in turn (but those it rides along,
    `grid.skip`), over its whole range, on the product of its own lines of the others (`grid_lines` along each, from
    the pair's boxes as built) and where each is built (when the pair's boxes meet along it there: elsewhere no line
    of it can touch), every line a stroke of its own (`_rigid_sweep`), the bands shared by all of them (`_Bands`).
    So no sweep of some of the slides (one alone, a pair of them, in either order) finds what this passes, and the
    list's order changes nothing but which failure is named first. Slide by slide, the last listed first, every pair
    along it (two slides: G2b's rectangle, the second along the first's lines, then the other way), so a collision
    the rectangle met is named first, as fast as before. The first failure, else a pass naming what was swept and the
    nearest line's reading. The slides are square to each other (`_square` refuses others), as the rectangle's
    were."""
    grid = decl.grid
    vs = _grid_vectors(node, grid)
    groups = _parallel(vs)
    if any(len(g) > 1 for g in groups):  # batch 7, B6 (a): slides along one line, swept along their relative travel
        return _grouped_sweep(node, decl, vs, groups)
    units: dict = {}
    shared: dict = {}
    results, met, never = [], 0, 0
    nearest = None  # batch 7, B6 (b): (gap, a, b) of the never-meeting pair whose boxes come nearest
    swept = [[0, 0] for _ in grid.slides]  # lines and pairs along each slide
    last = len(grid.slides) - 1
    meeting, bent = [], []
    for a, b in decl.pairs:
        if _bent_cable(grid, a, b):  # W1 review fix (soundness 1): proved over the whole box, not on lines
            bent.append((a, b))
            continue
        # where it is built: its sweep alone, or with another's; R1 batch 7: a drag chain on its own slide re-solved
        gaps: list = []
        lines = [_slide_lines(node, decl, grid, i, a, b, units, vs, shared, gaps) for i in range(len(grid.slides))]
        if not all(lines):
            never += 1
            if gaps and (nearest is None or max(gaps) < nearest[0]):
                nearest = (max(gaps), a, b)
            continue
        met += 1
        meeting.append((a, b, lines))
    for k in (k for k in range(last, -1, -1) if k not in grid.skip):
        for a, b, lines in meeting:
            belts = tuple(x for x in decl.belts if x is a or x is b)
            swept[k][1] += 1
            for ps in itertools.product(*(lines[:k] + lines[k + 1:])):
                swept[k][0] += 1
                at, ts, span = grid.line(k, ps)
                line = RigidSweep(steps=tuple(at(t) for t in ts), pairs=((a, b),), between=at, ts=ts, stroke=span,
                                  fix=decl.fix, source=decl.source, belts=belts, name=decl.name, allow=decl.allow,
                                  straight=True)  # B1: one slide's shifts on the others' fixed lines
                result = _rigid_sweep(node, line, shared)
                if not result.passed:
                    return result
                results.append(result)
    boxed = _cable_boxes(node, decl, bent, units, shared)
    if isinstance(boxed, CheckResult):
        return boxed

    def count(lines: int, pairs: int) -> str:
        return f"{lines} line{'' if lines == 1 else 's'} for {pairs} pair{'' if pairs == 1 else 's'}"

    names = [short_name(x.part) for x in grid.slides]
    across = _listed_names(names)
    lines_total = sum(n for n, _ in swept)
    tail = " (not swept between them)" if lines_total else ""
    if len(grid.slides) == 2:  # the rectangle both ways (G2b's, the second along the first's lines, first)
        ways = [f"of {names[k]}'s range across {names[1 - k]}: {count(*swept[k])}" for k in (1, 0)
                if swept[k][1] or k == 1 and not lines_total]
        message = (f"each pair on its own lines {', and '.join(ways)}, spaced under the pair's combined width across "
                   f"each over the band where their boxes meet, and where each is built{tail}")
    else:
        message = (f"each pair along each of its slides in turn, the others on lines (where they are built, and "
                   f"spaced under the pair's combined width across each over the band where their boxes meet): "
                   f"{count(lines_total, met)}{tail}")
    if any(x.chains for x in grid.slides):  # final review c8: what a drag chain's width is along its own slide
        message += "; a drag chain's width along its own slide its height (its bend's thickness, its least)"
    message += _never_text(never, across, nearest) + boxed
    measured = [r for r in results if r.measured is not None]
    if measured:
        near = min(measured, key=lambda r: r.measured.value)
        message += f"; nearest line: {near.message}"
        return _result(node, decl, PASS, message, near.measured, near.expected, location=near.location)
    return _result(node, decl, PASS, message)


def _cable_boxes(node: Built, decl: RigidSweep, bent: list, units: dict, shared: dict) -> "CheckResult | str":
    """Each pair of `bent` (`_bent_cable`) proved over the whole box (`_cable_box`): the first failure, else what a
    pass says of them ("" for none)."""
    cells, poses, nearest, jumped = 0, 0, None, 0
    for a, b in bent:
        try:
            failure, near, read, solved, jumps = _cable_box(node, decl, a, b, units, shared)
        except _BandBroken as broke:  # a drag chain past its stroke at a pose of the box
            return _broken(node, decl, broke, "")
        if failure is not None:
            return failure
        cells, poses, jumped = cells + read, poses + solved, jumped + jumps
        if near is not None and (nearest is None or near[0] < nearest[0]):
            nearest = near
    if not bent:
        return ""
    said = (f"; {len(bent)} pair{'' if len(bent) == 1 else 's'} with a cable these slides bend proved apart over the "
            f"whole box in {cells} cell{'' if cells == 1 else 's'} (counted by centre: a middle third shares its "
            f"parent's; {poses} solves, a pose dropped from the cache and asked again counted again: each cell read "
            f"at its centre against the most the cable moves past the other within it, measured at its corners and "
            f"its edges' and faces' middles)")
    if jumped:  # Decision 3's caveat, said where it applied
        said += (f", but for {jumped} cell{'' if jumped == 1 else 's'} across a jump of the cable's shape (a span that "
                 f"can't turn at some of their poses, drawn as its chord: cables_ok's turn names it) read every "
                 f"{2 * JUMP_FLOOR:g}mm")
    if nearest is not None:
        said += f", closest {nearest[3]} and {nearest[4]}, {nearest[0] * mm} at {nearest[1]}"
    return said


def _slide_lines(node: Built, decl: RigidSweep, grid, i: int, a, b, units: dict, vs, shared: dict,
                 gaps: list | None = None) -> list[float]:
    """The pair's lines along `grid.slides[i]` (`_grid_sweep`'s): a drag chain's own slide `_chain_lines`, else the
    rigid band's (`grid_lines`), and where it is built when their boxes meet there. None (they never meet along it)
    appends the boxes' least gap along it to `gaps` (`grid_gap`)."""
    slide = grid.slides[i]
    chain = next((p for p in (a, b) if any(p is c for c in slide.chains)), None)
    if chain is not None:
        return _chain_lines(node, decl, grid, i, chain, b if chain is a else a, units, vs[i],
                            shared.setdefault("chain_shapes", {}), gaps)
    s = grid.moves(a, i) - grid.moves(b, i)
    bends = any(x is a or x is b for x in grid.bent[i])
    ia, ib = _across(node, decl, a, units, vs[i]), _across(node, decl, b, units, vs[i])
    here = grid_lines(slide, ia, ib, s, bends)
    band = grid_band(slide, ia, ib, s)
    if here and (bends or (band is not None and band[0] <= slide.at <= band[1])):
        here = sorted({*here, round(slide.at, 9)})
    if not here and gaps is not None and s:
        gaps.append(grid_gap(slide, ia, ib, s))
    return here


def _never_text(never: int, across: str, nearest) -> str:
    """`"; 3 pairs never meet across x and y (their boxes; the nearest, a and b, stay at least 2mm apart)"`: batch 7,
    B6 (b), the closest reading of the pairs left out (their boxes' least gap: a lower bound on their distance)."""
    if not never:
        return ""
    near = (f"; the nearest, {short_name(nearest[1])} and {short_name(nearest[2])}, stay at least "
            f"{_mm3(nearest[0])}mm apart" if nearest is not None else "")
    return f"; {never} pair{'' if never == 1 else 's'} never meet{'s' if never == 1 else ''} across {across} " \
           f"(their boxes{near})"


def _line_layout(grid, groups) -> list:
    """A box's axes (final review c9): each `(slides, whether the class rides along them, its line's other part)`,
    slides along one line split into the ridden ones and the others."""
    layout = []
    for g in groups:
        swept, held = tuple(i for i in g if i not in grid.skip), tuple(i for i in g if i in grid.skip)
        if len(g) == 1 or not (swept and held):
            layout.append((tuple(g), bool(held), ()))
        else:
            layout += [(swept, False, held), (held, True, swept)]
    return layout


def _line_refusal(node: Built, decl: RigidSweep, layout, a, b) -> None:
    """Refuse the pair `a`, `b` when slides along one line move it as a belt they bend or a drag chain on one of them
    (`_grouped_sweep` cannot sweep those)."""
    grid = decl.grid
    for idx, _, partner in layout:
        if len(idx) == 1 and not partner:
            continue
        line_of = (*idx, *partner)
        if any(any(x is a or x is b for x in grid.bent[i]) or
               any(p is c for p in (a, b) for c in grid.slides[i].chains) for i in line_of):
            names = _listed_names([short_name(grid.slides[i].part) for i in line_of])
            raise ModelError(f"turns: {names} slide along one line, and {short_name(a)} or {short_name(b)} is a "
                             f"belt, a cable or a drag chain one of them moves: sweep each of those slides on its own, "
                             f"mech.turns(self, slide)", path=node.part.path, code="bad-check-args",
                             source=decl.source)


def _lined(node: Built, decl: Swept) -> None:
    """Every box's one-line refusal (`_line_refusal`) before any sweep (R1 batch 10 B11): raised mid-sweep, it came
    only when its class was swept before one that fails, so the slides' order chose a refusal or a collision."""
    for sweep in decl.sweeps:
        if sweep.grid is None:
            continue
        groups = _parallel(_grid_vectors(node, sweep.grid))
        if all(len(g) == 1 for g in groups):
            continue
        layout = _line_layout(sweep.grid, groups)
        for a, b in sweep.pairs:
            _line_refusal(node, sweep, layout, a, b)


def _grouped_sweep(node: Built, decl: RigidSweep, vs, groups) -> CheckResult:
    """`_grid_sweep` of a box with slides along one line (batch 7, B6 (a): two carriages on one rail; a box refused
    them, G2b's rectangle passed them unsoundly): a pair's distance changes with such slides only through its travel
    along that line relative to the other, `d` = Σ coef·(p - at) (coef the slide's speed of one less the other's,
    signed by its direction: `_Axis`), so they are one axis of its box, swept continuously over d's whole range (the
    slides moved in turn, each from one end to the other) or held on lines of it (`grid_lines` across the line, the
    pair's boxes as built) while each other axis is swept. A pair that rides along some of such slides (final review
    carry-over 9: a fine stage's carriage on its own rail, carried along the coarse one's: refused, naming a sweep of
    each alone, which missed the two moving together) holds those on lines of their travel (`d` split: the ridden
    slides' and the others', each line band widened by the other part's range) and sweeps the others along each. A
    belt such a slide bends or a drag chain on it is refused: sweep that slide on its own."""
    from types import SimpleNamespace

    from aicad.kits.mech.checks import _grid_step

    grid = decl.grid
    layout = _line_layout(grid, groups)
    units: dict = {}
    shared: dict = {}
    results, met, never, lines_total = [], 0, 0, 0
    nearest = None
    meeting = []
    for a, b in decl.pairs:
        _line_refusal(node, decl, layout, a, b)
    bent = []
    for a, b in decl.pairs:
        if _bent_cable(grid, a, b):  # W1 review fix (soundness 1): proved over the whole box, not on lines
            bent.append((a, b))
            continue
        axes, gaps = [], []
        for idx, skip, partner in layout:
            if len(idx) == 1 and not partner:
                i = idx[0]
                sl = grid.slides[i]
                axes.append(_Axis((i,), (1.0,), sl.lo, sl.hi, sl.at,
                                  _slide_lines(node, decl, grid, i, a, b, units, vs, shared, gaps), skip))
                continue
            line_of = (*idx, *partner)
            v = vs[line_of[0]]

            def travel(ks):
                cs = tuple((1.0 if sum(p * q for p, q in zip(vs[i], v)) > 0 else -1.0) *
                           (grid.moves(a, i) - grid.moves(b, i)) for i in ks)
                ends = [sorted((c * (grid.slides[i].lo - grid.slides[i].at),
                                c * (grid.slides[i].hi - grid.slides[i].at))) for i, c in zip(ks, cs)]
                return cs, sum(e[0] for e in ends), sum(e[1] for e in ends)

            coef, lo, hi = travel(idx)
            _, w0, w1 = travel(partner) if partner else ((), 0.0, 0.0)  # the line's other part's travel
            line = SimpleNamespace(lo=lo, hi=hi, at=0.0)
            ia, ib = _across(node, decl, a, units, v), _across(node, decl, b, units, v)
            here = grid_lines(line, ia, ib, 1.0, False, widen=(w0, w1))
            band = grid_band(line, (ia[0] + w0, ia[1] + w1), ib, 1.0)
            if here and band is not None and band[0] <= 0.0 <= band[1]:
                here = sorted({*here, 0.0})
            if not here:
                gaps.append(grid_gap(line, (ia[0] + w0, ia[1] + w1), ib, 1.0))
            axes.append(_Axis(tuple(idx), coef, lo, hi, 0.0, here, skip, relative=True))
        if not all(ax.lines for ax in axes):
            never += 1
            if gaps and (nearest is None or max(gaps) < nearest[0]):
                nearest = (max(gaps), a, b)
            continue
        met += 1
        meeting.append((a, b, axes))
    every = (*grid.slides, *grid.others)
    for k in range(len(layout) - 1, -1, -1):
        for a, b, axes in meeting:
            ax = axes[k]
            if ax.skip or ax.hi - ax.lo <= 1e-12:
                continue
            belts = tuple(x for x in decl.belts if x is a or x is b)
            for ps in itertools.product(*(x.lines for j, x in enumerate(axes) if j != k)):
                lines_total += 1

                def at(t: float, ps=ps, ax=ax, axes=axes, k=k):
                    coords = [*ps[:k], ax.lo + t * (ax.hi - ax.lo), *ps[k:]]
                    pos = [0.0] * len(grid.slides)
                    for x, c in zip(axes, coords):
                        for i, p in x.realize(c, grid).items():
                            pos[i] = p
                    return _grid_step(every, (*pos, *(o.at for o in grid.others)))

                ts = tuple(j / grid.n for j in range(grid.n + 1))
                line = RigidSweep(steps=tuple(at(t) for t in ts), pairs=((a, b),), between=at, ts=ts,
                                  stroke=ax.hi - ax.lo, fix=decl.fix, source=decl.source, belts=belts, name=decl.name,
                                  allow=decl.allow)
                result = _rigid_sweep(node, line, shared)
                if not result.passed:
                    return result
                results.append(result)
    boxed = _cable_boxes(node, decl, bent, units, shared)
    if isinstance(boxed, CheckResult):
        return boxed
    lined = "; ".join(f"{_listed_names([short_name(grid.slides[i].part) for i in g])} slide along one line: swept "
                      f"along their relative travel" for g in groups if len(g) > 1)
    held = [_listed_names([short_name(grid.slides[i].part) for i in idx]) for idx, skip, partner in layout
            if skip and partner]
    if held:  # final review c9
        lined += (f" ({_listed_names(held)} held on lines of {'its' if len(held) == 1 else 'their'} travel, a pair "
                  f"riding on it, the other swept along each)")
    message = (f"each pair along each line of its motion in turn, the others on lines (where they are built, and "
               f"spaced under the pair's combined width across each over the band where their boxes meet): "
               f"{lines_total} line{'' if lines_total == 1 else 's'} for {met} pair{'' if met == 1 else 's'}; {lined}")
    message += _never_text(never, _listed_names([short_name(x.part) for x in grid.slides]), nearest) + boxed
    measured = [r for r in results if r.measured is not None]
    if measured:
        near = min(measured, key=lambda r: r.measured.value)
        message += f"; nearest line: {near.message}"
        return _result(node, decl, PASS, message, near.measured, near.expected, location=near.location)
    return _result(node, decl, PASS, message)


def _chain_lines(node: Built, decl: RigidSweep, grid, i: int, chain, other, units: dict, v: tuple,
                 store: dict, gaps: list | None = None) -> list[float]:
    """A drag chain's pair's lines along the chain's own slide (`grid.slides[i]`, R1 batch 7): the slide re-solves
    the chain (its runs change length), so the rigid band (`grid_band`) does not hold. Where the chain's extent
    along the slide over its whole range (its two ends' boxes hold every place between: `kernel.chains.extent_along`)
    meets the other's (moved with the slide too, when it moves it), lines over the band of positions at which the
    other's extent meets that one (the whole range when the slide does not move it), spaced under the pair's
    combined width along it: the other's and the chain's height (final review carry-over 8: the other's alone made
    a 0.3mm part's sweep take 45s; every piece of the drawn chain, a run or its bend, is at least its height along
    the slide and moves at most as fast as the slide, relative to the other too, so a region where they touch spans
    at least that width), the band's ends and where it is built; else none (they never meet)."""
    from aicad.kernel.chains import extent_along, travel_of

    slide = grid.slides[i]
    built = _unit_of(node, chain, decl)
    sigma = 1.0 if travel_of(built, v, decl) > 0 else -1.0  # refuses a chain whose runs do not lie along it
    half = chain.stroke.value / 2
    qs = [max(-half, min(half, chain.place.value + sigma * (p - slide.at))) for p in (slide.lo, slide.hi)]
    c0, c1 = extent_along(built, qs, v, store)
    o0, o1 = _across(node, decl, other, units, v)
    moved = grid.moves(other, i) if not any(other is c for c in slide.chains) else 0.0
    d0, d1 = sorted((moved * (slide.lo - slide.at), moved * (slide.hi - slide.at)))
    if c1 < o0 + d0 or o1 + d1 < c0:
        if gaps is not None:
            gaps.append(max(o0 + d0 - c1, c0 - (o1 + d1)))
        return []
    p0, p1 = slide.lo, slide.hi
    if moved:  # final review c8: where the other's extent, moved with the slide, meets the chain's whole sweep
        p0, p1 = grid_band(slide, (o0, o1), (c0, c1), moved) or (slide.lo, slide.hi)
    width = (o1 - o0) + chain.spec.outer_h.value
    k = max(1, math.ceil((p1 - p0) / max(width - GRID_EPS, GRID_EPS)))
    k += 1 - k % 2
    lines = [p0 + (j + 0.5) * (p1 - p0) / k for j in range(k)]
    return sorted({round(p, 9) for p in (*lines, p0, p1, *((slide.at,) if p0 <= slide.at <= p1 else ()))})


def _allow_note(result: CheckResult, allow) -> CheckResult:
    """A passing sweep with `allow=` (R1) says what it let through: "; z.cutter may enter y.spoilboard up to 2mm
    (allow=)"."""
    if not allow or not result.passed:
        return result
    note = "; ".join(f"{short_name(c)} may enter {short_name(p)} up to {depth * mm} (allow=)" for c, p, depth in allow)
    return dataclasses.replace(result, message=f"{result.message}; {note}")


def _swept(node: Built, decl: Swept) -> CheckResult:
    """Each sweep of a `Swept` (G2b); the first failure, else one pass naming each part of the motion. A box of
    slides not square to each other is refused first (`_square`)."""
    from aicad.kernel.check_pool import SPLIT, Piece

    _square(node, decl)
    _once(node, decl)
    _lined(node, decl)
    split = SPLIT.get()
    split = split if split is not None and split.label == decl.label else None
    passes = []
    for k, (sweep, words) in enumerate(zip(decl.sweeps, decl.what)):
        if sweep.grid is not None and len(_parallel(_grid_vectors(node, sweep.grid))) < len(sweep.grid.slides):
            words = f"over {_listed_names([short_name(x.part) for x in sweep.grid.slides])}"  # batch 7: no rectangle
        if split is not None and split.only is not None:  # a piece of a spread check (`check_pool`): sweep k alone
            if k == split.only:
                split.got[k] = _rigid_sweep(node, dataclasses.replace(sweep, name=decl.label))
                raise Piece
            continue
        given = split.got.get(k) if split is not None else None  # measured as a piece, in a worker or here
        result = given if given is not None else _rigid_sweep(node, dataclasses.replace(sweep, name=decl.label))
        if not result.passed:
            return result
        passes.append(f"{words}: {result.message}")
    if split is not None and split.only is not None:
        raise Piece  # no sweep k: the whole check measures it
    return _result(node, decl, PASS, " | ".join(passes))


# --- check ----------------------------------------------------------------------------------


def _check(node: Built, decl: Check) -> CheckResult:
    if decl.ok:
        return _result(node, decl, PASS, decl.note or "passed", decl.measured, decl.expected)
    parts = []
    if decl.measured is not None:
        parts.append(f"measured {_text(decl.measured)}")
    if decl.expected is not None:
        parts.append(f"expected {_text(decl.expected)}")
    message = ", ".join(parts) or "failed"
    return _result(node, decl, FAIL, f"{message}: {decl.fix}" if decl.fix else message, decl.measured,
                   decl.expected)
