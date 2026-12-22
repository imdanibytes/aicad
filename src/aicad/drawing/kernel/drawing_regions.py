"""The region a cut removed from a made part's blank, read from its tools (drawings, round two): what a drawing
dimensions a cut by when `measure` names no face of it to read (a kit's cut placed on the owner's origin with a lift,
the gripper's shuttle slot) and for an assembly's `Cut` of the part (`Cut(leg, by=meeting)`: the table's mortises
and peg holes; the framing kit's birdsmouths and trims). Kernel.

Each tool the cut made (`Built.tools[(feature, index)]`), in the part's own axes, is moved into the shop frame and cut
down to the blank (`[0, X] x [0, Y] x [0, Z]`, the stock a shop starts from), and each separate solid of what is left
is one region. A tool kept as its solid is that solid; one kept as only its box (a box-shaped tool, or one whose
solid the evaluation dropped because no other feature shares its faces, `evaluate._shared_tool_solids`) is what of
its box the part's body does not fill, so a round or stadium tool is never read as its box. A region is read as:

- **a box** (six planar faces square to the shop axes): a pocket or mortise, open on one face of the blank along its
  depth axis (`depth` its extent there, `floor_pt` a point of its floor), or a cut-out through the blank along an
  axis open at both ends (`depth` None); `lo`, `hi` its corners, which locate it and give its plan sizes;
- **a prism** along a shop axis `j` (every face a plane or a cylinder along `j`, or a plane square to `j` at its
  ends): a birdsmouth, a plumb or angled trim, a round peg hole. A straight-sided one is given by its corners
  (`verts`, the distinct points of its section square to `j`), a round one (one cylinder) by its centre and
  diameter (`round`), a slot (two round ends of one radius) by its ends' centres and width (`slot`), a rectangle with
  its corners rounded as a box with their radii (`corners`); its depth along `j` where it stops short of the
  blank's far face (`outline`, which reads a measured pocket's walls too: `wall_outline`);
- **anything else**: its box (`lo`, `hi`) only, seen along its thinnest axis, with a note that its shape is not
  dimensioned (and its diameter, `bore`, when its one curved face is a cylinder: a vent drilled at a slant).

A region of a cut that removes several (a pegged breadboard's pegs) is `<path>#<n>`, 1-based, in the order of their
least corners; one alone keeps the cut's path."""
import numpy as np

from aicad.drawing.kernel.drawing_auto import to_shop_shape

class RegionError(Exception):
    """A tool's region could not be read (a boolean failed): the drawing notes the cut, never passes it."""


TOL = 1e-6  # mm: a face on the blank's own face, a corner on another
MIN_VOLUME = 1e-6  # mm3: less than this is a sliver of a boolean, not a region


def _tool_shape(box):
    """One `ToolBox` as a shape in the part's own axes: its solid, else its box."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Pnt

    if box.solid is not None:
        return box.solid
    return BRepPrimAPI_MakeBox(gp_Pnt(*box[:3]), gp_Pnt(*box[3:6])).Solid()


def _solids(shape) -> list:
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer

    out, ex = [], TopExp_Explorer(shape, TopAbs_SOLID)
    while ex.More():
        out.append(ex.Current())
        ex.Next()
    return out


def _unified(shape):
    """`shape` with the faces a boolean split on one surface joined again (an opening cut in two by the blank)."""
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain

    try:
        u = ShapeUpgrade_UnifySameDomain(shape, True, True, False)
        u.Build()
        return u.Shape()
    except Exception:  # noqa: BLE001 - an unjoined region reads as its box at worst
        return shape


def _volume(shape) -> float:
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return abs(props.Mass())


def _faces(shape) -> list:
    """`[(kind, data)]` of each face of `shape`: `("plane", (unit normal, point))`, `("cylinder", (unit axis,
    point on the axis, radius))` or `("other", None)`."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    out, ex = [], TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        srf = BRepAdaptor_Surface(TopoDS.Face(ex.Current()))
        t = srf.GetType()
        if t == GeomAbs_Plane:
            pl = srf.Plane()
            n, p = pl.Axis().Direction(), pl.Location()
            out.append(("plane", (np.array([n.X(), n.Y(), n.Z()]), np.array([p.X(), p.Y(), p.Z()]))))
        elif t == GeomAbs_Cylinder:
            cy = srf.Cylinder()
            d, p = cy.Axis().Direction(), cy.Location()
            out.append(("cylinder", (np.array([d.X(), d.Y(), d.Z()]), np.array([p.X(), p.Y(), p.Z()]),
                                     cy.Radius())))
        else:
            out.append(("other", None))
        ex.Next()
    return out


