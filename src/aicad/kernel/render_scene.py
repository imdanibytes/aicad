"""A render's scene: the bodies meshed (shared between pattern instances), coloured, cut by a section and
highlighted. Split out of `render`, which re-exports these names and draws the views."""
import contextlib
import math
from dataclasses import dataclass, field

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy, BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepLib import BRepLib_ToolTriangulatedShape
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap
from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.gp import gp_CompoundTrsf, gp_Identity, gp_Pnt, gp_Rotation, gp_Translation
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED
from OCP.TopExp import TopExp
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS

from aicad.colour import colour_of, rgb
from aicad.core.datums import Datum, DatumRef
from aicad.core.graph import Feature, FeatureInstance, Ref
from aicad.core.part import Part, PartPattern, Port, export_target
from aicad.core.units import Quantity, value_text
from aicad.diagnostics import ERROR, WARNING
from aicad.errors import AicadError
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.faces import FaceKey, bounds, faces_of, smooth_edges
from aicad.kernel.history import shapes_of
from aicad.kernel.op_guards import _box, _shape_or_raise
from aicad.kernel.query import part_nodes
from aicad.paths import UnknownPathError
from aicad.refs.faceset import FaceSet
from aicad.replies import SECTION_PLANES as PLANES
from aicad.refs.tags import face_label
from aicad.timing import timed


HIGHLIGHT = (226, 36, 36)


HATCH = (236, 196, 84)


# Muted body colours, one per body in tree order (cycling).
PALETTE = (
    (148, 168, 196),  # slate blue
    (196, 176, 142),  # sand
    (146, 184, 154),  # sage
    (188, 150, 172),  # mauve
    (168, 168, 168),  # grey
    (130, 176, 184),  # teal
    (200, 164, 128),  # clay
    (160, 150, 196),  # lavender
)


def _body_colour(node: Built, b: int) -> tuple:
    """Body `b`'s colour: its part's `colour` (`aicad.colour`, its own or an owner's), else the palette's, in tree
    order."""
    given = colour_of(node.part)
    return rgb(given) if given is not None else PALETTE[b % len(PALETTE)]


SOFT_ANGLE = math.radians(2.0)  # an edge whose faces' normals agree this closely along it is drawn as a tangent one


# Smoothness (organic shapes, 2026-10-28): a curved silhouette is a polygon of the mesh's chords, and one sample a
# pixel stairsteps every outline. The mesh's chord sag is DEFLECTION of the scene's diagonal (about a pixel at the
# default size; it was 1.5e-3) and its chords turn at most ANGULAR radians (finer turns cost the router twice the
# meshing for small holes that show no facets); each view is drawn SUPERSAMPLE times finer each way and averaged
# down, so outlines, edges and silhouettes are anti-aliased.
DEFLECTION = 1e-3


ANGULAR = 0.35




BAD_ARGS_CODE = "bad-render-args"


_FLAT_CUT = -2  # face index of a section cut face


@dataclass
class _Face:
    body: int  # index into the scene's bodies
    source: int  # index into the body's original faces, or _FLAT_CUT
    colour: tuple
    flat: bool = False  # drawn unshaded (hatch)
    label: str | None = None
    ghost: bool = False  # `render --ghost`: drawn translucent, over what is behind it (`render._ghost_layer`)


@dataclass
class _Scene:
    vertices: np.ndarray  # (N, 3)
    triangles: np.ndarray  # (M, 3) vertex indices, outward winding
    tri_face: np.ndarray  # (M,) face index
    faces: list
    segments: np.ndarray  # (S, 2, 3) edge polyline segments
    markers: list  # world points
    frames: list = field(default_factory=list)  # (name, frame) of each highlighted datum or frame port: a triad
    labels: bool = False  # number the faces (and triads) and list them in a legend
    steps: list = field(default_factory=list)  # X1: the exploded view's `exploded.StepUnit`s (`steps=True`)
    body_units: list = field(default_factory=list)  # each body's index into `steps` (-1: none)
    numbering: bool = False  # X1 `steps=True`: with no step to number, the legend says so (`NO_STEPS`)
    step_note: str | None = None  # X1: the legend's first line when the steps are not build-order.md's numbers
    normals: np.ndarray | None = None  # (N, 3) each vertex's surface normal (zeros: that face shades flat)
    fit_points: np.ndarray | None = None  # (K, 3) more points each view is fitted to (an animation's frames' box)
    soft_segments: np.ndarray | None = None  # (T, 2, 3) tangent edges' segments, drawn faint (`_edge_segments`)
    colour_field: object = None  # `render --field`: the `fields.Field` the parts are coloured by
    body_spans: list = field(default_factory=list)  # each body's `fields.PartField` (None: not coloured by the field)
    trails: list = field(default_factory=list)  # (k, 3) world polylines drawn over the picture (a leak's path)
    caption: str | None = None  # a line drawn under the view name (an animation's pose)
    ghost_segments: np.ndarray | None = None  # (G, 2, 3) the ghosted bodies' edges, drawn faint over the picture


