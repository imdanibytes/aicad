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
normal to where it comes out; where the part's far side there is the outside air, that is a pressure wall t thick.
Where it comes out on an outside thread of the part's own under the part that thread mates with (a joint, its far
side loaded), the wall runs to the thread's root; a tapped bore there, or a wall that is not turned, is named as not
read. A face turned about an axis, the ray radial, is read as a thick cylinder of bore radius r_i (the spot's
distance from the axis): sigma = p (r_o^2 + r_i^2) / (r_o^2 - r_i^2), r_o = r_i + t (Lamé). Anything else as a plate clamped
at its edge (`aicad.kits.fluid.pressure_plates`, Roark): a round face by its radius, any other by the least rectangle round it.
Each part's worst spot is held against its material's yield over the safety.

With `cycles=`, each spot is also read for fatigue (`aicad.kits.fluid.wall_notches`): its stress, Kt 1, or 3 where a drilled
port pierces the wall (a turned face meeting a cylinder whose axis crosses its own; a flat face with an inner wire off
its centre or bounding an off-axis hole: a concentric bore through an end wall is not a port); and where a thread's
root bounds the wall, the wall to that root (an outside thread the ray comes out on, free or mated: its minor radius;
a wetted tapped bore: its major one) read twice, its hoop stress at the bore (Kt 1: the groove runs along it) and the
joint's end load over the root's annulus, p r_s^2 / (r_o^2 - r_i^2), times the root's Kt, r_s the part's largest
wetted radius (the seal's, as `fluid.thread_holds_ok` takes it, on a turned part). Every outside thread of a wetted part
under its mating part that no wall's ray reached (a joint whose bore is behind a seal) is read the same way, from the
bore under it, the end load inside the larger of r_s and that bore. A thread is a
face tagged by a `Thread` or a tapped `Holes` feature. Each part's least Goodman safety is held against the declared
one; a metal with no endurance figure fails, naming the ones aicad has."""
import math

from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.BRepTools import BRepTools
from OCP.collections import (
    IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap,
)
from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap
from OCP.GeomAbs import (
    GeomAbs_Circle,
    GeomAbs_Cone,
    GeomAbs_Cylinder,
    GeomAbs_Plane,
    GeomAbs_SurfaceOfRevolution,
)
from OCP.gp import gp_Ax2, gp_Dir, gp_Lin, gp_Pnt, gp_Pnt2d, gp_Trsf, gp_Vec
from OCP.GProp import GProp_GProps
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_IN, TopAbs_REVERSED, TopAbs_WIRE
from OCP.TopExp import TopExp, TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Compound

from aicad.analysis.kernel.backbone_reader import material_at
from aicad.checks import FAIL, PASS, CheckResult
from aicad.kernel.evaluate import Built, port_frame
from aicad.core.vec import calipers, dot, face_axes
from aicad.kernel.explain import boundary_points
from aicad.kernel.faces import FaceKey, edges_of, faces_of, solids_of
from aicad.kernel.history import shapes_of
from aicad.kernel.measure.base import local_text, placed_bodies, check_result
from aicad.kernel.nondestructive import nd_cut
from aicad.kernel.units import resolve
from aicad.kits.fluid import pressure_plates
from aicad.kits.fluid.wall_notches import PETERSON, PORT_KT, thread_kt
from aicad.kits.fluid.passages import CAP, INSET, PROBE, chambers_key
from aicad.profile import active_profile
from aicad.structure import fatigue
from aicad.traits import has
from aicad.core.graph import walk as _all

MARGIN = 3.0  # mm round the bodies: the outside air's box
OFF = 0.02  # mm off a face, along its outward normal, where its wetting is read: inside a 0.05mm sliding gap
SPOTS = 3  # spots a side on each face's parameter grid
CONCENTRIC = 1e-3  # mm: an inner wire's centre this near its face's outer one's is a turned bore, not a port
_CACHE: dict = {}


class Chambers:
    """The chambers of `node` as placed (`moved` applied): `solids`, the outside's index `outside`, the bodies
    `bodies` ((built, shape) as moved) and `where(point)`, the index of the chamber holding a point (None: in
    material)."""

    def __init__(self, node: Built, openings, moved):
        self.node = node
        self.bodies = placed(node, moved)
        self.probes = probes(node, openings)
        caps = []
        for o in openings:
            frame = port_frame(node, o.port).frame
            origin, n = frame.origin, frame.n
            start = tuple(p - INSET * c for p, c in zip(origin, n))
            axis = gp_Ax2(gp_Pnt(*start), gp_Dir(*n))
            caps.append(BRepPrimAPI_MakeCylinder(axis, o.d.value / 2, INSET + CAP).Shape())
        box = Bnd_Box()
        for shape in [*(s for _, s in self.bodies), *caps]:
            BRepBndLib.Add_s(shape, box)
        (x0, y0, z0), (x1, y1, z1) = ((c.X(), c.Y(), c.Z()) for c in (box.CornerMin(), box.CornerMax()))
        lo = (x0 - MARGIN, y0 - MARGIN, z0 - MARGIN)
        air = BRepPrimAPI_MakeBox(gp_Pnt(*lo), gp_Pnt(x1 + MARGIN, y1 + MARGIN, z1 + MARGIN)).Shape()
        self.solids = solids_of(nd_cut(air, *(s for _, s in self.bodies), *caps, parallel=True).Shape())
        self.caps = caps
        self.box = (lo, (x1 + MARGIN, y1 + MARGIN, z1 + MARGIN))
        self.boxes = [_bounds(shape) for _, shape in self.bodies]  # each body's, a lower bound on its distances
        self.parts = {}  # chamber -> the parts touching it (`_chamber_parts`), read once
        corner = tuple(c + 0.01 for c in lo)
        self.outside = self.where(corner)
        self._volumes = {}
        self.leaks = {}  # (chamber, opening) -> the first check's trace of its way out: (label, words, path, at, named)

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


def placed(node: Built, moved) -> list:
    """`(built, shape)` of every placed body below `node`, the parts of `moved` (a declaration's `(part, vector)`s)
    shifted by their vector in `node`'s axes."""
    shifts = {}
    for part, vector in moved:
        for b in _all(resolve(node, part, None, named=False)):
            shifts[id(b)] = vector
    out = []
    for built, body in placed_bodies(node):
        shape = body.shape
        vector = shifts.get(id(built))
        if vector is not None:
            shape = shape.Moved(TopLoc_Location(_shift(node, vector)))
        out.append((built, shape))
    return out


def probes(node: Built, openings) -> dict:
    """Each opening's probe point by name (world): `INSET` + `PROBE` inside its mouth, against its n."""
    out = {}
    for o in openings:
        frame = port_frame(node, o.port).frame
        out[o.name] = tuple(p - (INSET + PROBE) * c for p, c in zip(frame.origin, frame.n))
    return out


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
    key = (id(node), *chambers_key(openings, moved))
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


def _bounds(shape) -> Bnd_Box:
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    return box


TOUCHES = 1e-4  # mm: a body this near a chamber wets it


def _chamber_parts(node: Built, ch: Chambers, i: int) -> list[str]:
    """The parts whose bodies touch chamber `i`, by name, read once per chambers model. A body is measured against
    the chamber's faces near its box alone, to the first that touches it (#62: the engine's 400 bodies against
    whole chambers took 11 minutes): the chamber is the air less the bodies, so a body lies outside it and is
    nearest it on a face."""
    if i in ch.parts:
        return ch.parts[i]
    faces = [(f, _bounds(f)) for f in faces_of(ch.solids[i])]
    out = ch.parts[i] = []
    for (built, shape), box in zip(ch.bodies, ch.boxes):
        name = _name(node, built)
        if name in out:
            continue
        for face, near in faces:
            if near.Distance(box) >= TOUCHES:
                continue
            d = BRepExtrema_DistShapeShape(face, shape)
            if d.IsDone() and d.Value() < TOUCHES:
                out.append(name)
                break
    return out


# --- a leak's path (plan item 14, the valve's finding 7: a leak found but not placed) ----------------------------------

ESCAPES = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)] + [
    (x, y, z) for x in (1, -1) for y in (1, -1) for z in (1, -1)]  # the rays a face's point is seen from outside by


