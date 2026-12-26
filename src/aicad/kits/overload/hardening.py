"""How the metal of a part that yields hardens, as a design gives it (`curve=`) and as a check's record says it."""
from aicad.checks import Input
from aicad.core.graph import ModelError
from aicad.core.units import require


def hardens(where: str, curve, line) -> tuple:
    """`((MPa, plastic strain), ...)` as `where(curve=)` was given it, () for None; refused where it is no curve a metal
    hardens on."""
    if curve is None:
        return ()
    try:
        points = tuple((require(s, "stress", f"{where} curve", line).value, float(e)) for s, e in curve)
    except (TypeError, ValueError):
        points = ()
    if (not points or points[0][0] <= 0 or points[0][1] != 0
            or any(b[0] < a[0] or not b[1] > a[1] for a, b in zip(points, points[1:]))):
        raise ModelError(f"{where}(curve=) is true stresses at rising plastic strains from 0, none under the "
                         "one before: ((250 * MPa, 0), (400 * MPa, 0.15))", code="bad-check-args", source=line)
    return points


def curve_of(curve: tuple, body) -> tuple:
    """`curve`, or, where none is given, the yield of `body` (`solid.kernel.joint.SolidBody`) and never more."""
    return curve or ((body.limit, 0.0),)


def said_of(curve: tuple, body) -> Input:
    if curve:
        return Input("curve", ", ".join(f"{a:g}MPa at {e:g}" for a, e in curve), "declared", "curve=")
    return Input("curve", f"{body.limit:g}MPa and no more, however far it yields", "assumed",
                 f"{body.material}'s yield_strength: metals harden, so it carries at least this")


__all__ = ["curve_of", "hardens", "said_of"]
