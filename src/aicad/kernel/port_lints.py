"""The port and assembly lints (M2d, split out of `aicad.kernel.lint`): `port-obstructed`, `load-on-brace`,
`load-across-layers`, `opening-too-small` and the overmould and payload lints, read from a part's ports and the
loads its mates carry.

All lengths are in mm, all reported points in world coordinates."""
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.Bnd import Bnd_Box
from OCP.ElSLib import ElSLib
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.IntTools import IntTools_FClass2d
from OCP.TopAbs import TopAbs_IN
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from OCP.collections import List_TopoDS_Shape
from OCP.gp import gp_Ax2
from OCP.gp import gp_Dir
from OCP.gp import gp_Lin
from OCP.gp import gp_Pnt
from OCP.gp import gp_Pnt2d
from OCP.gp import gp_Trsf
from OCP.gp import gp_Vec
from aicad.core.boolean import approach_of
from aicad.core.directions import direction_name
from aicad.core.graph import FeatureInstance
from aicad.core.part import Part
from aicad.core.part import Port
from aicad.core.part import _made_at
from aicad.core.part import relative_name
from aicad.core.units import Bound
from aicad.core.units import Quantity
from aicad.core.vec import dot as _dot
from aicad.diagnostics import Diagnostic
from aicad.diagnostics import WARNING
from aicad.errors import AicadError
from aicad.kernel.evaluate import Built
from aicad.kernel.evaluate import port_frame
from aicad.kernel.faces import SafeIntersector
from aicad.kernel.faces import area
from aicad.kernel.faces import centroid
from aicad.kernel.faces import faces_of
from aicad.kernel.faces import is_planar
from aicad.kernel.faces import plane_normal
from aicad.kernel.faces import ray_inside
from aicad.kernel.faces import volume_props
from aicad.kernel.lint_common import Vec, _EPS, _basis, _placed, _tight_bounds, _to_local, _unit, _walk
from aicad.kernel.nondestructive import nd_common
from aicad.kernel.nondestructive import nd_fuse
from aicad.kernel.ops import _done
from aicad.kernel.ops import _kernel_errors
from aicad.kernel.ops import _noise
from aicad.process import PROCESSES
from aicad.process import print_direction_of
from aicad.process import process_of
from aicad.profile import Profile
from aicad.refs.faceset import resolve
from aicad.refs.tags import Tag
import math


_OBSTRUCT_GRID = 25  # samples along each side of a port face's outline (`port-obstructed`)


_COLUMN_GRID = 9  # samples along each side of a loaded port's face (`load-across-layers`): at least 81 on it


_COLUMN_GRID_MAX = 144  # the finest grid a side, refined from 9 until 81 points lie on the face


_SIDE = 1e-3  # mm: how far either side of a face a sample is classified


# `port-obstructed`: joined parts whose footprints cover at least this share of the face's bare area hold the
# face, and only what stands under them counts (final review B3)
_MATES_HOLD = 0.5


_OBSTRUCT_MIN_AREA = 1.0  # mm²: `port-obstructed` fires at max(this, _OBSTRUCT_MIN_SHARE of the outline)


_OBSTRUCT_MIN_SHARE = 0.01


_SLOPE = (10.0, 80.0)  # deg: `load-on-brace` fires between these (the mating part bears on a slope)


_PULLS_OFF = 100.0  # deg: and above this (the load pulls the mating part off the face)


_ACROSS = 45.0  # deg: `load-across-layers` fires for a load within this of the print direction


_COLUMN_SHARE = 0.9  # unless it presses toward the bed over a column under this share of the face


_HOLD = 0.01  # mm: a gap's ceiling is read this far under and over it (`load-across-layers`' bridged gap)


_OPENING_MIN = 1e-3  # mm³: `opening-too-small` fires above max(this, the boolean noise floor)


LAYERED = ("fdm",)  # the processes `load-across-layers` reads (printed in layers)


class _Classifier:
    """Points against one solid: IN or not, by counting a ray's crossings (`faces.ray_inside`), else by OCCT's solid
    classifier, made when first needed."""

    def __init__(self, shape):
        self.shape = shape
        self.rays = SafeIntersector()
        self.rays.Load(shape, 1e-7)
        self.c = None

    def inside(self, p: Vec) -> bool:
        found = ray_inside(self.rays, p)
        if found is not None:
            return found
        if self.c is None:
            self.c = BRepClass3d_SolidClassifier(self.shape)
        self.c.Perform(gp_Pnt(*p), _EPS)
        return self.c.State() == TopAbs_IN


def _port_lints(built: Built, profile: Profile) -> list[Diagnostic]:
    """`port-obstructed` on every face port declared on a part's own face,
    and the load lints on every loaded port (a forwarded one only when it
    gives a load of its own, even one equal to its child's: the child may be
    turned), in tree order. Locations are world points."""
    diags = []
    for node in _walk(built):
        if node.part.kind == "tool":
            continue
        for port in node.part.ports.values():
            if port.via is None and port.kind == "face" and node.local_body is not None:
                diags += [_placed(d, node) for d in _obstructed(node, port, _mates(built, port))]
            if port.load is not None and (port.via is None or port.own_load):
                face_node = _face_node(built, port)
                if face_node is not None and face_node.local_body is not None and face_node.part.kind != "tool":
                    load = _load_in(node, face_node, port.load)
                    given = None if face_node is node else (node.part, _unit(port.load), port.via and port.via.load)
                    datum = port.kind in ("datum", "frame")
                    lies_on = _datum_faces(built, face_node, port) if datum else None
                    frame = _local_frame(built, face_node, port) if datum else None
                    diags += [_placed(d, face_node)
                              for d in _loaded(face_node, port, load, profile, given, lies_on, frame)]
    return diags


def load_angles(built: Built) -> dict[str, float]:
    """`{port path: θ}` for every loaded face port on one flat face (or
    several facing one way): θ the angle (deg) between its load and the
    face's inward normal, as `load-on-brace` reads it. Skill matching uses
    it (M2d Task 8): a load across its face (45deg < θ < 135deg) is a part
    hung on a wall or fixed to its side, which is what `mounting-and-bracing`
    is about; a load square into a face (a box on the floor, a board on its
    standoffs) is not.

    A hardware hole-pattern port of a loaded part gets θ too (M2d Task 8
    fix round 1): the angle between its holes' axis and the load of its
    part that runs most nearly across them, so 45deg < θ < 135deg is a part
    hung from its fixings (the screws in shear: a wall bracket whose only
    stated load is its arm's), and a load along the holes (a box screwed
    down to a base, a board on its standoffs' screws) is not."""
    out: dict[str, float] = {}
    for node in _walk(built):
        if node.part.kind == "tool":
            continue
        out.update(_fixings_angles(node))
        for port in node.part.ports.values():
            if port.load is None or port.kind != "face" or not (port.via is None or port.own_load):
                continue
            face_node = _face_node(built, port)
            if face_node is None or face_node.local_body is None:
                continue
            try:
                _tag, faces = _port_faces(face_node, port.ref)
            except AicadError:
                continue
            normals = {tuple(round(c, 9) for c in _unit(plane_normal(f))) for f in faces if is_planar(f)}
            if len(normals) != 1:
                continue
            n = next(iter(normals))
            out[str(port)] = _angle_deg(_load_in(node, face_node, port.load), tuple(-c for c in n))
    return out


def _fixings_angles(node: Built) -> dict[str, float]:
    """`{port path: θ}` for each hardware hole-pattern port of `node`'s
    part when the part states a load (`load_angles`): θ between the holes'
    axis and the load nearest square to it, both placed."""
    loads = [_world_vec(node, _unit(p.load)) for p in node.part.ports.values() if p.load is not None]
    out: dict[str, float] = {}
    for port in node.part.ports.values() if loads else ():
        if port.kind != "pattern" or port.hardware is None:
            continue
        try:
            n = _unit(port_frame(node, port).frame.n)
        except AicadError:
            continue
        out[str(port)] = min((_angle_deg(load, n) for load in loads), key=lambda theta: abs(theta - 90.0))
    return out


def _load_in(node: Built, face_node: Built, load: Vec) -> Vec:
    """A load given in `node`'s own axes (a forwarding port's, in its
    assembly's), in `face_node`'s (the child whose face it is on), through
    both placements."""
    if face_node is node:
        return _unit(load)
    world = _world_vec(node, _unit(load))
    if face_node.placement is None:
        return _unit(world)
    w = gp_Vec(*world).Transformed(face_node.placement.Inverted())
    return _unit((w.X(), w.Y(), w.Z()))


def _forwards(end: object, port: Port) -> bool:
    """Whether joint end `end` is `port` or a port forwarding it."""
    while isinstance(end, Port):
        if end is port:
            return True
        end = end.via
    return False


