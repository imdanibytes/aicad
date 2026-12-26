"""A part, or several bolted together, read from the build as what a stress analysis needs (`read_bodies`): each body's
shape in the frame of the assembly that holds them, its material, the names of its faces, its sharp inside corners, and
the screws that hold them, each found by the connection it makes.

A screw's thread is not modelled: its shank fills the hole it is driven into and is one with it there, so what it
carries is right and the stress in its threads is not read."""
from dataclasses import dataclass, replace

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.GCPnts import GCPnts_AbscissaPoint, GCPnts_UniformAbscissa
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_IN
from OCP.TopExp import TopExp
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap

from aicad.analysis.elements import TetMesh
from aicad.analysis.kernel.mesher import one_body, wall
from aicad.analysis.kernel.part_mesh import part_mesh, stands
from aicad.analysis.kits import material_property
from aicad.core.graph import ModelError
from aicad.kernel.connections import graph
from aicad.kernel.faces import FaceKey, edges_of, faces_of, smooth_edges, solids_of, volume
from aicad.kernel.fillet_heal import concave
from aicad.kernel.history import shapes_of
from aicad.kernel.mass import grams_per_cm3
from aicad.kernel.nondestructive import nd_cut
from aicad.materials import value
from aicad.strength.data import Heated, Printed, core_stiffness, infill_strength
from aicad.kits.solid.asked import FIRST
from aicad.kits.solid.bears import least_endurance
from aicad.kits.solid.peaks import CORNER
from aicad.traits import has
from aicad.process import (is_printed, material_of, mechanical_of, print_direction_of, printer_settings, process_of, processes, project_materials,
                           stated_of)

NEEDS = ("modulus", "yield_strength")
POISSON = 0.3  # where a material gives none: a metal's, 0.27 to 0.34


@dataclass(eq=False)
class SolidBody:
    """One body: `name`, `shape` (one solid, in the holding assembly's frame), `e` and `limit` in MPa (its yield, or
    what a print bears along its layers, both at room temperature), `nu`,
    `expansion` (1/K, or None), `density` in tonne/mm³, `faces` each face's name by number, `corners` its sharp inside
    corners `(points (k, 3), (face, face))`, `wall` its mean thickness (mm); `assumed` what was not given; `endurance` and
    `ultimate` (MPa, or None) what its stress may swing by without end, and its strength; `made` its part's mesh
    (`PartMesh`; None: a body that is no part's own) and `into` the `(turn, shift)` from that part's axes to this frame;
    `fine` points `(x, y, z, size)` round which every mesh of it is as fine as `size` times its `share`; `data` its
    material's figures (`aicad.strength.data`), which know its heat; `layers`, of a print, `(the unit way they stack, the
    share of `limit` it bears across them)`; `least_endurance` what stands for `endurance` where it is None
    (`bears.least_endurance`); `process` how it is made."""

    name: str
    shape: object
    material: str
    e: float
    nu: float
    density: float
    limit: float
    expansion: float | None
    faces: list
    corners: list
    wall: float
    assumed: tuple = ()
    endurance: float | None = None
    ultimate: float | None = None
    made: object = None
    into: tuple = ()
    fine: tuple = ()
    data: Heated | None = None
    layers: tuple = ()
    least_endurance: float = np.inf
    process: str = ""

    def at(self, data: Heated) -> "SolidBody":
        """It as stiff and as strong as its material's figures are at a temperature (`SolidCase.data`)."""
        return replace(self, e=self.e * data.e.value / self.data.e.value, limit=self.limit * data.k_temp.value, data=data)

    def meshed(self, points: tuple = (), share: float = 1.0, gridded: float = 0.0) -> TetMesh:
        """Its mesh in the frame of `shape`, finer at `points`, its elements at most `share` of the first mesh's: the part's
        own (`made`), put there by `into`, or, of a body no part is (a screw cut where its thread sits), one of its own.
        `gridded`: on a regular grid where its faces allow one (`Sizing.gridded`)."""
        points = (*points, *((*p[:3], p[3] * share) for p in self.fine))
        if self.made is None:
            return one_body(self.shape, replace(FIRST, gridded=gridded).finer(points, share))
        turn, shift = self.into
        own = tuple((*map(float, (np.array(p[:3]) - shift) @ turn), p[3]) for p in points)
        got = self.made.on_a_grid(gridded).finer(own, share).el
        return replace(got, points=got.points @ turn.T + shift)