def _vertices(shape) -> list:
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    out, ex = [], TopExp_Explorer(shape, TopAbs_VERTEX)
    while ex.More():
        p = BRep_Tool.Pnt_s(TopoDS.Vertex(ex.Current()))
        out.append(np.array([p.X(), p.Y(), p.Z()]))
        ex.Next()
    return out


def _along(u, k: int) -> bool:
    return abs(abs(float(u[k])) - 1) < 1e-9


def _square(u, k: int) -> bool:
    return abs(float(u[k])) < 1e-9


def _open_ends(faces, size) -> dict:
    """`{(k, "lo" | "hi")}`: the blank's faces a region's planar faces lie on (where it opens to the outside)."""
    out = set()
    for kind, data in faces:
        if kind != "plane":
            continue
        n, p = data
        k = int(np.argmax(np.abs(n)))
        if not _along(n, k):
            continue
        if abs(p[k]) <= TOL:
            out.add((k, "lo"))
        elif abs(p[k] - size[k]) <= TOL:
            out.add((k, "hi"))
    return out


def _distinct(points, j: int) -> list:
    """The distinct points of `points` with their `j` coordinate dropped (set to the least), in a stable order."""
    seen, out = set(), []
    for p in sorted(points, key=lambda q: tuple(np.round(q, 6))):
        key = tuple(round(float(p[i]), 6) + 0.0 for i in range(3) if i != j)
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


def outline(faces, vertices, k: int, lo, hi) -> dict | None:
    """What the walls of a cut along shop axis `k` make in plan, from their `faces` (`_faces`) and `vertices`, `lo` and
    `hi` their box: `{"shape": "round", "round"}`, `{"shape": "slot", "slot"}`, `{"shape": "box"}` (with `corners`, each
    rounded corner's `(point on it, radius)`, where it has them) or `{"shape": "prism", "verts"}`; `{"shape": "other"}`
    for rounds of any other kind, and None when a wall leans or is neither flat nor round, so no plan of it says it
    all."""
    plan = [j for j in range(3) if j != k]
    flats, rounds = [], {}
    for kind, data in faces:
        if kind == "plane" and _along(data[0], k):
            continue
        if kind == "plane" and _square(data[0], k):
            flats.append(data)
        elif kind == "cylinder" and _along(data[0], k):
            c = np.array(data[1], float)
            c[k] = lo[k]
            rounds[tuple(round(float(x), 6) + 0.0 for x in (*c, data[2]))] = (c, float(data[2]))
        else:
            return None
    found = [rounds[key] for key in sorted(rounds)]
    if len(found) == 1 and not flats:
        return {"shape": "round", "round": (found[0][0], 2 * found[0][1])}
    if len(found) == 2 and abs(found[0][1] - found[1][1]) <= TOL:
        (c0, r), (c1, _) = found
        run = c1 - c0
        if all(abs(float(np.dot(n, run))) <= TOL and abs(abs(float(np.dot(n, p - c0))) - r) <= TOL for n, p in flats):
            return {"shape": "slot", "slot": (c0, c1, 2 * r)}
    sides = all(any(_along(n, j) and min(abs(p[j] - lo[j]), abs(p[j] - hi[j])) <= TOL for j in plan) for n, p in flats)
    if not found:
        return {"shape": "box"} if sides else {"shape": "prism", "verts": _distinct(vertices, k)}
    corners = []
    for c, r in found:
        out = np.zeros(3)
        for j in plan:
            out[j] = -1.0 if abs(c[j] - lo[j] - r) <= TOL else 1.0 if abs(hi[j] - c[j] - r) <= TOL else 0.0
        if np.count_nonzero(out) == 2:
            corners.append((c + r * out / np.sqrt(2.0), r))
    if sides and len(corners) == len(found):
        return {"shape": "box", "corners": corners}
    return {"shape": "other"}