def _mates(built: Built, port: Port) -> list[Built]:
    """The placed parts joined to `port` (a joint's other end, through any
    forwarding port) or placed on it (`.on(port)`), as nodes of `built`."""
    by_part = {id(node.part): node for node in _walk(built)}
    found = []
    for node in _walk(built):
        for j in node.part.joints:
            for mine, other in ((j.anchor, j.moving), (j.moving, j.anchor)):
                if _forwards(mine, port) and isinstance(other, Port) and id(other.owner) in by_part:
                    found.append(by_part[id(other.owner)])
        for child in node.part.children.values():
            placement = child.__dict__.get("_placement")
            if placement is not None and _forwards(placement.ref, port) and id(child) in by_part:
                found.append(by_part[id(child)])
    return list({id(n): n for n in found}.values())


def _face_node(built: Built, port: Port) -> Built | None:
    """The node whose body the port's face or frame is on: its own part's,
    or for a forwarded port the child whose port it re-exposes."""
    origin = port
    while origin.via is not None:
        origin = origin.via
    for node in _walk(built):
        if node.part is origin.owner:
            return node
    return None


def _port_faces(node: Built, ref) -> tuple[Tag | None, list]:
    """The concrete tag of face ref `ref` on `node`'s body as modelled, and
    its faces there (none when a later feature consumed them all)."""
    try:
        tag = node.selected(ref).tag
        keys = list(resolve(node.local_body.table, tag))
    except AicadError:
        return None, []
    return tag, [key.face for key in keys]


def _recorded_normal(node: Built, tag: Tag) -> Vec | None:
    """The face role's normal as its feature recorded it when applied
    (`record_roles`), in the part's own axes, if it is one flat normal."""
    roles = node.roles.get((tag.feature, tag.index), {})
    n = roles.get((tag.role, tag.key))
    return tuple(float(c) for c in n) if isinstance(n, tuple) and len(n) == 3 else None


def _name_of(key) -> str:
    feature, index = key
    return feature.name if index is None else f"{feature.name}[{index}]"


def _listed(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + f" and {names[-1]}"


def _inside_box(p: Vec, box, eps: float = _EPS) -> bool:
    return all(box[i] - eps <= p[i] <= box[i + 3] + eps for i in range(3))


def _outlines(faces, boxes, n: Vec, w0: float):
    """The port face's original outline as rectangles in the frame (u, v)
    = `_basis(n)`, one per instance or connected piece: each tool box of
    its feature that has a face on its plane (along the part's axes: a
    box's side), and each face it has now; rectangles that overlap are
    merged (a face inside its instance's box side is that instance's).
    Several instances (a pattern's dado floors) are gridded each on its
    own outline, never on one rectangle round them all."""
    u, v = _basis(n)
    loc = _to_local(n, u)
    rects = []
    if max(abs(c) for c in n) > 1 - 1e-9:  # a box's face lies on the plane only along an axis
        for box in boxes:
            corners = [(box[0 + 3 * a], box[1 + 3 * b], box[2 + 3 * c]) for a in (0, 1) for b in (0, 1) for c in (0, 1)]
            ws = [_dot(p, n) for p in corners]
            if min(abs(min(ws) - w0), abs(max(ws) - w0)) > 1e-6:
                continue
            xs, ys = [_dot(p, u) for p in corners], [_dot(p, v) for p in corners]
            rects.append([min(xs), min(ys), max(xs), max(ys)])
    for face in faces:
        x0, y0, _z0, x1, y1, _z1 = _tight_bounds(face, loc)
        rects.append([x0, y0, x1, y1])
    merged = True
    while merged:  # merge rectangles that overlap with some area, until none do
        merged = False
        for i in range(len(rects)):
            for j in range(i + 1, len(rects)):
                a, b = rects[i], rects[j]
                if min(a[2], b[2]) - max(a[0], b[0]) > _EPS and min(a[3], b[3]) - max(a[1], b[1]) > _EPS:
                    rects[i] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                    del rects[j]
                    merged = True
                    break
            if merged:
                break
    return u, v, [((r[0], r[1]), (r[2], r[3])) for r in rects if r[2] - r[0] > _EPS and r[3] - r[1] > _EPS]


class _Region:
    """One outline rectangle of a port face, gridded K x K by cell centres:
    the grid's points on the plane, each cell's area, and which cells are
    covered (material both sides of the face) and by which features."""

    def __init__(self, lo, hi, u: Vec, v: Vec, n: Vec, w0: float):
        self.lo, self.hi, self.u, self.v, self.n, self.w0 = lo, hi, u, v, n, w0
        k = _OBSTRUCT_GRID
        self.du, self.dv = (hi[0] - lo[0]) / k, (hi[1] - lo[1]) / k
        self.cell = self.du * self.dv
        self.covered: dict[tuple[int, int], list] = {}  # cell -> the feature keys whose tool boxes hold it

    def point(self, i: int, j: int) -> Vec:
        a, b = self.lo[0] + (i + 0.5) * self.du, self.lo[1] + (j + 0.5) * self.dv
        return tuple(a * x + b * y + self.w0 * z for x, y, z in zip(self.u, self.v, self.n))

    def side(self, p: Vec, s: float) -> Vec:
        return tuple(c + s * _SIDE * e for c, e in zip(p, self.n))


def _islands(region: _Region, cells: set, classifier) -> set:
    """The cells of `cells` in islands (4-connected) entirely surrounded by
    bare face: none on the grid's edge, and every cell beside them has
    material just under the face and none just over it (a lip or boss
    inside the outline, not what touches the face's edge or splits it)."""
    k = _OBSTRUCT_GRID
    out, seen = set(), set()
    for start in cells:
        if start in seen:
            continue
        island, todo = {start}, [start]
        while todo:
            i, j = todo.pop()
            for c in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if c in cells and c not in island:
                    island.add(c)
                    todo.append(c)
        seen |= island
        if any(i in (0, k - 1) or j in (0, k - 1) for i, j in island):
            continue
        rim = {c for i, j in island for c in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1))} - island
        bare = True
        for c in rim:
            p = region.point(*c)
            if classifier.inside(region.side(p, 1)) or not classifier.inside(region.side(p, -1)):
                bare = False
                break
        if bare:
            out |= island
    return out


def _filled(hit: set) -> set:
    """The K x K grid cells `hit`, with every hole in them filled: the cells
    not hit and not reached from the grid's edge through cells not hit (a
    mate's footprint with a locating hole in it covers the hole)."""
    k = _OBSTRUCT_GRID
    outside = {(i, j) for i in range(k) for j in range(k) if (i in (0, k - 1) or j in (0, k - 1)) and (i, j) not in hit}
    todo = list(outside)
    while todo:
        i, j = todo.pop()
        for c in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if 0 <= c[0] < k and 0 <= c[1] < k and c not in hit and c not in outside:
                outside.add(c)
                todo.append(c)
    return {(i, j) for i in range(k) for j in range(k)} - outside


def _first_hit(intersector, start: Vec, d: Vec) -> float:
    """The parameter of the first crossing of a shape's faces along the ray
    from `start` along `d` (inf: none)."""
    intersector.Perform(gp_Lin(gp_Pnt(*start), gp_Dir(*d)), 0.0, 1e7)
    return min((intersector.WParameter(k) for k in range(1, intersector.NbPnt() + 1)), default=math.inf)


def _world_vec(node: Built, d: Vec) -> Vec:
    if node.placement is None:
        return d
    w = gp_Vec(*d).Transformed(node.placement)
    return (w.X(), w.Y(), w.Z())


def _leaves(mate: Built) -> list[Built]:
    """The bodies a joined part brings: itself, or every part (not a tool)
    inside a joined assembly."""
    return [m for m in _walk(mate) if m.part.kind == "part" and m.body is not None]


def _under_mates(node: Built, region: _Region, mates: list[Built], cells: set) -> tuple[set, dict, set]:
    """Which covered `cells` the joined parts' footprints sit over and
    clear, which they cut through (cell -> the mate), and the footprint
    itself (every grid cell any mate covers). A mate's footprint is its
    leaf bodies seen along the face's normal, holes filled; over a covered
    cell it clears when, along +n from the face, none of its material
    comes before the standing material ends."""
    n_world = _unit(_world_vec(node, region.n))
    own = IntCurvesFace_ShapeIntersector()
    own.Load(node.local_body.shape, _EPS)
    heights = {c: _first_hit(own, region.side(region.point(*c), 1), region.n) for c in cells}
    covers: dict[tuple, list] = {c: [] for c in cells}  # cell -> [(mate, clears)]
    k = _OBSTRUCT_GRID
    footprints: set = set()
    for mate in mates:
        for leaf in _leaves(mate):
            ray = IntCurvesFace_ShapeIntersector()
            ray.Load(leaf.body.shape, _EPS)
            starts = {(i, j): node.to_world(region.side(region.point(i, j), 1)) for i in range(k) for j in range(k)}
            first = {c: _first_hit(ray, s, n_world) for c, s in starts.items()}
            footprint = _filled({c for c, t in first.items() if t < math.inf})
            footprints |= footprint
            if not cells:
                continue
            inside = _Classifier(leaf.body.shape)
            for c in cells:
                if c in footprint:
                    clears = not inside.inside(starts[c]) and first[c] >= heights[c] - 1e-6
                    covers[c].append((mate, clears))
    exempt = {c for c, found in covers.items() if found and all(clears for _, clears in found)}
    cut = {c: next(m for m, clears in found if not clears) for c, found in covers.items()
           if found and not all(clears for _, clears in found)}
    return exempt, cut, footprints


