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
None`: None means "not handled", and the exception propagates. The default
handles `AicadError`s only. `aicad.build()` passes one that also handles
exceptions raised by the user's own code, which the kernel cannot tell
apart from aicad bugs.

All lengths are in mm, all points in world coordinates."""
import math
from collections.abc import Callable

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepExtrema import BRepExtrema_DistShapeShape

from aicad.checks import FAIL, PASS, Check, CheckResult, Declaration, Fits, MaxOverhang, MinWall, NoInterference
from aicad.core.graph import EncapsulationError, ModelError
from aicad.core.part import Part
from aicad.core.units import Quantity, mm
from aicad.errors import AicadError, _text
from aicad.kernel.evaluate import Built
from aicad.kernel.faces import volume
from aicad.kernel.lint import _tight_bounds, overhangs, thin_walls
from aicad.profile import Profile

_EPS = 1e-6  # mm and mm³: overlaps, gaps and bounding-box excess below this are zero


OnError = Callable[[Exception], "tuple[str, str | None] | None"]


class _KernelFailure(Exception):
    """An OCCT call failed or did not finish; caught and turned into a result."""


def aicad_errors_only(err: Exception) -> tuple[str, str | None] | None:
    """The default `on_error`: an `AicadError` fails its check with its own
    message and source; anything else propagates."""
    return (str(err), err.source) if isinstance(err, AicadError) else None


def run_checks(built: Built, profile: Profile, on_error: OnError = aicad_errors_only) -> list[CheckResult]:
    """Every part's `checks()`, parent before children, in tree order."""
    results: list[CheckResult] = []
    for node in _walk(built):
        results += _run_part(node, profile, on_error)
    return results


def _walk(built: Built):
    yield built
    for child in built.children.values():
        yield from _walk(child)


def _handled(on_error: OnError, err: Exception) -> tuple[str, str | None]:
    handled = on_error(err)
    if handled is None:
        raise err
    return handled


def _run_part(node: Built, profile: Profile, on_error: OnError) -> list[CheckResult]:
    part = node.part
    declared: list[Declaration] = []
    error: tuple[str, str | None] | None = None
    try:
        declared_by = part.checks()
        if isinstance(declared_by, Declaration):
            declared_by = [declared_by]  # `return min_wall()` instead of `yield`
        elif declared_by is None:
            declared_by = []
        elif not hasattr(declared_by, "__iter__"):
            raise ModelError(
                f"checks() must yield check declarations like min_wall(), got {declared_by!r}", source=part._source
            )
        for decl in declared_by:
            if not isinstance(decl, Declaration):
                raise ModelError(
                    f"checks() must yield check declarations like min_wall(), got {decl!r}", source=part._source
                )
            declared.append(decl)
    except Exception as err:
        error = _handled(on_error, err)
    results = [_run_declared(node, decl, profile, on_error) for decl in declared]
    if error is not None:
        message, source = error
        results.append(CheckResult("checks", part.path, FAIL, message, source=source or part._source))
    return results


def _run_declared(node: Built, decl: Declaration, profile: Profile, on_error: OnError) -> CheckResult:
    try:
        return _run_one(node, decl, profile)
    except Exception as err:
        message, source = _handled(on_error, err)
        return CheckResult(decl.label, node.part.path, FAIL, message, source=source or decl.source)


def _run_one(node: Built, decl: Declaration, profile: Profile) -> CheckResult:
    if isinstance(decl, Check):
        return _check(node, decl)
    if isinstance(decl, (NoInterference, Fits)):
        parts = (decl.a, decl.b) if isinstance(decl, NoInterference) else (decl.x, decl.inside)
        placed = [_child(node, p, decl) for p in parts]
    else:
        placed = []
    try:
        if isinstance(decl, MinWall):
            return _min_wall(node, decl, profile)
        if isinstance(decl, MaxOverhang):
            return _max_overhang(node, decl, profile)
        if isinstance(decl, NoInterference):
            return _no_interference(node, decl, *placed)
        if isinstance(decl, Fits):
            return _fits(node, decl, *placed)
    except AicadError as err:
        return _result(node, decl, FAIL, f"{decl.label}: {_own_message(err)}")
    except Exception as err:
        return _result(node, decl, FAIL, f"{decl.label}: the kernel failed to measure this check ({err})")
    raise ModelError(f"unsupported check {type(decl).__name__}", path=node.part.path, source=decl.source)


def _own_message(err: AicadError) -> str:
    """The error's message without its `path: ` prefix when the message
    already names that path (`holder.a has no body to measure`), so a check
    result never repeats it; otherwise the full `path: message`."""
    return err.message if err.path is None or err.path in err.message else str(err)


def _child(node: Built, part: Part, decl: Declaration) -> Built:
    """The placed, evaluated subtree of `part`, which must be a direct child
    of the checking part."""
    owner = node.part
    if part._owner is not owner or node.children.get(part._name) is None:
        raise EncapsulationError(
            f"{decl.label} uses {part.path}, which is not a direct child of {owner.path}; "
            f"checks can only name its own children ({', '.join(node.children) or 'none'})",
            path=owner.path, source=decl.source,
        )
    return node.children[part._name]


def _result(node: Built, decl: Declaration, status: str, message: str, measured=None, expected=None) -> CheckResult:
    return CheckResult(decl.label, node.part.path, status, message, measured, expected, decl.source)


def _bodies(node: Built):
    """`(path, shape)` of every body in `node`'s subtree, as placed."""
    if node.body is not None:
        yield node.part.path, node.body.shape
    for child in node.children.values():
        yield from _bodies(child)


def _shape(built: Built):
    solids = built.solids()
    if not solids:
        raise ModelError(f"{built.part.path} has no body to measure", path=built.part.path)
    return built.shape


# --- min_wall / max_overhang ---------------------------------------------------------


def _min_wall(node: Built, decl: MinWall, profile: Profile) -> CheckResult:
    """The thinnest wall of every body in the subtree (any thickness, so a
    passing check still reports it). No wall found (no opposite flat faces)
    passes with nothing measured."""
    limit = decl.t if decl.t is not None else profile.min_wall
    expected = f">= {limit}"
    thinnest: tuple[float, str] | None = None
    for path, shape in _bodies(node):
        for thickness, *_ in thin_walls(shape, math.inf):
            if thinnest is None or thickness < thinnest[0]:
                thinnest = (thickness, path)
    if thinnest is None:
        return _result(node, decl, PASS, "no opposite flat faces to measure a wall between", None, expected)
    measured = thinnest[0] * mm
    if thinnest[0] < limit.value - _EPS:
        return _result(node, decl, FAIL, f"thinnest wall is {measured} (in {thinnest[1]}), expected {expected}",
                       measured, expected)
    return _result(node, decl, PASS, f"thinnest wall is {measured}", measured, expected)


def _max_overhang(node: Built, decl: MaxOverhang, profile: Profile) -> CheckResult:
    """The steepest downward face off the plate, over every body in the
    subtree (each on its own plate). No downward face measures 0deg."""
    limit = decl.a if decl.a is not None else profile.max_overhang
    expected = f"<= {limit}"
    steepest, where = 0.0, None
    for path, shape in _bodies(node):
        for angle, _face in overhangs(shape, profile.print_direction, -1.0):
            if angle > steepest:
                steepest, where = angle, path
    measured = Quantity(steepest, "angle")
    if steepest > limit.value + 1e-6:
        return _result(node, decl, FAIL, f"a face in {where} overhangs {measured} from vertical, expected {expected} "
                       "(heuristic: ignores bridges/supports)", measured, expected)
    return _result(node, decl, PASS, f"steepest overhang is {measured}", measured, expected)


# --- no_interference / fits ------------------------------------------------------------


def _common_volume(a, b) -> float:
    op = BRepAlgoAPI_Common(a, b)
    if not op.IsDone():
        raise _KernelFailure("boolean common did not finish")
    return max(volume(op.Shape()), 0.0)


def _distance(a, b) -> float:
    dist = BRepExtrema_DistShapeShape(a, b)
    if not dist.IsDone():
        raise _KernelFailure("distance computation did not finish")
    return dist.Value()


def _volume_text(v: float) -> str:
    return f"{0.0 if v <= _EPS else v:g}mm³"


def _no_interference(node: Built, decl: NoInterference, a: Built, b: Built) -> CheckResult:
    overlap = _common_volume(_shape(a), _shape(b))
    measured, expected = _volume_text(overlap), "0mm³"
    if overlap > _EPS:
        return _result(node, decl, FAIL, f"{a.part.path} and {b.part.path} overlap by {measured}", measured, expected)
    return _result(node, decl, PASS, f"{a.part.path} and {b.part.path} do not overlap", measured, expected)


def _fits(node: Built, decl: Fits, x: Built, inside: Built) -> CheckResult:
    xs, ins = _shape(x), _shape(inside)
    xb, ib = _tight_bounds(xs), _tight_bounds(ins)
    outside = [axis for i, axis in enumerate("xyz") if xb[i] < ib[i] - _EPS or xb[i + 3] > ib[i + 3] + _EPS]
    overlap = _common_volume(xs, ins)
    gap = _distance(xs, ins)
    measured, expected = gap * mm, f">= {decl.margin}"
    problems = []
    if outside:
        problems.append(f"leaves the bounding box of {inside.part.path} along {', '.join(outside)}")
    if overlap > _EPS:
        problems.append(f"interferes with {inside.part.path} by {_volume_text(overlap)}")
    if gap < decl.margin.value - _EPS:
        problems.append(f"is {measured} from {inside.part.path}, expected {expected}")
    if problems:
        return _result(node, decl, FAIL, f"{x.part.path} " + "; ".join(problems), measured, expected)
    return _result(node, decl, PASS, f"{x.part.path} fits inside {inside.part.path}, {measured} clear",
                   measured, expected)


# --- check ----------------------------------------------------------------------------------


def _check(node: Built, decl: Check) -> CheckResult:
    if decl.ok:
        return _result(node, decl, PASS, "passed", decl.measured, decl.expected)
    parts = []
    if decl.measured is not None:
        parts.append(f"measured {_text(decl.measured)}")
    if decl.expected is not None:
        parts.append(f"expected {_text(decl.expected)}")
    return _result(node, decl, FAIL, ", ".join(parts) or "failed", decl.measured, decl.expected)