def _print_bodies(result, built: Built) -> list[tuple[Built, object]]:
    """`[(built, its own body in its print pose)]` (L1 `render --print`): moved as `export --each` poses it."""
    if built.local_body is None:
        raise AicadError(f"{built.part.path} has no body of its own to print", code="needs-body")
    from aicad.kernel.export import print_trsf
    from aicad.kernel.ops import moved
    from aicad.process import print_direction_of, process_of, processes
    from aicad.profile import Profile

    profile = getattr(result, "profile", None) or Profile()
    kind = process_of(built.part, profile).value
    if not processes()[kind].print_pose:  # router probe: export --each writes it as modelled
        raise AicadError(f"{built.part.path} is machined (process {kind}), not printed: it has no print pose, and "
                         f"export --each writes it as modelled; render it without --print", code=BAD_ARGS_CODE)
    direction = print_direction_of(built.part, profile).value
    return [(built, moved(built.local_body, print_trsf(built.local_body.shape, direction)))]


def _find(built: Built, part) -> Built | None:
    if built.part is part or (isinstance(part, str) and built.part.path == part):
        return built
    for child in built.children.values():
        found = _find(child, part)
        if found is not None:
            return found
    return None


def _section_args(section) -> tuple[int, float, bool]:
    if not isinstance(section, dict) or section.get("plane") not in PLANES:
        raise AicadError(
            f"section needs a plane, one of {', '.join(PLANES)}, and an offset in mm, got {section!r}",
            code=BAD_ARGS_CODE,
        )
    offset = section.get("offset", 0.0)
    if isinstance(offset, Quantity):
        if offset.dim != "length":
            raise AicadError(f"section offset must be a length, got {offset}", code=BAD_ARGS_CODE)
        offset = offset.value
    if isinstance(offset, bool) or not isinstance(offset, (int, float)):
        raise AicadError(f"section offset must be a number of mm, got {offset!r}", code=BAD_ARGS_CODE)
    return PLANES[section["plane"]], float(offset), bool(section.get("flip", False))


def _half_space(axis: int, offset: float, flip: bool, box: tuple) -> object | None:
    """A box covering the removed side of the plane over `box` (xmin, ymin,
    zmin, xmax, ymax, zmax), or None if that side holds nothing."""
    lo, hi = list(box[:3]), list(box[3:])
    pad = 10.0 + max(h - l for l, h in zip(lo, hi))
    lo = [c - pad for c in lo]
    hi = [c + pad for c in hi]
    if flip:
        hi[axis] = offset
    else:
        lo[axis] = offset
    if hi[axis] - lo[axis] <= 1e-9:
        return None
    return BRepPrimAPI_MakeBox(gp_Pnt(*lo), gp_Pnt(*hi)).Shape()


def _union_bounds(shapes) -> tuple:
    boxes = np.array([bounds(s) for s in shapes])
    return tuple(boxes[:, :3].min(0)) + tuple(boxes[:, 3:].max(0))


def _label(body, face) -> str | None:
    """A face's legend text, as inspect and messages name it
    (`refs.tags.face_label`, spec §4.3): a tag naming its sources first (a
    split piece, `post.split.below[post.stock.side[+u]]`, over
    `post.draft.faces`, so two pieces never share a label), then the
    longest, plus `(+N)` for the N others."""
    return face_label(body.table.faces.get(FaceKey(face), ()))