@dataclass(frozen=True)
class Bolted:
    """SolidBody `screw` clamping body `through` to body `into` (numbers): the unit `axis` its shank runs along, the `mouth`
    (a point) where its thread starts, its nominal diameter `d` and `pitch` (mm) and its name."""

    screw: int
    through: int
    into: int
    axis: tuple
    mouth: tuple
    d: float
    pitch: float
    name: str = ""


def _face_names(tagged) -> list:
    """Each face's name, as a part file writes it: the first feature that made it and its role there."""
    out = []
    for face in faces_of(tagged.shape):
        tags = sorted((f"{t.feature}.{t.role}" for t in tagged.table.faces.get(FaceKey(face), ())), key=lambda s: (len(s), s))
        out.append(tags[0] if tags else "")
    return out


def _corners(shape, spacing: float) -> list:
    """`shape`'s sharp inside corners: each a line of points `spacing` apart and the two faces that make it. A linear
    solve's stress has no end there: the finer the mesh, the more."""
    numbers = {FaceKey(f): i for i, f in enumerate(faces_of(shape))}
    edges = edges_of(shape)
    smooth, owners = smooth_edges(shape, edges), AncestorMap()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, owners)
    out = []
    for edge in edges:
        faces = {numbers[FaceKey(TopoDS.Face(f))]: TopoDS.Face(f) for f in shapes_of(owners.FindFromKey(edge))}
        if len(faces) != 2 or smooth.Contains(edge) or not concave(*faces.values(), edge):
            continue
        curve = BRepAdaptor_Curve(edge)
        count = max(3, int(GCPnts_AbscissaPoint.Length_s(curve) / spacing) + 2)
        at = GCPnts_UniformAbscissa(curve, count)
        points = [curve.Value(at.Parameter(i + 1)) for i in range(at.NbPoints())]
        out.append((np.array([(p.X(), p.Y(), p.Z()) for p in points]), tuple(sorted(faces))))
    return out


def _into(built, turn, shift) -> tuple:
    """`(turn, shift)` from the axes of `built` to those of a frame that stands at `turn`, `shift`."""
    own, at = stands(built.placement)
    return turn.T @ own, (at - shift) @ turn


def _holds(shape, point) -> bool:
    return BRepClass3d_SolidClassifier(shape, gp_Pnt(*point), 1e-4).State() == TopAbs_IN


def _class_yield(part) -> float | None:
    """A metric screw's yield by its property class (ISO 898-1: 8.8 is 800MPa at 0.8), else None: its part's own
    material is only what it weighs."""
    try:
        grade = part.spec.form.grade if has(part, "threaded") else ""
    except AttributeError:  # a thread of a kit's own, or a card's screw with no form
        return None
    whole, dot, share = grade.partition(".")
    return int(whole) * 100 * int(share) / 10 if dot and whole.isdigit() and share.isdigit() else None


def _figures(built, profile, endurance: float | None, turn) -> dict:
    """`SolidBody`'s fields of the material of `built`, whose axes `turn` (3, 3) takes to the body's."""
    part = built.part
    named = material_of(part, profile)
    project = project_materials(profile)
    process = process_of(part, profile).value
    _, data = stated_of(part, profile)
    got = {p: value(named.value, p, project=project) for p in (*NEEDS, "poisson", "ultimate_strength")}
    got = {p: None if v is None else v.number for p, v in got.items()}
    layers, assumed = (), []
    if isinstance(data, Printed):
        fused = processes()[process].extruded
        infill = printer_settings(profile).infill if fused else 1.0
        got |= {"modulus": data.e.value * core_stiffness(infill).value,
                "yield_strength": data.s_xy.value * infill_strength(infill).value}
        up = np.asarray(turn) @ np.array(print_direction_of(part, profile).value)
        layers = tuple(map(float, up / np.linalg.norm(up))), min(data.k_across.value, data.z_ratio.value)
        if infill < 1:
            assumed.append(f"{part.path} is drawn solid and printed at {infill:.0%} infill ([fdm] infill): stiffness x"
                           f"{core_stiffness(infill).value:.2g}, strength x{infill_strength(infill).value:.2g} all through it")
    elif is_printed(process) and mechanical_of(part, profile)[1] is None:
        if processes()[process].extruded:
            raise ModelError(f"{part.path}: {named.value} is weaker across its printed layers, and nothing says by how much: give "
                             f"it k_across, across_strength_ratio, across_modulus_ratio, modulus, ultimate_strength and hdt in "
                             f"project.toml's [materials.{named.value}]", path=part.path, code="unknown-material", source=part._source)
        assumed.append(f"{named.value} as strong across its printed layers as along them")
    expansion = material_property("expansion", named.value, profile)
    screw = _class_yield(part)
    got["yield_strength"] = screw or got["yield_strength"]
    endurance = None if screw else endurance
    lacking = [p for p in (*NEEDS, *(("ultimate_strength",) if endurance else ())) if got[p] is None]
    if lacking:
        lines = "\n".join(f"{p} = ..." for p in lacking)
        raise ModelError(f"{part.path}: its material {named.value} has no {' or '.join(lacking)} (MPa); give it in "
                         f"project.toml:\n[materials.{named.value}]\n{lines}", path=part.path, code="unknown-material",
                         source=part._source)
    nu = got["poisson"]
    return {"material": named.value, "process": process, "e": got["modulus"], "limit": got["yield_strength"],
            "nu": POISSON if nu is None else nu, "endurance": endurance, "ultimate": got["ultimate_strength"],
            "density": grams_per_cm3(built, profile) * 1e-9,
            "expansion": None if expansion is None else expansion[0],
            "data": data, "layers": layers,
            "least_endurance": least_endurance(named.value, got["yield_strength"])[0],
            "assumed": (*assumed, *(() if nu is not None else (f"{named.value}'s Poisson's ratio taken as {POISSON}",)))}


