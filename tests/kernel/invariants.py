"""Generic invariants that must hold after any tagged op, for any inputs."""
import re

import pytest

from aicad.kernel.faces import centroid, exact_volume, is_planar, plane_normal, solids_of, volume


def assert_single_solid(part):
    count = len(solids_of(part.shape))
    assert count == 1, f"body has {count} solids, expected exactly 1"


def assert_all_faces_tagged(part):
    for key, tags in part.table.faces.items():
        assert tags, f"face at {centroid(key.face)} has no tags"


def _planes(part, tag):
    """(normal, offset) of every planar face carrying `tag`."""
    planes = []
    for key in part.table.faces_with(tag):
        if is_planar(key.face):
            n = plane_normal(key.face)
            planes.append((n, sum(a * b for a, b in zip(n, centroid(key.face)))))
    return planes


def _same_plane(p, q, tol=1e-6):
    (n1, d1), (n2, d2) = p, q
    return all(abs(a - b) <= tol for a, b in zip(n1, n2)) and abs(d1 - d2) <= tol * max(1.0, abs(d1))


def _is_draft_tag(tag) -> bool:
    """`Tag(<a draft>, "faces")`: a `Draft` feature's, or a kernel step
    named `draft...` (the ops fuzz's)."""
    from aicad.core.features import Draft

    return (tag.role == "faces" and tag.source is None
            and (isinstance(tag.feature, Draft) or str(tag.feature).startswith("draft")))


def _drafted(part, key) -> bool:
    return any(_is_draft_tag(t) for t in part.table.faces.get(key, ()))


def assert_planes_preserved(before, after, draft=None):
    """No surviving tag may jump to a different plane: a tagged planar face
    can shrink or split, but its plane (normal + offset) is fixed. A draft
    step (`draft`, its feature) tilts the faces it names: the faces
    carrying its `Tag(draft, "faces")` are exempt (sanctioned edit 4, M2b
    Task 6); every other face keeps its plane."""
    from aicad.refs.tags import Tag

    tilted = set() if draft is None else set(after.table.faces_with(Tag(draft, "faces")))
    for tag in before.table.all_tags() & after.table.all_tags():
        old = _planes(before, tag)
        new = [(n, sum(a * b for a, b in zip(n, centroid(k.face))))
               for k in after.table.faces_with(tag) if k not in tilted and is_planar(k.face)
               for n in [plane_normal(k.face)]]
        if old:
            for plane in new:
                assert any(_same_plane(plane, o) for o in old), f"{tag} moved from {old} to {plane}"


def assert_nominal_frames_preserved(before, after, draft=None):
    """Every surviving tag keeps exactly the nominal frame it had: ops never
    recompute or drop a primitive face's anchor frame (spec §5.2). A draft
    step (`draft`) drops the frame of a tag it tilted whole (every face now
    carrying a draft's `faces` tag, `assert_tilted_frames_dropped`): those
    are exempt here (sanctioned edit 4, M2b Task 6)."""
    for tag in before.frames.keys() & after.table.all_tags():
        if draft is not None and tag not in after.frames and all(
                _drafted(after, k) for k in after.table.faces_with(tag)):
            continue
        assert after.frames.get(tag) == before.frames[tag], f"{tag} nominal frame changed"


def assert_volume(before, after, direction):
    """`direction` is "down", "up", "same" (a split), or "changed" (either way, e.g. a fillet
    that rounds both convex and concave edges). Exact volumes: OCCT's
    default accuracy was off by 8e-4 of a body with a BSpline fillet face
    (M2b Task 2, fix round 2), enough to read a fuse as a loss."""
    if direction == "same":  # a split (M2b Task 5): only faces are added
        assert_split_volume(before, after)
        return
    change = exact_volume(after.shape) - exact_volume(before.shape)
    expected = {"down": change < 0, "up": change > 0, "changed": change != 0}[direction]
    assert expected, f"volume change {change}, expected {direction}"


def _on_frame(face, frame, tol) -> bool:
    if not is_planar(face):
        return False
    normal = plane_normal(face)
    offset = sum((c - o) * n for c, o, n in zip(centroid(face), frame.origin, frame.n))
    return (all(abs(a - b) <= tol for a, b in zip(normal, frame.n))
            and abs(offset) <= tol * max(1.0, *map(abs, frame.origin)))


