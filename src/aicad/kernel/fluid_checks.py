"""The fluid kit's checks, measured (`aicad.kits.fluid.passages`): the chambers of a placed assembly and the walls
round them.

The chambers: a box 3mm round every placed body and each opening's closing disc (from `INSET` inside the opening to
`CAP` outside it, so it closes a mouth on a curved face too), less all of them in one boolean (OCCT's
general fuse takes the overlapping tools: the O-rings squeezed into their grooves and bores); each solid of the result
is a chamber, the one holding the box's corner the outside air. A point is in the chamber whose solid classifies it in.
A part moved by `moved=` is moved first, its body as placed shifted in the world (the checking assembly's axes turned
into the world's).

The walls: a spot on a part's face (a 3 x 3 grid of each face's parameters) is wetted when a point just off it, along
its outward normal, lies in an opening's chamber. From each wetted spot a ray runs into the part along the inward
normal to where it comes out; where the part's far side there is the outside air, that is a pressure wall t thick. A
face turned about an axis, the ray radial, is read as a thick cylinder of bore radius r_i (the spot's distance from
the axis): sigma = p (r_o^2 + r_i^2) / (r_o^2 - r_i^2), r_o = r_i + t (Lamé). Anything else as a round plate clamped
at its edge, a its radius (the face's centroid to its box's corners over sqrt 2): sigma = 0.75 p (a/t)^2 (Roark).
Each part's worst spot is held against its material's yield over the safety."""
import math

from OCP.Bnd import Bnd_Box
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.collections import List_TopoDS_Shape as TopTools_ListOfShape
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_SurfaceOfRevolution
from OCP.gp import gp_Ax2, gp_Dir, gp_Lin, gp_Pnt, gp_Pnt2d, gp_Trsf, gp_Vec
from OCP.GProp import GProp_GProps
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.TopAbs import TopAbs_IN, TopAbs_REVERSED
from OCP.TopLoc import TopLoc_Location

from aicad.checks import FAIL, PASS, CheckResult
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.faces import faces_of, solids_of
from aicad.kernel.measure.base import _local_text, _placed_bodies, _result
from aicad.kernel.units import resolve
from aicad.kits.fluid.passages import CAP, INSET, PROBE
from aicad.process import mechanical_of
from aicad.profile import active_profile
from aicad.traits import has

MARGIN = 3.0  # mm round the bodies: the outside air's box
OFF = 0.02  # mm off a face, along its outward normal, where its wetting is read: inside a 0.05mm sliding gap
SPOTS = 3  # spots a side on each face's parameter grid
_CACHE: dict = {}


class Chambers:
    """The chambers of `node` as placed (`moved` applied): `solids`, the outside's index `outside`, the bodies
    `bodies` ((built, shape) as moved) and `where(point)`, the index of the chamber holding a point (None: in
    material)."""

    def __init__(self, node: Built, openings, moved):
        self.node = node
        shifts = {}
        for part, vector in moved:
            for b in _all(resolve(node, part, None, named=False)):
                shifts[id(b)] = vector
        self.bodies = []
        for built, body in _placed_bodies(node):
            shape = body.shape
            vector = shifts.get(id(built))
            if vector is not None:
                shape = shape.Moved(TopLoc_Location(_shift(node, vector)))
            self.bodies.append((built, shape))
        self.probes = {}
        caps = []
        for o in openings:
            frame = port_frame(node, o.port).frame
            origin, n = frame.origin, frame.n
            start = tuple(p - INSET * c for p, c in zip(origin, n))
            axis = gp_Ax2(gp_Pnt(*start), gp_Dir(*n))
            caps.append(BRepPrimAPI_MakeCylinder(axis, o.d.value / 2, INSET + CAP).Shape())
            self.probes[o.name] = tuple(p - (INSET + PROBE) * c for p, c in zip(origin, n))
        box = Bnd_Box()
        for _, shape in self.bodies:
            BRepBndLib.Add_s(shape, box)
        (x0, y0, z0), (x1, y1, z1) = ((c.X(), c.Y(), c.Z()) for c in (box.CornerMin(), box.CornerMax()))
        lo = (x0 - MARGIN, y0 - MARGIN, z0 - MARGIN)
        air = BRepPrimAPI_MakeBox(gp_Pnt(*lo), gp_Pnt(x1 + MARGIN, y1 + MARGIN, z1 + MARGIN)).Shape()
        args, tools = TopTools_ListOfShape(), TopTools_ListOfShape()
        args.Append(air)
        for shape in [s for _, s in self.bodies] + caps:
            tools.Append(shape)
        cut = BRepAlgoAPI_Cut()
        cut.SetArguments(args)
        cut.SetTools(tools)
        cut.SetRunParallel(True)
        cut.Build()
        if not cut.IsDone():
            raise RuntimeError("the chambers' boolean failed")
        self.solids = solids_of(cut.Shape())
        corner = tuple(c + 0.01 for c in lo)
        self.outside = self.where(corner)
        self._volumes = {}

    def where(self, point) -> int | None:
        p = gp_Pnt(*point)
        for i, solid in enumerate(self.solids):
            if BRepClass3d_SolidClassifier(solid, p, 1e-7).State() == TopAbs_IN:
                return i
        return None

    def volume(self, i: int) -> float:
        if i not in self._volumes:
            props = GProp_GProps()
            BRepGProp.VolumeProperties_s(self.solids[i], props)
            self._volumes[i] = props.Mass()
        return self._volumes[i]