def wall_outline(node, frame, feature, index, k: int, lo, hi) -> dict:
    """`outline` of the walls instance `index` of the cut `feature` left on `node`'s body, in the shop frame, with the
    `lo` and `hi` of its plan: the given box (its floor's) out to its walls, which stand clear of a floor whose edges
    are filleted. Leaning or curved walls, and a cut that left none, are `"shape": "other"`."""
    faces, vertices = [], []
    for key, tags in node.local_body.table.faces.items():
        if any(t.feature is feature and t.index == index and t.role not in ("start", "end") for t in tags):
            face = to_shop_shape(getattr(key, "face", key), node, frame, placed=False)
            faces += _faces(face)
            vertices += _vertices(face)
    lo, hi = np.array(lo, float), np.array(hi, float)
    for j in (j for j in range(3) if j != k and vertices):
        lo[j], hi[j] = min(lo[j], *(p[j] for p in vertices)), max(hi[j], *(p[j] for p in vertices))
    return {"lo": lo, "hi": hi, **((outline(faces, vertices, k, lo, hi) if faces else None) or {"shape": "other"})}


def read_region(solid, size) -> dict:
    """What one region (a solid in the shop frame) is: the module docstring's `{"shape": "box" | "prism" | "round" |
    "other", "k", "normal", "depth", "floor_pt", "lo", "hi", "verts", "round"}`."""
    from aicad.kernel.lint_common import tight_bounds

    box = tight_bounds(solid)
    lo, hi = np.array(box[:3]), np.array(box[3:])
    X = np.array(size, float)
    faces = _faces(solid)
    opened = _open_ends(faces, X)
    rec = {"shape": "other", "k": None, "normal": None, "depth": None, "floor_pt": None, "lo": lo, "hi": hi,
           "verts": None, "round": None}

    def closed_along(k):
        """`(normal, depth, floor point)` of a region closed at both ends along `k` (it opens onto a face inside the
        blank, a dowel hole in a tenon's shoulder): blind, its mouth taken at the end nearer the blank's face."""
        up = X[k] - hi[k] <= lo[k]
        u = np.eye(3)[k] * (1.0 if up else -1.0)
        floor = np.array(lo, float)
        floor[k] = lo[k] if up else hi[k]
        return u, float(hi[k] - lo[k]), floor

    def depth_along(k):
        """`(normal, depth, floor point)` of a region open at one end along `k`, else None."""
        ends = {e for kk, e in opened if kk == k}
        if len(ends) != 1:
            return None
        end = next(iter(ends))
        u = np.eye(3)[k] * (1.0 if end == "hi" else -1.0)
        floor = np.array(lo, float)
        floor[k] = lo[k] if end == "hi" else hi[k]
        return u, float(hi[k] - lo[k]), floor

    planar = [d for kind, d in faces if kind == "plane"]
    if len(faces) == 6 and len(planar) == 6 and all(any(_along(n, k) for k in range(3)) for n, _ in planar):
        rec["shape"] = "box"
        through = [k for k in range(3) if (k, "lo") in opened and (k, "hi") in opened]
        if through:
            k = min(through, key=lambda i: hi[i] - lo[i])
            rec.update(k=k, normal=np.eye(3)[k])
            return rec
        blind = [k for k in range(3) if depth_along(k) is not None]
        if blind:
            k = min(blind, key=lambda i: hi[i] - lo[i])
            u, d, floor = depth_along(k)
        else:  # open on no face of the blank: blind along its thinnest axis
            k = int(np.argmin(hi - lo))
            u, d, floor = closed_along(k)
        rec.update(k=k, normal=u, depth=d, floor_pt=floor)
        return rec
    for j in range(3):  # a prism along j: its sides along j, its ends square to it
        plan = outline(faces, _vertices(solid), j, lo, hi)
        if plan is None:
            continue
        rec["k"] = j
        got = depth_along(j)
        if (j, "lo") in opened and (j, "hi") in opened:
            rec["normal"] = np.eye(3)[j]
        elif got is not None:
            rec["normal"], rec["depth"], rec["floor_pt"] = got
        elif (j, "lo") in opened or (j, "hi") in opened:
            rec["normal"] = np.eye(3)[j]
        else:
            rec["normal"], rec["depth"], rec["floor_pt"] = closed_along(j)
        if plan["shape"] == "other":  # rounds along j with flats that are no corners of a box: their radius noted
            rec["rounded"] = (j, min(float(d[2]) for kind, d in faces if kind == "cylinder"))
        rec.update(plan)
        return rec
    return _other(rec, faces)