def _mid(face):
    """A point on `face` (its parameters' middle) and the face's outward normal there (out of the chamber)."""
    surf = BRepAdaptor_Surface(face)
    u = (surf.FirstUParameter() + surf.LastUParameter()) / 2
    v = (surf.FirstVParameter() + surf.LastVParameter()) / 2
    props = BRepLProp_SLProps(surf, u, v, 1, 1e-6)
    p = props.Value()
    n = props.Normal() if props.IsNormalDefined() else gp_Dir(0, 0, 1)
    if face.Orientation() == TopAbs_REVERSED:
        n.Reverse()
    return (p.X(), p.Y(), p.Z()), (n.X(), n.Y(), n.Z())


def _nearest_on(face, point) -> tuple | None:
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
    d = BRepExtrema_DistShapeShape(vertex, face)
    if not d.IsDone() or not d.NbSolution():
        return None
    q = d.PointOnShape2(1)
    return (q.X(), q.Y(), q.Z())


def _edge_mid(edge) -> tuple:
    curve = BRepAdaptor_Curve(edge)
    p = curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)
    return (p.X(), p.Y(), p.Z())


class _Rays:
    """Rays against every body and opening disc: whether a point sees out of the bodies' box along one."""

    def __init__(self, ch: Chambers):
        builder, compound = BRep_Builder(), TopoDS_Compound()
        builder.MakeCompound(compound)
        for _, shape in ch.bodies:
            builder.Add(compound, shape)
        for cap in ch.caps:
            builder.Add(compound, cap)
        self.hits = IntCurvesFace_ShapeIntersector()
        self.hits.Load(compound, 1e-6)
        self.reach = math.dist(*ch.box)
        self.box = ch.box  # the bodies' box, `MARGIN` round

    def escape(self, point) -> tuple | None:
        """Where the first ray (axes first, then diagonals) from `point` that meets nothing leaves the bodies' box
        (`MARGIN` round them), or None."""
        for d in ESCAPES:
            size = math.sqrt(sum(c * c for c in d))
            u = [c / size for c in d]
            line = gp_Lin(gp_Pnt(*point), gp_Dir(*u))
            self.hits.Perform(line, 0.0, self.reach)
            if self.hits.IsDone() and self.hits.NbPnt() == 0:
                t = min((h - p) / c if c > 0 else (l - p) / c for p, c, l, h in zip(point, u, *self.box) if c)
                return tuple(p + t * c for p, c in zip(point, u))
        return None


