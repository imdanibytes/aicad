"""`feet_ok` (R1 spec §2): a machine's weight shared over its feet, each foot's share against its load window (the
maker's: Sorbothane, Newport, RS PRO; `aicad.parts.foot_data.RATED_FEET`). The kernel measures it
(`aicad.kits.structure.kernel.feet_measured`): the built machine's mass and centre of mass, each `aicad.parts.Foot`'s contact point, the
shares of equal-stiffness feet under a rigid machine. Pure Python."""
from dataclasses import dataclass

from aicad.checks import Declaration, Measured
from aicad.core.graph import ModelError
from aicad.core.part import Assembly
from aicad.core.surroundings import HEAVY
from aicad.core.units import value_text
from aicad.errors import caller_source
from aicad.checks import declares

__all__ = ["FeetOk", "feet_ok"]


@dataclass(frozen=True, eq=False)
class FeetOk(Declaration):
    """`feet_ok(self)`'s declaration: `machine`, the assembly standing on its feet (the checking part)."""

    surrounded_by = (HEAVY,)
    measured_by = Measured("aicad.kits.structure.kernel.feet_measured:run_feet")
    scope = "assembly"

    machine: object = None

    def default_name(self) -> str:
        return "feet_ok"


@declares
def feet_ok(machine, *, name: str | None = None) -> FeetOk:
    """The machine's weight over its feet (the `aicad.parts.Foot`s below it, at any depth, whose bottoms lie on the
    plane it stands on: the lowest foot's, within 0.1mm; a bumper on a lid or a side is no support, named as left
    out): each foot's share, for equal-stiffness feet under a rigid machine (W/n plus the centre of mass's offset
    shared by each foot's lever), within its load window. Over the window fails (a larger foot, or more); under it
    warns `foot-load` (it isolates poorly: Sorbothane's 20 to 30% deflection); a foot with no rating (a 3M Bumpon)
    is refused, naming rated feet; a share below zero fails: the machine tips (its centre of mass outside the feet)
    or rocks on the others (inside them); a part reaching below the feet's plane fails: the machine stands on it.
    Yield it in the machine's own checks(): `yield feet_ok(self)`."""
    source = caller_source()
    if not isinstance(machine, Assembly):
        raise ModelError(f"feet_ok takes the machine standing on its feet, feet_ok(self) in its checks(), got "
                         f"{value_text(machine)}", code="bad-check-args", source=source)
    return FeetOk(machine, name=name, source=source)
