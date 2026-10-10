"""Masses (G2b spec §3): one reckoning for `aicad measure`'s `mass()` and for `mass(part)` and `part.mass` inside
`checks()`. Each body's volume times its own part's material density (`aicad.process.material_of`); a `Tool` has
none, nor anything under it. `run_checks` sets `aicad.checks._MASS` to a `MassReader` of the evaluated tree."""
from aicad.core.graph import ModelError
from aicad.core.part import PartPattern
from aicad.kernel.evaluate import Built
from aicad.kernel.faces import volume_props
from aicad.process import material_of


def nodes(node: Built, *, tools: bool = True):
    """`node` and its descendants, parent first in tree order; with `tools=False` a `Tool` child and its subtree
    are left out (they carry no material)."""
    yield node
    for child in node.children.values():
        if tools or child.part.kind != "tool":
            yield from nodes(child, tools=tools)


def mass_and_centre(tops, profile) -> tuple[float, tuple | None]:
    """The grams and the centre of mass (world, or None with no body) of the bodies under `tops` (evaluated nodes)."""
    total, moment = 0.0, [0.0, 0.0, 0.0]
    for top in tops:
        for n in nodes(top, tools=False):
            if n.body is None or n.part.kind == "tool":
                continue
            props = volume_props(n.body.shape)
            c = props.CentreOfMass()
            grams = props.Mass() / 1000 * material_of(n.part, profile).density.value  # mm³ -> cm³, times g/cm³
            total += grams
            moment = [m + grams * x for m, x in zip(moment, (c.X(), c.Y(), c.Z()))]
    return total, (tuple(m / total for m in moment) if total else None)


class MassReader:
    """`reader(part)`: the grams of `part` (a part or a part pattern) in the evaluated tree `root`."""

    def __init__(self, root: Built, profile):
        self.profile = profile
        self.index = {id(n.part): n for n in nodes(root)}

    def nodes(self, part) -> list:
        if isinstance(part, PartPattern):
            return [n for p in part.instances for n in self.nodes(p)]
        node = self.index.get(id(part))
        if node is None:
            raise ModelError(f"mass({getattr(part, 'path', part)}): not a part of this build", code="bad-check-args")
        return [node]

    def __call__(self, part) -> float:
        return mass_and_centre(self.nodes(part), self.profile)[0]
