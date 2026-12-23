"""The solid kit, `from aicad.kits import solid`: the stress in solid parts, alone or bolted together, by finite
elements, in every situation the design's `sims()` names.

    from aicad.kits import solid

    class Rig(Assembly):
        def sims(self):
            yield Sim("redline", given(self.cycle, turn=360 * deg, speed=6500 * rpm))
        def checks(self):
            yield solid.strong_ok(self.rod.rod, self.rod.cap, *self.rod.bolts, moves_with=self.cycle,
                                  preload=20000 * N, margin=1.5)

`strong_ok` meshes the parts as built, tightens the screws that join them, puts each situation's loads on them and
holds every part's highest stress to its yield. The loads are the design's: a part that moves with a linkage gets its
pins' forces from the linkage's speed, what presses on it and the weights as built, and its own inertia. A stress that
no mesh settles (a sharp inside corner) is never a pass.

Needs `pip install 'aicad[solid]'` (Netgen and PyAMG). Pure Python here: `aicad.kits.solid.kernel` meshes and reads."""
from dataclasses import dataclass

from aicad.analysis.elements import Sizing
from aicad.analysis.kits import Code
from aicad.checks import Declaration, Measured, moved
from aicad.core.declaration import check_part
from aicad.core.graph import ModelError
from aicad.core.part import Port
from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source
from aicad.kit import Kit, register
from aicad.kits.mech.linkage import Linkage

# the first mesh: the finer ones add what the stress asks for (`kernel.study`)
FIRST = Sizing(walls=1.0, curvature=1.0)


@dataclass(frozen=True, eq=False)
class StrongOk(Declaration):
    """`solid.strong_ok(*parts, ...)`: the function's own words. Heavy alone."""

    measured_by = Measured("aicad.kits.solid.kernel.strong:measure_strong")

    parts: tuple = ()
    moves_with: object = None
    held: tuple = ()
    preload: Quantity | None = None
    margin: float = 1.5
    friction: float = 0.15
    endurance: Quantity | None = None
    levels = ("heavy",)
    across_cases = True
    keyed = False
    typical_seconds = 200.0

    def meshes(self) -> tuple:
        return tuple((p, FIRST) for p in self.parts)

    def default_name(self) -> str:
        return f"solid.strong_ok({', '.join(p.name for p in self.parts)})"


def _number(value, what: str, least: float, line) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not value >= least:
        raise ModelError(f"solid.strong_ok {what} is a number of {least:g} or more, got {value_text(value)}",
                         code="bad-check-args", source=line)
    return float(value)


def strong_ok(*parts, moves_with=None, held=(), preload=None, margin=1.5, friction=0.15, endurance=None,
              name: str | None = None, runs_at: str | None = None) -> StrongOk:
    """Each of `parts` (parts that touch or are screwed together, the screws among them) keeps its highest von Mises
    stress under its yield by `margin`, in every settled state of this assembly's `sims()`. `moves_with`: the
    `mech.Linkage` they move with as one link; else `held`: the face ports they are held fast by. `preload`: the
    force each screw among them is tightened to pull with, needed where there are any. `friction`: between the parts.
    `endurance`: the stress the parts bear reversed without end, their surface counted (`250 * MPa`): given, the swing
    between each sim's states is held to it by the same `margin`; a screw's own is known."""
    line = caller_source()
    if not parts:
        raise ModelError("solid.strong_ok takes the parts whose stress is asked for: solid.strong_ok(self.arm, "
                         "held=[self.arm.foot])", code="bad-check-args", source=line)
    parts = tuple(check_part(p, "solid.strong_ok", line) for p in parts)
    if moves_with is not None and not isinstance(moves_with, Linkage):
        raise ModelError(f"solid.strong_ok(moves_with=) is a mech.Linkage, got {value_text(moves_with)}",
                         code="bad-check-args", source=line)
    held = tuple(held) if isinstance(held, (list, tuple)) else (held,)
    if not all(isinstance(p, Port) and p.kind == "face" for p in held):
        raise ModelError("solid.strong_ok(held=) is the face ports the parts are held by: held=[self.arm.foot]",
                         code="bad-check-args", source=line)
    if (moves_with is None) != bool(held):
        raise ModelError("solid.strong_ok says how the parts are held: moves_with= the linkage they move with, or "
                         "held= the faces that stand still, one of them", code="bad-check-args", source=line)
    preload = None if preload is None else require(preload, "force", "solid.strong_ok preload", line)
    endurance = None if endurance is None else require(endurance, "stress", "solid.strong_ok endurance", line)
    return moved(StrongOk(parts=parts, moves_with=moves_with, held=held, preload=preload, endurance=endurance,
                          margin=_number(margin, "margin", 1.0, line), friction=_number(friction, "friction", 0.0, line),
                          name=name, source=line, function="solid.strong_ok"), runs_at)


KIT = register(Kit(
    name="solid", module=__name__, requires=("mech",),
    summary="the stress in solid parts by finite elements: bolted joints, loads from the design's own situations",
    codes=(Code("over-stressed", "solid.strong_ok: a part's highest stress is over its yield less the margin"),
           Code("stress-unresolved", "solid.strong_ok: a stress that decides the check grows as the mesh gets finer (a "
                                     "sharp inside corner): it has no value to hold to a limit"),
           Code("not-solved", "solid.strong_ok: a part could not be meshed, or the solve did not settle")),
))

__all__ = ["KIT", "StrongOk", "strong_ok"]
