"""`solid.modes` and `solid.buckling` solved: the parts meshed, their screws tightened, each case's loads put on them,
and the lowest natural frequency or buckling factor read, on finer and finer meshes until two in a row agree."""
from functools import partial

import numpy as np

from aicad.analysis.kernel.compose import solved
from aicad.checks import PASS
from aicad.kernel.measure.base import check_result
from aicad.kits.solid.bolted import joined, loaded, tighten
from aicad.analysis.elements import NotSolved
from aicad.analysis.kernel.mesher import MeshRefused, in_parallel, side_by_side
from aicad.kits.solid.kernel.running import read_joint
from aicad.kits.solid.kernel.study import _heat
from aicad.kits.solid.solving import FAR
from aicad.kits.solid.steady import BUCKLING, MODE, BucklingSolve, SolidModes, ModeSolve
from aicad.kits.vibration import structure_key
from aicad.run_context import active_case

# the elements of each mesh, as shares of the first mesh of a stress: a whole body's bend needs none as fine as its walls
SHARES = (2.0, 1.4, 1.0, 0.7)
SETTLED = 0.02  # two meshes' figures this near each other are enough: their difference is the answer's band


def _on_a_mesh(asked, share: float, of_mode: bool, case) -> float:
    """The figure on a mesh whose elements are `share` of the first's: the lowest frequency (Hz), or the factor on `case`'s loads."""
    mesh = side_by_side(in_parallel([partial(b.meshed, share=share) for b in asked.bodies]))
    joint = joined(mesh, asked.bodies, asked.bolted, asked.friction, asked.held, asked.as_one)
    start = tighten(joint, asked.bodies, asked.bolted, asked.pulls) if asked.bolted else None
    if of_mode:
        return float(joint.model.modes(1, start)[0][0])
    state = loaded(joint, case.loads, start, _heat(mesh, asked.bodies, case.rises))
    return float(min(joint.model.buckling(state, start)[0][0], FAR))


def _figures(node, decl, profile) -> tuple:
    """`((coarse, fine, words), origin)`: the figure on the last two meshes solved, or None twice and why."""
    of_mode = isinstance(decl, SolidModes)
    asked = read_joint(node, decl, profile, decl.label)
    case, said = (None, []) if of_mode else asked.reader.case("", active_case.get())
    if not of_mode and not case.loads and not any(case.rises):
        return (None, None, "nothing loads the parts here"), ""
    got, why = [], ""
    for share in SHARES:
        try:
            got.append(_on_a_mesh(asked, share, of_mode, case))
        except (MeshRefused, NotSolved) as err:
            got, why = [], f"not solved: {err}"  # one too coarse to stand is no answer, nor a neighbour of the next
        if len(got) > 1 and abs(got[-2] - got[-1]) <= SETTLED * got[-1]:
            break
    if len(got) < 2:
        return (None, None, why), ""
    coarse, fine = got[-2:]
    words = "; ".join(said) or "the parts as built" + (", tightened" if asked.bolted else "")
    return (coarse, fine, words), decl.label


def steady_plugin(node, decl, profile, backbone) -> ModeSolve | BucklingSolve:
    """`decl`'s plugin, the view it reads added to `backbone`, one for each case."""
    facet, scope, case = MODE if isinstance(decl, SolidModes) else BUCKLING, node.part.path, active_case.get()
    view = f"solid_{facet}:{scope}:{decl.label}" + ("" if case is None or facet == MODE else f":{case.label}")
    backbone.provide(view, lambda: ({structure_key(scope): _figures(node, decl, profile)}, {}))
    return (ModeSolve if facet == MODE else BucklingSolve)(scope, view, decl.source)


def measure_steady(node, decl, call):
    """The figure, as this analysis' own line: a limit judges it."""
    [(facet, got)] = solved(node, decl, call).items()
    key = structure_key(node.part.path)
    if key in got.missing:
        return check_result(node, decl, PASS, got.missing[key])
    value, unit = got.values[key], "Hz" if facet == MODE else " times the load"
    more = "over " if facet == BUCKLING and value >= FAR else ""
    return check_result(node, decl, PASS, f"{facet} {more}{value:.4g}{unit}: {got.assumed[0].value}", np.round(value, 4).item(),
                   inputs=got.assumed)


__all__ = ["measure_steady", "steady_plugin"]
