"""`overload.carries_ok` measured: the part and its loads read from the build as `solid.strong_ok` reads them, solved by
CalculiX on two meshes, and what it yields and moves by held to its limits. What the two meshes differ by is each
figure's range, and a figure passes only with all of its range."""
from dataclasses import dataclass

import numpy as np

from aicad.analysis import elements as el
from aicad.analysis.cases import sims_of
from aicad.analysis.elements import NotSolved
from aicad.analysis.kernel.mesher import MeshRefused
from aicad.analysis.program import ProgramError
from aicad.checks import FAIL, PASS, Input
from aicad.core.graph import ModelError
from aicad.core.units import mm
from aicad.kernel.measure.base import check_result
from aicad.kits.overload.ccx_run import OFF, OVER, WORKING, OverloadCase, overloaded
from aicad.kits.solid.kernel.running import DRAWN_AT, built_of, cases_of, read_joint
from aicad.kits.solid.kernel.study import MORE
from aicad.kits.solid.peaks import highest, unread
from aicad.materials import value
from aicad.process import project_materials

SHARES = (1.0, 0.7)  # the elements of the two meshes, as shares of a stress's first: a strain needs the walls' own size


@dataclass(frozen=True)
class Figure:
    """One figure on the finer mesh, `value`, and how far it `moved` from the coarser one; `at` which point (mm)."""

    value: float
    moved: float
    at: tuple

    @property
    def most(self) -> float:
        return self.value + self.moved


@dataclass(frozen=True)
class Overloading:
    """One sim's state solved: the highest plastic `strain` at the margin, the furthest any point `moves` under the load and
    `sets` after it, each a `Figure`; `corners`, the `peaks.Peak`s of strain that cannot be read; the program's `inputs`."""

    name: str
    strain: Figure
    moves: Figure
    sets: Figure
    corners: tuple
    inputs: tuple


def _furthest(mesh, moved: np.ndarray) -> tuple:
    size = np.linalg.norm(moved, axis=1)
    i = int(size.argmax())
    return float(size[i]), tuple(map(float, mesh.points[i]))


def _on_a_mesh(asked, case, decl, share: float) -> tuple:
    """`(strain, moves, sets, corners, the program's inputs)` on one mesh, the first three `(value, place)`."""
    [body] = asked.bodies
    body = body.at(case.data[0])
    mesh = body.meshed(share=share)
    held = np.unique(np.concatenate([mesh.tris[mesh.on(i, (face,))].ravel() for i, face in asked.held]))
    answer = overloaded(OverloadCase(mesh, held, case.loads, body.e, body.nu, decl.curve or ((body.limit, 0.0),),
                                     decl.margin, case.rises[0], body.expansion or 0.0))
    got = answer.value
    strain = np.maximum(el.at_nodes(mesh, got[OVER if OVER in got else WORKING].strain[..., None])[:, 0], 0.0)
    [peak], corners = highest(mesh, asked.bodies, strain, unread(mesh, asked.bodies, None, asked.held), "")
    return ((peak.reading.value, peak.reading.at), _furthest(mesh, got[WORKING].moved), _furthest(mesh, got[OFF].moved),
            tuple(corners), answer.inputs)


def _overloading(asked, case, decl) -> Overloading:
    coarse, fine = (_on_a_mesh(asked, case, decl, share) for share in SHARES)
    figures = [Figure(b[0], abs(b[0] - a[0]), b[1]) for a, b in zip(coarse[:3], fine[:3])]
    return Overloading(case.name, *figures, *fine[3:])


def _bears(decl, body, profile) -> None:
    """Refuses a `strain=` the metal breaks before."""
    breaks = value(body.material, "elongation", project=project_materials(profile))
    if breaks is not None and decl.strain * 100 > breaks.number:
        raise ModelError(f"{decl.label}: {body.material} breaks at {breaks.number:g}%: strain={decl.strain:g} is more than it "
                         f"bears", code="bad-check-args", source=decl.source)


