"""How much of its strength each part uses as it is pushed (`Bearer.used`), at each step of the way: a metal's yield, or what a
print bears along its layers and across them, which turn with the part as it bends.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

import numpy as np

from aicad.analysis import elements as el
from aicad.kits.overload.meeting import pressed_on
from aicad.kits.solid.bears import crossing
from aicad.kits.solid.peaks import CORNER, Unreadable


@dataclass(frozen=True, eq=False)
class Bearer:
    """What the parts of one mesh bear: of each, its name in `names`, its mean thickness in `walls` (mm), and in `prints` None
    for a metal, whose yield is its `Stuff`'s, or a print's `(MPa along its layers, how many times under it aicad asks for, the
    unit way they stack, the share of it across them)`. `apart`: the nodes whose stress is a sharp corner's, or a held edge's."""

    names: tuple
    walls: tuple
    prints: tuple
    apart: Unreadable

    def used(self, case, shape) -> tuple:
        """`(share, node, share at the worst corner, its words, the share of a print's bare strength)`: the most of what it may
        bear that a part of `case` uses at `shape`, 1 all of it, but for the dents where they press on each other."""
        mesh, share, bare = case.mesh, np.zeros(len(shape.moved)), 0.0
        size = el.von_mises(shape.stress)
        of = np.zeros(len(size), int)
        of[mesh.tets] = mesh.body[:, None]
        dent = pressed_on(mesh, shape.moved, [CORNER * w for w in self.walls]) if len(self.names) > 1 else np.zeros(len(size), bool)
        clear = self.apart.clear & ~dent
        for i, printed in enumerate(self.prints):
            on = of == i
            if printed is None:
                stuff = case.stuff[i]
                share[on] = (size[on] + stuff.modulus * shape.yielded[on]) / stuff.curve[0][0]
                continue
            limit, needs, up, across = printed
            stands = _turned(mesh, shape.moved, np.asarray(up))[on]
            own = np.maximum(size[on], crossing(shape.stress[on], stands) / across) / limit
            share[on] = own * needs
            bare = max(bare, float(own[clear[on]].max(initial=0.0)))
        node = int(np.where(clear, share, -1.0).argmax())
        corners = [(float(share[(self.apart.why == r) & ~dent].max(initial=0.0)), words) for r, (_, words) in enumerate(self.apart.reasons)
                   if "sharp inside corner" in words]
        return float(share[node]), node, *max(corners, default=(0.0, "")), bare


def _turned(mesh, moved: np.ndarray, up: np.ndarray) -> np.ndarray:
    """The unit way (n, 3) that layers drawn square to `up` stand square to at each node, once it has `moved`: as F^-T turns
    it, F how the metal round it is stretched and turned."""
    f = np.eye(3) + np.einsum("mai,mqaj->mqij", moved[mesh.tets], mesh.integrals[0], optimize=True)
    way = np.linalg.solve(np.swapaxes(el.at_nodes(mesh, f.reshape(*f.shape[:2], 9)).reshape(-1, 3, 3), 1, 2),
                          np.broadcast_to(up[:, None], (len(moved), 3, 1)))[..., 0]
    return way / np.linalg.norm(way, axis=1)[:, None]


__all__ = ["Bearer"]