def _on_face(region: _Region, c: tuple, classifier, mine) -> bool:
    """Whether grid cell `c` is on the bare face: on the port feature's own
    outline, material just under it and none just over it."""
    p = region.point(*c)
    return mine.holds(region, p) and classifier.inside(region.side(p, -1)) and not classifier.inside(region.side(p, 1))


def _edge_band(cells: set) -> set:
    """One band of `cells` peeled from one edge of the grid: the lines
    (rows or columns) covered end to end, consecutive from that edge, at
    most a third of the grid deep; of the four edges, the one whose band
    is deepest. A wall standing along the face's edge (with its foot's
    fillet): a mating part butts against it. A second band, or more than a
    third of the face, still obstructs."""
    k = _OBSTRUCT_GRID
    best: set = set()
    for lines in ([[(i, j) for i in range(k)] for j in range(k)],  # rows, from v's low edge up
                  [[(i, j) for i in range(k)] for j in reversed(range(k))],
                  [[(i, j) for j in range(k)] for i in range(k)],  # columns, from u's low edge
                  [[(i, j) for j in range(k)] for i in reversed(range(k))]):
        band: set = set()
        for line in lines[:k // 3]:
            if not all(c in cells for c in line):
                break
            band.update(line)
        if len(band) > len(best):
            best = band
    return best


def _obstructed(node: Built, port: Port, mates: list[Built]) -> list[Diagnostic]:
    """`port-obstructed`: material of the port's own part standing on its
    face. Each piece of the face's original outline (`_outlines`: each
    instance's tool box side on the face's plane, with the faces it has
    now) is gridded 25 x 25 by cell centres; each point offset 1e-3mm
    along +n and -n is classified against the body: material on both sides
    is covered. Only points inside another feature's tool box can be
    covered (that box is what stands there), so only those are classified;
    and only points on the face the port's feature made (`_OwnOutline`:
    within its own tools, so a round pocket's floor is its circle, not the
    square box round it). On a cut's floor, features before the cut stand
    nowhere: it removed them there (M2d Task 5 fix round 1).
    The outline's area is the face's area now plus the covered area.

    Of the covered cells, these do not count: when parts are joined to the
    port, those their footprints sit over and clear (`_under_mates`: a
    lid's lip inside the case's rim, a boss through the mate's locating
    hole); when nothing is joined, islands surrounded by bare face
    (`_islands`: a lip or boss inside the outline); and then one band
    along one edge of each piece, at most a third deep (`_edge_band`: an
    upright along the face's edge). It fires when the cells that count
    cover at least max(1mm², 1% of the outline); that area is `measured`.
    It names the features whose tool boxes hold the covered points and
    the share of the outline they stand on, measured exactly.

    Limits: a face along none of the part's axes takes its outline from
    the faces it has now (an edge strip covered whole can go unseen); a
    face no tool box of its feature lies on (a fillet's, a shell's) too."""
    tag, faces = _port_faces(node, port.ref)
    if tag is None:
        return []
    faces = [f for f in faces if is_planar(f)]
    n = plane_normal(faces[0]) if faces else _recorded_normal(node, tag)
    if n is None:
        return []
    n = _unit(n)
    own = [key for key in node.tools if key[0] is tag.feature and (tag.index is None or key[1] == tag.index)]
    boxes = [box for key in own for box in node.tools[key]]
    if faces:
        w0 = _dot(centroid(faces[0]), n)
    else:  # consumed whole: the feature's box side along n
        ends = [max(_dot((box[0 + 3 * a], box[1 + 3 * b], box[2 + 3 * c]), n)
                    for a in (0, 1) for b in (0, 1) for c in (0, 1)) for box in boxes]
        if not ends:
            return []
        w0 = max(ends)
    u, v, rects = _outlines(faces, boxes, n, w0)
    if not rects:
        return []
    others = [(key, box) for key, bs in node.tools.items() if key[0] is not tag.feature for box in bs]
    if getattr(tag.feature, "cut", False) is True:  # a cut's floor: what stood there before it was cut away
        timeline = {id(f): k for k, f in enumerate(node.part.features)}
        at = timeline.get(id(tag.feature), -1)
        others = [(key, box) for key, box in others if timeline.get(id(key[0]), at + 1) > at]
    shape = node.local_body.shape
    classifier = None
    mine = _OwnOutline(boxes)
    regions = []
    for lo, hi in rects:
        region = _Region(lo, hi, u, v, n, w0)
        for i in range(_OBSTRUCT_GRID):
            for j in range(_OBSTRUCT_GRID):
                p = region.point(i, j)
                above = region.side(p, 1)
                holders = [key for key, box in others if _inside_box(above, box)]
                if not holders or not mine.holds(region, p):
                    continue
                classifier = classifier or _Classifier(shape)
                if classifier.inside(above) and classifier.inside(region.side(p, -1)):
                    region.covered[(i, j)] = holders
        regions.append(region)
    covered_area = sum(len(r.covered) * r.cell for r in regions)
    if covered_area == 0:
        return []
    outline = sum(area(f) for f in faces) + covered_area
    threshold = max(_OBSTRUCT_MIN_AREA, _OBSTRUCT_MIN_SHARE * outline)
    counted_area, counted, standing, cutters = 0.0, [], set(), []
    under = {id(r): _under_mates(node, r, mates, set(r.covered)) for r in regions} if mates else {}
    # When the joined parts' footprints cover most of the face's bare area (`_MATES_HOLD`), the face is
    # theirs: where they sit is measured, so only what stands under them counts (they clear it or cut it),
    # and what stands beside them is the locating geometry they sit between (a battery between its cradle's
    # walls, a lid inside its rim), which no_interference checks. A small mate (a washer) leaves most of the
    # face to whatever else the port carries, so the whole face still counts there (final review B3).
    # The features whose tool box holds the whole outline (the Box a Shell hollowed, round its own floor) hold
    # the face itself: they are named only where nothing else stands (final review B-M2).
    k = _OBSTRUCT_GRID - 1
    enclosing = {key for key, box in others
                 if all(_inside_box(r.point(i, j), box, 1e-3) for r in regions for i in (0, k) for j in (0, k))}
    held = False
    if mates:
        bare = sum(area(f) for f in faces)
        on_bare = sum(r.cell for r in regions for c in under[id(r)][2]
                      if c not in r.covered and _on_face(r, c, classifier or _Classifier(shape), mine))
        held = bare > 0 and on_bare >= _MATES_HOLD * bare
    for region in regions:
        cells = set(region.covered)
        if mates:
            exempt, cut, footprint = under[id(region)]
            cutters += [cut[c] for c in sorted(cut)]
            if held:
                cells &= footprint
        else:
            exempt = _islands(region, cells, classifier)
        cells -= exempt
        for c in cells:
            holders = region.covered[c]
            standing.update([h for h in holders if h not in enclosing] or holders)
        cells -= _edge_band(cells)
        counted_area += len(cells) * region.cell
        counted += [region.point(*c) for c in sorted(cells)]
    if counted_area < threshold - _EPS:
        return []
    # The grid decides; the share the message gives is measured exactly: the material in a thin slab
    # just over each piece of the outline, as an area.
    exact = [_standing_area(shape, u, v, n, r.lo, r.hi, w0, port, mine.solids) for r in regions]
    share = covered_area
    if all(x is not None for x in exact):
        share = sum(exact)
    outline_area = sum(area(f) for f in faces) + share
    if held:  # only what stands under the mates is named: the share is of those features alone (round 2)
        named = [box for key, box in others if key in standing]
        within = [_standing_area(shape, u, v, n, r.lo, r.hi, w0, port, mine.solids, within=named) for r in regions]
        if named and all(x is not None for x in within):
            share = sum(within)
    pct = 100 * share / outline_area
    order = {id(f): k for k, f in enumerate(node.part.features)}
    keys = sorted(standing, key=lambda key: (order.get(id(key[0]), -1), -1 if key[1] is None else key[1]))
    names = list(dict.fromkeys(_name_of(key) for key in keys))
    flags = {port} | {key[0] if key[1] is None else FeatureInstance(key[0], key[1]) for key in keys}
    face = relative_name(node.part, port.ref)
    opposite = _opposite_role(node, tag, n)
    where = f" ({opposite})" if opposite else ""
    one = len(names) == 1
    if cutters:
        joined = f"{cutters[0].part.path}, joined here, cuts through {'it' if one else 'them'}"
    elif mates:  # the joined parts clear it: never say they cut (final review B3)
        mated = _listed(list(dict.fromkeys(m.part.path for m in mates)))
        joined = (f"{mated}, joined here, {'clears' if len(mates) == 1 else 'clear'} {'it' if one else 'them'}, "
                  f"but a part seated on the rest of the face would cut through {'it' if one else 'them'}")
    else:
        joined = f"a part joined here would cut through {'it' if one else 'them'}"
    message = (f"{port} is on {face}, but {_listed(names)} {'stands' if one else 'stand'} on {pct:.1f}% of it: "
               f"{joined}; put the port on the face nothing stands on{where}, or move what stands there to the "
               f"other side")
    location = tuple(sum(c) / len(counted) for c in zip(*counted))
    return [Diagnostic(WARNING, "port-obstructed", str(port), message, source=port._source,
                       measured=Quantity(counted_area, "area"), expected=Bound("<", Quantity(threshold, "area")),
                       location=location, flags=frozenset(flags))]


class _OwnOutline:
    """The port feature's own tools, which bound the face it made: a sample
    point of the outline counts only if it lies on that face's footprint,
    within a tool (a round pocket's floor is its circle, not the square
    box round it). A tool kept as a solid (`ToolBox.solid`: a circle, a
    hexagon, a slot, a revolve) holds a point when the point offset
    either way along the face's normal is inside it (a cut's tool lies
    over its floor, an add's under its end); a box-shaped tool holds what
    its box holds. No tools: every point."""

    def __init__(self, boxes):
        self.boxes = list(boxes)
        self.solids = [box.solid for box in self.boxes if getattr(box, "solid", None) is not None]
        self._classifiers: dict = {}

    def holds(self, region: "_Region", p: Vec) -> bool:
        if not self.boxes or not self.solids:
            return True
        for box in self.boxes:
            solid = getattr(box, "solid", None)
            if solid is None:
                if _inside_box(p, box):
                    return True
                continue
            if not _inside_box(p, box, 1e-3):
                continue
            c = self._classifiers.get(id(solid)) or self._classifiers.setdefault(id(solid), _Classifier(solid))
            if c.inside(region.side(p, 1)) or c.inside(region.side(p, -1)):
                return True
        return False


_SLAB = 1e-2  # mm: the slab over a port face whose material, divided by this, is the area standing on it


def _standing_area(shape, u: Vec, v: Vec, n: Vec, lo, hi, w0: float, feature, solids=(),
                   within=None) -> float | None:
    """The area of `shape`'s material standing on the rectangle `lo`..`hi`
    (in (u, v)) of the plane n.p = w0: its volume within a `_SLAB`-thick
    slab just over the plane, over the slab's thickness (exact for walls
    square to the plane). With the port feature's tool `solids`, only what
    stands within them counts (the face's own outline, as the grid clips
    it): each solid as it lies (a cut's tool, over its floor) or moved
    `_SLAB` along n (an add's tool, under its end), whichever holds more.
    With `within` (tool boxes, `(xmin, ymin, zmin, xmax, ymax, zmax)`),
    only the material inside their union counts (the named features').
    None if the boolean fails (the grid's figure stands)."""
    origin = tuple(lo[0] * a + lo[1] * b + w0 * c for a, b, c in zip(u, v, n))
    try:
        slab = BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*origin), gp_Dir(*n), gp_Dir(*u)), hi[0] - lo[0], hi[1] - lo[1],
                                   _SLAB).Shape()
        if within:
            clip = None
            for box in within:
                solid = BRepPrimAPI_MakeBox(gp_Pnt(*box[:3]), gp_Pnt(*box[3:])).Shape()
                clip = solid if clip is None else _done(nd_fuse(clip, solid), feature, "overlap")
            slab = _done(nd_common(slab, clip), feature, "overlap")
        if not solids:
            return _overlap(shape, slab, feature) / _SLAB
        with _kernel_errors(feature, f"{feature}: measuring what overlaps the port's face failed"):
            common = _done(nd_common(shape, slab), feature, "overlap")
        if not faces_of(common):
            return 0.0
        up = gp_Trsf()
        up.SetTranslation(gp_Vec(*(_SLAB * c for c in n)))
        total = 0.0
        for solid in solids:
            total += max(_overlap(common, solid, feature), _overlap(common, solid.Moved(TopLoc_Location(up)), feature))
        return total / _SLAB
    except Exception:  # measuring only: the grid's figure stands
        return None