@timed("render.triangles")
def _triangles(face):
    """`(vertices (n, 3), triangles (m, 3))` of a meshed face, triangles wound
    so their normal points out of the solid."""
    loc = TopLoc_Location()
    tri = BRep_Tool.Triangulation_s(face, loc)
    if tri is None or tri.NbTriangles() == 0:
        return None
    trsf = loc.Transformation()
    nodes = []
    for i in range(1, tri.NbNodes() + 1):
        p = tri.Node(i).Transformed(trsf)
        nodes.append((p.X(), p.Y(), p.Z()))
    idx = np.array([tri.Triangle(i).Get() for i in range(1, tri.NbTriangles() + 1)], dtype=np.int64) - 1
    if face.Orientation() == TopAbs_REVERSED:
        idx = idx[:, [0, 2, 1]]
    return np.array(nodes, dtype=float), idx


def _normals(face, count: int) -> np.ndarray:
    """The outward unit normal of the surface at each of a meshed face's `count` nodes (`(count, 3)`, in the order
    `_triangles` gives them), for smooth shading; zeros where OCCT gives none (the face is then shaded flat)."""
    loc = TopLoc_Location()
    tri = BRep_Tool.Triangulation_s(face, loc)
    out = np.zeros((count, 3))
    if tri is None or tri.NbNodes() != count:
        return out
    try:
        BRepLib_ToolTriangulatedShape.ComputeNormals_s(face, tri)
    except Exception:  # a face OCCT cannot evaluate: flat
        return out
    if not tri.HasNormals():
        return out
    trsf = loc.Transformation()
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    for i in range(1, count + 1):
        d = tri.Normal(i).Transformed(trsf)
        out[i - 1] = (sign * d.X(), sign * d.Y(), sign * d.Z())
    return out


@timed("render.edges")
def _edge_segments(shape, deflection: float) -> tuple[list[np.ndarray], list[np.ndarray]]:
    """Polyline segments `(k, 2, 3)` of every edge of `shape` that bounds two
    faces (seams, which border one face twice, and degenerate edges are left out),
    as `(hard, soft)`: `soft` the edges whose two faces meet tangent, to `SOFT_ANGLE` (`faces.smooth_edges`: a fillet's boundary,
    a G1 loft seam), drawn faint, so a smooth form does not read as panels."""
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    edges = []
    for i in range(1, ancestors.Extent() + 1):
        edge = TopoDS.Edge(ancestors.FindKey(i))
        if BRep_Tool.Degenerated_s(edge):
            continue
        faces = shapes_of(ancestors.FindFromIndex(i))
        if len(faces) < 2 or all(f.IsSame(faces[0]) for f in faces[1:]):
            continue
        edges.append(edge)
    tangent = smooth_edges(shape, edges, SOFT_ANGLE)
    hard, soft = [], []
    for edge in edges:
        curve = BRepAdaptor_Curve(edge)
        sampler = GCPnts_QuasiUniformDeflection(curve, deflection)
        if not sampler.IsDone() or sampler.NbPoints() < 2:
            continue
        pts = []
        for j in range(1, sampler.NbPoints() + 1):
            p = sampler.Value(j)
            pts.append((p.X(), p.Y(), p.Z()))
        pts = np.array(pts, dtype=float)
        (soft if tangent.Contains(edge) else hard).append(np.stack([pts[:-1], pts[1:]], axis=1))
    return hard, soft


# M6c (spec §3): the scene meshes each distinct local body once (`_mesh_key`: a pattern's instances are one) and
# places that mesh per instance (`_placed`); False meshes every body, the reference the equality tests render.
SHARE_MESHES = True


@dataclass
class _Mesh:
    """A body's tessellation: `nodes` (n, 3), `faces` `(source, triangles)`
    per meshed face (`source` the body's original face index, or
    `_FLAT_CUT`; `triangles` (m, 3) indices into `nodes`), and the edge
    `segments` (s, 2, 3), and each node's surface `normals` (n, 3; zeros: shade
    flat), and `soft` (t, 2, 3) the tangent edges' segments (drawn faint). In the body's local frame, unless
    section-cut."""
    nodes: np.ndarray
    faces: list
    segments: np.ndarray
    normals: np.ndarray
    soft: np.ndarray