def _all(node: Built):
    yield node
    for c in node.children.values():
        yield from _all(c)


def _shift(node: Built, vector) -> gp_Trsf:
    """A translation by `vector` given in `node`'s own axes, in the world."""
    v = gp_Vec(*vector)
    if node.placement is not None:
        v = v.Transformed(node.placement)
    t = gp_Trsf()
    t.SetTranslation(v)
    return t


def chambers(node: Built, openings, moved) -> Chambers:
    """The chambers of `node` for these openings and shifts, kept for the run's other checks of the same."""
    key = (id(node), tuple((o.name, id(o.port), o.d.value) for o in openings),
           tuple((id(p), v) for p, v in moved))
    found = _CACHE.get(key)
    if found is not None and found.node is node:
        return found
    if len(_CACHE) > 8:
        _CACHE.clear()
    found = _CACHE[key] = Chambers(node, openings, moved)
    return found


def _name(node: Built, built: Built) -> str:
    path, root = built.part.path, node.part.path
    return path[len(root) + 1:] if path.startswith(root + ".") else path


def _chamber_parts(node: Built, ch: Chambers, i: int) -> list[str]:
    """The parts whose bodies touch chamber `i`, by name."""
    solid = ch.solids[i]
    out = []
    for built, shape in ch.bodies:
        d = BRepExtrema_DistShapeShape(solid, shape)
        if d.IsDone() and d.Value() < 1e-4:
            name = _name(node, built)
            if name not in out:
                out.append(name)
    return out


def run_passages(node: Built, decl, call) -> CheckResult:
    ch = chambers(node, decl.openings, decl.moved)
    at = {name: ch.where(p) for name, p in ch.probes.items()}
    faults, said = [], []
    for name, i in at.items():
        if i is None:
            faults.append(f"opening {name} is blocked: 0.3mm inside it is material, not a chamber")
        elif i == ch.outside:
            faults.append(f"opening {name}'s chamber reaches the outside air: a gap no seal closes (or a vent) "
                          f"joins them")
    for group in decl.joined:
        rooms = {at[n] for n in group}
        if len(rooms) > 1 or None in rooms:
            faults.append(f"{' and '.join(group)} do not share a chamber: no passage joins them")
    for a, b in decl.apart:
        if at[a] is not None and at[a] == at[b]:
            faults.append(f"{a} and {b} share a chamber: the passage between them is open")
    for vent in decl.vents:
        frame = port_frame(node, vent).frame
        i = ch.where(tuple(frame.origin))
        if i != ch.outside:
            why = "in material" if i is None else "its chamber is sealed"
            faults.append(f"vent {vent} does not reach the outside air ({why})")
        else:
            said.append(f"vent {vent} reaches the outside air")
    rooms = []
    for i in sorted({i for i in at.values() if i is not None and i != ch.outside}):
        names = [n for n, j in at.items() if j == i]
        wetted = ", ".join(_chamber_parts(node, ch, i))
        rooms.append(f"{' and '.join(names)}: {ch.volume(i) / 1000:.2f}cm³, wetting {wetted}")
    summary = "; ".join(rooms) or "no sealed chamber holds an opening"
    moved = (" (moved: " + ", ".join(f"{_name(node, resolve(node, p, None, named=False))} by "
                                       f"({', '.join(f'{x:g}' for x in v)})mm" for p, v in decl.moved) + ")"
             if decl.moved else "")
    extra = ("; " + "; ".join(said)) if said else ""
    if faults:
        return _result(node, decl, FAIL, f"{decl.label}: {'; '.join(faults)}{moved}. Chambers: {summary}")
    pockets = len(ch.solids) - 1 - len(rooms)
    others = f"; {pockets} other sealed pocket(s) (behind seals, in grooves)" if pockets else ""
    return _result(node, decl, PASS, f"{decl.label}: sealed; {summary}{others}{extra}{moved}", len(rooms), None)