def _overlap(a, b, feature) -> float:
    """vol(a ∩ b) of two placed bodies."""
    with _kernel_errors(feature, f"{feature}: measuring what overlaps the port's face failed"):
        common = _done(nd_common(a, b), feature, "overlap")
        return volume_props(common).Mass() if faces_of(common) else 0.0


def _opposite_role(node: Built, tag: Tag, n: Vec) -> str | None:
    """The role of the port's feature facing the other way (`shelf.start`
    for `shelf.end`), by the normals it recorded, or None."""
    roles = node.roles.get((tag.feature, tag.index), {})
    for (role, key), normal in roles.items():
        if isinstance(normal, tuple) and len(normal) == 3 and _dot(_unit(normal), n) < -1 + 1e-9:
            name = role if key is None else f"{role}[{key}]"
            prefix = tag.feature.name if tag.index is None else f"{tag.feature.name}[{tag.index}]"
            return f"{prefix}.{name}"
    return None


def _angle_deg(a: Vec, b: Vec) -> float:
    return math.degrees(math.acos(max(-1.0, min(1.0, _dot(a, b)))))


def _shown(v: Vec) -> str:
    """A direction in a message, in brackets: `(-z)` for an axis, else its
    components to two decimals: `(0, 0.19, -0.98)`."""
    name = direction_name(v)
    if not name.startswith("("):
        return f"({name})"
    return "(" + ", ".join(f"{round(c, 2) + 0.0:g}" for c in v) + ")"


def _as_load(v: Vec) -> str:
    """How a message spells `load=` for a direction: `"+z"` or a tuple."""
    name = direction_name(v)
    return f'"{name}"' if not name.startswith("(") else _shown(v)


def _local_frame(built: Built, node: Built, port: Port) -> tuple[Vec, Vec] | None:
    """`(origin, n)` of datum or frame port `port`'s frame in `node`'s own
    axes (the body as modelled), or None when the frame cannot be found."""
    origin = port
    while origin.via is not None:
        origin = origin.via
    try:
        frame = port_frame(built, origin).frame
    except AicadError:
        return None
    o, n = frame.origin, _unit(frame.n)
    if node.placement is not None:
        back = node.placement.Inverted()
        p = gp_Pnt(*o).Transformed(back)
        w = gp_Vec(*n).Transformed(back)
        o, n = (p.X(), p.Y(), p.Z()), _unit((w.X(), w.Y(), w.Z()))
    return o, n


def _datum_faces(built: Built, node: Built, port: Port) -> tuple[list, Vec | None] | None:
    """The planar faces of `node`'s body as modelled that lie in the plane
    of datum or frame port `port` (round 2 revisions: a lid's seat on a
    datum is read by the plate's top round its lip), and their common
    outward normal (None when they face both ways); None when none lies
    there or the frame cannot be found."""
    local = _local_frame(built, node, port)
    if local is None:
        return None
    o, n = local
    faces, normals = [], set()
    for face in faces_of(node.local_body.shape):
        if not is_planar(face):
            continue
        m = _unit(plane_normal(face))
        if abs(_dot(m, n)) < 1 - 1e-9 or abs(_dot(tuple(c - q for c, q in zip(centroid(face), o)), n)) > 1e-6:
            continue
        faces.append(face)
        normals.add(1 if _dot(m, n) > 0 else -1)
    if not faces:
        return None
    return faces, (tuple(c * next(iter(normals)) for c in n) if len(normals) == 1 else None)


