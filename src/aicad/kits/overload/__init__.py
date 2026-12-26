"""The overload kit, `from aicad.kits import overload`: a part loaded past its elastic limit, solved by a separate program
(CalculiX): it yields, bends far, and stays bent.

    class Rig(Assembly):
        def sims(self):
            yield Sim("dropped", given(self.hook.eye, force=(0 * N, 0 * N, -9000 * N)))
        def checks(self):
            yield overload.carries_ok(self.hook, held=[self.hook.foot], margin=1.5, strain=0.05, sets=0.5 * mm)

`solid.strong_ok` is the check for a part that must never yield, and the quicker one. This one is for a part that may: a
hook, a crash bracket, a clip that bends by its own length. The loads are the design's, as `solid`'s are.

Pure Python: the kernel side is `aicad.kits.overload.kernel`."""
from dataclasses import dataclass

from aicad.analysis.facets import Reader
from aicad.analysis.kits import Code
from aicad.checks import Declaration, Measured, moved
from aicad.core.graph import ModelError
from aicad.core.surroundings import HEAVY
from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source
from aicad.kit import Kit, register
from aicad.kits.overload.ccx_run import CALCULIX
from aicad.kits.solid.asked import Joined, joined_parts, number


@dataclass(frozen=True, eq=False)
class CarriesOk(Joined, Declaration):
    """`overload.carries_ok(part, ...)`: the function's own words. Heavy alone."""

    surrounded_by = (HEAVY,)
    measured_by = Measured("aicad.kits.overload.kernel.overloaded:measure_carries")

    margin: float = 1.5
    strain: float = 0.0
    curve: tuple = ()
    moves: Quantity | None = None
    sets: Quantity | None = None
    across_cases = True
    typical_seconds = 120.0

    def default_name(self) -> str:
        return f"overload.carries_ok({self.parts[0].name})"


def _curve(curve, line) -> tuple:
    """`((MPa, plastic strain), ...)` as given, refused where it is no curve a metal hardens on."""
    try:
        points = tuple((require(s, "stress", "overload.carries_ok curve", line).value, float(e)) for s, e in curve)
    except (TypeError, ValueError):
        points = ()
    if (not points or points[0][0] <= 0 or points[0][1] != 0
            or any(b[0] < a[0] or not b[1] > a[1] for a, b in zip(points, points[1:]))):
        raise ModelError("overload.carries_ok(curve=) is true stresses at rising plastic strains from 0, none under the "
                         "one before: ((250 * MPa, 0), (400 * MPa, 0.15))", code="bad-check-args", source=line)
    return points


def carries_ok(part, *, held, strain, margin=1.5, curve=None, moves=None, sets=None, name: str | None = None,
             runs_at: str | None = None) -> CarriesOk:
    """`part`, `held` fast by those of its face ports, carries `margin` times the loads of every settled state of this
    assembly's `sims()`, however it yields and moves, with no more than the plastic `strain` anywhere (0.05 is 5%, what
    EN 1993-1-5 recommends for structural steel; a brittle metal bears far less). `moves`: the furthest any point goes
    under the loads themselves; `sets`: the furthest any stays out once they are taken off. `curve`: how the metal
    hardens, true stresses at plastic strains, ((250 * MPa, 0), (400 * MPa, 0.15)); without it it carries its yield
    and never more."""
    line = caller_source()
    where = "overload.carries_ok"
    asked = joined_parts(where, (part,), None, held, None, 0.0, (), (), line)
    if isinstance(strain, bool) or not isinstance(strain, (int, float)) or not 0 < strain < 1:
        raise ModelError(f"{where}(strain=) is the plastic strain the metal may take, a share: 0.05 for 5%; got "
                         f"{value_text(strain)}", code="bad-check-args", source=line)
    moves, sets = (None if v is None else require(v, "length", f"{where} {n}", line)
                   for n, v in (("moves", moves), ("sets", sets)))
    return moved(CarriesOk(**asked, margin=number(where, margin, "margin", 1.0, line), strain=float(strain),
                         curve=() if curve is None else _curve(curve, line), moves=moves, sets=sets, name=name,
                         source=line, function=where), runs_at)


KIT = register(Kit(
    name="overload", module=__name__, requires=("solid",),
    summary="a part loaded past its elastic limit, solved by CalculiX: yielding, large bending, what stays bent",
    readers=(Reader("overload.carries_ok", ("pressure[port]", "force[port]", "temperature[part]"),
                    "every sim's loads on the part, from which it solves how far it yields and moves"),),
    codes=(Code("over-strained", "overload.carries_ok: the metal yields by more than it may"),
           Code("strain-unresolved", "overload.carries_ok: a strain that decides the check is not settled between two "
                                     "meshes, or sits at a sharp inside corner, where it has no highest value"),
           Code("moves-too-far", "overload.carries_ok: a point goes further under the loads, or stays further out after "
                                 "them, than it may")),
    programs=(CALCULIX,),
))

__all__ = ["KIT", "CarriesOk", "carries_ok"]