def assert_frames_on_faces(part, tol=1e-6):
    """Every surviving nominal frame lies in its face's plane: each face still
    carrying the tag is planar, its outward normal is `frame.n`, and its
    centroid is on the frame's plane (`(centroid - origin) . n == 0`). A
    face a draft tilted (carrying a draft's `faces` tag) may leave the
    frame only while an undrafted face of the same tag still lies on it
    (the post's `side[+u]` over its upper piece), or while some face of
    the tag still lies on it (a coplanar fuse's merge, fix round 2); a
    frame whose every face was drafted off it is stale and fails (sanctioned edit 4; M2b Task 6 fix
    round 1: a cut that took the undrafted face left one)."""
    for tag, frame in part.frames.items():
        keys = part.table.faces_with(tag)
        on_frame = [k for k in keys if _on_frame(k.face, frame, tol)]
        assert not keys or not all(_drafted(part, k) for k in keys) or on_frame, (
            f"{tag} keeps a nominal frame, but a draft tilted every face of it and none lies on it")
        for key in keys:
            if _drafted(part, key):
                continue
            assert is_planar(key.face), f"{tag} has a nominal frame but a curved face"
            normal = plane_normal(key.face)
            assert all(abs(a - b) <= tol for a, b in zip(normal, frame.n)), f"{tag}: face normal {normal} != {frame.n}"
            offset = sum((c - o) * n for c, o, n in zip(centroid(key.face), frame.origin, frame.n))
            assert abs(offset) <= tol * max(1.0, *map(abs, frame.origin)), f"{tag}: face is {offset} off its frame plane"


# --- M2a: extrude and cut faces (spec §8.8, "start / end / side[key]", "cut operations") -------


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _unit(a):
    length = _dot(a, a) ** 0.5
    return tuple(x / length for x in a)