def _loaded(node: Built, port: Port, load: Vec, profile: Profile, given=None, lies_on=None,
            frame=None) -> list[Diagnostic]:
    """`load-on-brace` and `load-across-layers` on a loaded port whose face
    or frame is on `node`'s body, `load` in that body's axes. Every face of
    the port is read: faces facing different ways are a `load-on-brace` of
    their own (the load cannot press square into them all). `given` is
    (the part, the load in its axes) when a forwarding port gave the load
    in its assembly's axes: messages name both, and the fix's `load=` is
    in the assembly's axes. `lies_on` is a datum or frame port's `(faces,
    normal)` (`_datum_faces`) and `frame` its frame's `(origin, n)` in the
    body's axes (`_local_frame`): `load-on-brace` reads the faces lying in
    its plane by their outward normal (both ways: faces facing different
    ways), or, with none there, the frame's n as the face's outward normal
    (final review B2: an arm's underside given as a frame); `load-across-
    layers` reads the faces only. A curved face is not read."""
    faces, normals = [], []
    if port.kind == "face":
        _tag, faces = _port_faces(node, port.ref)
        faces = [f for f in faces if is_planar(f)]
        for face in faces:
            m = _unit(plane_normal(face))
            if not any(_dot(m, k) > 1 - 1e-9 for k in normals):
                normals.append(m)
    elif lies_on is not None:
        faces = list(lies_on[0])
        n0 = lies_on[1]
        if n0 is not None:
            normals = [n0]
        elif frame is not None:
            normals = [frame[1], tuple(-c + 0.0 for c in frame[1])]
    elif frame is not None:
        normals = [frame[1]]
    diags = []
    shown = _shown(load)
    back, axes = tuple(-c + 0.0 for c in load), ""
    if given is not None and any(abs(a - b) > 1e-9 for a, b in zip(given[1], load)):
        axes = f" in {node.part.path}'s axes"
        shown = f"({_shown(given[1])[1:-1]} in {given[0].path}'s axes, {shown[1:-1]} in {node.part.path}'s)"
        back = tuple(-c + 0.0 for c in given[1])
    n = normals[0] if len(normals) == 1 else None
    message = None
    note = ""
    if given is not None and given[2] is not None and _angle_deg(load, _unit(given[2])) > 10.0:
        note = (f"; {node.part.path} is mounted so its declared load {_shown(given[2])} is not {given[0].path}'s: "
                f"the load given there is {_shown(load)} in {node.part.path}'s axes, "
                f"{_angle_deg(load, _unit(given[2])):.0f}deg from it")
    if len(normals) > 1:
        theta = max(_angle_deg(load, tuple(-c for c in m)) for m in normals)
        listed = _listed([direction_name(m) if not direction_name(m).startswith("(") else _shown(m) for m in normals])
        message = (f"{port}'s faces face different ways (normals {listed}): its load {shown} cannot press square "
                   f"into them all; put a loaded port on one flat face, square to its load")
    elif n is not None:
        theta = _angle_deg(load, tuple(-c for c in n))
        if theta > _PULLS_OFF:
            message = (f"{port}'s load {shown} pulls the mating part off its face (normal {_shown(n)[1:-1]}{axes}): it "
                       f"would hang from the fixings, with the brace above it; a bracket carries its load on a face "
                       f"the load presses into, with the brace below; if the part is modelled upside down, give "
                       f"the load in its own axes (load={_as_load(back)})")
        elif _SLOPE[0] < theta < _SLOPE[1]:
            message = (f"{port}'s load {shown} bears on a face sloped {theta:.0f}deg to it (normal "
                       f"{_shown(n)[1:-1]}{axes}): the mating part would slide down it, as on a brace's diagonal; "
                       f"carry it on a face square to the load (within {_SLOPE[0]:.0f}deg), with the brace below")
    if message is not None:
        message += note
        where = centroid(faces[0]) if faces else frame[0] if frame is not None else None
        diags.append(Diagnostic(WARNING, "load-on-brace", str(port), message, source=port._source,
                                measured=Quantity(theta, "angle"), location=where, flags=frozenset({port})))
    if process_of(node.part, profile).value in LAYERED:
        if port.kind != "face" and lies_on is not None:
            diags += _across_layers(node, port, load, *lies_on, profile)
        else:
            diags += _across_layers(node, port, load, faces, n, profile)
    return diags


def _across_layers(node: Built, port: Port, load: Vec, faces: list, n: Vec | None, profile: Profile):
    """`load-across-layers`: the load within 45deg of the print direction,
    unless it presses toward the bed and, under at least 90% of a grid of
    points on the port's faces (`_column_share`), the part's material
    reaches down to its lowest level along the print direction. A
    datum or frame port is read by the faces lying in its plane
    (`_datum_faces`); with none, it has no column to show. The print
    direction is the part's own (L1: `print_direction_of`)."""
    d = _unit(print_direction_of(node.part, profile).value)
    along = _dot(load, d)
    if abs(along) < math.cos(math.radians(_ACROSS)) - 1e-12:
        return []
    share = None
    if along < 0 and n is not None:
        share = _column_share(node.local_body.shape, faces, n, d)
        if share is not None and share >= _COLUMN_SHARE:
            return []
    across = min(((0, 1, 0), (1, 0, 0), (0, 0, 1)), key=lambda axis: abs(_dot(load, axis)))
    message = (f"{port}'s load {_shown(load)} runs within {_ACROSS:.0f}deg of the print direction "
               f"({direction_name(d)}): it pulls the layers apart; print the part on its side: give class "
               f"{type(node.part).__name__} print_direction = {across} (an axis across the load, in its own axes), "
               f"or [fdm] print_direction for every part")
    if share is not None:
        message += (f"; {share * 100:.0f}% of its face has material under it down to the bed ("
                    f"{_COLUMN_SHARE * 100:.0f}% would be a column in compression)")
    location = centroid(faces[0]) if faces else None
    return [Diagnostic(WARNING, "load-across-layers", str(port), message, source=port._source,
                       measured=Quantity(_angle_deg(tuple(-c for c in load) if along < 0 else load, d), "angle"),
                       expected=Bound(">", Quantity(_ACROSS, "angle")), location=location, flags=frozenset({port}))]


def _on_faces(faces: list, n: Vec) -> list:
    """Points on `faces` (planar, in one plane square to `n`): cell centres
    of a 9 x 9 grid over their rectangle in `_basis(n)`, those inside a face
    (each face's own outline, holes left out), the grid refined (18, 36, ...
    up to 144 a side) until at least 81 lie on the faces, so a ring rim or a
    thin annulus is sampled on itself, not over its hole (round 2
    revisions)."""
    u, v = _basis(n)
    loc = _to_local(n, u)
    lo, hi = [math.inf, math.inf], [-math.inf, -math.inf]
    for face in faces:
        x0, y0, _z0, x1, y1, _z1 = _tight_bounds(face, loc)
        lo, hi = [min(lo[0], x0), min(lo[1], y0)], [max(hi[0], x1), max(hi[1], y1)]
    w0 = _dot(centroid(faces[0]), n)
    planes = [(BRepAdaptor_Surface(face).Plane(), IntTools_FClass2d(face, _EPS)) for face in faces]
    points: list = []
    grid = _COLUMN_GRID
    while True:
        points = []
        for i in range(grid):
            for j in range(grid):
                a = lo[0] + (i + 0.5) * (hi[0] - lo[0]) / grid
                b = lo[1] + (j + 0.5) * (hi[1] - lo[1]) / grid
                p = tuple(a * x + b * y + w0 * z for x, y, z in zip(u, v, n))
                for plane, inside in planes:
                    pu, pv = ElSLib.Parameters_s(plane, gp_Pnt(*p))
                    if inside.Perform(gp_Pnt2d(pu, pv)) == TopAbs_IN:
                        points.append(p)
                        break
        if len(points) >= _COLUMN_GRID ** 2 or grid >= _COLUMN_GRID_MAX:
            return points
        grid *= 2