def _placed(points: np.ndarray, trsf) -> np.ndarray:
    """`points` (..., 3) moved by `trsf` (a `gp_Trsf`; None: as they are),
    computed as `gp_Pnt.Transformed` computes it (rigid forms; any other
    form point by point through OCCT), so it does not matter whether a mesh
    was made for this body or shared from another instance."""
    if trsf is None or trsf.Form() == gp_Identity or not len(points):
        return points
    shape = points.shape
    p = points.reshape(-1, 3)
    t = trsf.TranslationPart()
    if trsf.Form() == gp_Translation:
        out = np.stack([p[:, 0] + t.X(), p[:, 1] + t.Y(), p[:, 2] + t.Z()], axis=1)
    elif trsf.Form() in (gp_Rotation, gp_CompoundTrsf) and trsf.ScaleFactor() == 1.0:
        m = trsf.HVectorialPart()  # gp_XYZ.Multiply(gp_Mat), then the translation: the same sums in the same order
        out = np.stack([m.Value(i, 1) * p[:, 0] + m.Value(i, 2) * p[:, 1] + m.Value(i, 3) * p[:, 2] + c
                        for i, c in ((1, t.X()), (2, t.Y()), (3, t.Z()))], axis=1)
    else:
        out = np.array([gp_Pnt(*q).Transformed(trsf).Coord() for q in p.tolist()], dtype=float).reshape(-1, 3)
    return out.reshape(shape)


@timed("render.mesh")
def _mesh(shape, deflection: float, half=None, path: str = "") -> _Mesh:
    """A copy of `shape` tessellated (and cut by the half-space `half`, if
    given), with each meshed face's original face index."""
    originals = faces_of(shape)
    copier = BRepBuilderAPI_Copy(shape, True, False)
    copied = copier.Shape()
    # result face -> original face index
    source = ShapeMap()
    source_index: list[int] = []

    def remember(face, j):
        n = source.Add(face)
        if n > len(source_index):
            source_index.append(j)

    copies = [TopoDS.Face(copier.ModifiedShape(f)) for f in originals]
    if half is not None:
        op = BRepAlgoAPI_Cut(copied, half)
        copied = _shape_or_raise(op, f"{path} (section)", "section cut failed", build=False, check=False)
        for j, cf in enumerate(copies):
            images = [s for s in shapes_of(op.Modified(cf)) if s.ShapeType() == TopAbs_FACE]
            if images:
                for s in images:
                    remember(s, j)
            elif not op.IsDeleted(cf):
                remember(cf, j)
    else:
        for j, cf in enumerate(copies):
            remember(cf, j)

    BRepMesh_IncrementalMesh(copied, deflection, False, ANGULAR, False)
    nodes, faces, normals = [], [], []
    base = 0
    for face in faces_of(copied):
        mesh = _triangles(face)
        if mesh is None:
            continue
        k = source.FindIndex(face)
        pts, idx = mesh
        nodes.append(pts)
        normals.append(_normals(face, len(pts)))
        faces.append((source_index[k - 1] if k else _FLAT_CUT, idx + base))
        base += len(pts)
    segments, soft = _edge_segments(copied, deflection)
    return _Mesh(np.concatenate(nodes) if nodes else np.zeros((0, 3)), faces,
                 np.concatenate(segments) if segments else np.zeros((0, 2, 3)),
                 np.concatenate(normals) if normals else np.zeros((0, 3)),
                 np.concatenate(soft) if soft else np.zeros((0, 2, 3)))


_SHAPES = "shapes"  # `_scene`'s `meshes`: the key of its map of unlocated shapes (`_mesh_key`'s `shared`)


def _mesh_key(node: Built, local, shared: ShapeMap) -> tuple:
    """Which bodies one mesh draws (M6c spec §3): `local` (a body's shape,
    unlocated) and every other body with the same `TShape`, or else with
    the same effective cache key (`Built.key`: within a build the parts of
    one key share a `TShape` (`evaluate.SHARE_INSTANCES`), but bodies of one
    key need not, as with sharing off, or bodies from two builds; one key is
    one body as modelled, as `export._same_body` takes it) and the same box
    in that frame (from the geometry, never a triangulation left on the
    shape, to 1e-6mm: a cheap guard, not the test). A body its assembly solves (`solved_by_owner`: a cable, a belt)
    keeps its declaration's key, so it is keyed by its shape alone. The
    orientation is part of either key."""
    if node.key is not None and not getattr(type(node.part), "solved_by_owner", False):
        return "key", node.key, local.Orientation(), tuple(round(x, 6) for x in _box(local))
    return "shape", shared.Add(local), local.Orientation()