def measure_carries(node, decl, call):
    asked = read_joint(node, decl, call.profile, "overload.carries_ok")
    [body] = asked.bodies
    _bears(decl, body, call.profile)
    if body.layers:
        raise ModelError(f"{decl.label}: {body.name} is printed, and how a print yields across its layers is not known: hold it "
                         f"under its strength with solid.strong_ok", code="bad-check-args", source=decl.source)
    running = cases_of(asked.reader, sims_of(node.part))
    for case in running.cases:
        [data] = case.data
        if data.melted:
            return check_result(node, decl, FAIL, f"\"{case.name}\": {body.material} has no strength at {body.name}'s "
                                f"{case.rises[0] + DRAWN_AT:g}°C: its figures hold to {data.heat.gone}", code="over-strained")
    if not any(case.loads or any(case.rises) for case in running.cases):
        raise ModelError(f"{decl.label}: no sim of {node.part.path} loads {body.name}: say what pushes on it, Sim(\"dropped\", "
                         f"given(self.hook.eye, force=(0 * N, 0 * N, -9000 * N)))", code="bad-check-args", source=decl.source)
    found = []
    for case in running.cases:
        try:
            found.append(_overloading(asked, case, decl))
        except (MeshRefused, NotSolved) as err:
            return check_result(node, decl, FAIL, f"\"{case.name}\" is not solved: {err}", code="not-solved")
        except ProgramError as err:
            raise ProgramError(f"\"{case.name}\": {err}", code=err.code, source=decl.source, path=body.name) from None
    return _verdict(node, decl, call, body, running, found)


def _verdict(node, decl, call, body, running, found: list):
    def worst(of) -> Overloading:
        return max(found, key=lambda o: of(o).most)

    strained, moving, setting = (worst(of) for of in (lambda o: o.strain, lambda o: o.moves, lambda o: o.sets))
    s, m, t = strained.strain, moving.moves, setting.sets
    said = (f"yields by up to {s.value:.2%} at {decl.margin:g} times \"{strained.name}\"; moves {m.value:.3g}mm under "
            f"\"{moving.name}\" itself, {round(t.value, 4):.2g}mm of it left after \"{setting.name}\"")
    hardens = (Input("curve", ", ".join(f"{a:g}MPa at {e:g}" for a, e in decl.curve), "declared", "curve=") if decl.curve else
               Input("curve", f"{body.limit:g}MPa and no more, however far it yields", "assumed",
                     f"{body.material}'s yield_strength: metals harden, so it carries at least this"))
    inputs = (*(Input(f"loads: {k}", "; ".join(v) or "none", "derived", "this assembly's sims() and the build")
                for k, v in running.said.items()),
              hardens, *(Input("assumed", a, "assumed", "aicad") for a in body.assumed),
              Input("range", f"strain {s.moved:.2%}, movement {m.moved:.2g}mm, set {round(t.moved, 4):.2g}mm", "derived",
                    "how far each moved from one mesh to a finer one"),
              *strained.inputs)
    built = built_of(node, decl.parts[0].owner)

    def result(status, words, figure, measured, limit, code=None):
        return check_result(node, decl, status, words, measured, limit, code=code, inputs=inputs,
                       location=built.to_world(figure.at))

    def reads(words, value_, limit, code):
        return result(FAIL, words, s, value_, limit, code)

    if s.value > decl.strain:
        return reads(f"{said}: over the {decl.strain:.2%} it may. Make it thicker where it yields, or its load smaller",
                     round(s.value, 5), decl.strain, "over-strained")
    corners = [(o.name, c) for o in found for c in o.corners
               if "sharp inside corner" in c.reading.why and c.reading.value * MORE > decl.strain]
    if corners:
        name, c = max(corners, key=lambda pair: pair[1].reading.value)
        return reads(f"{said}; but {c.reading.why} yields by {c.reading.value:.2%} at \"{name}\" and more on any finer "
                     f"mesh: a sharp corner has no highest strain. Draw its fillet", round(s.value, 5), decl.strain,
                     "strain-unresolved")
    if s.most > decl.strain:
        return reads(f"{said}; that moved by {s.moved:.2%} from one mesh to a finer one, too much to be sure of the "
                     f"{decl.strain:.2%} it may", round(s.value, 5), decl.strain, "strain-unresolved")
    for figure, limit, words in ((m, decl.moves, "it may move"), (t, decl.sets, "it may stay out by")):
        if limit is not None and figure.most > limit.value:
            return result(FAIL, f"{said}: {figure.most:.3g}mm with its range, over the {limit.value:g}mm {words}", figure,
                          figure.value * mm, limit, "moves-too-far")
    return result(PASS, f"{said}, within {decl.strain:.2%}", s, round(s.value, 5), decl.strain)


__all__ = ["Figure", "Overloading", "measure_carries"]