def _column_share(shape, faces: list, n: Vec, d: Vec) -> float | None:
    """The share of the points on `faces` (`_on_faces`; those with material
    just under the face and none just over it) under which the body's
    material, along -`d`, ends at its lowest level along `d` (the bed) with
    every air gap on the way bridged. A gap is bridged when, both ways along
    u or both ways along v (`_basis(d)`), the layer over it is held: just
    under the gap's ceiling (`_HOLD` below it) a horizontal ray meets
    material, the same ray just over the gap's floor meets material too
    (the side stands on the floor: what hangs from the ceiling, a jaw pad
    or an arm's underside sloping to its tip, does not), and just over the
    ceiling (`_HOLD` above) the ray crosses no air on
    the way there without material straight above that air (the ceiling
    goes on to the wall: a sloped ceiling, an arch or a pointed vent's top,
    may rise over the ray; open sky past an arm's end may not): the wall
    beside a slot or vent carries the layer that spans it (a rim over a case's vents, round 2 revisions; a shelf between
    two sides). A gap open to one side is not: a C's or clamp's mouth under
    its arm, even with a foot or a lip below it, and material that stands
    beyond the ceiling's end (a fin past an arm's tip) holds nothing (final
    review B1, bounded in round 2). None: no point is on the face."""
    floor = _tight_bounds(shape, _to_local(d, _basis(d)[0]))[2]
    u, v = _basis(d)
    classifier = _Classifier(shape)
    hits = IntCurvesFace_ShapeIntersector()
    hits.Load(shape, _EPS)
    side = IntCurvesFace_ShapeIntersector()
    side.Load(shape, _EPS)

    def crossings(p: Vec, e: Vec) -> list[float]:
        side.Perform(gp_Lin(gp_Pnt(*p), gp_Dir(*e)), 0.0, 1e7)
        return sorted(side.WParameter(k) for k in range(1, side.NbPnt() + 1))

    def held(top: Vec, e: Vec, low: Vec) -> bool:
        # top: a point on the gap's ceiling. Just under it, the ray along e meets the material beside the gap
        # at `reach`; just over it, the ceiling's own material must carry the layer that far: every stretch of
        # air the ray crosses on the way has material straight above it (an arch's or a pointed vent's sloped
        # ceiling rising over the ray), never open sky (past an arm's end, before a fin or a lip beyond it)
        under = tuple(c - _HOLD * x for c, x in zip(top, d))
        over = tuple(c + _HOLD * x for c, x in zip(top, d))
        # and the side stands on the gap's floor: the same ray just over the floor meets material too, which
        # a slot's wall, an arch's jamb or a hole's side does, and what hangs from the ceiling (a jaw pad, an
        # arm's underside sloping down to its tip) never does (round 3 of the final review)
        if not crossings(tuple(c + _HOLD * x for c, x in zip(low, d)), e):
            return False
        found = crossings(under, e)
        if not found:
            return False
        reach = found[0]
        ts = crossings(over, e)  # from inside the ceiling: exit, entry, exit, ...
        for a, b in zip(ts[0::2], ts[1::2] + [math.inf]):
            if a >= reach:
                break
            mid = (a + min(b, reach)) / 2
            if _first_hit(side, tuple(c + mid * x for c, x in zip(over, e)), d) == math.inf:
                return False
        return True

    def bridged(top: Vec, low: Vec) -> bool:
        return any(held(top, e, low) and held(top, tuple(-c for c in e), low) for e in (u, v))

    on, columns = 0, 0
    for p in _on_faces(faces, n):
        start = tuple(c - _SIDE * e for c, e in zip(p, n))
        if not classifier.inside(start) or classifier.inside(tuple(c + _SIDE * e for c, e in zip(p, n))):
            continue
        on += 1
        need = _dot(start, d) - floor
        hits.Perform(gp_Lin(gp_Pnt(*start), gp_Dir(*(-c for c in d))), 0.0, need + 1.0)
        ts = sorted(hits.WParameter(k) for k in range(1, hits.NbPnt() + 1))
        # the last crossing straight down is where the material under the point ends: it must be the bed
        if not ts or ts[-1] < need - 1e-6:
            continue
        # from inside the material the crossings alternate exit, entry, ...: each gap runs from its ceiling
        # (ts[0], ts[2], ...) down to its floor (ts[1], ts[3], ...)
        if all(bridged(tuple(c - a * e for c, e in zip(start, d)), tuple(c - b * e for c, e in zip(start, d)))
               for a, b in zip(ts[0::2], ts[1::2])):
            columns += 1
    return None if on == 0 else columns / on


_BEARS_MIN = 1.0  # mm²: another part's material over less of a loaded face than this does not bear on it


_OUTSIDE = 1e-3  # mm: a face this close to the assembly's outer extent along its normal is at the outside


_PAYLOAD = math.cos(math.radians(45.0))  # a load pressing down within 45deg into a face up within 45deg


def _unsupported_loads(built: Built) -> list[Diagnostic]:
    """`load-unsupported` on each loaded face port of a part inside an
    assembly (the root is an assembly; a single part's loads are all the
    world's): it warns when no other part bears on the port's faces (their
    material in a `_SLAB` slab over them under `_BEARS_MIN`), the load is no
    payload (pressing down into a face that faces up: jars, toys, a lid sat
    on, which the model does not hold), and either the face lies inside the
    assembly's outer extent along its normal, where no floor or wall reaches
    it (storage_box-1's raised bottom loaded "up"), or it lies at the
    outside but its load points down on a face that does not face up (round
    1's cleat face loaded "down" against the wall: a floor or wall holds a
    part up, never down). A payload nothing bears on warns when a part meant
    to rest on it stands clear (`_clear_payload`). The assembly's +z is up.
    Path and source are the port's; its flags the port; `measured` how far
    inside the face lies, or the payload's gap."""
    if built.part.kind != "assembly":
        return []
    leaves = [n for n in _walk(built) if n.part.kind == "part" and n.body is not None]
    if not leaves:
        return []
    diags = []
    for node in _walk(built):
        if node.part.kind == "tool":
            continue
        for port in node.part.ports.values():
            if port.load is None or port.kind != "face" or not (port.via is None or port.own_load):
                continue
            face_node = _face_node(built, port)
            if face_node is None or face_node.body is None or face_node.part.kind == "tool":
                continue
            found = _unsupported(built, node, face_node, port, leaves)
            if found is not None:
                diags.append(found)
    return diags


def _unsupported(built: Built, node: Built, face_node: Built, port: Port, leaves: list[Built]) -> Diagnostic | None:
    origin = port
    while origin.via is not None:
        origin = origin.via
    try:
        faces = [key.face for key in built.faces(origin.ref)]
    except AicadError:
        return None
    faces = [f for f in faces if is_planar(f)]
    if not faces:
        return None
    n = _unit(plane_normal(faces[0]))
    if any(_dot(_unit(plane_normal(f)), n) < 1 - 1e-9 for f in faces[1:]):
        return None  # faces facing different ways: load-on-brace's
    load = _unit(_world_vec(node, _unit(port.load)))
    others = [leaf for leaf in leaves if leaf is not face_node]
    if _bearing_area(faces, n, others, port) >= _BEARS_MIN:
        return None
    w = _dot(centroid(faces[0]), n)
    local = _to_local(n, _basis(n)[0])
    if load[2] <= -_PAYLOAD and n[2] >= _PAYLOAD:
        # a payload (jars, toys, a lid sat on) the model need not hold; unless a part meant to rest on it stands
        # clear (round 3's scorer: a bracket arm lowered 10mm under its shelf)
        return _clear_payload(built, port, face_node, faces, n, w, local, others)
    extent = max(_tight_bounds(leaf.body.shape, local)[5] for leaf in leaves)
    inside = extent - w
    root = built.part.path
    direction = direction_name(n) if not direction_name(n).startswith("(") else _shown(n)[1:-1]
    head = f"nothing bears on {port}: no part of {root} touches its face, and "
    tail = ("state the load where the parts touch (a box stands on its walls' bottom edges, a cabinet hangs on its "
            "cleat's bevel), or move the port to the face that bears")
    if inside > _OUTSIDE:
        message = (f"{head}it lies {_mm_text(inside)} inside {root}'s outer face along {direction} (where a floor or "
                   f"wall would be), so nothing outside reaches it either; {tail}")
        measured = Quantity(inside, "length")
    elif load[2] < -1e-9:
        message = (f"{head}its load {_shown(load)} points down on a face at {root}'s outside (normal {direction}): "
                   f"a floor or wall holds a part up, it does not press it down; {tail}")
        measured = None
    else:
        return None
    return Diagnostic(WARNING, "load-unsupported", str(port), message, source=port._source, measured=measured,
                      location=centroid(faces[0]), flags=frozenset({port}))


_PAYLOAD_TAIL = ("bring them into contact (check the heights they are placed at), or move the port to the face that "
                 "bears")


def _clear_payload(built: Built, port: Port, face_node: Built, faces: list, n: Vec, w: float, local,
                   others: list[Built]) -> Diagnostic | None:
    """`load-unsupported` on a payload face port nothing bears on, when a
    part meant to rest on it stands clear of it: a part jointed or placed on
    the port (measured: the gap to its lowest point along `n`), or else
    another part's loaded face facing it (normals opposite), over its faces
    by a gap under the payload part's own extent along `n` (a support
    lowered by part of itself, not a shelf a storey down), overlapping them
    by `_BEARS_MIN` or more seen along `n`, with no other part's material
    in between: the nearest such face (measured: its gap)."""
    found: tuple[float, str] | None = None
    for mate in _mates(built, port):
        for leaf in _leaves(mate):
            if leaf is face_node:
                continue
            gap = _tight_bounds(leaf.body.shape, local)[2] - w
            if gap > _OUTSIDE and (found is None or gap < found[0]):
                found = (gap, f"{leaf.part.path} is jointed to it but stands {_mm_text(gap)} clear of its face")
    if found is None:
        found = _facing_load(built, port, face_node, faces, n, w, local, others)
    if found is None:
        return None
    gap, why = found
    message = f"nothing bears on {port}: {why}; {_PAYLOAD_TAIL}"
    return Diagnostic(WARNING, "load-unsupported", str(port), message, source=port._source,
                      measured=Quantity(gap, "length"), location=centroid(faces[0]), flags=frozenset({port}))