def _turned(normals: np.ndarray, trsf) -> np.ndarray:
    """Directions `normals` (n, 3) turned by `trsf`'s rotation (None: as they are)."""
    if trsf is None or trsf.Form() in (gp_Identity, gp_Translation) or not len(normals):
        return normals
    m = trsf.HVectorialPart()
    rot = np.array([[m.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)]) / trsf.ScaleFactor()
    return normals @ rot.T


def _side_of(body_box: tuple, axis: int, offset: float, removed_plus: bool) -> str:
    """Where a body whose (loose, never short) box is `body_box` stands against a section plane: `"kept"` wholly on
    the kept side, `"removed"` wholly on the removed one, else `"cut"` (a body touching the plane is cut)."""
    lo, hi = body_box[axis], body_box[axis + 3]
    eps = 1e-6
    below, above = hi < offset - eps, lo > offset + eps
    if below or above:
        return "removed" if above == removed_plus else "kept"
    return "cut"


def _trsf_key(trsf) -> tuple:
    """A placement as a key: its 3x4 matrix, to 1e-9 (a section's cut is cached by where its body stands)."""
    return tuple(round(trsf.Value(i, j), 9) for i in (1, 2, 3) for j in (1, 2, 3, 4))


@timed("render.scene")
def _scene(bodies, highlighted: set, section, labels: bool, meshes: dict | None = None, *, ghost=frozenset(),
           cuts: dict | None = None) -> _Scene:
    """The scene of `bodies`: each meshed (shared, `meshes`), coloured, `highlighted` faces red, cut by `section`
    (`(axis, offset, removed_plus)`), the bodies at the indices in `ghost` marked to be drawn translucent.

    A section cuts only a body that crosses its plane: one wholly on the kept side is drawn as its shared mesh, one
    wholly on the removed side not at all. A cut body is cut where it stands, and `cuts` (an animation passes one for
    all its frames) keeps each cut by the body and its placement, so a body no frame moves is cut once."""
    shapes = [body.shape for _, body in bodies]
    box = _union_bounds(shapes)
    diag = float(np.linalg.norm(np.subtract(box[3:], box[:3]))) or 1.0
    deflection = max(diag * DEFLECTION, 1e-3)  # the scene's: the same for every instance of a body
    half = None
    if section is not None:
        axis, offset, plus = section
        half = _half_space(axis, offset, not plus, box)
    cuts = {} if cuts is None else cuts

    vertices, triangles, tri_face, faces, segments, normals, soft, ghosts = [], [], [], [], [], [], [], []
    # `_mesh_key` -> its _Mesh, in the body's own frame; an animation passes one dict for all its frames' scenes. The
    # unlocated shapes keyed by their TShape (`_mesh_key`) are one map for all of them, kept in that dict: a body a
    # frame re-solves (a cable, a belt, W2 §2.4) is a new TShape there, and its index in a map of its own frame's
    # named the same index's mesh in the first frame, another pose's or another body's (issue #97)
    meshes = {} if meshes is None else meshes
    shared = meshes.setdefault(_SHAPES, ShapeMap())
    base = 0
    for b, (node, body) in enumerate(bodies):
        colour = _body_colour(node, b)
        local = body.shape.Located(TopLoc_Location())
        key = _mesh_key(node, local, shared)
        side = "kept" if half is None else _side_of(_box(body.shape), axis, offset, plus)
        if side == "removed":
            continue
        if side == "cut":  # a section cuts each body where it stands: a mesh per placement, in the world
            at = (key, _trsf_key(body.shape.Location().Transformation()), section)
            mesh = cuts.get(at)
            if mesh is None:
                mesh = cuts[at] = _mesh(body.shape, deflection, half, node.part.path)
            trsf = None
        else:  # meshed in its own frame and placed, shared or not (OCCT-080: meshing it placed gives other triangles)
            mesh = meshes.get(key) if SHARE_MESHES else None
            if mesh is None:
                mesh = meshes[key] = _mesh(local, deflection)
            trsf = body.shape.Location().Transformation()
        see_through = b in ghost
        originals = faces_of(body.shape) if labels else ()
        for j, idx in mesh.faces:
            if j == _FLAT_CUT:
                record = _Face(b, j, HATCH, flat=True, ghost=see_through)
            else:
                lit = (b, j) in highlighted
                record = _Face(b, j, HIGHLIGHT if lit else colour, ghost=see_through)
                if labels:
                    record.label = _label(body, originals[j])
            triangles.append(idx + base)
            tri_face.append(np.full(len(idx), len(faces)))
            faces.append(record)
        vertices.append(_placed(mesh.nodes, trsf))
        normals.append(_turned(mesh.normals, trsf))
        (ghosts if see_through else segments).append(_placed(mesh.segments, trsf))
        if not see_through:
            soft.append(_placed(mesh.soft, trsf))
        base += len(mesh.nodes)

    return _Scene(
        np.concatenate(vertices) if vertices else np.zeros((0, 3)),
        np.concatenate(triangles) if triangles else np.zeros((0, 3), dtype=np.int64),
        np.concatenate(tri_face) if tri_face else np.zeros(0, dtype=np.int64),
        faces,
        np.concatenate(segments) if segments else np.zeros((0, 2, 3)),
        [],
        normals=np.concatenate(normals) if normals else np.zeros((0, 3)),
        soft_segments=np.concatenate(soft) if soft else np.zeros((0, 2, 3)),
        ghost_segments=np.concatenate(ghosts) if ghosts else None,
    )