def _spots(face, n: int = SPOTS):
    """Points on `face` with its outward normal at each: an n x n grid of its parameter range, kept where the face's
    classifier puts them on it."""
    surf = BRepAdaptor_Surface(face)
    u0, u1, v0, v1 = surf.FirstUParameter(), surf.LastUParameter(), surf.FirstVParameter(), surf.LastVParameter()
    reverse = face.Orientation() == TopAbs_REVERSED
    out = []
    for a in range(n):
        for b in range(n):
            u = u0 + (u1 - u0) * (a + 0.5) / n
            v = v0 + (v1 - v0) * (b + 0.5) / n
            if BRepClass_FaceClassifier(face, gp_Pnt2d(u, v), 1e-6).State() != TopAbs_IN:
                continue
            props = BRepLProp_SLProps(surf, u, v, 1, 1e-6)
            if not props.IsNormalDefined():
                continue
            p, nn = props.Value(), props.Normal()
            if reverse:
                nn.Reverse()
            out.append(((p.X(), p.Y(), p.Z()), (nn.X(), nn.Y(), nn.Z())))
    return out


def _axis_radius(face, point) -> float | None:
    """The radius at `point` of a face turned about an axis (a cylinder, a cone, a surface of revolution): its
    distance from that axis; None for any other face."""
    surf = BRepAdaptor_Surface(face)
    kind = surf.GetType()
    if kind == GeomAbs_Cylinder:
        axis = surf.Cylinder().Axis()
    elif kind == GeomAbs_Cone:
        axis = surf.Cone().Axis()
    elif kind == GeomAbs_SurfaceOfRevolution:
        axis = surf.AxeOfRevolution()
    else:
        return None
    return gp_Lin(axis).Distance(gp_Pnt(*point))


def _plate_radius(face) -> float:
    """A flat wetted face read as a clamped round plate: the largest distance from its centroid to its boundary."""
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    c = props.CentreOfMass()
    box = Bnd_Box()
    BRepBndLib.Add_s(face, box)
    lo, hi = box.CornerMin(), box.CornerMax()
    return max(math.dist((c.X(), c.Y(), c.Z()), (x, y, z)) for x in (lo.X(), hi.X()) for y in (lo.Y(), hi.Y())
               for z in (lo.Z(), hi.Z())) / math.sqrt(2)


class _Classifiers:
    """A solid classifier per chamber, made once (each `Perform` reuses its solid's set-up), with its box."""

    def __init__(self, ch: Chambers):
        self.ch = ch
        self.made = {}

    def inside(self, i: int, point) -> bool:
        if i not in self.made:
            solid = self.ch.solids[i]
            box = Bnd_Box()
            BRepBndLib.Add_s(solid, box)
            self.made[i] = (BRepClass3d_SolidClassifier(solid), box)
        c, box = self.made[i]
        p = gp_Pnt(*point)
        if box.IsOut(p):
            return False
        c.Perform(p, 1e-7)
        return c.State() == TopAbs_IN