def trail(ch: Chambers, i: int, start, end=None) -> list:
    """The way through chamber `i` from point `start` to point `end` (None: out to where a face of it sees the open
    air along a straight ray), along its walls: `[start, the shared edges' middles..., the last face's point, the
    escape's far end]` (world mm), or [] when none is found. A Dijkstra over the chamber's faces, two faces joined
    by an edge they share, each step the distance between the faces' points through that edge's middle."""
    import heapq

    solid = ch.solids[i]
    faces = faces_of(solid)
    if not faces:
        return []
    edge_faces = AncestorMap()
    TopExp.MapShapesAndAncestors_s(solid, TopAbs_EDGE, TopAbs_FACE, edge_faces)
    index = ShapeMap()
    for f in faces:
        index.Add(f)
    mids = [_mid(f) for f in faces]
    links: dict = {k: [] for k in range(len(faces))}
    for e in range(1, edge_faces.Extent() + 1):
        edge = TopoDS.Edge(edge_faces.FindKey(e))
        if BRep_Tool.Degenerated_s(edge):
            continue
        owners = sorted({index.FindIndex(f) - 1 for f in shapes_of(edge_faces.FindFromIndex(e))} - {-1})
        if len(owners) < 2:
            continue
        m = _edge_mid(edge)
        for a in owners:
            for b in owners:
                if a != b:
                    links[a].append((b, m, edge))

    def nearest(point) -> int:
        vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
        best = (math.inf, 0)
        for k, f in enumerate(faces):
            d = BRepExtrema_DistShapeShape(vertex, f)
            if d.IsDone() and d.Value() < best[0]:
                best = (d.Value(), k)
        return best[1]

    rays = _Rays(ch) if end is None else None
    escapes: dict = {}

    def goal(k):
        if end is not None:
            return k == last
        if k not in escapes:
            p, n = mids[k]
            escapes[k] = rays.escape(tuple(x - OFF * c for x, c in zip(p, n)))
        return escapes[k] is not None

    first = nearest(start)
    last = nearest(end) if end is not None else None
    seen, came = {first: 0.0}, {first: None}
    queue = [(0.0, first)]
    found = None
    while queue:
        cost, k = heapq.heappop(queue)
        if cost > seen.get(k, math.inf):
            continue
        if goal(k):
            found = k
            break
        for j, m, edge in links[k]:
            c = cost + math.dist(mids[k][0], m) + math.dist(m, mids[j][0])
            if c < seen.get(j, math.inf):
                seen[j], came[j] = c, (k, edge)
                heapq.heappush(queue, (c, j))
    if found is None:
        return []
    edges, k = [], found
    while came[k] is not None:
        k, edge = came[k]
        edges.append(edge)
    pts = [tuple(start)]
    for edge in reversed(edges):  # each crossing where its edge comes nearest the last: no chord across a round face
        vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*pts[-1])).Vertex()
        d = BRepExtrema_DistShapeShape(vertex, edge)
        if d.IsDone() and d.NbSolution():
            q = d.PointOnShape2(1)
            pts.append((q.X(), q.Y(), q.Z()))
        else:
            pts.append(_edge_mid(edge))
    if end is not None:
        pts.append(tuple(end))
    else:  # across the last face to the point its ray leaves from, and out
        p, n = mids[found]
        pts += [tuple(x - OFF * c for x, c in zip(p, n)), escapes[found]]
    return [tuple(float(c) for c in p) for p in pts]


GAP_STEP = 0.5  # mm: a trail is read for its narrowest gap this often along it...
GAP_SAMPLES = 160  # ...at most this many points
TOUCH = 1e-3  # mm: two bodies this close touch, and no water passes between them there


def _gap(ch: Chambers, node: Built, pts: list) -> tuple | None:
    """`(width, point, a, b)`: the narrowest place along a trail between two bodies, or None. The trail is read at
    points `GAP_STEP` apart (its first and last legs, into the chamber and out into the air past the bodies' box,
    left out), each point's gap the distance to the nearest body plus that to the nearest other one."""
    lo, hi = ch.box
    inner = [c + MARGIN for c in lo], [c - MARGIN for c in hi]
    legs = list(zip(pts[1:-1], pts[2:]))
    length = sum(math.dist(a, b) for a, b in legs)
    step = max(GAP_STEP, length / GAP_SAMPLES)
    samples = []
    for a, b in legs:
        n = max(1, int(math.dist(a, b) / step))
        samples += [tuple(x + (y - x) * k / n for x, y in zip(a, b)) for k in range(n + (b is pts[-1]))]
    best = None
    names = [_name(node, built) for built, _ in ch.bodies]
    for p in samples:
        if any(c < l - 1e-6 or c > h + 1e-6 for c, l, h in zip(p, *inner)):
            continue
        vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*p)).Vertex()
        point = Bnd_Box()
        point.Add(gp_Pnt(*p))
        near = {}
        # nearest boxes first: a body whose box is past the second-nearest part read so far cannot be either
        for bound, k in sorted((point.Distance(box), k) for k, box in enumerate(ch.boxes)):
            if len(near) >= 2 and bound > sorted(near.values())[1]:
                break
            d = BRepExtrema_DistShapeShape(vertex, ch.bodies[k][1])
            if d.IsDone():
                near[names[k]] = min(d.Value(), near.get(names[k], math.inf))
        if len(near) < 2:
            continue
        (d1, a), (d2, b) = sorted((d, n) for n, d in near.items())[:2]
        if d1 + d2 < TOUCH:  # where two bodies touch (a washer on its seat): not the passage
            continue
        if best is None or d1 + d2 < best[0] - 1e-9:
            best = (d1 + d2, p, a, b)
    return best


