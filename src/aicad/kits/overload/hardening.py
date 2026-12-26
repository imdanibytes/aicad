"""How the metal of a part that yields hardens, as a design gives it (`curve=`) and as a check's record says it."""
from collections.abc import Mapping

from aicad.checks import Input
from aicad.core.graph import ModelError
from aicad.core.units import require


def hardens(where: str, curve, parts: tuple, line) -> tuple:
    """`((a part's path, ((MPa, plastic strain), ...)), ...)` as `where(curve=)` was given it, the curve of the one part it is
    asked about or a dict of some of its `parts`, () for None; refused where one is no curve a metal hardens on."""
    if curve is None:
        return ()
    if not isinstance(curve, Mapping):
        if len(parts) > 1:
            raise ModelError(f"{where}(curve=) of several parts says whose each is: curve={{self.hook: ((250 * MPa, 0), (400 * MPa, "
                             f"0.15))}}", code="bad-check-args", source=line)
        curve = {parts[0]: curve}
    if not all(any(p is q for q in parts) for p in curve):
        raise ModelError(f"{where}(curve=) names a part it is not asked about", code="bad-check-args", source=line)
    return tuple((p.path, _points(where, points, line)) for p, points in curve.items())


def _points(where: str, curve, line) -> tuple:
    try:
        points = tuple((require(s, "stress", f"{where} curve", line).value, float(e)) for s, e in curve)
    except (TypeError, ValueError):
        points = ()
    if (not points or points[0][0] <= 0 or points[0][1] != 0
            or any(b[0] < a[0] or not b[1] > a[1] for a, b in zip(points, points[1:]))):
        raise ModelError(f"{where}(curve=) is true stresses at rising plastic strains from 0, none under the "
                         "one before: ((250 * MPa, 0), (400 * MPa, 0.15))", code="bad-check-args", source=line)
    return points


def curve_of(curves: tuple, body) -> tuple:
    """`body`'s (`solid.kernel.joint.SolidBody`) of `curves` (`hardens`), or, where none is given, its yield and never more; a
    print's none: how it yields across its layers is not known."""
    return () if body.layers else dict(curves).get(body.name) or ((body.limit, 0.0),)


def said_of(curves: tuple, body) -> Input:
    if body.layers:
        return Input("curve", f"{body.name} is printed: it bends and never yields here, and is held to its strength", "assumed", "aicad")
    if curve := dict(curves).get(body.name):
        return Input("curve", ", ".join(f"{a:g}MPa at {e:g}" for a, e in curve), "declared", "curve=")
    return Input("curve", f"{body.limit:g}MPa and no more, however far it yields", "assumed",
                 f"{body.material}'s yield_strength: metals harden, so it carries at least this")


__all__ = ["curve_of", "hardens", "said_of"]
