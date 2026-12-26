"""`solid.modes` and `solid.buckling` solved: the parts meshed, their screws tightened, each case's loads put on them (for
a frequency, their own weight), and the lowest natural frequencies or the buckling factor read, on finer and finer meshes
until two in a row agree. How far the figure moves with what the screws of `gripped=` parts really hold is solved on the
first mesh, each ring at its ends (`PressRing.at_ends`)."""
from functools import partial

import numpy as np

from aicad.analysis.elements import NotSolved
from aicad.analysis.kernel.compose import solved
from aicad.analysis.kernel.mesher import MeshRefused, in_parallel, side_by_side
from aicad.analysis.kernel.part_mesh import view as mesh_view
from aicad.analysis.kernel.stored import identity
from aicad.checks import PASS
from aicad.kernel.measure.base import check_result
from aicad.kits.solid.asked import FIRST
from aicad.kits.solid.bolted import joined, loaded, tighten
from aicad.kits.solid.kernel.running import built_of, local_way, read_joint
from aicad.kits.solid.kernel.study import _heat
from aicad.kits.solid.mode_shapes import Mode, matched, read_shapes, together
from aicad.kits.solid.solid_loads import WeightLoad
from aicad.kits.solid.solving import FAR
from aicad.kits.solid.steady import BUCKLING, MODE, BucklingSolve, SolidModes, ModeSolve
from aicad.kits.vibration import structure_key
from aicad.profile import gravity_here
from aicad.run_context import active_case

# the elements of each mesh, as shares of the first mesh of a stress: a whole body's bend needs none as fine as its walls
SHARES = (2.0, 1.4, 1.0, 0.7)
SETTLED = 0.02  # two meshes' figures this near each other are enough: their difference is the answer's band
SPARE = 2  # modes solved past those asked for: two near each other may change places from one mesh to the next


def _on_a_mesh(asked, share: float, count: int, case, ends: bool) -> list:
    """The figures on a mesh whose elements are `share` of the first's: the `count` lowest `Mode`s, or for no count the
    buckling factor on `case`'s loads, as one with no shape; with their `reach` where `ends` asks for it."""
    mesh = side_by_side(in_parallel([partial(b.meshed, share=share) for b in asked.bodies]))
    joint = joined(mesh, asked.bodies, asked.bolted, asked.friction, asked.held, asked.as_one)
    start = tighten(joint, asked.bodies, asked.bolted, asked.pulls) if asked.bolted else None
    if count:
        if asked.held:
            start = loaded(joint, [WeightLoad(tuple(local_way(asked.reader.frame, (0.0, 0.0, -1000 * gravity_here()))))], start)

        def read(model):
            return read_shapes(model, *model.modes(count, start))
    else:
        state = loaded(joint, case.loads, start, _heat(mesh, asked.bodies, case.rises))

        def read(model):
            return [Mode(float(min(model.buckling(state, start)[0][0], FAR)))]
    got = read(joint.model)
    if ends and any(asked.as_one.values()):
        shares = [[1.0] * len(got)]
        for end in (0, 1):
            as_one = {two: rings and tuple(r.at_ends()[end] for r in rings) for two, rings in asked.as_one.items()}
            other = joined(mesh, asked.bodies, asked.bolted, asked.friction, asked.held, as_one)
            shares.append([a.figure / b.figure for a, b in matched(read(joint.regripped(other).model), got)])
        for mode, *each in zip(got, *shares):
            mode.reach = min(each), max(each)
    return got


def _figures(node, decl, asked, case, said) -> tuple:
    """`((rows, words), origin)`: `(coarse, fine, reach, shape in words)` of each figure on the last two meshes solved, or
    no rows and why."""
    count = decl.count if isinstance(decl, SolidModes) else 0
    if not count and not case.loads and not any(case.rises):
        return ((), "nothing loads the parts here"), ""
    first, was, pairs, why = None, None, (), ""
    for share in SHARES:
        try:
            now = _on_a_mesh(asked, share, count + SPARE if count > 1 else count, case, ends=first is None)
        except (MeshRefused, NotSolved) as err:
            was, pairs, why = None, (), f"not solved: {err}"  # one too coarse to stand is no answer, nor a neighbour of the next
            continue
        first = first or now
        pairs = () if was is None else matched(was, now)[:max(count, 1)]
        was = now
        if pairs and all(abs(a.figure - b.figure) <= SETTLED * b.figure for a, b in pairs):
            break
    if not pairs:
        return ((), why), ""
    names = [b.name.removeprefix(f"{node.part.path}.") for b in asked.bodies]
    if count:
        said = ["the parts as built" + (", tightened" if asked.bolted else ""),
                "their own weight on them" if asked.held else "their own weight left out: which way is down turns with them"]
    return (tuple((a.figure, b.figure, one.reach, together(b, names)) for (a, b), (one, _) in zip(pairs, matched(first, now))),
            "; ".join(said)), decl.label


def steady_plugin(node, decl, profile, backbone) -> ModeSolve | BucklingSolve:
    """`decl`'s plugin, the view it reads added to `backbone`, one for each case, keyed by what it is made from: the
    assembly, the meshes, how `decl` holds and joins the parts, and the case's loads."""
    of_mode, scope = isinstance(decl, SolidModes), node.part.path
    case = None if of_mode else active_case.get()
    view = f"solid_{MODE if of_mode else BUCKLING}:{scope}:{decl.label}" + ("" if case is None else f":{case.label}")
    kept = {}

    def asked() -> tuple:
        if not kept:
            joint = read_joint(node, decl, profile, decl.label)
            kept["asked"] = joint, *((None, []) if of_mode else joint.reader.case("", case))
        return kept["asked"]

    def digest():
        who = identity(node)
        if who is None:
            return None
        meshes = [backbone.digest(mesh_view(backbone, built_of(node, p), (FIRST,))) for p in decl.parts]
        return repr((view, who, meshes, decl.said(), gravity_here(), () if of_mode else asked()[1:]))

    backbone.provide(view, lambda: ({structure_key(scope): _figures(node, decl, *asked())}, {}), digest)
    return (ModeSolve if of_mode else BucklingSolve)(scope, view, decl.source)


def measure_steady(node, decl, call):
    """The figure, as this analysis' own line: a limit judges it."""
    [(facet, got)] = solved(node, decl, call).items()
    key = structure_key(node.part.path)
    if key in got.missing:
        return check_result(node, decl, PASS, got.missing[key])
    value, words = got.values[key], got.assumed[0].value
    if facet == MODE:
        said = "; ".join(f"{i.name} {i.value}" for i in got.assumed[1:]) + f" ({words})"
    else:
        said = f"{facet} {'over ' if value >= FAR else ''}{value:.4g} times the load: {words}"
    return check_result(node, decl, PASS, said, np.round(value, 4).item(), inputs=got.assumed)


__all__ = ["measure_steady", "steady_plugin"]