def _facing_load(built: Built, port: Port, face_node: Built, faces: list, n: Vec, w: float, local,
                 others: list[Built]) -> tuple[float, str] | None:
    """The nearest other part's loaded face over the payload `faces` that
    is meant to rest on them (`_clear_payload`), as (gap, why), or None."""
    lo, hi = _tight_bounds(face_node.body.shape, local)[2::3]
    reach = hi - lo
    best: tuple[float, str] | None = None
    for loaded, leaf, qfaces in _loaded_faces(built):
        if leaf is face_node or not all(_dot(_unit(plane_normal(f)), n) < -1 + 1e-6 for f in qfaces):
            continue
        gap = min(_dot(centroid(f), n) for f in qfaces) - w
        if not _OUTSIDE < gap < reach or (best is not None and gap >= best[0]):
            continue
        between = _between(faces, qfaces, n, gap, port)
        if between is None or volume_props(between).Mass() < _BEARS_MIN * gap:
            continue  # they do not overlap seen along n
        if any(_overlap(o.body.shape, between, port) > _BEARS_MIN * _SLAB for o in others if o is not leaf):
            continue  # something stands between them: it is not meant to rest here
        best = (gap, f"{loaded}, loaded against it, is meant to rest on it but stands {_mm_text(gap)} clear of its "
                     "face")
    return best


def _between(faces: list, qfaces: list, n: Vec, gap: float, feature):
    """The solid between `faces` (facing `n`) and `qfaces` (facing them,
    `gap` along `n`), where they overlap seen along `n`; None if empty."""
    up, down = gp_Vec(*(gap * c for c in n)), gp_Vec(*(-gap * c for c in n))
    out = None
    for face in faces:
        rise = BRepPrimAPI_MakePrism(face, up).Shape()
        for qface in qfaces:
            fall = BRepPrimAPI_MakePrism(qface, down).Shape()
            with _kernel_errors(feature, f"{feature}: measuring what overlaps the port's face failed"):
                common = _done(nd_common(rise, fall), feature, "overlap")
            if not faces_of(common):
                continue
            if out is None:
                out = common
            else:
                with _kernel_errors(feature, f"{feature}: measuring what overlaps the port's face failed"):
                    out = _done(nd_fuse(out, common), feature, "overlap")
    return out


def _loaded_faces(built: Built) -> list[tuple[Port, Built, list]]:
    """Every loaded port in the tree whose faces can be found, once each
    (a forwarded port by the port it re-exposes, unless it gives a load of
    its own): (the port, the part whose body its faces are on, those faces
    placed and planar). A face port gives its faces; a datum or frame port
    the faces of its part lying in its plane (`_datum_faces`)."""
    out, seen = [], set()
    for node in _walk(built):
        if node.part.kind == "tool":
            continue
        for port in node.part.ports.values():
            if port.load is None or (port.via is not None and not port.own_load):
                continue
            origin = port
            while origin.via is not None:
                origin = origin.via
            leaf = _face_node(built, port)
            if leaf is None or leaf.body is None or leaf.part.kind == "tool" or (id(port), id(origin)) in seen:
                continue
            seen.add((id(port), id(origin)))
            if port.kind == "face":
                try:
                    faces = [key.face for key in built.faces(origin.ref)]
                except AicadError:
                    continue
            else:
                lies = _datum_faces(built, leaf, port)
                if lies is None:
                    continue
                where = None if leaf.placement is None else TopLoc_Location(leaf.placement)
                faces = [f if where is None else TopoDS.Face(f.Moved(where)) for f in lies[0]]
            faces = [f for f in faces if is_planar(f)]
            if faces:
                out.append((port, leaf, faces))
    return out


def _unstated_loads(built: Built) -> list[Diagnostic]:
    """`load-unstated` on each joint, anywhere in the tree, with a hardware
    hole-pattern port at an end (round 3's enclosure-2: a board on its
    standoffs), when neither part (the bodies the two ends' faces are on)
    states a load on a face that touches the other: a loaded port
    (`_loaded_faces`) with any of its faces borne on by the other part's
    material, `_BEARS_MIN` or more in a `_SLAB` slab over it. Path the
    anchor's port; source the joint's line; flags both ends, so an allow on
    either covers it."""
    diags, loaded = [], None
    for node in _walk(built):
        for j in node.part.joints:
            ends = (j.anchor, j.moving)
            if not all(isinstance(e, Port) for e in ends):
                continue
            if not any(e.kind == "pattern" and e.hardware is not None for e in ends):
                continue
            a, b = (_face_node(built, e) for e in ends)
            if a is None or b is None or a is b:
                continue
            if any(x.body is None or x.part.kind == "tool" for x in (a, b)):
                continue
            if loaded is None:
                loaded = _loaded_faces(built)
            if any(_touches(faces, b if leaf is a else a, port)
                   for port, leaf, faces in loaded if leaf is a or leaf is b):
                continue
            diags.append(_unstated(node, j, a, b))
    return diags


def _touches(faces: list, other: Built, feature) -> bool:
    """Whether `other`'s material bears on any of `faces`, each read along
    its own outward normal."""
    return any(_bearing_area([f], _unit(plane_normal(f)), [other], feature) >= _BEARS_MIN for f in faces)


def _unstated(node: Built, j, a: Built, b: Built) -> Diagnostic:
    prefix = f"{node.part.path}."

    def rel(text: str) -> str:
        return text[len(prefix):] if text.startswith(prefix) else text

    carrier, carried = rel(a.part.path), rel(b.part.path)
    message = (f"{rel(str(j.anchor))} carries {carried} through a hole pattern, but no load is stated where they "
               f"touch; give the face of {carried} that rests on {carrier} a load into it (a board's underside "
               f"load=\"up\"), or the face of {carrier} it rests on (standoff tops load=\"down\")")
    return Diagnostic(WARNING, "load-unstated", str(j.anchor), message, source=getattr(j, "_source", None),
                      flags=frozenset({j.anchor, j.moving}))


def _mm_text(value: float) -> str:
    return f"{round(value, 2) + 0.0:g}mm"


def _bearing_area(faces: list, n: Vec, others: list[Built], feature) -> float:
    """The area of the other parts' material standing in a `_SLAB` slab over
    `faces` (placed), along `n`: what bears on them."""
    total = 0.0
    shift = gp_Vec(*(_SLAB * c for c in n))
    for face in faces:
        slab = BRepPrimAPI_MakePrism(face, shift).Shape()
        box = Bnd_Box()
        BRepBndLib.Add_s(slab, box)
        for leaf in others:
            near = Bnd_Box()
            BRepBndLib.Add_s(leaf.body.shape, near)
            if box.IsOut(near):
                continue
            try:
                total += _overlap(leaf.body.shape, slab, feature) / _SLAB
            except AicadError:
                continue
    return total


def _openings(built: Built, profile: Profile) -> list[Diagnostic]:
    """`opening-too-small` for every placed `Tool` with an `approach`, in
    each assembly of the tree, in tree order."""
    diags = []
    for node in _walk(built):
        for child in node.children.values():
            if child.part.kind == "tool" and child.body is not None and approach_of(child.part) is not None:
                diags += _opening(node, child, profile)
    return diags


def _hosts(assembly: Part, tool: Part) -> set[int]:
    """The parts (by id) the tool is seated on: the owners of the ports it
    is jointed to or placed on, and of the ports those forward."""
    ports = []
    for j in assembly.joints:
        ends = (j.anchor, j.moving)
        for mine, other in (ends, ends[::-1]):
            if isinstance(mine, Port) and mine.owner is tool and isinstance(other, Port):
                ports.append(other)
    placement = tool.__dict__.get("_placement")
    if placement is not None and isinstance(placement.ref, Port):
        ports.append(placement.ref)
    out = set()
    for port in ports:
        while port is not None:
            owner = port.owner
            while owner is not None and owner is not assembly:  # its part and each part holding it
                out.add(id(owner))
                owner = owner.owner
            port = port.via
    return out