def ghost_bodies(root: Built, bodies, paths) -> set:
    """The indices into `bodies` of the bodies `render --ghost` draws translucent: each path (full or relative to the
    root, as `--part` takes it: a part, a sub-assembly, a part port, or a whole pattern) names a part of the build
    whose bodies, and those below it, are ghosted. An unknown path, or one that names no part or no body drawn here,
    is `bad-render-args`."""
    names = [paths] if isinstance(paths, str) else list(paths)
    if not names or not all(isinstance(p, str) and p.strip() for p in names):
        raise AicadError(f"ghost takes part paths (housing, frame.block), got {paths!r}", code=BAD_ARGS_CODE)
    out: set = set()
    for name in names:
        try:
            nodes = part_nodes(root, name.strip(), code=BAD_ARGS_CODE)
        except UnknownPathError as err:
            raise AicadError(f"ghost {name!r}: {err.message}", code=BAD_ARGS_CODE) from None
        except AicadError as err:  # a datum, a feature, a motion: not a part
            raise AicadError(f"ghost {name!r}: {err.message}", code=BAD_ARGS_CODE) from None
        prefixes = [n.part.path for n in nodes]
        got = {i for i, (node, _) in enumerate(bodies)
               if any(node.part.path == q or node.part.path.startswith(q + ".") for q in prefixes)}
        if not got:
            raise AicadError(f"ghost {name!r}: no body of it is drawn here (it has none, or it is outside the part "
                             f"rendered)", code=BAD_ARGS_CODE)
        out |= got
    return out


def paths_below(root: Built, part: Built, paths):
    """The paths a view of `part` is given (`--ghost`, `--highlight`), each that names nothing from the root but
    something below `part` written in full; any other as it is (one that names nothing is refused as written)."""
    from aicad.paths import resolve_from_root

    def full(path):
        for start in (root, part):
            if isinstance(path, str):
                with contextlib.suppress(AicadError):
                    return resolve_from_root(start.part, path)[0]
        return path

    if paths is None or part is root or paths == "diagnostics":
        return paths
    return full(paths) if isinstance(paths, str) else [full(p) for p in paths] if isinstance(paths, (list, tuple)) \
        else paths


def _resolve_path(root: Built, path: str):
    """A dotted path, full (`bracket.base.top`) or relative to the root
    (`base.top`, as `--part` takes it), to what it names, through
    `aicad.paths.resolve_from_root` when it is available."""
    try:
        from aicad.paths import resolve_from_root
    except ImportError:
        raise AicadError(
            f"highlight {path!r}: dotted paths need aicad.paths; pass the ref itself (self.base.top)",
            code=BAD_ARGS_CODE,
        ) from None
    try:  # what a path names is labelled by its own name (a triad's is its full path), not the text as typed
        return resolve_from_root(root.part, path)[1]
    except AicadError as err:  # `unknown-path` (why, and close matches from under the root): a bad argument
        raise AicadError(f"highlight {path!r}: {err.message}", code=BAD_ARGS_CODE) from None