SEAL_NEAR = 3.0  # mm: a seal this near a leak's narrowest gap is the one that should close it


def _seal_text(ch: Chambers, node: Built, gap) -> str:
    """What seals (or should seal) a leak's narrowest gap (fluids round two): the nearest seal part (trait `seal`)
    within `SEAL_NEAR` of it, which does not close it; or none, an open gap (a groove without its ring, a joint
    without its washer)."""
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*gap[1])).Vertex()
    best = None
    for built, shape in ch.bodies:
        if not has(built.part, "seal"):
            continue
        d = BRepExtrema_DistShapeShape(vertex, shape)
        if d.IsDone() and (best is None or d.Value() < best[0]):
            best = (d.Value(), _name(node, built))
    if best is None or best[0] > SEAL_NEAR:
        return "; no seal there: a gap left open (a groove without its ring, a joint without its washer or gasket)"
    return (f"; past {best[1]}, {best[0]:.2f}mm from the gap: it does not reach across it (too little squeeze, or "
            f"the wrong place)")


def _section_hint(pts: list, at) -> str:
    """`xz:12.5`: the section plane through `at` across which the trail spreads least (it lies nearest that plane)."""
    spread = [max(p[k] for p in pts) - min(p[k] for p in pts) for k in range(3)]
    k = min(range(3), key=lambda a: spread[a])
    return f"{('yz', 'xz', 'xy')[k]}:{round(at[k], 2) + 0.0:g}"


NEAR = 0.05  # mm: a leak trail's waypoint this near a body lies on it (heavy's waypoints)


def _material(node: Built, bodies: list, boxes: list, point) -> str | None:
    """The part whose material holds `point` (classified in one of its solids), by name, else None."""
    p = gp_Pnt(*point)
    for (built, shape), box in zip(bodies, boxes):
        if box.IsOut(p):
            continue
        for solid in solids_of(shape):
            if BRepClass3d_SolidClassifier(solid, p, 1e-7).State() == TopAbs_IN:
                return _name(node, built)
    return None


def _moved_text(node: Built, decl) -> str:
    return (" (moved: " + ", ".join(f"{_name(node, resolve(node, p, None, named=False))} by "
                                    f"({', '.join(f'{x:g}' for x in v)})mm" for p, v in decl.moved) + ")"
            if decl.moved else "")


def _fast_passages(node: Built, decl) -> CheckResult:
    """`passages_ok` at fast (check levels): each opening's probe point (and each vent's) classified against the
    placed bodies themselves, no air box and no boolean. A probe in material is blocked: the chambers would hold no
    point there either, so medium and heavy fail it too. Whether the openings share a chamber, or one reaches the
    outside air, is medium's: a fast pass says it was not read."""
    bodies = placed(node, decl.moved)
    boxes = [_bounds(shape) for _, shape in bodies]
    faults = []
    for name, point in probes(node, decl.openings).items():
        part = _material(node, bodies, boxes, point)
        if part is not None:
            faults.append(f"opening {name} is blocked: 0.3mm inside it is material ({part}), not a chamber")
    for vent in decl.vents:
        part = _material(node, bodies, boxes, tuple(port_frame(node, vent).frame.origin))
        if part is not None:
            faults.append(f"vent {vent} does not reach the outside air (in material: {part})")
    moved = _moved_text(node, decl)
    if faults:
        return check_result(node, decl, FAIL, f"{decl.label}: {'; '.join(faults)}{moved} (fast)")
    return check_result(node, decl, PASS, f"{decl.label}: openings clear (0.3mm inside each is no material); not "
                   f"sealed-checked (fast: medium reads the chambers){moved}")


def waypoints(ch: Chambers, node: Built, path) -> tuple:
    """A leak trail's waypoints with what each lies on (heavy, GitHub #57 item 4): `((x, y, z), part)` each, `part`
    the body within `NEAR` of it by name, else "outside air" or "chamber" (where `ch` puts the point)."""
    out = []
    for point in path:
        p = gp_Pnt(*point)
        vertex = BRepBuilderAPI_MakeVertex(p).Vertex()
        best = (NEAR, None)
        for (built, shape), box in zip(ch.bodies, ch.boxes):
            if box.Distance(_point_box(p)) > best[0]:
                continue
            d = BRepExtrema_DistShapeShape(vertex, shape)
            if d.IsDone() and d.Value() <= best[0]:
                best = (d.Value(), _name(node, built))
        if best[1] is None:
            lo, hi = ch.box
            beyond = any(c <= low or c >= high for c, low, high in zip(point, lo, hi))
            best = (0.0, "outside air" if beyond or ch.where(point) == ch.outside else "chamber")
        out.append((tuple(round(c, 6) for c in point), best[1]))
    return tuple(out)


def _point_box(p) -> Bnd_Box:
    box = Bnd_Box()
    box.Add(p)
    return box