def _opening(asm: Built, tool: Built, profile: Profile) -> list[Diagnostic]:
    """The tool's placed body swept out along its approach (in the world)
    by the assembly's diagonal, against every other part's placed body
    (after cuts) but its host's: each overlap over max(1e-3mm³, the boolean
    noise floor) names the part hit and where along the approach, from the
    tool's seat (its origin), the overlap starts and ends."""
    part = tool.part
    a = approach_of(part)
    if tool.placement is not None:
        vec = gp_Vec(*a).Transformed(tool.placement)
        a = (vec.X(), vec.Y(), vec.Z())
    a = _unit(a)
    seat = tool.to_world((0.0, 0.0, 0.0))
    hosts = _hosts(asm.part, part)
    bodies = [node for node in _walk(asm) if node is not asm and node.body is not None]
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    for node in bodies:
        b = _tight_bounds(node.body.shape)
        lo, hi = [min(x, y) for x, y in zip(lo, b[:3])], [max(x, y) for x, y in zip(hi, b[3:])]
    reach = math.dist(lo, hi)
    others = [node for node in bodies if node.part.kind != "tool" and id(node.part) not in hosts]
    if not others or reach <= 0:
        return []
    shape = tool.body.shape
    floor = max(_OPENING_MIN, _noise(volume_props(shape).Mass()))
    loc = _to_local(a, _basis(a)[0])
    seat_w = _dot(seat, a)
    diags, hit = [], set()
    with _kernel_errors(part, f"{part.path}: sweeping the tool along its approach failed"):
        swept = _swept(shape, tuple(c * reach for c in a), part)
        for node in others:
            common = _done(nd_common(swept, node.body.shape), part, "opening")
            if not faces_of(common) or volume_props(common).Mass() <= floor:
                continue
            b = _tight_bounds(common, loc)
            diags.append(_opening_diag(asm.part, part, node.part, a, b[2] - seat_w, b[5] - seat_w))
            hit.add(id(node))
        diags += _overmold_inside(asm, tool, loc, seat_w, hit, profile)
    return diags


def _overmold_inside(asm: Built, tool: Built, loc, seat_w: float, hit: set, profile: Profile) -> list[Diagnostic]:
    """For a connector's plug that cuts a part (`Cut(..., by=plug)`) and
    clears it: the part's outer face, along the approach from the seat, is
    where the plug's body leaves the part's material as modelled (before
    the cut). Deeper than the tip's insertion length, the overmold must
    enter the wall; the opening fits this plug's overmold, but cables'
    overmolds vary, so it warns, naming the size cut and the typical range.

    And the mouth's recess (M2d Task 5 fix round 1): where a cable's
    overmold stops, the outer face or, for a plug that counterbores
    (`counterbore`), the front of its overmold's box, whichever is nearer
    the mouth. Deeper than the connector's `max_recess` (typical: about
    1mm), or than the part's `min_wall` where that is larger (a web thinned
    in front of the socket prints no thinner), it warns: the plug's tip
    enters only what is left of its length."""
    connector = tool.part.params().get("connector")
    if connector is None:
        return []
    tip = connector.tip_length.value
    bore = tool.part.params().get("counterbore")
    bore = 0.0 if bore is None else bore.value
    diags = []
    for cut in asm.part.cuts:
        if not any(t is tool.part for t in cut.tools):
            continue
        target = asm.children.get(cut.target.name)
        if target is None or target.own is None or any(id(n) in hit for n in _walk(target)):
            continue
        shape = target.own.shape
        if target.placement is not None:
            shape = shape.Moved(TopLoc_Location(target.placement))
        common = _done(nd_common(tool.body.shape, shape), tool.part, "opening")
        if not faces_of(common) or volume_props(common).Mass() <= _OPENING_MIN:
            continue
        outer = _tight_bounds(common, loc)[5] - seat_w
        if outer > tip + 1e-6 and bore <= 0:
            diags.append(_overmold_diag(tool.part, target.part, connector, outer))
            continue
        recess = min(outer, tip - bore)
        limit, why = connector.max_recess.value, f"{connector}'s max_recess"
        if getattr(connector, "typical", False):
            why += ", typical"
        if "thin-wall" in PROCESSES[process_of(target.part, profile).value].lints and \
                profile.min_wall.value > limit:
            limit, why = profile.min_wall.value, f"{target.part.path}'s min_wall, the thinnest wall it prints"
        if recess > limit + 1e-6:
            diags.append(_recess_diag(tool.part, target.part, connector, recess, limit, why))
    return diags


def _recess_diag(tool: Part, target: Part, connector, recess: float, limit: float, why: str) -> Diagnostic:
    tip = connector.tip_length.value
    message = (f"{tool.path} ({connector} plug) seats {recess:.2f}mm inside {target.path}'s outer face: the plug's tip "
               f"enters only {max(tip - recess, 0.0):.2f}mm of its {tip:.2f}mm when a cable's overmold stops on the "
               f"wall; the mouth must be within about {limit:.2f}mm of the outside ({why}): thin the wall from "
               f"inside round the socket, or counterbore the outside with the plug "
               f"(Plug(connector={connector}, counterbore={connector}.tip_length))")
    return Diagnostic(WARNING, "opening-too-small", tool.path, message, source=_made_at(tool),
                      measured=Quantity(recess, "length"), expected=Bound("<=", Quantity(limit, "length")),
                      flags=frozenset({tool}))


def _overmold_diag(tool: Part, target: Part, connector, outer: float) -> Diagnostic:
    from aicad.catalog import OVERMOLD_RANGES

    tip = connector.tip_length.value
    c = tool.params().get("clearance")
    c = 0.0 if c is None else c.value
    w, h = connector.overmold_w.value + 2 * c, connector.overmold_h.value + 2 * c
    typical = ", typical" if getattr(connector, "typical", False) else ""
    ranges = OVERMOLD_RANGES.get(connector.name)
    if ranges is not None:
        (w0, w1), (h0, h1) = ranges
        vary = (f"overmolds run about {w0.value:g} to {w1.value:g} x {h0.value:g} to {h1.value:g}mm (typical), so a "
                f"cable's may not pass")
    else:
        vary = "another cable's overmold may not pass"
    message = (f"{tool.path} ({connector} plug) seats {outer:.2f}mm inside {target.path}'s outer face, deeper than "
               f"its {tip:.2f}mm tip ({connector}'s insertion length{typical}): the overmold must enter the wall "
               f"{outer - tip:.2f}mm, through an opening cut for a {w:.2f} x {h:.2f}mm overmold (with {c:g}mm "
               f"clearance), and {vary}; bring the socket within {tip:.2f}mm of the outer face")
    return Diagnostic(WARNING, "opening-too-small", tool.path, message, source=_made_at(tool),
                      measured=Quantity(outer - tip, "length"),
                      expected=Bound("<=", Quantity(0.0, "length")), flags=frozenset({tool}))


def _swept(shape, vec: Vec, feature):
    """`shape` swept along `vec`: the shape with the prism of each face
    that faces along `vec` (where the shape leaves a point it sweeps over,
    it crosses such a face), fused."""
    prisms = []
    for face in faces_of(shape):
        if is_planar(face) and _dot(plane_normal(face), vec) <= _EPS:
            continue
        prism = BRepPrimAPI_MakePrism(face, gp_Vec(*vec))
        prism.Build()
        if prism.IsDone() and volume_props(prism.Shape()).Mass() > _EPS:  # a face along vec sweeps no volume
            prisms.append(prism.Shape())
    if not prisms:
        return shape
    args, tools = List_TopoDS_Shape(), List_TopoDS_Shape()
    args.Append(shape)
    for prism in prisms:
        tools.Append(prism)
    fuse = BRepAlgoAPI_Fuse()
    fuse.SetArguments(args)
    fuse.SetTools(tools)
    fuse.SetNonDestructive(True)  # OCCT-082
    fuse.Build()
    return _done(fuse, feature, "sweep")


def _opening_diag(assembly: Part, tool: Part, hit: Part, a: Vec, start: float, end: float) -> Diagnostic:
    target = hit
    while target.owner is not None and target.owner is not assembly:
        target = target.owner
    connector = tool.params().get("connector")
    what = f"{connector} plug" if connector is not None else type(tool).__name__
    noun = "plug" if connector is not None else "tool"
    message = (f"{tool.path} ({what}) cannot reach its seat: moving out along {direction_name(a)} it hits {hit.path} "
               f"from {start:.2f}mm to {end:.2f}mm out; cut the opening with the {noun} "
               f"(Cut(self.{target.name}, by=self.{tool.name}))")
    if connector is not None:
        typical = ", typical" if getattr(connector, "typical", False) else ""
        message += (f" and bring the socket within {connector.tip_length} of the outer face ({connector}'s insertion "
                    f"length{typical})")
    return Diagnostic(WARNING, "opening-too-small", tool.path, message, source=_made_at(tool),
                      measured=Quantity(end - start, "length"), flags=frozenset({tool}))
