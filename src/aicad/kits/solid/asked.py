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
READS = ("pressure", "force", "moved", "temperature", "turn", "travel", "speed", "travel_speed")
# the first mesh of a part: a solve that needs a finer one makes it from that (`PartMesh.finer`)
FIRST = Sizing(walls=1.0, curvature=1.0)


@dataclass(frozen=True, eq=False, kw_only=True)
class Joined:
    """`parts`, which move with the linkage `moves_with` or are `held` by faces; `preload`, each screw's pull;
    `mirrors` and `slides`, the faces cut by a plane they are alike across, and those free to move only straight out;
    `friction` between them; `as_one`, groups of them that hold each other wherever they touch; `gripped`, groups that do
    only where their screws press them together. Heavy, and solved again whenever it is asked."""

    parts: tuple = ()
    moves_with: object = None
    held: tuple = ()
    mirrors: tuple = ()
    slides: tuple = ()
    preload: Quantity | None = None
    friction: float = 0.15
    as_one: tuple = ()
    gripped: tuple = ()
    follows = False  # whether its solve follows a face `moved` by a distance, past the most the part carries
    levels = ("heavy",)
    keyed = False

    def said(self) -> tuple:
        """How it holds and joins the parts, by value: with the assembly as built, all an analysis of it is made from."""
        def paths(groups):
            return tuple(tuple(p.path for p in group) for group in groups)
        return (tuple(p.path for p in self.parts), *(tuple(map(str, on)) for on in (self.held, self.mirrors, self.slides)),
                None if self.moves_with is None else self.moves_with.entity,
                None if self.preload is None else self.preload.value, self.friction, paths(self.as_one), paths(self.gripped))

    def meshes(self) -> tuple:
        return tuple((p, FIRST) for p in self.parts)

    def facet_reads(self) -> tuple:
        return tuple((name, None) for name in READS)


def number(where: str, value, what: str, least: float, line) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not value >= least:
        raise ModelError(f"{where} {what} is a number of {least:g} or more, got {value_text(value)}",
                         code="bad-check-args", source=line)
    return float(value)


def _groups(where: str, name: str, groups, parts: tuple, how: str, line) -> tuple:
    groups = tuple(tuple(group) if isinstance(group, (list, tuple)) else (group,) for group in groups)
    if not all(len(group) > 1 and all(any(p is q for q in parts) for p in group) for group in groups):
        raise ModelError(f"{where}({name}=) is groups of its own parts, two or more in each, that hold each other {how}: "
                         f"{name}=[(self.tube, self.lug)]", code="bad-check-args", source=line)
    return groups


def faces_of_part(where: str, name: str, ports, what: str, line) -> tuple:
    """`ports` as `where(name=)` was given them, one or several, refused where one is no face port."""
    ports = tuple(ports) if isinstance(ports, (list, tuple)) else (ports,)
    if not all(isinstance(p, Port) and p.kind == "face" for p in ports):
        raise ModelError(f"{where}({name}=) is the face ports {what}: {name}=[self.arm.foot]", code="bad-check-args", source=line)
    return ports


def joined_parts(where: str, parts: tuple, moves_with, held, preload, friction, as_one, gripped, line, mirrors=(),
                 slides=()) -> dict:
    """`Joined`'s fields as `where` (`solid.strong_ok`) was given them, refused as `bad-check-args` at `line`."""
    if not parts:
        raise ModelError(f"{where} takes the parts it is asked about: {where}(self.arm, held=[self.arm.foot])",
                         code="bad-check-args", source=line)
    parts = tuple(check_part(p, where, line) for p in parts)
    if moves_with is not None and not isinstance(moves_with, Linkage):
        raise ModelError(f"{where}(moves_with=) is a mech.Linkage, got {value_text(moves_with)}",
                         code="bad-check-args", source=line)
    held = faces_of_part(where, "held", held, "the parts are held by", line)
    mirrors = faces_of_part(where, "mirrors", mirrors, "that lie on a plane the whole is alike across", line)
    slides = faces_of_part(where, "slides", slides, "that move only straight out of themselves", line)
    if (moves_with is None) != bool(held or mirrors or slides):
        raise ModelError(f"{where} says how the parts are held: moves_with= the linkage they move with, or held= the "
                         f"faces that stand still, one of them", code="bad-check-args", source=line)
    as_one = _groups(where, "as_one", as_one, parts, "wherever they touch", line)
    gripped = _groups(where, "gripped", gripped, parts, "where their screws press them together", line)
    return {"parts": parts, "moves_with": moves_with, "held": held, "mirrors": mirrors, "slides": slides,
            "preload": None if preload is None else require(preload, "force", f"{where} preload", line),
            "friction": number(where, friction, "friction", 0.0, line), "as_one": as_one, "gripped": gripped}