def run_passages(node: Built, decl, call) -> CheckResult:
    if call.level == "fast":
        return _fast_passages(node, decl)
    ch = chambers(node, decl.openings, decl.moved)
    at = {name: ch.where(p) for name, p in ch.probes.items()}
    faults, said, path, where, named = [], [], (), None, False

    def _leak(ch: Chambers, i: int, name: str, label: str, placed) -> str:
        """The way out of chamber `i` from opening `name`, traced once per chambers model (#62): a later check of
        the same model leaking from the same opening is told the first's trace, and says it is that one's."""
        nonlocal path, where, named
        got = ch.leaks.get((i, name))
        if got is not None:
            first, words, path, where, named = got
            return words if first == label else f"; the same leak as {first!r}{words}"
        words = placed(trail(ch, i, ch.probes[name]))
        ch.leaks[(i, name)] = (label, words, path, where, named)
        return words

    def placed(pts) -> str:
        """Where a trail's narrowest gap is, in words (and the check's path and location set from it)."""
        nonlocal path, where, named
        if not pts:
            return ""
        gap = _gap(ch, node, pts)
        if not path:
            path, where, named = tuple(pts), (gap[1] if gap else pts[-2]), gap is not None
        hint = f"; see it: render --highlight diagnostics --section {_section_hint(pts, where)}"
        if gap is None:
            return hint
        return (f"; its way out narrows to {gap[0]:.3g}mm between {gap[2]} and {gap[3]} at "
                f"{local_text(node, gap[1])}{_seal_text(ch, node, gap)}{hint}")

    for name, i in at.items():
        if i is None:
            faults.append(f"opening {name} is blocked: 0.3mm inside it is material, not a chamber")
        elif i == ch.outside:  # the first leak is traced (the rest leak into the same air)
            faults.append(f"opening {name}'s chamber reaches the outside air: a gap no seal closes (or a vent) "
                          f"joins them{_leak(ch, i, name, decl.label, placed) if not path else ''}")
    for group in decl.joined:
        rooms = {at[n] for n in group}
        if len(rooms) > 1 or None in rooms:
            faults.append(f"{' and '.join(group)} do not share a chamber: no passage joins them")
    for a, b in decl.apart:
        if at[a] is not None and at[a] == at[b]:
            faults.append(f"{a} and {b} share a chamber: the passage between them is open"
                          f"{placed(trail(ch, at[a], ch.probes[a], ch.probes[b]))}")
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
    moved = _moved_text(node, decl)
    extra = ("; " + "; ".join(said)) if said else ""
    if faults:
        trailed, measured = "", None
        if call.level == "heavy" and path:  # check levels: the trail's waypoints and what each lies on (#57 item 4)
            measured = waypoints(ch, node, path)
            along = [p for p in dict.fromkeys(part for _, part in measured) if p not in ("chamber", "outside air")]
            trailed = f"; its trail: {len(measured)} waypoints (world mm, in measured)" + (
                f", along {', '.join(along)}" if along else "")
        return check_result(node, decl, FAIL, f"{decl.label}: {'; '.join(faults)}{moved}. Chambers: {summary}{trailed}",
                       measured, location=where, trail=path, said=named)
    pockets = len(ch.solids) - 1 - len(rooms)
    others = f"; {pockets} other sealed pocket(s) (behind seals, in grooves)" if pockets else ""
    return check_result(node, decl, PASS, f"{decl.label}: sealed; {summary}{others}{extra}{moved}", len(rooms), None)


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


def _plate(face, normal, p: float, t: float) -> tuple[float, str]:
    """`(stress, how)` of a wetted face that is no turned wall, `t` thick at a spot of outward `normal`, as a plate
    clamped at its edge: a round one where one of its edges is a circle nothing of it lies outside of, else the least
    rectangle round it, seen along `normal`."""
    points = list(boundary_points(face))
    arcs = [c.Circle() for c in map(BRepAdaptor_Curve, edges_of(face)) if c.GetType() == GeomAbs_Circle]
    if arcs:
        rim = max(arcs, key=lambda c: c.Radius())
        axis, r = gp_Lin(rim.Axis()), rim.Radius()
        if all(axis.Distance(gp_Pnt(*x)) <= r + 1e-6 for x in points):
            return pressure_plates.round_stress(p, t, r), f"a clamped plate {2 * r:.1f}mm across"
    u, v = face_axes(normal)
    short, long = min(calipers([(dot(x, u), dot(x, v)) for x in points]), key=lambda s: s[0] * s[1])
    short, long = sorted((short, long))
    return pressure_plates.rectangle_stress(p, t, short, long), f"a clamped plate {short:.1f} x {long:.1f}mm"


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