def _highlight(root: Built, bodies, maps, items, frames: list | None = None) -> set:
    """`{(body index, original face index)}` for the highlight items; the
    frames of datums and datum, frame and pattern ports go to `frames`."""
    out = set()
    frames = [] if frames is None else frames
    nodes = [node for node, _ in bodies]

    def add_keys(node_index, keys):
        for key in keys:
            j = maps[node_index].FindIndex(key.face)
            if j:
                out.add((node_index, j - 1))

    for item in items:
        shown = item if isinstance(item, str) else str(item)
        if isinstance(item, str):
            item = _resolve_path(root, item)
        if isinstance(item, Port) and item.kind == "motion":  # audit m17: no geometry; name the part it moves
            moved = getattr(export_target(item), "part", None)
            fix = (f"highlight the part it moves, --highlight {moved.path}" if isinstance(moved, Part) else
                   "highlight the parts it moves")
            raise AicadError(f"highlight {shown!r}: {item} is a motion (a slide or a swing), not geometry: {fix}",
                             code=BAD_ARGS_CODE)
        if isinstance(item, Port) and item.kind == "part":  # audit m17: an export stands for the part it exports
            item = export_target(item)
        if isinstance(item, PartPattern):  # every instance
            out |= _highlight(root, bodies, maps, list(item.instances), frames)
            continue
        if isinstance(item, Port) and item.kind != "face":
            frames.append((str(item), port_frame(root, item).frame))
            continue
        if isinstance(item, Port):
            item = item.ref
        if isinstance(item, Datum) and item.pattern_count is not None:
            frames.extend((str(ref), root.frame_of(ref)) for ref in item[:])
            continue
        if isinstance(item, (Datum, DatumRef)):
            frames.append((str(item), root.frame_of(item)))
            continue
        if isinstance(item, FeatureInstance):  # its faces: those tagged with its feature and index
            feature, index = item.feature, item.index
            for i, (_, body) in enumerate(bodies):
                add_keys(i, [k for k, tags in body.table.faces.items()
                             if any(t.feature is feature and t.index == index for t in tags)])
            continue
        if isinstance(item, Ref):
            owner = root.owner_of(item)
            if owner.body is None or not any(owner is n for n in nodes):
                continue
            add_keys(next(i for i, n in enumerate(nodes) if n is owner), root.faces(item))
        elif isinstance(item, FaceSet):
            for i in range(len(bodies)):
                add_keys(i, item)
        elif isinstance(item, Feature):
            for i, (_, body) in enumerate(bodies):
                add_keys(i, [k for k, tags in body.table.faces.items() if any(t.feature is item for t in tags)])
        elif isinstance(item, Part):
            for i, node in enumerate(nodes):
                if node.part is item or item.path == node.part.path or node.part.path.startswith(item.path + "."):
                    out.update((i, j) for j in range(maps[i].Extent()))
        else:
            raise AicadError(
                f"highlight: expected refs, ports, features, parts, face sets, dotted paths or \"diagnostics\", "
                f"got {value_text(item)}",
                code=BAD_ARGS_CODE,
            )
    return out


def _locations(result) -> list[tuple[float, float, float]]:
    """Where the unsuppressed errors and warnings, and the failed checks, are."""
    points = [
        d.location for d in getattr(result, "diagnostics", ())
        if d.location is not None and d.level in (ERROR, WARNING) and d.suppressed_reason is None
    ]
    points += [c.location for c in getattr(result, "checks", ()) if not c.passed and c.location is not None]
    return [tuple(float(c) for c in p) for p in points]


def _nearest_faces(bodies, point, tol: float) -> set:
    """`{(body, face)}` of the faces within `tol` of the closest one to `point`."""
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
    found = []
    for b, (_, body) in enumerate(bodies):
        for j, face in enumerate(faces_of(body.shape)):
            dist = BRepExtrema_DistShapeShape(vertex, face)
            if dist.IsDone():
                found.append((dist.Value(), b, j))
    if not found:
        return set()
    best = min(d for d, _, _ in found)
    return {(b, j) for d, b, j in found if d <= best + tol}
