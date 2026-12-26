"""The overload kit, `from aicad.kits import overload`: parts loaded past their elastic limit, solved by a separate program
(CalculiX): they yield, bend far, press on each other, and stay bent.

    class Rig(Assembly):
        def sims(self):
            yield Sim("dropped", given(self.hook.eye, force=(0 * N, 0 * N, -9000 * N)))
        def checks(self):
            yield overload.carries_ok(self.hook, held=[self.hook.foot], margin=1.5, strain=0.05, sets=0.5 * mm)

`solid.strong_ok` is the check for a part that must never yield, and the quicker one. This one is for a part that may: a
hook, a crash bracket, a clip that bends by its own length. The loads are the design's, as `solid`'s are. `overload.push`
moves a face by a distance instead, and says what force and energy that takes.

Pure Python: the kernel side is `aicad.kits.overload.kernel`."""
from dataclasses import dataclass

from aicad.analysis.facets import Facet, Reader
from aicad.analysis.kits import Code, Solver
from aicad.checks import Declaration, Measured, moved
from aicad.core.graph import ModelError
from aicad.core.surroundings import HEAVY
from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source
from aicad.kit import Kit, register
from aicad.kits.overload.ccx_run import CALCULIX
from aicad.kits.overload.hardening import hardens
from aicad.kits.overload.pushing import ENERGY, MEAN, PEAK, USED, WRITES, Pushed, PushSolve, push
from aicad.kits.solid.asked import READS, Joined, faces_of_part, joined_parts, number
from aicad.kits.vibration import KIND


@dataclass(frozen=True, eq=False)
class CarriesOk(Joined, Declaration):
    """`overload.carries_ok(*parts, ...)`: the function's own words. Heavy alone."""

    surrounded_by = (HEAVY,)
    measured_by = Measured("aicad.kits.overload.kernel.overloaded:measure_carries")

    margin: float = 1.5
    strain: float = 0.0
    curve: tuple = ()
    moves: Quantity | None = None
    sets: Quantity | None = None
    free: tuple = ()
    across_cases = True
    follows = True
    typical_seconds = 120.0

    def default_name(self) -> str:
        return f"overload.carries_ok({', '.join(p.name for p in self.parts)})"


def carries_ok(*parts, held, strain, margin=1.5, curve=None, moves=None, sets=None, free=(), mirrors=(), slides=(),
             friction: float = 0.15, name: str | None = None, runs_at: str | None = None) -> CarriesOk:
    """`parts`, `held` fast by those of their face ports, carry `margin` times the loads of every settled state of this
    assembly's `sims()`, however they yield, move and press on each other (rubbing with `friction`), with no more than the plastic `strain` anywhere (0.05 is 5%, what
    EN 1993-1-5 recommends for structural steel; a brittle metal bears far less). `moves`: the furthest any point goes
    under the loads themselves; `sets`: the furthest any stays out once they are taken off. `curve`: how the metal
    hardens, true stresses at plastic strains, ((250 * MPa, 0), (400 * MPa, 0.15)); without it it carries its yield
    and never more; of several parts, a dict: {self.hook: (...)}. A face a sim says is `moved=` goes that far, `margin` times it, and is let go where the loads are
    taken off; gripped, or one of those `free` to turn, as `overload.push`'s. `mirrors`, `slides`: `solid.strong_ok`'s."""
    line = caller_source()
    where = "overload.carries_ok"
    asked = joined_parts(where, parts, None, held, None, friction, (), (), line, mirrors, slides)
    if isinstance(strain, bool) or not isinstance(strain, (int, float)) or not 0 < strain < 1:
        raise ModelError(f"{where}(strain=) is the plastic strain the metal may take, a share: 0.05 for 5%; got "
                         f"{value_text(strain)}", code="bad-check-args", source=line)
    moves, sets = (None if v is None else require(v, "length", f"{where} {n}", line)
                   for n, v in (("moves", moves), ("sets", sets)))
    return moved(CarriesOk(**asked, margin=number(where, margin, "margin", 1.0, line), strain=float(strain),
                         curve=hardens(where, curve, parts, line), moves=moves, sets=sets, name=name,
                         free=faces_of_part(where, "free", free, "that may turn and slide as they are moved", line),
                         source=line, function=where), runs_at)


KIT = register(Kit(
    name="overload", module=__name__, requires=("solid", "vibration"),
    summary="parts loaded past their elastic limit, solved by CalculiX: yielding, large bending, snap fits and clamps that press on each other, the force and energy a push takes",
    facets=(Facet(PEAK, (KIND,), "N", means="the most force it takes to move a part's face as far as a sim says; overload.push"),
            Facet(MEAN, (KIND,), "N", means="the average force along that way; overload.push"),
            Facet(ENERGY, (KIND,), "J", means="the work that push takes, what springs back among it; overload.push"),
            Facet(USED, (KIND,), "", means="the most of its strength that a part uses along that way, 1 all of it; overload.push")),
    plugins=(PushSolve,),
    solvers=(Solver(Pushed, "aicad.kits.overload.kernel.pushed:push_plugin", writes=WRITES, reads=READS,
                    plugins=("overload.push",), tables=WRITES, kind=KIND, json_key="overload_push"),),
    readers=(Reader("overload.carries_ok", ("pressure[port]", "force[port]", "moved[port]", "temperature[part]"),
                    "every sim's loads on the part, from which it solves how far it yields and moves"),),
    codes=(Code("over-strained", "overload.carries_ok: the metal yields by more than it may"),
           Code("strain-unresolved", "overload.carries_ok: a strain that decides the check is not settled between two "
                                     "meshes, or sits at a sharp inside corner, where it has no highest value"),
           Code("moves-too-far", "overload.carries_ok: a point goes further under the loads, or stays further out after "
                                 "them, than it may")),
    programs=(CALCULIX,),
))

__all__ = ["KIT", "CarriesOk", "Pushed", "carries_ok", "push"]
