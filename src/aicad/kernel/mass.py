"""Masses inside `checks()` (G2b spec §3): `run_checks` sets `aicad.checks._MASS` to a reader of the evaluated tree, so
`mass(part)` and `part.mass` read each body's volume times its own material's density, as `aicad measure`'s
`mass()` does (a `Tool` has none)."""
from aicad.core.graph import ModelError
from aicad.core.part import PartPattern
from aicad.kernel.evaluate import Built
from aicad.kernel.faces import volume_props
from aicad.process import material_of


def _walk(node: Built):
    yield node
    for child in node.children.values():
        yield from _walk(child)


def mass_and_centre(nodes, profile) -> tuple[float, tuple | None]:
    """The grams and the centre of mass (world) of the bodies under `nodes`."""
    total, moment = 0.0, [0.0, 0.0, 0.0]
    for top in nodes:
        for n in _walk(top):
            if n.body is None or n.part.kind == "tool":
                continue
            props = volume_props(n.body.shape)
            c = props.CentreOfMass()
            vol, centre = props.Mass(), (c.X(), c.Y(), c.Z())
            grams = vol / 1000 * material_of(n.part, profile).density.value
            total += grams
            moment = [m + grams * c for m, c in zip(moment, centre)]
    return total, (tuple(m / total for m in moment) if total else None)


class MassReader:
    """`reader(part)`: the grams of `part` (a part or a part pattern) in the evaluated tree `root`."""

    def __init__(self, root: Built, profile):
        self.profile = profile
        self.index = {id(n.part): n for n in _walk(root)}

    def nodes(self, part) -> list:
        if isinstance(part, PartPattern):
            return [n for p in part.instances for n in self.nodes(p)]
        node = self.index.get(id(part))
        if node is None:
            raise ModelError(f"mass({getattr(part, 'path', part)}): not a part of this build", code="bad-check-args")
        return [node]

    def __call__(self, part) -> float:
        return mass_and_centre(self.nodes(part), self.profile)[0]
