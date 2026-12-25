"""What every analysis of the solid kit is asked about: parts that touch or are screwed together, how they are held, and
what their screws are tightened to (`Joined`), checked at the line that asks (`joined_parts`)."""
from dataclasses import dataclass

from aicad.analysis.elements import Sizing
from aicad.core.declaration import check_part
from aicad.core.graph import ModelError
from aicad.core.part import Port
from aicad.core.units import Quantity, require, value_text
from aicad.kits.mech.linkage import Linkage

# what a case says that loads the parts, or moves them
READS = ("pressure", "force", "temperature", "turn", "travel", "speed", "travel_speed")
# the first mesh of a part: a solve that needs a finer one makes it from that (`PartMesh.finer`)
FIRST = Sizing(walls=1.0, curvature=1.0)


@dataclass(frozen=True, eq=False, kw_only=True)
class Joined:
    """`parts`, which move with the linkage `moves_with` or are `held` by faces; `preload`, each screw's pull;
    `friction` between them; `as_one`, groups of them that hold each other wherever they touch. Heavy, and solved again
    whenever it is asked."""

    parts: tuple = ()
    moves_with: object = None
    held: tuple = ()
    preload: Quantity | None = None
    friction: float = 0.15
    as_one: tuple = ()
    levels = ("heavy",)
    keyed = False

    def meshes(self) -> tuple:
        return tuple((p, FIRST) for p in self.parts)

    def facet_reads(self) -> tuple:
        return tuple((name, None) for name in READS)


def number(where: str, value, what: str, least: float, line) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not value >= least:
        raise ModelError(f"{where} {what} is a number of {least:g} or more, got {value_text(value)}",
                         code="bad-check-args", source=line)
    return float(value)


def joined_parts(where: str, parts: tuple, moves_with, held, preload, friction, as_one, line) -> dict:
    """`Joined`'s fields as `where` (`solid.strong_ok`) was given them, refused as `bad-check-args` at `line`."""
    if not parts:
        raise ModelError(f"{where} takes the parts it is asked about: {where}(self.arm, held=[self.arm.foot])",
                         code="bad-check-args", source=line)
    parts = tuple(check_part(p, where, line) for p in parts)
    if moves_with is not None and not isinstance(moves_with, Linkage):
        raise ModelError(f"{where}(moves_with=) is a mech.Linkage, got {value_text(moves_with)}",
                         code="bad-check-args", source=line)
    held = tuple(held) if isinstance(held, (list, tuple)) else (held,)
    if not all(isinstance(p, Port) and p.kind == "face" for p in held):
        raise ModelError(f"{where}(held=) is the face ports the parts are held by: held=[self.arm.foot]",
                         code="bad-check-args", source=line)
    if (moves_with is None) != bool(held):
        raise ModelError(f"{where} says how the parts are held: moves_with= the linkage they move with, or held= the "
                         f"faces that stand still, one of them", code="bad-check-args", source=line)
    as_one = tuple(tuple(group) if isinstance(group, (list, tuple)) else (group,) for group in as_one)
    if not all(len(group) > 1 and all(any(p is q for q in parts) for p in group) for group in as_one):
        raise ModelError(f"{where}(as_one=) is groups of its own parts, two or more in each, that hold each other wherever "
                         f"they touch: as_one=[(self.tube, self.lug)]", code="bad-check-args", source=line)
    return {"parts": parts, "moves_with": moves_with, "held": held,
            "preload": None if preload is None else require(preload, "force", f"{where} preload", line),
            "friction": number(where, friction, "friction", 0.0, line), "as_one": as_one}
