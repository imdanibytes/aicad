"""`solid.modes` and `solid.buckling` solved: the parts meshed, their screws tightened, each case's loads put on them (for a
frequency, their own weight), and the lowest natural frequencies or the buckling factor read, on finer and finer meshes
until two in a row agree. How far the figure moves with what the screws of `gripped=` parts really hold is solved on the
first mesh, each ring at its ends (`PressRing.at_ends`). A buckling factor is of a perfect wall: what dents take off it is
read from the shape it buckles in, on the last mesh (`dented`)."""
from dataclasses import dataclass
from functools import partial
from itertools import combinations

import numpy as np

from aicad.analysis.elements import NotSolved
from aicad.analysis.kernel.compose import solved
from aicad.analysis.kernel.mesher import MeshRefused, in_parallel, side_by_side
from aicad.analysis.kernel.part_mesh import view as mesh_view
from aicad.analysis.kernel.stored import identity
from aicad.checks import PASS
from aicad.kernel.measure.base import check_result
from aicad.kits.solid.asked import FIRST
from aicad.kits.solid.bolted import fast, joined, loaded, tighten
from aicad.kits.solid.kernel.dented import dented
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
GRID = 7.0  # the longest block of the first mesh a body buckles on, in mean walls, where its faces allow a regular grid
SPARE = 2  # modes solved past those asked for: two near each other may change places from one mesh to the next


@dataclass(eq=False)
class Buckle(Mode):
    """The buckling factor as one `Mode`: `opposite`, the mirrors it moves opposite ways across, and the `mesh` and the
    load's `stress` on it."""

    opposite: tuple = ()
    mesh: object = None
    stress: np.ndarray = None


def _buckles(asked, model, state, start, ways: list) -> Buckle:
    """The least load that buckles the settled `model`, opposite across any of the mirrors in one of `ways`."""
    held = [fast(model.mesh, asked.held, asked.stops(opposite)) for opposite in ways]
    factor, moves, i = model.first_to_buckle(state, start, held)
    return Buckle(min(factor, FAR), moves=moves, opposite=ways[i], mesh=model.mesh,
                  stress=state.stress - (0.0 if start is None else start.stress))


def _on_a_mesh(asked, share: float, count: int, case, before: list | None) -> list:
    """The figures on a mesh whose elements are `share` of the first's: the `count` lowest `Mode`s, or for no count the
    `Buckle` on `case`'s loads; with their `reach` on the first mesh, where there are none `before`."""
    bodies = asked.bodies if count else [b.at(data) for b, data in zip(asked.bodies, case.data)]
    mesh = side_by_side(in_parallel([partial(b.meshed, share=share, gridded=0.0 if count else GRID) for b in bodies]))
    joint = joined(mesh, bodies, asked.bolted, asked.friction, asked.held, asked.as_one, asked.stops())
    # a joint that slips or opens settles in many steps, each a matrix of its own: too many to factor
    joint.model.direct = not count and all(m.bonded for m in joint.model.contacts)
    start = tighten(joint, bodies, asked.bolted, asked.pulls) if asked.bolted else None
    if count:
        if asked.held:
            start = loaded(joint, [WeightLoad(tuple(local_way(asked.reader.frame, (0.0, 0.0, -1000 * gravity_here()))))], start)

        def read(model):
            return read_shapes(model, *model.modes(count, start))
    else:
        state = loaded(joint, case.loads, start, _heat(mesh, bodies, case.rises))

        planes = range(len(asked.mirrors))
        # every way on the first mesh, then the lowest alone: finer elements take as much off each, and each costs a factor
        ways = [some for n in range(len(planes) + 1) for some in combinations(planes, n)] if before is None else [before[0].opposite]

        def read(model):
            return [_buckles(asked, model, state, start, ways)]
        joint.model.direct = True
    got = read(joint.model)
    if before is None and any(asked.as_one.values()):
        shares = [[1.0] * len(got)]
        for end in (0, 1):
            as_one = {two: rings and tuple(r.at_ends()[end] for r in rings) for two, rings in asked.as_one.items()}
            other = joined(mesh, bodies, asked.bolted, asked.friction, asked.held, as_one, asked.stops())
            shares.append([a.figure / b.figure for a, b in matched(read(joint.regripped(other).model), got)])
        for mode, *each in zip(got, *shares):
            mode.reach = min(each), max(each)
    return got