def read_bodies(node, parts, profile, frame=None, endurance: float | None = None,
                undrawn: tuple = ()) -> tuple:
    """`(bodies, bolted)`: `parts` (parts of the evaluated assembly `node`; or `node`'s own part alone) as `SolidBody`s in
    the frame of `frame` (an evaluated part: `node` itself unless given), and the screws among them that clamp two
    others. `endurance` (MPa): what those that are no screws bear reversed without end.
    The screws between two parts of one of the groups `undrawn` are left out: they hold each other without them."""
    frame = node if frame is None else frame
    if parts == [node.part]:
        kids, screws = {node.part.name: node}, []
    else:
        g = graph(node)
        kids = {n: k for n, k in g.kids.items() if any(k.part is p for p in parts)}
        missing = [p.path for p in parts if not any(k.part is p for k in kids.values())]
        if missing:
            raise ModelError(f"{missing[0]} is not a part of {node.part.path} with a body", code="bad-check-args")
        whole = [{n for n, k in kids.items() if any(k.part is p for p in group)} for group in undrawn]
        screws = [s for s in g.all_screws if s.a in kids and s.b in kids and not any({s.a, s.b} <= w for w in whole)]
    names = list(kids)
    shapes = {n: solids_of(k.shape)[0] for n, k in kids.items()}
    drawn = []
    for s in screws:
        inside = tuple(p + 0.5 * a for p, a in zip(s.point, s.axis))
        screw = next((n for n in names if n not in (s.a, s.b) and _holds(shapes[n], inside)), None)
        if screw is None:
            raise ModelError(f"the {s.screw} through {kids[s.a].part.path} into {kids[s.b].part.path} is not among the "
                             f"parts: draw it (aicad.parts.Screw) and name it with them", code="bad-check-args")
        cut = solids_of(nd_cut(shapes[screw], shapes[s.b]).Shape())
        shapes[screw] = max(cut, key=volume)
        drawn.append((s, screw))
    back = TopLoc_Location() if frame.placement is None else TopLoc_Location(frame.placement.Inverted())
    placed = {n: shape.Moved(back) for n, shape in shapes.items()}
    cut = {screw for _, screw in drawn}
    turn, shift = stands(frame.placement)
    bodies = []
    for n, k in kids.items():
        one = placed[n]
        faces = [""] * len(faces_of(one)) if n in cut or k.body is None else _face_names(k.body)
        thick = wall(one)
        into = _into(k, turn, shift)
        bodies.append(SolidBody(k.part.path, one, faces=faces, corners=_corners(one, thick * CORNER / 2), wall=thick,
                                made=None if n in cut else part_mesh(k, (FIRST,)), into=into,
                                **_figures(k, profile, endurance, into[0])))
    bolted = []
    for s, screw in drawn:
        mouth = np.array(frame.to_local(s.point))
        axis = np.array(frame.to_local(np.add(s.point, s.axis))) - mouth
        bolted.append(Bolted(names.index(screw), names.index(s.a), names.index(s.b), tuple(axis), tuple(mouth),
                             s.screw.d.value, s.screw.pitch.value, str(s.screw)))
    return bodies, bolted
