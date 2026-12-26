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

from aicad.analysis.facets import Facet, Reader
from aicad.analysis.kits import Code, Solver
from aicad.checks import Declaration, Measured, moved
from aicad.core.graph import ModelError
from aicad.core.surroundings import HEAVY
from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source
from aicad.kit import Kit, register
from aicad.kits.solid.asked import READS, Joined, joined_parts, number
from aicad.kits.solid.steady import BUCKLING, MODE, SolidBuckling, BucklingSolve, SolidModes, ModeSolve, buckling, modes
from aicad.kits.vibration import KIND
from aicad.strength.fatigue import SURFACES


@dataclass(frozen=True, eq=False)
class StrongOk(Joined, Declaration):
    """`solid.strong_ok(*parts, ...)`: the function's own words. Heavy alone."""

    surrounded_by = (HEAVY,)
    measured_by = Measured("aicad.kits.solid.kernel.strong:measure_strong")

    margin: float = 1.5
    endurance: Quantity | None = None
    surface: str | None = None
    across_cases = True
    typical_seconds = 200.0

    def default_name(self) -> str:
        return f"solid.strong_ok({', '.join(p.name for p in self.parts)})"


def strong_ok(*parts, moves_with=None, held=(), mirrors=(), slides=(), preload=None, margin=1.5, friction=0.15, as_one=(), gripped=(),
              endurance=None, surface=None, name: str | None = None, runs_at: str | None = None) -> StrongOk:
    """Each of `parts` (parts that touch or are screwed together, the screws among them) keeps its highest von Mises stress
    under its yield by `margin`, in every settled state of this assembly's `sims()`. `moves_with`: the `mech.Linkage` they
    move with as one link; else `held`: the face ports they are held fast by. `mirrors`: a face port on each plane the whole
    is alike across, where only a piece of it is drawn, with its share of the loads: all that lies on the plane stays on it.
    `slides`: face ports that move only straight out of themselves, as an end held round in a ring that is pressed.
    `preload`: the force each screw among them is tightened to pull with, needed where there are any. `friction`: between
    the parts. `as_one`: groups of them (`[(self.tube, self.lug)]`) that hold each other wherever they touch, neither
    slipping nor parting: glued, soldered, or pinched harder than the load can slip. The screws within a group need not be
    drawn. `gripped`: groups that hold each other only where the screws through their holes press them together, a ring a
    little wider than each head, as bolted sheet and flat bar do; those screws are not drawn either. The swing between each
    sim's states is held by the same `margin` to what the parts bear reversed without end, where one of these says it:
    `surface`, how they are finished ("ground", "machined", "hot_rolled", "as_forged"), which lowers their material's
    `endurance_strength`; or `endurance`, a figure for the parts as finished (`250 * MPa`), shot peened or tested. A screw's
    own is known."""
    line = caller_source()
    asked = joined_parts("solid.strong_ok", parts, moves_with, held, preload, friction, as_one, gripped, line, mirrors, slides)
    endurance = None if endurance is None else require(endurance, "stress", "solid.strong_ok endurance", line)
    if surface is not None and (surface not in SURFACES or endurance is not None):
        raise ModelError(f"solid.strong_ok(surface=) is one of {', '.join(SURFACES)}, given without endurance=, which "
                         f"counts the surface already; got {value_text(surface)}", code="bad-check-args", source=line)
    return moved(StrongOk(**asked, margin=number("solid.strong_ok", margin, "margin", 1.0, line), endurance=endurance,
                          surface=surface, name=name, source=line, function="solid.strong_ok"), runs_at)


KIT = register(Kit(
    name="solid", module=__name__, requires=("mech", "vibration"),
    summary="the stress in solid parts by finite elements: bolted joints, loads from the design's own situations",
    # what a sim gives of a linkage: where its drive stands and how fast it goes (a pin's turn, a slide's travel)
    entities={"linkage": "aicad.kits.solid.kernel.running:linkages"},
    facets=(Facet("pressure", ("port",), "MPa", means="what presses on a face, into it"),
            Facet("force", ("port",), "N", shape="vec3", mapping="conservative",
                  means="the whole push on a face, as (x, y, z)"),
            Facet("turn", ("linkage",), "deg", means="where a linkage driven by a pin stands: its drive's turn"),
            Facet("travel", ("linkage",), "mm", means="where a linkage driven by a slide stands: its drive's travel"),
            Facet("speed", ("linkage",), "rpm", means="how fast a linkage driven by a pin turns"),
            Facet("travel_speed", ("linkage",), "mm/s", means="how fast a linkage driven by a slide goes"),
            Facet(BUCKLING, (KIND,), "1", means="how many times a case's loads its solid parts carry before they buckle, "
                                                "elastic, less what dents take off a thin round wall")),
    plugins=(ModeSolve, BucklingSolve),
    solvers=(Solver(SolidModes, "aicad.kits.solid.kernel.steady_solved:steady_plugin", writes=(MODE,), reads=(),
                    plugins=("solid.modes",), tables=(MODE,), kind=KIND, json_key="solid_modes"),
             Solver(SolidBuckling, "aicad.kits.solid.kernel.steady_solved:steady_plugin", writes=(BUCKLING,), reads=READS,
                    plugins=("solid.buckling",), kind=KIND, json_key="solid_buckling")),
    readers=(Reader("solid.strong_ok", ("pressure[port]", "force[port]", "temperature[part]", "turn[linkage]",
                                        "travel[linkage]", "speed[linkage]", "travel_speed[linkage]"),
                    "every sim's loads on the parts, from which it solves their stress"),),
    codes=(Code("over-stressed", "solid.strong_ok: a part's highest stress is over its yield less the margin"),
           Code("stress-unresolved", "solid.strong_ok: a stress that decides the check grows as the mesh gets finer (a "
                                     "sharp inside corner): it has no value to hold to a limit"),
           Code("not-solved", "solid.strong_ok: a part could not be meshed, or the solve did not settle")),
))

__all__ = ["KIT", "SolidBuckling", "SolidModes", "StrongOk", "buckling", "modes", "strong_ok"]