def _figures(node, decl, asked, case, said) -> tuple:
    """`((rows, words, doubt), origin)`: `(coarse, fine, how far it may still fall, reach, shape in words, the share of it
    that is sure)` of each figure on the last two meshes solved, or no rows and why; and why no limit is shown to hold by
    it, or ""."""
    count = decl.count if isinstance(decl, SolidModes) else 0
    if not count and not case.loads and not any(case.rises):
        return ((), "nothing loads the parts here", ""), ""
    gone = [] if count else [f"{b.name}: {d.name} has no strength there, {d.heat.gone} is the most it is read at"
                             for b, d in zip(asked.bodies, case.data) if d.melted]
    if gone:
        return ((), f"not solved: {'; '.join(gone)}", ""), ""
    first, was, pairs, why = None, None, (), ""
    for coarser, share in zip((np.inf, *SHARES), SHARES):
        try:
            now = _on_a_mesh(asked, share, count + SPARE if count > 1 else count, case, before=first)
        except (MeshRefused, NotSolved) as err:
            if pairs:
                break  # too fine to solve: the two before it stand, and their range says how far they may fall
            was, pairs, why = None, (), f"not solved: {err}"  # one too coarse to stand is no answer, nor a neighbour of the next
            continue
        first = first or now
        pairs = () if was is None else matched(was, now)[:max(count, 1)]
        was = now
        if pairs and all(abs(a.figure - b.figure) <= SETTLED * b.figure for a, b in pairs):
            break
    if not pairs:
        return ((), why, ""), ""
    names = [b.name.removeprefix(f"{node.part.path}.") for b in asked.bodies]
    if count:
        said = ["the parts as built" + (", tightened" if asked.bolted else ""),
                "their own weight on them" if asked.held else "their own weight left out: which way is down turns with them"]
        sure, doubt = 1.0, ""
    else:
        sure, dents, doubt = _sure(decl, asked, now[0])
        said = [*said, dents]
    # a finer mesh is softer: what is left to fall is under what the last one took off, or, where blocks far wider than their
    # wall settle no faster than they shrink, what that comes to in all
    left = 1.0 if count else share / (coarser - share)
    return (tuple((a.figure, b.figure, abs(a.figure - b.figure) * left, one.reach, together(b, names), sure)
                  for (a, b), (one, _) in zip(pairs, matched(first, now))),
            "; ".join(s for s in said if s), doubt), decl.label


def _sure(decl, asked, buckle: Buckle) -> tuple:
    """`(share, words, doubt)`: how much of a perfect wall's load the walls that buckle are sure of, what says so, and what
    nothing published covers."""
    if buckle.figure >= FAR:
        return 1.0, "", ""
    if decl.knockdown is not None:
        return decl.knockdown, f"{decl.knockdown:.3g} of a perfect wall's {buckle.figure:.4g} times, as the design says", ""
    wall, why = dented(asked.bodies, buckle.mesh, buckle.stress, buckle.moves)
    doubt = why and (f"it buckles in {why}: how much its dents and waves take off its {buckle.figure:.4g} times is not known here; "
                     f"say it from tests (solid.buckling(knockdown=0.5))")
    if wall is None:
        return 1.0, "", doubt
    return wall.lowest, (f"a round wall {'with ribs, as stiff as one ' if wall.ribbed else ''}{wall.t:.3g}mm thick at {wall.r:.4g}mm radius: "
                         f"for its dents and waves {wall.lowest:.2f} of a perfect one's {buckle.figure:.4g} times (NASA SP-8007)"), doubt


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