def _walls_of(ch: Chambers, cls: _Classifiers, shape, wet: set, p: float, threads):
    """Each wetted spot of `shape` whose wall, along its inward normal, comes out in the outside air, or on an outside
    thread of its own under the part it mates with (a joint's thread, the far side loaded: the wall to the thread's
    root): `(stress, thickness, point, how, face, exit face, r_i)`, the hoop stress of a thick cylinder at a face
    turned about an axis (r_i its bore radius), else a clamped plate's bending stress (`_plate`, r_i
    None). Also the largest radius of a wetted turned face (the end load's sealed radius), and the threads under a
    mating part it cannot read (a tapped bore, a wall not turned) by name. `threads(face)` is `_Threads`'."""
    rays = IntCurvesFace_ShapeIntersector()
    rays.Load(shape, 1e-6)
    out, r_wet, skipped = [], 0.0, set()
    for face in faces_of(shape):
        spots = _spots(face)
        hits = [(pt, n) for pt, n in spots
                if any(cls.inside(i, tuple(x + OFF * c for x, c in zip(pt, n))) for i in wet)]
        if not hits:
            continue
        for pt, n in hits:
            r_i = _axis_radius(face, pt)
            turned = r_i is not None and r_i > 1e-6 and abs(sum(a * b for a, b in zip(n, _radial(face, pt)))) > 0.7
            if turned:
                r_wet = max(r_wet, r_i)
            line = gp_Lin(gp_Pnt(*pt), gp_Dir(*(-c for c in n)))
            rays.Perform(line, 1e-3, 1e4)
            if not rays.IsDone() or rays.NbPnt() == 0:
                continue
            k = min(range(1, rays.NbPnt() + 1), key=rays.WParameter)
            t = rays.WParameter(k)
            q = rays.Pnt(k)
            exit_face = rays.Face(k)
            beyond = (q.X() - OFF * n[0], q.Y() - OFF * n[1], q.Z() - OFF * n[2])
            mated = None
            if not cls.inside(ch.outside, beyond):
                on = threads(exit_face)
                if on is None or any(cls.inside(i, beyond) for i in wet):
                    continue  # against another part, or into a wetted chamber: no wall to the air
                # under its mating part: in its material, or a sealed pocket between the two threads' flanks
                if not (on[1] and turned and on[0].minor_d.value / 2 > r_i + 1e-6):
                    skipped.add(f"{on[0].label} thread under its mating part")
                    continue
                mated = on[0]
                t = min(t, mated.minor_d.value / 2 - r_i)  # to its root
            if turned:
                r_o = r_i + t
                sigma = p * (r_o ** 2 + r_i ** 2) / (r_o ** 2 - r_i ** 2)
                how = f"a cylinder of bore r {r_i:.1f}mm" + (
                    f" to the {mated.label} thread's root under its mating part" if mated is not None else "")
            else:
                (sigma, how), r_i = _plate(face, n, p, t), None
            out.append((sigma, t, pt, how, face, exit_face, r_i))
    return out, r_wet, sorted(skipped)


def _axis_of(face):
    """A turned face's axis direction, None for any other."""
    surf = BRepAdaptor_Surface(face)
    kind = surf.GetType()
    if kind == GeomAbs_Cylinder:
        return surf.Cylinder().Axis().Direction()
    if kind == GeomAbs_Cone:
        return surf.Cone().Axis().Direction()
    if kind == GeomAbs_SurfaceOfRevolution:
        return surf.AxeOfRevolution().Direction()
    return None


class _Ported:
    """Whether a wetted face is pierced by a drilled port: a turned face that shares an edge with a cylinder whose
    axis crosses its own (by more than 30deg); a flat face with an inner wire off its outer wire's centre, or bounding
    a cylinder whose axis is not the one through that centre along the face's normal (a hole off the part's axis). A
    turned annulus (a bore through an end wall, concentric) is not pierced."""

    def __init__(self, shape):
        self.edges = AncestorMap()
        TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, self.edges)
        self.known = {}

    def __call__(self, face) -> bool:
        key = FaceKey(face)
        if key not in self.known:
            self.known[key] = self._pierced(face)
        return self.known[key]

    def _pierced(self, face) -> bool:
        axis = _axis_of(face)
        if axis is None:
            return self._holed(face)
        edges = TopExp_Explorer(face, TopAbs_EDGE)
        while edges.More():
            edge = edges.Current()
            edges.Next()
            if not self.edges.Contains(edge):
                continue
            for other in shapes_of(self.edges.FindFromKey(edge)):
                other = TopoDS.Face(other)
                if other.IsSame(face):
                    continue
                surf = BRepAdaptor_Surface(other)
                if surf.GetType() != GeomAbs_Cylinder:
                    continue
                if abs(surf.Cylinder().Axis().Direction().Dot(axis)) < math.cos(math.radians(30)):
                    return True
        return False

    def _holed(self, face) -> bool:
        outer = BRepTools.OuterWire_s(face)
        if outer.IsNull():
            return False
        centre = _wire_centre(outer)
        surf = BRepAdaptor_Surface(face)
        normal = surf.Plane().Axis().Direction() if surf.GetType() == GeomAbs_Plane else None
        wires = TopExp_Explorer(face, TopAbs_WIRE)
        while wires.More():
            wire = wires.Current()
            wires.Next()
            if wire.IsSame(outer):
                continue
            if centre.Distance(_wire_centre(wire)) > CONCENTRIC:
                return True
            edges = TopExp_Explorer(wire, TopAbs_EDGE)
            while edges.More():
                edge = edges.Current()
                edges.Next()
                if not self.edges.Contains(edge):
                    continue
                for other in shapes_of(self.edges.FindFromKey(edge)):
                    other = TopoDS.Face(other)
                    if other.IsSame(face) or BRepAdaptor_Surface(other).GetType() != GeomAbs_Cylinder:
                        continue
                    cyl = BRepAdaptor_Surface(other).Cylinder().Axis()
                    if gp_Lin(cyl).Distance(centre) > CONCENTRIC or (
                            normal is not None and abs(cyl.Direction().Dot(normal)) < math.cos(math.radians(1))):
                        return True
        return False