def _walls_of(ch: Chambers, cls: _Classifiers, shape, wet: set, p: float):
    """Each wetted spot of `shape` whose wall, along its inward normal, comes out in the outside air: `(stress,
    thickness, point, how)`, the hoop stress of a thick cylinder at a face turned about an axis, else a clamped round
    plate's bending stress, 0.75 p (a/t)^2."""
    rays = IntCurvesFace_ShapeIntersector()
    rays.Load(shape, 1e-6)
    out = []
    for face in faces_of(shape):
        spots = _spots(face)
        hits = [(pt, n) for pt, n in spots
                if any(cls.inside(i, tuple(x + OFF * c for x, c in zip(pt, n))) for i in wet)]
        if not hits:
            continue
        for pt, n in hits:
            line = gp_Lin(gp_Pnt(*pt), gp_Dir(*(-c for c in n)))
            rays.Perform(line, 1e-3, 1e4)
            if not rays.IsDone() or rays.NbPnt() == 0:
                continue
            k = min(range(1, rays.NbPnt() + 1), key=rays.WParameter)
            t = rays.WParameter(k)
            q = rays.Pnt(k)
            beyond = (q.X() - OFF * n[0], q.Y() - OFF * n[1], q.Z() - OFF * n[2])
            if not cls.inside(ch.outside, beyond):
                continue
            r_i = _axis_radius(face, pt)
            if r_i is not None and r_i > 1e-6 and abs(sum(a * b for a, b in zip(n, _radial(face, pt)))) > 0.7:
                r_o = r_i + t
                sigma, how = p * (r_o ** 2 + r_i ** 2) / (r_o ** 2 - r_i ** 2), f"a cylinder of bore r {r_i:.1f}mm"
            else:
                a = _plate_radius(face)
                sigma, how = 0.75 * p * (a / t) ** 2, f"a clamped plate {2 * a:.1f}mm across"
            out.append((sigma, t, pt, how))
    return out


def _radial(face, point):
    """The unit direction from a turned face's axis out to `point` (for telling a bore's radial wall from an end)."""
    surf = BRepAdaptor_Surface(face)
    kind = surf.GetType()
    axis = (surf.Cylinder().Axis() if kind == GeomAbs_Cylinder else surf.Cone().Axis() if kind == GeomAbs_Cone
            else surf.AxeOfRevolution())
    o, d = axis.Location(), axis.Direction()
    v = [point[0] - o.X(), point[1] - o.Y(), point[2] - o.Z()]
    along = v[0] * d.X() + v[1] * d.Y() + v[2] * d.Z()
    r = [v[0] - along * d.X(), v[1] - along * d.Y(), v[2] - along * d.Z()]
    size = math.sqrt(sum(c * c for c in r)) or 1.0
    return [c / size for c in r]


def run_walls(node: Built, decl, call) -> CheckResult:
    ch = chambers(node, decl.openings, decl.moved)
    wet = {i for i in (ch.where(p) for p in ch.probes.values()) if i is not None and i != ch.outside}
    if not wet:
        return _result(node, decl, FAIL, f"{decl.label}: no opening's chamber is sealed: run passages() first")
    p = decl.pressure.value
    profile = active_profile()
    cls = _Classifiers(ch)
    rows, worst, faults = [], None, []
    for built, shape in ch.bodies:
        if has(built.part, "seal", "spring"):
            continue
        name, metal = mechanical_of(built.part, profile)
        if metal is None or not hasattr(metal, "yield_"):
            continue
        walls = _walls_of(ch, cls, shape, wet, p)
        if not walls:
            continue
        sigma, t, point, how = max(walls)
        part = _name(node, built)
        allow = metal.yield_.value / decl.safety
        rows.append(f"{part} {t:.2f}mm at {_local_text(node, point)} ({how}): {sigma:.1f}MPa against {allow:.0f}MPa "
                    f"({name} {metal.yield_.value:g}MPa / {decl.safety:g})")
        if sigma > allow:
            faults.append(f"{part}'s wall is {t:.2f}mm at {_local_text(node, point)} ({how}): {sigma:.1f}MPa at "
                          f"{p * 10:g}bar, over its {allow:.0f}MPa ({name} yield / {decl.safety:g}): a thicker wall")
        ratio = sigma / allow
        if worst is None or ratio > worst[0]:
            worst = (ratio, point)
    if not rows:
        return _result(node, decl, FAIL, f"{decl.label}: no metal part both wetted and in the air")
    text = "; ".join(rows)
    if faults:
        return _result(node, decl, FAIL, f"{decl.label}: {'; '.join(faults)}. All: {text}", location=worst[1])
    return _result(node, decl, PASS, f"{decl.label}: {text}", f"{worst[0]:.2f}", "<= 1 (stress over allowable)",
                   location=worst[1])