def _other(rec: dict, faces) -> dict:
    """A region of no shape read here (an oblique drill, a socket's bore): given by its box, seen along its thinnest
    axis; its smallest cylinder's diameter as `bore` when under half the next (a vent drilled at a slant through a
    tube's wall)."""
    lo, hi = rec["lo"], rec["hi"]
    k = int(np.argmin(hi - lo))
    radii = sorted({round(float(d[2]), 6) for kind, d in faces if kind == "cylinder"})
    # a drill through a tube's wall: its cylinder, well under the tube's own (the blank's round faces)
    bore = 2 * radii[0] if radii and (len(radii) == 1 or radii[0] < radii[1] / 2) else None
    rec.update(shape="other", k=k, normal=np.eye(3)[k], depth=None, floor_pt=None, bore=bore)
    return rec


def regions(node, frame, feature, index=None) -> list:
    """The regions `feature` (instance `index`) removed from `node`'s blank, each `read_region`'s record, ordered by
    their least corners; [] when its tools remove nothing inside the blank, None when it made no tool there. A
    boolean that fails raises `RegionError`."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Pnt

    from aicad.kernel.nondestructive import BooleanFailed, nd_common, nd_cut

    boxes = node.tools.get((feature, index)) or ()
    if not boxes:
        return None
    X = tuple(float(x) for x in frame.size)
    blank = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), gp_Pnt(*X)).Solid()
    body = None
    out = []
    for box in boxes:
        tool = to_shop_shape(_tool_shape(box), node, frame, placed=False)
        try:
            got = nd_common(tool, blank).Shape()
        except BooleanFailed:
            raise RegionError(f"{getattr(feature, 'path', feature)}: its tool could not be cut down to the blank") from None
        if box.solid is None and node.local_body is not None:  # only its box: what of it the body leaves empty
            if body is None:
                body = to_shop_shape(node.local_body.shape, node, frame, placed=False)
            try:
                got = nd_cut(got, body).Shape()
            except BooleanFailed:
                raise RegionError(f"{getattr(feature, 'path', feature)}: its box could not be cut by the body") from None
        for s in _solids(_unified(got)):
            if _volume(s) > MIN_VOLUME:
                out.append(read_region(s, X))
    return _joined_rounds(sorted(out, key=lambda r: tuple(np.round(r["lo"], 6))), X)


def _joined_rounds(recs, size) -> list:
    """`recs` with the round regions on one axis and of one diameter joined: a peg hole a groove crosses is one hole,
    through when it reaches both of the blank's faces."""
    groups: dict = {}
    out = []
    for r in recs:
        if r["shape"] != "round":
            out.append(r)
            continue
        k = r["k"]
        centre, d = r["round"]
        key = (k, round(d, 6)) + tuple(round(float(centre[j]), 6) for j in range(3) if j != k)
        if key in groups:
            g = groups[key]
            g["lo"], g["hi"] = np.minimum(g["lo"], r["lo"]), np.maximum(g["hi"], r["hi"])
            continue
        groups[key] = dict(r)
        out.append(groups[key])
    for g in groups.values():
        k = g["k"]
        lo, hi = g["lo"], g["hi"]
        centre = np.array(g["round"][0], float)
        if abs(lo[k]) <= TOL and abs(hi[k] - size[k]) <= TOL:
            g.update(normal=np.eye(3)[k], depth=None, floor_pt=None)
            centre[k] = lo[k]
        elif g["depth"] is not None:
            up = g["normal"][k] > 0  # open at the blank's far (hi) face
            g["depth"] = float(hi[k] - lo[k])
            centre[k] = hi[k] if up else lo[k]
            floor = np.array(lo, float)
            floor[k] = lo[k] if up else hi[k]
            g["floor_pt"] = floor
        g["round"] = (centre, g["round"][1])
    return out


def region_items(node, frame, feature, path: str, source, index=None) -> list:
    """`regions` as `drawing_auto.cut_items` records (`item` the path, `<path>#<n>` for one of several); None as
    `regions` gives it."""
    got = regions(node, frame, feature, index)
    if got is None:
        return None
    out = []
    for n, r in enumerate(got):
        item = path if len(got) == 1 else f"{path}#{n + 1}"
        out.append({"item": item, "feature": path, "source": source, "floor": None, **r})
    return out