def _wire_centre(wire) -> gp_Pnt:
    """A wire's centre of length."""
    props = GProp_GProps()
    BRepGProp.LinearProperties_s(wire, props)
    return props.CentreOfMass()


class _Threads:
    """The thread (`_thread_on`) a face of `built`'s body belongs to, as placed or moved (`shape`): a moved body's
    faces are its placed faces at a new location, and carry their tags."""

    def __init__(self, built: Built, shape):
        self.built = built
        self.placed = (None if shape is built.body.shape else
                       {FaceKey(m): f for m, f in zip(faces_of(shape), faces_of(built.body.shape))})
        self.known = {}

    def __call__(self, face):
        key = FaceKey(face)
        if key not in self.known:
            self.known[key] = _thread_on(self.built, face if self.placed is None else self.placed.get(key, face))
        return self.known[key]


def _thread_on(built: Built, face):
    """`(spec, external)` of the thread a face of `built`'s placed body belongs to (a `Thread`'s core, flank or
    lead-in, a tapped `Holes` feature's wall; never a thread's end face), else None."""
    from aicad.core.features import Holes
    from aicad.thread import Thread
    from aicad.thread import thread_of

    for tag in built.body.table.faces.get(FaceKey(face), ()):
        feature = tag.feature
        if isinstance(feature, Thread) and tag.role in ("side", "flank", "bevel"):
            return feature.spec, True
        if isinstance(feature, Holes) and tag.role == "wall" and getattr(feature.spec, "purpose", None) == "tapped":
            spec = feature.spec.thread_spec if feature.spec.thread_spec is not None else thread_of(feature.spec.item)
            return spec, False
    return None


def _readings(wall, p: float, ported: _Ported, thread_at, r_seal: float):
    """A wall spot's fatigue readings, `(stress, Kt, load, thickness, how)`: its own stress (Kt 3 at a drilled port),
    and where a thread's root bounds a turned wall, the wall to that root's hoop stress at the bore and its axial
    stress times the root's Kt: the joint's end load, p over the sealed radius `r_seal` (the part's largest wetted
    one), on the annulus from the bore to the root."""
    sigma, t, _, how, face, exit_face, r_i = wall
    load = "bending" if r_i is None else "tension"
    pierced = ported(face)
    if pierced:
        how += ", a cross-drilled port" if r_i is not None else ", pierced by a hole"
    out = [(sigma, PORT_KT if pierced else 1.0, load, t, how)]
    if r_i is None:
        return out
    r_o = r_i + t
    inner, outer = thread_at(face), thread_at(exit_face)
    inner = inner if inner is not None and not inner[1] else None  # a wetted tapped bore: from its major diameter
    outer = outer if outer is not None and outer[1] else None  # an outside thread it comes out on: to its minor
    if inner is not None:
        r_i = max(r_i, inner[0].major_d.value / 2)
    if outer is not None:
        r_o = min(r_o, outer[0].minor_d.value / 2)
    for spec, _ in (x for x in (inner, outer) if x is not None):
        if r_o - r_i <= 1e-6:
            continue
        hoop = p * (r_o ** 2 + r_i ** 2) / (r_o ** 2 - r_i ** 2)
        sealed = max(r_seal, r_i)
        axial = p * sealed ** 2 / (r_o ** 2 - r_i ** 2)
        at = f"the {spec.label} thread's root, the wall r {r_i:.2f} to {r_o:.2f}mm"
        out.append((hoop, 1.0, "tension", r_o - r_i, f"{at}: its hoop stress"))
        out.append((axial, thread_kt(spec), "tension", r_o - r_i,
                    f"{at}: the end load's axial stress (p inside r {sealed:.1f}mm)"))
    return out


def _joint_roots(ch: Chambers, cls: _Classifiers, shape, threads, p: float, r_seal: float):
    """The roots of a wetted part's outside threads under their mating part (a joint: a spot just off its core is not
    in the outside air) that no wall's ray reached: each thread's end load, p inside the larger of the part's largest
    wetted radius `r_seal` and the bore under the thread (where a ray from the core inward comes out: an upper bound
    for the seal's), over the annulus from that bore to the root, times the root's Kt. `(stress, Kt, load,
    thickness, how, point)` each."""
    rays = IntCurvesFace_ShapeIntersector()
    rays.Load(shape, 1e-6)
    out, seen = [], set()
    for face in faces_of(shape):
        on = threads(face)
        if on is None or not on[1] or on[0].label in seen or BRepAdaptor_Surface(face).GetType() != GeomAbs_Cylinder:
            continue
        spec = on[0]
        root = spec.minor_d.value / 2
        for pt, n in _spots(face, 1):
            r = _axis_radius(face, pt)
            if r is None or abs(r - root) > 0.05:
                continue
            if cls.inside(ch.outside, tuple(x + OFF * c for x, c in zip(pt, n))):
                continue  # a free thread: no mating part, no joint
            rays.Perform(gp_Lin(gp_Pnt(*pt), gp_Dir(*(-c for c in n))), 1e-3, 1e4)
            if not rays.IsDone() or rays.NbPnt() == 0:
                continue
            r_i = root - min(rays.WParameter(k) for k in range(1, rays.NbPnt() + 1))
            if r_i <= 1e-6:
                continue  # a solid core: no bore, no pressure inside it
            seen.add(spec.label)
            sealed = max(r_seal, r_i)
            axial = p * sealed ** 2 / (root ** 2 - r_i ** 2)
            how = (f"the {spec.label} thread's root under its mating part, the wall r {r_i:.2f} to {root:.2f}mm: the "
                   f"joint's end load's axial stress (p inside r {sealed:.1f}mm)")
            out.append((axial, thread_kt(spec), "tension", root - r_i, how, pt))
            break
    return out


