"""The vibration kit's kernel side (`aicad.kits.vibration`): the structure entities, the plugin maker with its view
(the first modes of a stiffness check's loop, `structure.kernel.stiffness_report.first_modes`), and the measurements
of `vibration.modes` and `vibration.mode_ok`.

The view solves the loop with the `modulus` the kit's solve composes: its members read E through
`backbone_reader.facet`, which reads the run's requested analyses (`CheckRun.solves`); the view installs, for its
own solve, a run whose only `modulus` writer is the one this solve composed (the analysis of the same checks() that
writes it, else none: the core's fallback), so the modes and the facet agree in a build, in `aicad analyse` and under
an enclosing assembly's own modulus analysis alike. It imports no other kit."""
import dataclasses
import functools

from aicad.analysis.facets import AnalysisError
from aicad.analysis.kernel.compose import solve, solved
from aicad.analysis.kits import solver_for
from aicad.check_run import CheckRun, current, running
from aicad.checks import FAIL, PASS, Input
from aicad.core.foretold import Foretold, granted
from aicad.errors import AicadError
from aicad.kernel.measure.base import check_result
from aicad.kernel.units import view
from aicad.kits.vibration import (
    ModeOk,
    ModesAnalysis,
    ModesSolve,
    modulus_writers,
    stiffness_of,
    structure_key,
    view_name,
)
from aicad.kits.structure.kernel.stiffness_measured import LoopRefused
from aicad.kits.structure.kernel.stiffness_report import first_modes


def structures(sub) -> list:
    """The entity kind `structure`: the subtree's own assembly, at its own path."""
    return [structure_key(sub.node.part.path)]


def _only_modulus(node, writer, profile, declared) -> list:
    """The run's requested analyses with every `modulus` writer replaced by `writer` (None: none, the fallback)."""
    run = current()
    kept = [s for s in (() if run is None else run.solves)
            if solver_for(s[1]) is None or "modulus" not in solver_for(s[1]).writes]
    if writer is not None:
        kept.append((node, writer, functools.partial(solve, node, writer, profile, declared)))
    return kept


def mode_rows(node, of, writer, profile, declared) -> tuple:
    """`of`'s loop's first modes on `node` as the plugin reads them: rows `(way, pose, kind, dunkerley, lumped,
    rayleigh, words, ground)` (`first_modes`' `DirectionMode`s), or one row `("refused", message, code)`, solved
    with `writer`'s `modulus` alone (the module's docstring)."""
    run = current()
    solves = _only_modulus(node, writer, profile, declared)
    # a loops memo of its own: a run's loops are keyed by what their geometry reads, not by the modulus their
    # members read, so a loop shared with the run's own stiffness checks would carry one's modulus into the other
    scoped = CheckRun(solves=solves) if run is None else dataclasses.replace(run, solves=solves, loops={})
    try:
        with running(scoped):
            got = first_modes(view(node), of, profile, declared)
    except AicadError as err:
        return (("refused", err.message, err.code or ""),)
    if isinstance(got, LoopRefused):
        return (("refused", got.message, got.code),)
    out = []
    for m in got:
        b = m.band
        out.append((m.way, m.pose, m.kind, *((float(b.dunkerley), float(b.lumped), float(b.rayleigh)) if b is not None
                                             else (0.0, 0.0, 0.0)), m.words, m.ground))
    return tuple(out)


def modes_plugin(node, decl, profile, backbone, declared) -> ModesSolve:
    """`decl`'s (a `vibration.modes`) plugin on `node`'s subtree, its view added to `backbone` (the kit's
    `Solver.plugin`, given the declarations of its checks(): `Solver(declared=True)`). Keyed by value: the rows are
    what the store keys the plugin on, so a changed load, pose, torque or modulus re-solves it."""
    of = stiffness_of(decl, declared)
    writers = modulus_writers(decl, declared)
    scope = node.part.path
    key = structure_key(scope)
    kept: dict = {}

    def rows():
        if not kept:
            kept["v"] = mode_rows(node, of, writers[0] if writers else None, profile, declared)
        return {key: (kept["v"], of.label)}, {}

    backbone.provide(view_name(scope, of.label), rows)
    return ModesSolve(scope, of.label, decl.source)


def measure_modes(node, decl, call):
    """`vibration.modes`' line: f1 with its band, the direction and pose it is at, and every direction's."""
    f1 = solved(node, decl, call)["first_mode"]
    key = structure_key(node.part.path)
    value = f1.of(key)
    lo, hi = f1.bands[key]
    return check_result(node, decl, PASS, f"f1 {value:.3g}Hz (Dunkerley {lo:.3g} ≤ f ≤ Rayleigh {hi:.3g}): "
                   f"{f1.origins[key]}", value, inputs=tuple(f1.assumed))


def _modes_of(node, decl, call) -> ModesAnalysis:
    """The `vibration.modes` of the same checks() that `decl` (a `vibration.mode_ok`) reads."""
    found = decl.depends_on(call.declared)
    owner = type(node.part).__name__
    if len(found) == 1:
        return found[0]
    if not found:
        raise AnalysisError(f"{decl.label} reads first_mode[{node.part.path}]; nothing solves it here: add yield "
                            f"vibration.modes(of=...) in {owner}.checks()" if decl.modes is None else
                            f"{decl.label} reads the vibration.modes named {decl.modes!r}, which {owner}.checks() "
                            f"does not declare", path=node.part.path, source=decl.source, code="missing-input")
    raise AnalysisError(f"{decl.label}: {owner}.checks() declares {len(found)} vibration.modes; say which it reads: "
                        f"vibration.mode_ok(..., modes=\"<name>\") (each named with name=)", path=node.part.path,
                        source=decl.source, code="bad-check-args")


def measure_mode_ok(node, decl: ModeOk, call):
    """The lumped f1 against `at_least`: fail `mode-too-low` under it."""
    f1 = solved(node, _modes_of(node, decl, call), call)["first_mode"]
    key = structure_key(node.part.path)
    value = f1.of(key)
    lo, hi = f1.bands[key]
    said = f"f1 {value:.3g}Hz (Dunkerley {lo:.3g} ≤ f ≤ Rayleigh {hi:.3g}; {f1.origins[key]})"
    inputs = (Input("floor", f"{decl.at_least:g}Hz", "declared", "vibration.mode_ok(at_least=)"), *f1.assumed)
    if value < decl.at_least:
        return check_result(node, decl, FAIL, f"{said} under {decl.at_least:g}Hz: stiffen the loop or lighten what moves",
                       value, decl.at_least, code="mode-too-low", inputs=inputs)
    return check_result(node, decl, PASS, f"{said} at or over {decl.at_least:g}Hz", value, decl.at_least, inputs=inputs,
                        foretells=[Foretold(decl.label, f"tap {node.part.path} and read the lowest note it rings at (an "
                                            f"accelerometer, or a phone's, on it)", "Hz", "loaded", value, lo, hi,
                                            at_least=decl.at_least, assumes=granted(f1.assumed))])