def _line_of(edge):
    """(point, direction) of a straight edge, or None for a curved one."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Line

    curve = BRepAdaptor_Curve(edge)
    if curve.GetType() != GeomAbs_Line:
        return None
    line = curve.Line()
    p, d = line.Location(), line.Direction()
    return (p.X(), p.Y(), p.Z()), (d.X(), d.Y(), d.Z())


def _assert_on_plane(face, point, normal, what, tol=1e-6):
    n = plane_normal(face)
    assert abs(abs(_dot(n, normal)) - 1) <= tol, f"{what}: normal {n} is not along {normal}"
    offset = _dot(_sub(centroid(face), point), normal)
    assert abs(offset) <= tol * max(1.0, *map(abs, point)), f"{what}: face is {offset} off its plane"


def assert_keyed_sides_on_edge_planes(result, sf, feature):
    """Each planar `side[k]` face of `feature` lies in the plane its sketch
    edge `k` (the edge `sf.edges[k]` maps to) sweeps: the edge's line,
    swept along the sketch normal n. This checks the *history*, that the
    face tagged `side[k]` is the one swept from edge `k` and stays on its
    plane; it does not check what a key means (that `+u` is the edge at
    the +u side): the key → edge map is `sketch_face`'s, tested in
    `test_prism_histories.py`."""
    from aicad.refs.tags import Tag

    n = sf.frame.n
    for key, edge in sf.edges.items():
        line = _line_of(edge)
        if line is None:
            continue
        point, direction = line
        normal = _unit(_cross(direction, n))
        for face_key in result.table.faces_with(Tag(feature, "side", key=key)):
            assert is_planar(face_key.face), f"{feature}.side[{key}] of a straight edge is curved"
            _assert_on_plane(face_key.face, point, normal, f"{feature}.side[{key}]")


def assert_start_end_on_sketch_planes(result, feature, frame, start_dn, end_dn):
    """`feature`'s `start` faces lie on the sketch plane (`frame` moved
    `start_dn` along n) facing −n, and its `end` faces on the plane moved
    `end_dn`, facing +n (an add's far face, or a cut's floor). A None
    offset checks nothing for that role."""
    from aicad.refs.tags import Tag

    for role, dn, sign in (("start", start_dn, -1), ("end", end_dn, 1)):
        if dn is None:
            continue
        point = frame.point(dn=dn)
        for key in result.table.faces_with(Tag(feature, role)):
            assert is_planar(key.face), f"{feature}.{role} is curved"
            n = plane_normal(key.face)
            assert _dot(n, frame.n) == pytest.approx(sign, abs=1e-6), f"{feature}.{role} faces {n}"
            _assert_on_plane(key.face, point, frame.n, f"{feature}.{role}")


def material_over_opening(before, sf, gap=1e-3) -> bool:
    """Whether `before` has material standing on the sketch region, just
    above its plane (a boss over part of a pocket's opening). Only there can
    a cut keep a face of its tool's `start`: the covered part of the
    opening, a ceiling under the overhang (fuzz regression
    `pocket_under_a_boss_keeps_tool_start`)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common

    from aicad.kernel.ops import extrude

    slab = extrude("probe", sf, gap)
    return volume(BRepAlgoAPI_Common(before.shape, slab.shape).Shape()) > 1e-9


def _face_samples(face, grid):
    """Points inside the planar `face`: those of a `grid` x `grid` sample of
    its uv bounds that fall inside it, then the centroid of every triangle
    of a triangulation of it (of a copy: the face's own mesh is left
    alone), which lie inside it however thin or slanted in its bounds it
    is."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.BRepTools import BRepTools
    from OCP.gp import gp_Pnt2d
    from OCP.TopAbs import TopAbs_IN
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS

    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    surface = BRepAdaptor_Surface(face)
    for i in range(grid):
        for j in range(grid):
            uv = gp_Pnt2d(u0 + (u1 - u0) * (i + 0.5) / grid, v0 + (v1 - v0) * (j + 0.5) / grid)
            if BRepClass_FaceClassifier(face, uv, 1e-9).State() == TopAbs_IN:
                p = surface.Value(uv.X(), uv.Y())
                yield (p.X(), p.Y(), p.Z())
    copy = TopoDS.Face(BRepBuilderAPI_Copy(face).Shape())
    BRepMesh_IncrementalMesh(copy, 0.1, True, 0.5, False)
    location = TopLoc_Location()
    mesh = BRep_Tool.Triangulation_s(copy, location)
    if mesh is None:
        return
    trsf = location.Transformation()
    nodes = [mesh.Node(k).Transformed(trsf) for k in range(1, mesh.NbNodes() + 1)]
    for k in range(1, mesh.NbTriangles() + 1):
        corners = [nodes[n - 1] for n in mesh.Triangle(k).Get()]
        yield tuple(sum(getattr(c, axis)() for c in corners) / 3 for axis in ("X", "Y", "Z"))


def material_over(part, face, direction, gaps=(1e-3, 1e-4, 1e-5, 1e-6), grid=15) -> bool:
    """Whether `part` has material just beyond the planar `face` along
    `direction`: some point inside the face (`_face_samples`), moved a
    small gap along `direction`, lies inside `part`. The gaps shrink from
    1e-3mm to 1e-6mm (ten times the classifier's tolerance): the material
    over a ceiling can be a feather thinner than 1e-3mm (fuzz regression
    `ceiling_under_a_sub_micron_fillet_feather`: 0.49um at most). It
    classifies points rather than intersecting a thin slab with `part`:
    OCCT can return an empty Common for a slab that plainly overlaps it
    (fuzz regression `ceiling_on_a_slanted_side_slab_probe_misses`)."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.gp import gp_Pnt
    from OCP.TopAbs import TopAbs_IN

    points = list(_face_samples(face, grid))
    for gap in gaps:
        for x, y, z in points:
            q = gp_Pnt(x + gap * direction[0], y + gap * direction[1], z + gap * direction[2])
            if BRepClass3d_SolidClassifier(part.shape, q, 1e-7).State() == TopAbs_IN:
                return True
    return False


def assert_no_tool_start(before, result, sf, feature):
    """A cut removes only material below its sketch plane, so its tool's
    `start` (the sketch face) never ends up anywhere but on that plane: any
    face of it left is the part of the opening that material stands over,
    lying on the sketch plane, facing −n, with `before`'s material just
    above it. With nothing over the opening it has no face, and is not even
    a known tag. Each face is judged by itself (`material_over`), not by a
    slab over the whole opening (`material_over_opening`), whose OCCT
    Common can miss the material."""
    from aicad.refs.tags import Tag

    tag = Tag(feature, "start")
    faces = result.table.faces_with(tag)
    assert faces or not result.table.is_known(tag), f"{feature}.start is known but has no face"
    n = sf.frame.n
    for key in faces:
        assert is_planar(key.face), f"{feature}.start is curved"
        assert _dot(plane_normal(key.face), n) == pytest.approx(-1, abs=1e-6), f"{feature}.start does not face -n"
        _assert_on_plane(key.face, sf.frame.origin, n, f"{feature}.start")
        assert material_over(before, key.face, n), f"{feature}.start survived the cut with no material over it"


# --- M2b: tapered extrude and cut faces (spec §8.8, "start / end / side[key]", taper) ------------


def _ends_of(edge):
    """The two end points of an edge."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve

    curve = BRepAdaptor_Curve(edge)
    return [(p.X(), p.Y(), p.Z()) for p in (curve.Value(curve.FirstParameter()), curve.Value(curve.LastParameter()))]


def assert_tapered_sides(result, sf, feature, taper, cut=False, tol=1e-6):
    """Each planar `side[k]` face of `feature` (an add's side or a cut's
    wall) is the plane through sketch edge `k` tilted `taper` degrees
    toward the sketch frame's n: both ends of the edge lie on it, and its
    outward normal is `cos(taper) * out + sin(taper) * n`, `out` being the
    edge's outward direction in the sketch plane (`direction x n`, the
    sketch running counterclockwise about n), reversed for a cut's wall,
    whose material lies outside the pocket. So its component along n is
    `sin(taper)` for an add side and a cut wall alike. Written from the
    sketch edge's end points and the frame alone."""
    import math

    from aicad.refs.tags import Tag

    n = sf.frame.n
    c, s = math.cos(math.radians(taper)), math.sin(math.radians(taper))
    sign = -1 if cut else 1
    for key, edge in sf.edges.items():
        line = _line_of(edge)
        if line is None:
            continue
        a, b = _ends_of(edge)
        out = _unit(_cross(_unit(_sub(b, a)), n))
        expected = tuple(sign * c * o + s * m for o, m in zip(out, n))
        for face_key in result.table.faces_with(Tag(feature, "side", key=key)):
            what = f"{feature}.side[{key}]"
            assert is_planar(face_key.face), f"{what} of a straight edge is curved"
            normal = plane_normal(face_key.face)
            assert _dot(normal, n) == pytest.approx(s, abs=tol), f"{what}: normal {normal} . n != sin({taper}deg)"
            assert all(abs(x - y) <= tol for x, y in zip(normal, expected)), f"{what}: normal {normal} != {expected}"
            for end in (a, b):
                offset = _dot(_sub(end, centroid(face_key.face)), normal)
                assert abs(offset) <= tol * max(1.0, *map(abs, end)), f"{what}: sketch edge end {end} is {offset} off it"


def _rodrigues(p, axis_point, axis_dir, angle):
    """`p` turned `angle` radians, right-handed, about the line through
    `axis_point` along the unit `axis_dir` (Rodrigues' formula)."""
    import math

    r = _sub(p, axis_point)
    c, s = math.cos(angle), math.sin(angle)
    kr = _dot(axis_dir, r)
    k_x_r = _cross(axis_dir, r)
    return tuple(a + c * x + s * y + kr * (1 - c) * k for a, x, y, k in zip(axis_point, r, k_x_r, axis_dir))


def assert_revolved_sides(result, sf, feature, axis, offset, angle, tol=1e-6):
    """Each `side[k]` face of `feature` (a revolve of `sf` about the line
    along its frame's `axis` direction, "u" or "v", through the origin
    shifted `offset` across it) is swept by sketch edge `k`: every vertex
    of it, turned back about that line into the sketch's half-plane
    (Rodrigues' formula, by minus its angle from that half-plane), lies on
    the line of edge `k`. Straight edges only; written from the frame and
    the edge's end points alone. `angle` (degrees, the sweep) is not a
    bound: a face merged with a neighbour on the same surface of
    revolution (the same edge line swept further by an earlier feature)
    carries this tag past it."""
    import math

    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    from aicad.refs.tags import Tag

    f = sf.frame
    across, along = (f.u, f.v) if axis == "v" else (f.v, f.u)
    point = tuple(o + offset * a for o, a in zip(f.origin, across))
    for key, edge in sf.edges.items():
        if _line_of(edge) is None:
            continue
        a, b = _ends_of(edge)
        da, db = _dot(_sub(a, point), across), _dot(_sub(b, point), across)
        side = 1.0 if (da if abs(da) > abs(db) else db) > 0 else -1.0
        home = tuple(side * c for c in across)  # the sketch's half-plane, from the line
        direction = _unit(_sub(b, a))
        for face_key in result.table.faces_with(Tag(feature, "side", key=key)):
            explorer = TopExp_Explorer(face_key.face, TopAbs_VERTEX)
            while explorer.More():
                q = BRep_Tool.Pnt_s(TopoDS.Vertex(explorer.Current()))
                p = (q.X(), q.Y(), q.Z())
                explorer.Next()
                rel = _sub(p, point)
                radial = _sub(rel, tuple(_dot(rel, along) * c for c in along))
                if _dot(radial, radial) ** 0.5 <= tol:  # on the axis: on every turn of the line
                    back = p
                else:
                    # (a face merged with a neighbour on the same surface may reach past this sweep's angle)
                    theta = math.atan2(_dot(_cross(home, radial), along), _dot(home, radial))
                    back = _rodrigues(p, point, along, -theta)
                off = _sub(back, a)
                dist = _sub(off, tuple(_dot(off, direction) * c for c in direction))
                assert _dot(dist, dist) ** 0.5 <= tol * max(1.0, *map(abs, p)), (
                    f"{feature}.side[{key}]: vertex {p} turned back to {back} is off its edge's line")


def assert_loft_caps(result, feature, first, last, tol=1e-6):
    """A loft's `start` faces lie on its first section's plane (`first`, a
    frame) and its `end` faces on its last's (`last`), every vertex within
    `tol`, each facing out of the loft, away from the solid it came from:
    `end` along its section's n toward which the loft ran, `start` against
    its own. Written for a loft whose sections run along their frames' +n
    (the ops fuzz's, from a face outward); from the frames alone."""
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    from aicad.refs.tags import Tag

    for role, frame, sign in (("start", first, -1), ("end", last, 1)):
        for key in result.table.faces_with(Tag(feature, role)):
            assert is_planar(key.face), f"{feature}.{role} is curved"
            n = plane_normal(key.face)
            assert _dot(n, frame.n) == pytest.approx(sign, abs=1e-9), f"{feature}.{role} faces {n}"
            explorer = TopExp_Explorer(key.face, TopAbs_VERTEX)
            while explorer.More():
                q = BRep_Tool.Pnt_s(TopoDS.Vertex(explorer.Current()))
                p = (q.X(), q.Y(), q.Z())
                explorer.Next()
                off = _dot(_sub(p, frame.origin), frame.n)
                assert abs(off) <= tol * max(1.0, *map(abs, p)), f"{feature}.{role}: vertex {p} is {off} off its plane"


# --- M2b Task 5: split pieces (spec §8.8, "Split pieces") ---------------------------------------


def assert_split_volume(before, after, rel=1e-9):
    """A split adds faces only: the volume is unchanged (1e-9 relative)."""
    a, b = exact_volume(before.shape), exact_volume(after.shape)
    assert abs(b - a) <= rel * max(abs(a), 1.0), f"split changed the volume from {a} to {b}"


def _points_on(face, n=7):
    """Points of `face`, written here: its vertices, points along each of
    its edges, and interior points of its UV box that lie on it."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.BRepTools import BRepTools
    from OCP.gp import gp_Pnt2d
    from OCP.TopAbs import TopAbs_IN

    from aicad.kernel.faces import edges_of, vertices_of

    out = []
    for v in vertices_of(face):
        p = BRep_Tool.Pnt_s(v)
        out.append((p.X(), p.Y(), p.Z()))
    for edge in edges_of(face):
        curve = BRepAdaptor_Curve(edge)
        t0, t1 = curve.FirstParameter(), curve.LastParameter()
        for i in range(n):
            p = curve.Value(t0 + (t1 - t0) * i / (n - 1))
            out.append((p.X(), p.Y(), p.Z()))
    surface = BRepAdaptor_Surface(face)
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    for i in range(1, n - 1):
        for j in range(1, n - 1):
            u, v = u0 + (u1 - u0) * i / (n - 1), v0 + (v1 - v0) * j / (n - 1)
            if BRepClass_FaceClassifier(face, gp_Pnt2d(u, v), 1e-9).State() == TopAbs_IN:
                p = surface.Value(u, v)
                out.append((p.X(), p.Y(), p.Z()))
    return out


def assert_pieces_on_their_side(result, feature, plane, tol=1e-6):
    """Every point of a `below` piece of `feature` has a signed distance
    from `plane` (`(origin, unit n)`) of at most `tol`, of an `above` piece
    at least `-tol`: the side by the piece's own points, where the kernel
    classifies by centroid. Both sides have a piece."""
    from aicad.refs.tags import Tag

    origin, n = plane
    for side in ("below", "above"):
        keys = result.table.faces_with(Tag(feature, side))
        assert keys, f"{feature} has no {side} piece"
        for key in keys:
            for p in _points_on(key.face):
                d = _dot(_sub(p, origin), n)
                assert (d <= tol) if side == "below" else (d >= -tol), f"{side} piece point {p} at {d} from the plane"


def wire_gaps(face) -> list[float]:
    """The distance from each edge's end to the next edge's start, round
    each wire of `face` in order (degenerate edges skipped): 0 where the
    wire closes exactly, else a gap its vertices' tolerances bridge."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepTools import BRepTools_WireExplorer
    from OCP.TopAbs import TopAbs_REVERSED, TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    out = []
    wires = TopExp_Explorer(face, TopAbs_WIRE)
    while wires.More():
        ends = []
        edges = BRepTools_WireExplorer(TopoDS.Wire(wires.Current()), face)
        while edges.More():
            edge = edges.Current()
            if not BRep_Tool.Degenerated_s(edge):
                curve = BRepAdaptor_Curve(edge)
                start, end = curve.Value(curve.FirstParameter()), curve.Value(curve.LastParameter())
                ends.append((end, start) if edge.Orientation() == TopAbs_REVERSED else (start, end))
            edges.Next()
        out.extend(ends[i][1].Distance(ends[(i + 1) % len(ends)][0]) for i in range(len(ends)))
        wires.Next()
    return out


# The largest gap between consecutive edges of a face's wire (mm) that the
# cover invariant allows for, as measurement: the tolerance aicad builds
# its own results to (`ops.SHELL_TOL`, 1e-3mm). Seed 6's fused backs left
# 3e-7mm, and a fillet blend on a loft side 1.24e-5mm (fuzz profile, seed
# 7), each bridged by its vertex tolerance. A larger gap is no measurement
# noise but a loose face (the raw loose shell left 0.369mm, which read as
# 1mm2 of slack, enough to hide a lost sliver): the cover cannot be
# checked, and the invariant fails, naming it (review of the M2b
# hardening). At the limit, a gap's slack is 1e-3mm times half the face's
# diagonal: a sliver thinner than the build tolerance.
GAP_SLACK_LIMIT = 1e-3


def assert_pieces_cover_source(before, result, feature, rel=1e-9):
    """Each face `feature` split is covered by its pieces: the faces of
    `before` carrying exactly the tags T have the area of the pieces whose
    sourced tags name exactly T (`Tag(feature, side, t)` for each t), to
    within how far the faces' areas are defined (`wire_gaps`, each gap at
    most `GAP_SLACK_LIMIT`; a face with a larger gap fails outright)."""
    import math

    from aicad.kernel.faces import bounds, surface_props

    def area(face):  # to OCCT's exact accuracy: the default is off by 1e-7 of a twisted loft side's B-spline
        return surface_props(face).Mass()

    def gaps(face, what):
        """How far `face`'s area is defined: its wires need only close to
        within their vertices' tolerances. Each gap between consecutive
        edges (measured: one edge's end to the next one's start) leaves a
        triangle out of the integration no larger than the gap times half
        the face's bounding diagonal. 0 for a face whose wires close
        exactly. (Fuzz profile, seed 6: a fuse of two bosses 3e-7mm apart
        merged their backs into a face whose edges end 3e-7mm short of each
        other; split across, its pieces summed 3e-7mm² over it.) Only gaps
        within `GAP_SLACK_LIMIT` count: a larger one fails here."""
        found = wire_gaps(face)
        worst = max(found, default=0.0)
        x0, y0, z0, x1, y1, z1 = bounds(face)
        assert worst <= GAP_SLACK_LIMIT, (
            f"{what}: a wire of a face near ({(x0 + x1) / 2:.3g}, {(y0 + y1) / 2:.3g}, {(z0 + z1) / 2:.3g}) has an "
            f"edge ending {worst:.3g}mm from the next, beyond the {GAP_SLACK_LIMIT:g}mm its area is defined to: a "
            f"loose face, whose cover cannot be checked")
        return sum(found) * math.dist((x0, y0, z0), (x1, y1, z1)) / 2

    groups: dict[frozenset, list] = {}
    for key, tags in result.table.faces.items():
        sources = frozenset(t.source for t in tags if t.feature == feature and t.source is not None)
        if sources:
            groups.setdefault(sources, []).append(key.face)
    assert groups, f"{feature} made no pieces"
    for sources, faces in groups.items():
        originals = [k.face for k, tags in before.table.faces.items() if tags == sources]
        pieces, source = sum(area(f) for f in faces), sum(area(f) for f in originals)
        # on a curved face the plane's section edge is an approximation (`Section.Approximation`) unless
        # it is a line or circle: an oblique cut of a fillet's cylinder was 3e-9 of it apart (fuzz
        # profile, seed 2, M2b Task 5), so 1e-7 there; `rel` for planar faces, whose edges are exact lines
        tol = rel if all(is_planar(f) for f in faces) else 1e-7
        what = f"pieces of {sorted(map(str, sources))}"
        slack = sum(gaps(f, what) for f in faces + originals)
        assert abs(source - pieces) <= tol * max(source, 1.0) + slack, (
            f"{what}: {pieces} != {source} (the boundaries' gaps allow {slack:.3g})")


# --- M2b Task 6: draft (spec §8.8, the `Draft` row) --------------------------------------------------


def assert_draft_volume_direction(before, after, angle):
    """A draft of faces standing square to the neutral plane (0deg draft
    before) moves the volume with the sign of `angle`: a positive angle
    moves them into the material (less volume), a negative one out."""
    change = exact_volume(after.shape) - exact_volume(before.shape)
    assert (change < 0) if angle > 0 else (change > 0), f"volume change {change} for a {angle}deg draft"


def _step(feature) -> int:
    """A fuzz step's index, from its name (`draft3` is 3); -1 for the base."""
    match = re.search(r"(\d+)$", str(feature))
    return int(match.group(1)) if match else -1


def assert_tilted_frames_dropped(before, after, feature):
    """A draft step `feature` drops a nominal frame exactly for the tags
    all of whose faces now carry the `faces` tag of a draft that ran after
    the tag's feature made it (the step's, or an earlier draft's), keeping
    every other frame. A draft that ran before only tilted the plane the
    frame was then made on: a revolve sketched on a drafted face merges
    its `start` into that face, and its frame lies on it (fuzz profile,
    seed 7, M2b hardening). Fuzz steps are named `<op><index>`."""
    def tilted(key, tag) -> bool:
        return any(_is_draft_tag(t) and _step(t.feature) > _step(tag.feature) for t in after.table.faces.get(key, ()))

    for tag in before.frames.keys() & after.table.all_tags():
        keys = after.table.faces_with(tag)
        whole = bool(keys) and all(tilted(k, tag) for k in keys)
        assert (tag not in after.frames) == whole, (
            f"{tag}: frame {'kept' if tag in after.frames else 'dropped'}, but it is "
            f"{'wholly' if whole else 'not wholly'} tilted by {feature}")


def assert_drafted_angles(after, feature, pull, angle, tol=1e-9):
    """Each face `feature` drafted stands `|angle|` from the pull direction
    `pull` (unit): the sine of its plane's angle to the neutral plane,
    |n . pull|, is sin|angle|."""
    import math

    from aicad.refs.tags import Tag

    keys = after.table.faces_with(Tag(feature, "faces"))
    assert keys, f"{feature} drafted no face"
    for key in keys:
        n = plane_normal(key.face)
        assert abs(abs(sum(a * b for a, b in zip(n, pull))) - math.sin(math.radians(abs(angle)))) <= tol, (
            f"{feature}: a face stands {math.degrees(math.asin(min(1.0, abs(sum(a * b for a, b in zip(n, pull)))))):.9g}"
            f"deg from the pull direction, not {abs(angle)}deg")


# --- shell tightness (M2 decision 2026-10-01, spec §5.2) ------------------------------------------


def max_tolerances(shape) -> tuple[float, float]:
    """The largest edge tolerance and the largest vertex tolerance of `shape`."""
    from OCP.ShapeAnalysis import ShapeAnalysis_ShapeTolerance
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_VERTEX

    tol = ShapeAnalysis_ShapeTolerance()
    return tol.Tolerance(shape, 1, TopAbs_EDGE), tol.Tolerance(shape, 1, TopAbs_VERTEX)


def assert_tight(before, after, what: str):
    """`after` has no edge or vertex looser than `ops.LOOSE_EDGE` (or
    than anything in `before`) by its tolerance flag, and none that really
    stands further off its vertices or faces (measured, `tighten.edge_gap`,
    so a flag too small is caught too)."""
    from aicad.kernel import ops, tighten
    from aicad.kernel import blend_ops
    from aicad.kernel.faces import edges_of

    limit = max(blend_ops.LOOSE_EDGE, *max_tolerances(before.shape))
    edge, vertex = max_tolerances(after.shape)
    assert edge <= limit and vertex <= limit, f"{what}: an edge {edge:.3g}mm or vertex {vertex:.3g}mm loose"
    had, gap = (max((tighten.edge_gap(s, e, faces) for e in edges_of(s)), default=0.0)
                for s, faces in ((x.shape, tighten.faces_of_edges(x.shape)) for x in (before, after)))
    assert gap <= max(limit, had), f"{what}: an edge really stands {gap:.3g}mm off its vertices or faces"


def shell_wall_disagreements(before, openings, thickness, after, n=1000, seed=0, band=1e-3):
    """Check a shell pointwise against its definition, independently of
    OCCT's offset: a point inside the solid `before` belongs to the shell
    `after` exactly when it lies within `thickness` of a face of `before`
    that is not one of `openings` (faces). Samples `n` points in `before`'s
    bounds (seeded); points within `band` of the wall's inner surface are
    skipped. Returns (points checked, points where `after` disagrees)."""
    import random

    from OCP.BRep import BRep_Builder
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    from OCP.TopAbs import TopAbs_IN
    from OCP.TopoDS import TopoDS_Compound

    from aicad.kernel.faces import bounds, faces_of

    kept, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(kept)
    for face in faces_of(before):
        if not any(face.IsSame(o) for o in openings):
            builder.Add(kept, face)
    x0, y0, z0, x1, y1, z1 = bounds(before)
    rnd = random.Random(seed)
    inside, result = BRepClass3d_SolidClassifier(before), BRepClass3d_SolidClassifier(after)
    dist = BRepExtrema_DistShapeShape()
    dist.LoadS1(kept)
    checked = wrong = 0
    for _ in range(n):
        p = gp_Pnt(rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.uniform(z0, z1))
        inside.Perform(p, 1e-7)
        if inside.State() != TopAbs_IN:
            continue
        dist.LoadS2(BRepBuilderAPI_MakeVertex(p).Vertex())
        dist.Perform()
        d = dist.Value()
        if abs(d - thickness) < band:
            continue
        result.Perform(p, 1e-7)
        checked += 1
        wrong += (result.State() == TopAbs_IN) != (d < thickness)
    return checked, wrong