def _fatigue(decl, metal_name: str, walls, shape, threads, r_seal: float, joints=()):
    """The part's worst fatigue reading, `(safety, text, point)`, or None when aicad has no endurance figure for its
    metal: its walls' readings (`_readings`) and its joints' thread roots (`_joint_roots`)."""
    figures = fatigue.metal(metal_name)
    if figures is None:
        return None
    sut = figures.ultimate
    p, cycles = decl.pressure.value, decl.cycles
    ported = _Ported(shape)
    readings = [(*r, wall[2]) for wall in walls for r in _readings(wall, p, ported, threads, r_seal)]
    worst = None
    for sigma, kt, load, t, how, point in readings + list(joints):
        half = kt * sigma / 2
        strength = fatigue.fatigue_strength(metal_name, cycles, surface=decl.surface, t=t, load=load)
        n = fatigue.goodman_safety(half, half, strength, sut)
        if worst is None or n < worst[0]:
            text = (f"{how}, Kt {kt:.2g}: {half:.2f}MPa amplitude and mean against Sf {strength:.0f}MPa and "
                    f"Sut {sut:.0f}MPa")
            worst = (n, text, point)
    return worst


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
        return check_result(node, decl, FAIL, f"{decl.label}: no opening's chamber is sealed: run passages() first")
    p = decl.pressure.value
    profile = active_profile()
    cls = _Classifiers(ch)
    rows, worst, faults, tired, unread = [], None, [], [], []
    for built, shape in ch.bodies:
        if has(built.part, "seal", "spring"):
            continue
        name, metal = material_at(built.part, profile)
        if metal is None or not hasattr(metal, "yield_"):
            continue
        threads = _Threads(built, shape)
        walls, r_seal, skipped = _walls_of(ch, cls, shape, wet, p, threads)
        part = _name(node, built)
        unread.extend(f"{part}'s {what}" for what in skipped)
        if not walls:
            continue
        sigma, t, point, how = max(walls, key=lambda w: w[0])[:4]
        allow = metal.strength.value / decl.safety
        rows.append(f"{part} {t:.2f}mm at {local_text(node, point)} ({how}): {sigma:.1f}MPa against {allow:.0f}MPa "
                    f"({name} {metal.yield_.value:g}MPa{metal.warm} / {decl.safety:g})")
        if sigma > allow:
            faults.append(f"{part}'s wall is {t:.2f}mm at {local_text(node, point)} ({how}): {sigma:.1f}MPa at "
                          f"{p * 10:g}bar, over its {allow:.0f}MPa ({name} yield{metal.warm} / {decl.safety:g}): "
                          + ("a thicker wall" if allow > 0 else f"{name} holds to {metal.heat.gone}, so one for the heat"))
        ratio = sigma / allow if allow > 0 else math.inf
        if worst is None or ratio > worst[0]:
            worst = (ratio, point)
        if decl.cycles is None:
            continue
        read = _fatigue(decl, name, walls, shape, threads, r_seal, _joint_roots(ch, cls, shape, threads, p, r_seal))
        if read is None:
            faults.append(f"{part} is {name}, with no endurance figure for its fatigue: give it in project.toml "
                          f"([materials.{name}] endurance_strength, endurance_cycles, ultimate_strength), or leave out "
                          f"cycles=")
            continue
        n, why, at = read
        tired.append(f"{part} at {local_text(node, at)} ({why}): Goodman safety {n:.1f}")
        if n < decl.fatigue_safety:
            faults.append(f"{part}'s wall tires at {local_text(node, at)} ({why}): Goodman safety {n:.2f}, under "
                          f"{decl.fatigue_safety:g}, for {fatigue.cycles_text(decl.cycles)} cycles of 0 to "
                          f"{p * 10:g}bar: a thicker wall, a rounder port or root, or a stronger metal")
        if decl.fatigue_safety / n > worst[0]:
            worst = (decl.fatigue_safety / n, at)
    if not rows:
        return check_result(node, decl, FAIL, f"{decl.label}: no metal part both wetted and in the air")
    text = "; ".join(rows)
    if unread:
        text += f" (not read: {', '.join(unread)})"
    if decl.cycles is not None:
        text += (f". Fatigue, {fatigue.cycles_text(decl.cycles)} cycles of 0 to {p * 10:g}bar, {decl.surface}, "
                 f"safety {decl.fatigue_safety:g} ({fatigue.SHIGLEY.title}; {PETERSON.title}; typical): "
                 + ("; ".join(tired) or "no part read"))
    if faults:
        return check_result(node, decl, FAIL, f"{decl.label}: {'; '.join(faults)}. All: {text}", location=worst[1])
    expected = ("<= 1 (stress over allowable; the fatigue safety wanted over Goodman's)" if decl.cycles is not None
                else "<= 1 (stress over allowable)")
    return check_result(node, decl, PASS, f"{decl.label}: {text}", f"{worst[0]:.2f}", expected, location=worst[1])
