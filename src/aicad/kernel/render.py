"""Headless PNG rendering: pictures the AI looks at to check its geometry.

`render(result, ...)` draws the evaluated part tree of a `BuildResult` (or a
`Built`) from named orthographic cameras and returns one `RenderedView` (PNG
bytes) per view. No display, GPU or OpenGL: the shapes are tessellated with
`BRepMesh_IncrementalMesh` and rasterised by a vectorised numpy z-buffer.

What a picture shows:

- Each body (the root's own, then each child's, in tree order) in its
  part's `colour` (`aicad.colour`), else its own muted colour, flat Lambert shading from one key light (fixed relative to
  the camera) plus ambient light.
- The BRep edges (seams and degenerate edges left out), projected and
  depth-tested so only visible edges show, plus the outline where a body
  meets the background, another body, or a big jump in depth.
- A small X/Y/Z triad in the bottom-left corner and the view name top left.
- `highlight`: faces drawn in red. Refs, ports, features, parts, `FaceSet`s,
  dotted path strings, full or relative to the root (when `aicad.paths` is
  available; an unknown one is `bad-render-args`, with why and the close
  matches), or `"diagnostics"`: every unsuppressed error
  or warning and every failed check with a `location` gets a red marker
  there, and the faces nearest that location are drawn red. A datum (each
  of a datum pattern's), an origin, and a datum, frame or hole-pattern
  port have no faces: each is drawn as a triad at its frame's origin, u
  red, v green, n blue, each axis `TRIAD_SIZE` of the view's extent, over
  the picture (spec §6). The view is fitted to include each triad's origin.
- `labels`: a small numbered marker on each face with room for one (at
  its pixel deepest inside its own outline), and a legend panel on the
  right listing `N  <tag> (+k)` per marker, then each highlighted frame's
  triad (`N  <path>  triad: u red, v green, n blue`, its marker beside the
  origin), then every other labelled face as `\u2013 <tag> (not visible
  in this view)`.
- `section`: `{"plane": "xy"|"yz"|"xz", "offset": mm}` cuts every body with
  a half-space before tessellating. Each view removes the half on its
  camera's side of the plane, so every view looks at the cut face (`front`
  of an `xz` section shows the back half's cut, `back` the front half's); a
  view along the plane (`top` of an `xz` section) removes the side toward
  +Z, +X or +Y. `"flip": True` removes the other half instead: the camera
  then sees the outside of the half nearer it. A plane that misses every
  body is `bad-render-args` naming the bodies' extent along its normal.
  Cut faces are a flat hatch colour with diagonal lines (M2d Task 8:
  friction 45, 46).
- `print_pose` (L1, `render --print`): `part`'s own body alone, in its
  print pose, as `export --each` writes it (`export.print_trsf`: its
  print direction up, its lowest point on z = 0, its footprint centred).
- `explode` (X1, spec §2-§3): a factor >= 0; each body is moved by its
  world offset (`aicad.explode.offsets`, from the build orders in
  `plans` or the result's passing `build_order` checks, adapted by
  `kernel.exploded`) before the scene is made, and the views fit what
  they show. `explode_depth` stops the nesting (None: every level).
  Cables and belts are hidden unless `show_flexible`, which draws them
  riding with their assembly, not pulled off themselves (below
  `explode_depth` they ride with their sub-assembly and are drawn). Each
  view's `not_exploded` lists `(path, why)` for the children left in
  place (an assembly with no passing plan, a step with no way off, a
  cable or belt), and `overlaps` the pairs of parts it draws through each
  other that did not overlap as built (`overlaps_unchecked` the pairs OCCT
  could not check), said rather than moved apart. `explode=0` is one rule:
  nothing moves, nothing is hidden, nothing is listed; without `steps` it
  is the plain picture byte for byte (with them, the legend says there is
  nothing to number). With `section` or `print_pose`, or `highlight` when
  it moves anything, it is `bad-render-args`.
- `steps` (X1, with `explode`): a marker numbered as its build step on
  each part the exploded view moved, numbered as the fab pack's
  `build-order.md` numbers it (`kernel.exploded.number_steps`: one run
  across the tree, sub-assemblies first, so a `part` picture shows the
  whole tree's numbers; when not every assembly had its build order run,
  a `part` picture numbers its own steps from 1 and the legend's first
  line says so), placed as `labels` places a face's (its visible pixel
  deepest inside the part's own outline), and a legend panel in number
  order: `N  <part>  off along +z, 16mm` (the part named from the
  rendered root, `y.carriages[0]`; its way off in the world's axes, an
  axis word only within about 2.6 degrees of one, else the unit vector
  `(0.39, 0, 0.92)`; its true travel; `with <assembly>` for a part moved
  only with its sub-assembly), `N  <part>  stays (base)` with no marker
  for a step that stays put, `N  <sub>  ..., fitted whole after its own
  steps` for a sub-assembly's own step, so every step number has a line;
  then `\u2013 N  <part> (not visible in this view)` for each moved one
  with no room for a marker; a view that moved nothing says `no moved
  parts to number`. A step marker's `number` is a string (`"12"`), a face
  label's an int. It takes no `labels`.

Cameras: `iso` looks from +X+Y+Z toward the origin; `front` looks along +Y
(from -Y), `back` along -Y, `left` along +X (from -X), `right` along -X,
`top` down -Z, `bottom` up +Z. `along+x` ... `along-z` looks along that
axis; `from+x-y+z` (any signs, each axis once in x, y, z order) looks from
that corner toward the origin: `from+x-y+z` is an iso that sees the front,
`from+x-y-z` one that sees the underside (M2d Task 8: friction 26, 61,
99). Z is up on screen except when the camera looks along z, where +Y is
up. Each view is fitted to what it shows with a margin.

The same build gives byte-identical PNGs: meshing is serial, every order is
the shapes' own, ties in the z-buffer go to the lower triangle, and the PNG
carries no timestamp. The build's own shapes are never meshed: a copy is,
so no triangulation is left on them to change later bounding boxes. Each
distinct body (a pattern's instances are one: the same `TShape`, or the
same cache key) is meshed once, in its own frame, and the mesh placed per
instance (M6c); a section cuts and meshes each body where it stands. A
body is meshed in its own frame even when it is not shared, since OCCT
triangulates a placed shape differently (OCCT-080), so sharing never
changes a byte (`SHARE_MESHES = False` meshes every body)."""
import math
from dataclasses import dataclass, field, replace
from functools import lru_cache
from io import BytesIO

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
from PIL import Image, ImageDraw, ImageFont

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
from aicad.kernel.ops import _box, _shape_or_raise
from aicad.refs.faceset import FaceSet
from aicad.refs.tags import face_label
from aicad.timing import timed

# --- look ---------------------------------------------------------------------------------------

BACKGROUND = (246, 246, 244)
EDGE = (38, 40, 46)
HIGHLIGHT = (226, 36, 36)
HATCH = (236, 196, 84)
HATCH_LINE = (150, 112, 30)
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


AMBIENT = 0.4
SOFT_EDGE = 0.3  # a tangent edge's line: this much of EDGE over the face's shade
SOFT_ANGLE = math.radians(2.0)  # an edge whose faces' normals agree this closely along it is drawn as a tangent one
# Smoothness (organic shapes, 2026-10-28): a curved silhouette is a polygon of the mesh's chords, and one sample a
# pixel stairsteps every outline. The mesh's chord sag is DEFLECTION of the scene's diagonal (about a pixel at the
# default size; it was 1.5e-3) and its chords turn at most ANGULAR radians (finer turns cost the router twice the
# meshing for small holes that show no facets); each view is drawn SUPERSAMPLE times finer each way and averaged
# down, so outlines, edges and silhouettes are anti-aliased.
DEFLECTION = 1e-3
ANGULAR = 0.35
SUPERSAMPLE = 2
MARGIN = 0.08  # of the image size, each side
TRIAD = ((1, 0, 0, (200, 60, 60), "X"), (0, 1, 0, (40, 150, 60), "Y"), (0, 0, 1, (50, 90, 210), "Z"))
# A highlighted frame's triad: u, v, n colours, and each axis's length as a share of the view's extent.
FRAME_AXES = ((230, 30, 30), (20, 170, 40), (30, 70, 235))
TRIAD_SIZE = 0.12

# view name -> (direction the camera looks, world vector that is up on screen)
VIEWS = {
    "iso": ((-1.0, -1.0, -1.0), (0.0, 0.0, 1.0)),
    "front": ((0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
    "back": ((0.0, -1.0, 0.0), (0.0, 0.0, 1.0)),
    "left": ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
    "right": ((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
    "top": ((0.0, 0.0, -1.0), (0.0, 1.0, 0.0)),
    "bottom": ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0)),
}
PLANES = {"xy": 2, "yz": 0, "xz": 1}  # section plane -> the axis it is normal to

BAD_ARGS_CODE = "bad-render-args"
FONT_SIZE = 12
MARKER_RADIUS = 8  # label markers: circles about 16px across
MARKER_GAP = 2 * MARKER_RADIUS + 1  # the least distance between two marker centres
LABEL_MIN_PIXELS = 40  # a face needs this many visible pixels for a marker...
LABEL_MIN_DEPTH = 6  # ...and a pixel at least this far (px) inside its outline
NOT_VISIBLE = "(not visible in this view)"
NO_STEPS = "no moved parts to number"  # X1: steps=True on a view that moved nothing (explode=0, no passing plan)
_FLAT_CUT = -2  # face index of a section cut face


@dataclass(frozen=True)
class LabelMarker:
    """A numbered label marker: `number` in the legend, `text` the face's tag
    (`bracket.base.right (+1)`: its first tag, and how many more it has),
    drawn centred on pixel (`x`, `y`), which shows face `face`."""

    number: int | str  # a face label's a whole number; a step marker's its step as a string, `"3"`, `"2.3"` (`steps=True`)
    text: str
    x: int
    y: int
    face: int


@dataclass(frozen=True)
class RenderedView:
    """One rendered picture: `png` is the encoded image, `width` x `height`
    pixels. `to_pixel(point)` maps a world point (mm) to its image position.

    With `labels`, `markers` are the numbered markers drawn on faces and
    `legend` the lines of the legend panel, as drawn: `"3  bracket.base.top"`
    per marker, then `"\u2013 <tag> (not visible in this view)"` for each
    labelled face that got no marker. With `debug`, `face_ids` is the
    (height, width) array of which face each pixel shows (-1: background),
    in the numbering `LabelMarker.face` uses. With `explode`,
    `not_exploded` is `((path, why), ...)`: the children left in place, and
    `overlaps` `((path, path), ...)`: the bodies drawn overlapping that did
    not as built."""

    view: str
    png: bytes = field(repr=False)
    width: int
    height: int
    _camera: tuple = field(default=None, repr=False, compare=False)
    markers: tuple = ()
    legend: tuple = ()
    face_ids: np.ndarray | None = field(default=None, repr=False, compare=False)
    not_exploded: tuple = ()  # X1: `(path, why)` of each child an exploded render left in place
    overlaps: tuple = ()  # X1: `(path, path)` of each pair drawn overlapping in an exploded view, not as built
    overlaps_unchecked: tuple = ()  # X1: `(path, path)` of each pair whose overlap OCCT could not compute

    def to_pixel(self, point) -> tuple[float, float]:
        """`(x, y)` image coordinates of a world point, with pixel centres at
        whole numbers (`round()` gives the pixel it falls in)."""
        right, up, cx, cy, scale, ox = self._camera
        p = np.asarray(point, dtype=float)
        return (
            float(ox + (p @ right - cx) * scale - 0.5),
            float(self.height / 2 - (p @ up - cy) * scale - 0.5),
        )


# --- scene --------------------------------------------------------------------------------------


@dataclass
class _Face:
    body: int  # index into the scene's bodies
    source: int  # index into the body's original faces, or _FLAT_CUT
    colour: tuple
    flat: bool = False  # drawn unshaded (hatch)
    label: str | None = None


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
    body_spans: list = field(default_factory=list)  # each body's `fields.Span` (None: not coloured by the field)
    trails: list = field(default_factory=list)  # (k, 3) world polylines drawn over the picture (a leak's path)
    caption: str | None = None  # a line drawn under the view name (an animation's pose)


def _unit(v) -> np.ndarray:
    v = np.asarray(v, dtype=float)
    return v / np.linalg.norm(v)


def _bodies(built: Built) -> list[tuple[Built, object]]:
    """`(node, TaggedShape)` for every body in the subtree, own body first,
    then each child's, in tree order (`Built.bodies()`: a `Tool` only cuts,
    so render and export leave it out, spec M2d §1)."""
    return built.bodies()


def _print_bodies(result, built: Built) -> list[tuple[Built, object]]:
    """`[(built, its own body in its print pose)]` (L1 `render --print`): moved as `export --each` poses it."""
    if built.local_body is None:
        raise AicadError(f"{built.part.path} has no body of its own to print", code="needs-body")
    from aicad.kernel.export import print_trsf
    from aicad.kernel.ops import moved
    from aicad.process import print_direction_of, process_of
    from aicad.profile import Profile

    profile = getattr(result, "profile", None) or Profile()
    if process_of(built.part, profile).value == "cnc":  # router probe: export --each writes it as modelled
        raise AicadError(f"{built.part.path} is machined (process cnc), not printed: it has no print pose, and "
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


def _removed_plus(axis: int, view: str, flip: bool) -> bool:
    """Whether a section seen in `view` removes the plane's + side: the half
    on the camera's side, so the view looks at the cut (the + side for a
    view along the plane); `flip` removes the other half."""
    d = view_direction(view)[0]
    plus = True if abs(d[axis]) < 1e-9 else d[axis] < 0
    return plus != flip


def _require_crossing(bodies, axis: int, offset: float) -> None:
    """A section plane must cut at least one body: one that misses them all
    would draw every view empty or uncut. Each body is checked on its own
    (a solid is one piece, so a plane strictly inside its extent along the
    axis cuts it): a plane in the gap between two parts misses too (fix
    round 1), named with the nearest body."""
    plane, letter = {0: "yz", 1: "xz", 2: "xy"}[axis], "xyz"[axis]
    spans = [(built, bounds(body.shape)) for built, body in bodies]
    if any(box[axis] + 1e-9 < offset < box[axis + 3] - 1e-9 for _, box in spans):
        return
    box = _union_bounds([body.shape for _, body in bodies])
    lo, hi = box[axis], box[axis + 3]
    if not lo + 1e-9 < offset < hi - 1e-9:
        raise AicadError(f"section {plane} at {offset:g}mm misses every body: their {letter} runs from {lo:g}mm "
                         f"to {hi:g}mm; give an offset between them, e.g. {plane}:{(lo + hi) / 2:g}",
                         code=BAD_ARGS_CODE)
    built, near = min(spans, key=lambda s: max(s[1][axis] - offset, offset - s[1][axis + 3]))
    a, b = near[axis], near[axis + 3]
    raise AicadError(f"section {plane} at {offset:g}mm misses every body: it falls between them; the nearest, "
                     f"{built.part.path}, runs along {letter} from {a:g}mm to {b:g}mm; give an offset within a body, "
                     f"e.g. {plane}:{(a + b) / 2:g}", code=BAD_ARGS_CODE)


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


@timed("render.scene")
def _scene(bodies, highlighted: set, section, labels: bool, meshes: dict | None = None) -> _Scene:
    shapes = [body.shape for _, body in bodies]
    box = _union_bounds(shapes)
    diag = float(np.linalg.norm(np.subtract(box[3:], box[:3]))) or 1.0
    deflection = max(diag * DEFLECTION, 1e-3)  # the scene's: the same for every instance of a body
    half = None
    if section is not None:
        axis, offset, plus = section
        half = _half_space(axis, offset, not plus, box)

    vertices, triangles, tri_face, faces, segments, normals, soft = [], [], [], [], [], [], []
    shared = ShapeMap()  # the unlocated shapes keyed by their TShape (`_mesh_key`)
    # `_mesh_key` -> its _Mesh, in the body's own frame; an animation passes one dict for all its frames' scenes (its
    # frames list the same bodies in one order, so an unkeyed body's index in each frame's map names the same body)
    meshes = {} if meshes is None else meshes
    base = 0
    for b, (node, body) in enumerate(bodies):
        colour = _body_colour(node, b)
        if half is not None:  # a section cuts each body where it stands: a mesh per instance, in the world
            mesh, trsf = _mesh(body.shape, deflection, half, node.part.path), None
        else:  # meshed in its own frame and placed, shared or not (OCCT-080: meshing it placed gives other triangles)
            local = body.shape.Located(TopLoc_Location())
            key = _mesh_key(node, local, shared)
            mesh = meshes.get(key) if SHARE_MESHES else None
            if mesh is None:
                mesh = meshes[key] = _mesh(local, deflection)
            trsf = body.shape.Location().Transformation()
        originals = faces_of(body.shape) if labels else ()
        for j, idx in mesh.faces:
            if j == _FLAT_CUT:
                record = _Face(b, j, HATCH, flat=True)
            else:
                lit = (b, j) in highlighted
                record = _Face(b, j, HIGHLIGHT if lit else colour)
                if labels:
                    record.label = _label(body, originals[j])
            triangles.append(idx + base)
            tri_face.append(np.full(len(idx), len(faces)))
            faces.append(record)
        vertices.append(_placed(mesh.nodes, trsf))
        normals.append(_turned(mesh.normals, trsf))
        segments.append(_placed(mesh.segments, trsf))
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
    )


# --- highlight ----------------------------------------------------------------------------------


@timed("render.face-maps")
def _face_maps(bodies) -> list[ShapeMap]:
    maps = []
    for _, body in bodies:
        m = ShapeMap()
        for f in faces_of(body.shape):
            m.Add(f)
        maps.append(m)
    return maps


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


# --- rasterising --------------------------------------------------------------------------------


_AXES = {"x": 0, "y": 1, "z": 2}
VIEW_SPELLINGS = ("iso, front, back, left, right, top, bottom; along+x ... along-z (looking along an axis); "
                  "from+x-y+z (looking from that corner toward the origin, any signs)")


def view_direction(name) -> tuple[tuple, tuple] | None:
    """`(direction the camera looks, world up on screen)` of a view name, or
    None when `name` is not one (`VIEW_SPELLINGS`)."""
    if not isinstance(name, str):
        return None
    if name in VIEWS:
        return VIEWS[name]
    d = None
    if name.startswith("along") and len(name) == 7 and name[5] in "+-" and name[6] in _AXES:
        d = [0.0, 0.0, 0.0]
        d[_AXES[name[6]]] = 1.0 if name[5] == "+" else -1.0
    elif name.startswith("from") and len(name) == 10:
        signs = name[4::2]
        if all(c in "+-" for c in signs) and name[5::2] == "xyz":
            d = [-1.0 if c == "+" else 1.0 for c in signs]
    if d is None:
        return None
    up = (0.0, 1.0, 0.0) if d[0] == 0.0 and d[1] == 0.0 else (0.0, 0.0, 1.0)
    return tuple(d), up


def _camera(name):
    """`(direction, right, up)` of a view name, or of a `(direction, up)` pair (an animation's camera path)."""
    d, up = name if isinstance(name, tuple) else view_direction(name)
    d = _unit(d)
    right = _unit(np.cross(d, up))
    return d, right, np.cross(right, d)


def _expand(counts: np.ndarray):
    """`(owner, offset)` for `counts[i]` items per owner i: owner index of
    each item and its position within its owner's run (int32 when they fit: a
    supersampled view's pixel runs are tens of millions long)."""
    total = int(counts.sum())
    kind = np.int32 if total < 2**31 and len(counts) < 2**31 else np.int64
    owner = np.repeat(np.arange(len(counts), dtype=kind), counts)
    starts = (np.cumsum(counts) - counts).astype(kind)
    return owner, np.arange(total, dtype=kind) - starts[owner]


@timed("render.rasterise")
def _smooth_normals(scene: _Scene, t: np.ndarray, pix: np.ndarray, px, py, w: int, flat: np.ndarray) -> np.ndarray:
    """Each covered pixel's shading normal: its triangle's vertex normals (the surface's, `_normals`) interpolated at
    the pixel's centre, so a freeform face shades smoothly rather than facet by facet; the triangle's own normal
    (`flat`) where a vertex has none or the interpolation turns away from it (a sliver at a silhouette)."""
    out = flat[t]
    vn = scene.normals
    if vn is None or not len(vn):
        return out
    tri = scene.triangles[t]
    n0, n1, n2 = vn[tri[:, 0]], vn[tri[:, 1]], vn[tri[:, 2]]
    have = (np.abs(n0).sum(1) > 0) & (np.abs(n1).sum(1) > 0) & (np.abs(n2).sum(1) > 0)
    if not have.any():
        return out
    xc, yc = pix % w + 0.5, pix // w + 0.5
    x0, x1, x2 = px[tri[:, 0]], px[tri[:, 1]], px[tri[:, 2]]
    y0, y1, y2 = py[tri[:, 0]], py[tri[:, 1]], py[tri[:, 2]]
    det = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
    ok = have & (np.abs(det) > 1e-12)
    safe = np.where(ok, det, 1.0)
    l0 = ((y1 - y2) * (xc - x2) + (x2 - x1) * (yc - y2)) / safe
    l1 = ((y2 - y0) * (xc - x2) + (x0 - x2) * (yc - y2)) / safe
    l2 = 1.0 - l0 - l1
    n = l0[:, None] * n0 + l1[:, None] * n1 + l2[:, None] * n2
    length = np.linalg.norm(n, axis=1)
    ok &= (length > 1e-9) & ((n * out).sum(1) > 0)
    n = n / np.where(length > 1e-9, length, 1.0)[:, None]
    return np.where(ok[:, None], n, out)


def _rasterise(px, py, pz, tris, w: int, h: int):
    """Z-buffer: `(depth, triangle)` per pixel (inf / -1 where empty). Each
    triangle covers the pixels whose centres lie in it; ties go to the lower
    triangle index."""
    zbuf = np.full(w * h, np.inf)
    tbuf = np.full(w * h, -1, dtype=np.int64)
    if len(tris) == 0:
        return zbuf, tbuf
    x, y, z = px[tris], py[tris], pz[tris]
    det = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0])
    keep = np.abs(det) > 1e-12
    ids = np.nonzero(keep)[0]
    x, y, z, det = x[keep], y[keep], z[keep], det[keep]
    # depth plane z = a*x + b*y + c (orthographic: affine in screen space)
    a = ((z[:, 1] - z[:, 0]) * (y[:, 2] - y[:, 0]) - (z[:, 2] - z[:, 0]) * (y[:, 1] - y[:, 0])) / det
    b = ((x[:, 1] - x[:, 0]) * (z[:, 2] - z[:, 0]) - (x[:, 2] - x[:, 0]) * (z[:, 1] - z[:, 0])) / det
    c = z[:, 0] - a * x[:, 0] - b * y[:, 0]

    # rows whose pixel centres (row + 0.5) the triangle spans
    r0 = np.clip(np.ceil(y.min(1) - 0.5), 0, h).astype(np.int64)
    r1 = np.clip(np.floor(y.max(1) - 0.5), -1, h - 1).astype(np.int64)
    t, off = _expand(np.maximum(r1 - r0 + 1, 0))
    row = r0[t] + off
    yc = row + 0.5
    xl = np.full(len(t), np.inf)
    xr = np.full(len(t), -np.inf)
    for i, j in ((0, 1), (1, 2), (2, 0)):
        ya, yb, xa, xb = y[t, i], y[t, j], x[t, i], x[t, j]
        cross = ((yc - ya) * (yc - yb) <= 0) & (ya != yb)
        with np.errstate(divide="ignore", invalid="ignore"):
            xi = xa + (yc - ya) * (xb - xa) / (yb - ya)
        xl = np.where(cross, np.minimum(xl, xi), xl)
        xr = np.where(cross, np.maximum(xr, xi), xr)
    valid = np.isfinite(xl) & np.isfinite(xr)
    c0 = np.where(valid, np.clip(np.ceil(xl - 0.5), 0, w), 0).astype(np.int64)
    c1 = np.where(valid, np.clip(np.floor(xr - 0.5), -1, w - 1), -1).astype(np.int64)
    span, off = _expand(np.maximum(c1 - c0 + 1, 0))
    tri = t[span]
    col = c0[span] + off
    row = row[span]
    depth = a[tri] * (col + 0.5) + b[tri] * (row + 0.5) + c[tri]
    pix = row.astype(np.int64) * w + col
    np.minimum.at(zbuf, pix, depth)
    win = depth <= zbuf[pix]
    best = np.full(w * h, np.iinfo(np.int64).max, dtype=np.int64)
    np.minimum.at(best, pix[win], ids[tri[win]])
    hit = best != np.iinfo(np.int64).max
    tbuf[hit] = best[hit]
    return zbuf, tbuf


def _neighbour_max(buf: np.ndarray) -> np.ndarray:
    """3x3 maximum of a 2-D array (edges padded with -inf), in two passes (rows, then columns)."""
    rows = buf.copy()
    np.maximum(rows[1:], buf[:-1], out=rows[1:])
    np.maximum(rows[:-1], buf[1:], out=rows[:-1])
    out = rows.copy()
    np.maximum(out[:, 1:], rows[:, :-1], out=out[:, 1:])
    np.maximum(out[:, :-1], rows[:, 1:], out=out[:, :-1])
    return out


@timed("render.draw")
def _draw_view(scene: _Scene, name: str, size, font, panel: int = 0, debug: bool = False,
               fit_box=None, camera=None) -> RenderedView:
    """One view. `panel` px on the right are kept free for the legend.
    `fit_box` (a box's size along x, y and z, mm) sets the scale: the view is
    fitted to that box, or to what it shows when that is larger. `camera`
    (an animation's) is `(direction, up, centre, scale)`: it looks along
    `direction` (`name` only labels the picture), at the world point `centre`
    held in the middle, `scale` px a mm (either None: fitted as above)."""
    w, h = size
    wm = w - panel  # the model's share of the width
    d, right, up = _camera(name if camera is None else (camera[0], camera[1]))
    v = scene.vertices
    sx, sy, sz = v @ right, v @ up, v @ d
    fit = np.concatenate([v, np.array([f.origin for _, f in scene.frames], dtype=float).reshape(-1, 3)]
                         + ([] if scene.fit_points is None else [np.asarray(scene.fit_points, dtype=float)]))
    fx, fy = fit @ right, fit @ up
    if len(fit):
        lo = np.array([fx.min(), fy.min()])
        hi = np.array([fx.max(), fy.max()])
    else:
        lo = hi = np.zeros(2)
    cx, cy = (lo + hi) / 2
    extent = np.maximum(hi - lo, 1e-6)
    if fit_box is not None:  # one scale for several pictures (`aicad compare`): a box this size, wherever it is
        box = np.abs(np.asarray(fit_box, dtype=float))
        extent = np.maximum(extent, [np.abs(right) @ box, np.abs(up) @ box])
    scale = float(min(wm * (1 - 2 * MARGIN) / extent[0], h * (1 - 2 * MARGIN) / extent[1]))
    if camera is not None and camera[2] is not None:
        cx, cy = float(np.asarray(camera[2]) @ right), float(np.asarray(camera[2]) @ up)
    if camera is not None and camera[3] is not None:
        scale = float(camera[3])
    ox = wm / 2
    px = ox + (sx - cx) * scale
    py = h / 2 - (sy - cy) * scale

    # drawn SUPERSAMPLE times finer each way (`hw` x `hh` samples), then averaged down to w x h
    k = SUPERSAMPLE
    hw, hh = w * k, h * k
    hx, hy = px * k, py * k
    tris = scene.triangles
    if len(tris):
        e1 = v[tris[:, 1]] - v[tris[:, 0]]
        e2 = v[tris[:, 2]] - v[tris[:, 0]]
        normals = np.cross(e1, e2)
        lengths = np.linalg.norm(normals, axis=1)
        normals = normals / np.where(lengths > 0, lengths, 1.0)[:, None]
        facing = normals @ d < 0
    else:
        normals = np.zeros((0, 3))
        facing = np.zeros(0, dtype=bool)
    front = np.nonzero(facing)[0]
    zbuf, tbuf = _rasterise(hx, hy, sz, tris[front], hw, hh)
    covered = tbuf >= 0
    tri = np.where(covered, front[np.maximum(tbuf, 0)] if len(front) else 0, -1)

    # shading
    light = _unit(0.25 * right + 0.5 * up - 0.83 * d)  # from over the viewer's right shoulder
    image = np.empty((hh * hw, 3))
    image[:] = BACKGROUND
    if covered.any():
        t = tri[covered]
        face = scene.tri_face[t]
        colours = np.array([f.colour for f in scene.faces], dtype=float)[face]
        flat = np.array([f.flat for f in scene.faces])[face]
        lit = np.array([f.colour == HIGHLIGHT for f in scene.faces])[face]
        shading_normals = _smooth_normals(scene, t, np.nonzero(covered)[0], hx, hy, hw, normals)
        diffuse = np.clip(shading_normals @ light, 0.0, 1.0)
        shade = np.where(lit, 0.8 + 0.2 * diffuse, AMBIENT + (1 - AMBIENT) * diffuse)
        pix = np.nonzero(covered)[0]
        stripes = flat & (((pix % hw) // k + (pix // hw) // k) % 7 == 0)  # the hatch's lines a whole pixel wide
        if scene.colour_field is not None:  # `--field`: each sample's value at its world point, on the colour scale
            sx_ = ((pix % hw + 0.5) / k - ox) / scale + cx
            sy_ = cy + (h / 2 - (pix // hw + 0.5) / k) / scale
            world = np.outer(sx_, right) + np.outer(sy_, up) + np.outer(zbuf[pix], d)
            got = _field_colours(scene, np.array([f.body for f in scene.faces])[face], world, 1.5 / scale)
            valued = ~np.isnan(got[:, 0])
            colours = np.where(lit[:, None], colours, FADED_MIX * colours + (1 - FADED_MIX) * np.array(FADED))
            colours[valued & ~lit] = got[valued & ~lit]
            stripes &= ~valued
            flat = flat & ~valued
        shaded = colours * np.where(flat, 1.0, shade)[:, None]
        shaded[stripes] = HATCH_LINE
        image[covered] = shaded

    # outlines (`k` samples wide, a pixel): body against background or another body, and depth jumps from one face
    # to another (within a face a steep but smooth surface, a freeform side seen edge on, changes depth fast without
    # an edge)
    body = np.full(hh * hw, -1)
    face_of = np.full(hh * hw, -1)
    if covered.any():
        face_of[covered] = scene.tri_face[tri[covered]]
        body[covered] = np.array([f.body for f in scene.faces])[face_of[covered]]
    body2 = body.reshape(hh, hw)
    face2 = face_of.reshape(hh, hw)
    z2 = np.where(covered, zbuf, np.inf).reshape(hh, hw)
    jump = 6.0 / scale
    outline = np.zeros((hh, hw), dtype=bool)
    inside = body2 >= 0
    for axis in (0, 1):  # each pair of neighbours along the axis: the pixel(s) on a body where they differ
        a = (slice(None, -1), slice(None)) if axis == 0 else (slice(None), slice(None, -1))
        b = (slice(1, None), slice(None)) if axis == 0 else (slice(None), slice(1, None))
        other = (body2[a] != body2[b]) | (face2[a] != face2[b])
        with np.errstate(invalid="ignore"):  # inf - inf between two background pixels
            dz = z2[b] - z2[a]
        # a body against another body or the background: both sides that are body; a depth jump from one face to
        # another: the nearer side
        cross = body2[a] != body2[b]
        outline[a] |= inside[a] & (cross | (other & (dz > jump)))
        outline[b] |= inside[b] & (cross | (other & (-dz > jump)))
    outline[[0, -1], :] |= inside[[0, -1], :]  # a body cut by the picture's border
    outline[:, [0, -1]] |= inside[:, [0, -1]]
    for _ in range(k - 1):  # `k` samples wide (a pixel), on the body side
        grown = outline.copy()
        grown[1:] |= outline[:-1]
        grown[:-1] |= outline[1:]
        grown[:, 1:] |= outline[:, :-1]
        grown[:, :-1] |= outline[:, 1:]
        outline = grown & inside
    image[outline.ravel()] = EDGE

    # visible BRep edges: hard ones `k` samples wide in EDGE, tangent ones one sample wide and faint
    near = None
    for seg, wide, mix in ((scene.soft_segments, 1, SOFT_EDGE), (scene.segments, k, 1.0)):
        if seg is None or not len(seg):
            continue
        s0, s1 = seg[:, 0], seg[:, 1]
        p0 = np.stack([(ox + (s0 @ right - cx) * scale) * k, (h / 2 - (s0 @ up - cy) * scale) * k, s0 @ d], axis=1)
        p1 = np.stack([(ox + (s1 @ right - cx) * scale) * k, (h / 2 - (s1 @ up - cy) * scale) * k, s1 @ d], axis=1)
        steps = np.ceil(np.linalg.norm(p1[:, :2] - p0[:, :2], axis=1) * 1.5).astype(np.int64) + 1
        owner, n = _expand(steps)
        f = (n / np.maximum(steps[owner] - 1, 1))[:, None]
        pts = p0[owner] * (1 - f) + p1[owner] * f
        col0 = np.floor(pts[:, 0] - (wide - 1) / 2).astype(np.int64)
        row0 = np.floor(pts[:, 1] - (wide - 1) / 2).astype(np.int64)
        cols = np.concatenate([col0 + i for i in range(wide) for _ in range(wide)])
        rows = np.concatenate([row0 + j for _ in range(wide) for j in range(wide)])
        depth = np.tile(pts[:, 2], wide * wide)
        inside = (cols >= 0) & (cols < hw) & (rows >= 0) & (rows < hh)
        cols, rows, depth = cols[inside], rows[inside], depth[inside]
        if near is None:
            near = _neighbour_max(np.where(np.isfinite(z2), z2, -np.inf))
        tol = 1.5 / scale + 1e-6
        visible = depth <= near[rows, cols] + tol  # an edge with no body around it lies on the outline, drawn already
        at = np.unique(rows[visible] * hw + cols[visible])
        image[at] = image[at] * (1 - mix) + np.array(EDGE, dtype=float) * mix

    image = image.reshape(h, k, w, k, 3).mean(axis=(1, 3))
    picture = Image.fromarray(np.clip(np.rint(image), 0, 255).astype(np.uint8), "RGB")
    draw = ImageDraw.Draw(picture)
    camera = (right, up, float(cx), float(cy), scale, ox)
    view = RenderedView(name, b"", w, h, camera)

    ids = np.full(hh * hw, -1)
    if covered.any():
        ids[covered] = scene.tri_face[tri[covered]]
    ids = ids.reshape(hh, hw)[k // 2::k, k // 2::k]  # the face at each pixel's centre sample
    markers, legend = (), ()
    if scene.steps:
        markers, legend = _step_labels(scene, ids, font)
        if not any(u.marked for u in scene.steps):
            legend = (NO_STEPS, *legend)
        if scene.step_note:
            legend = (scene.step_note, *legend)
    elif scene.numbering:
        legend = (NO_STEPS,)
    if any(f.label for f in scene.faces):
        markers, legend = _labels(scene, ids)
    if scene.labels:
        markers, legend = _triad_labels(scene, view, markers, legend)
    if markers or legend:
        _draw_markers(draw, markers, font)
        _draw_legend(draw, legend, (w - panel, 0, w, h), font)
    if scene.colour_field is not None:
        legend = _draw_field_bar(draw, scene.colour_field, (w - panel, 0, w, h), font)
    for trail in scene.trails:
        _draw_trail(draw, view, trail, z2, d, scale)
    for point in scene.markers:
        x, y = view.to_pixel(point)
        draw.ellipse((x - 10, y - 10, x + 10, y + 10), outline=(0, 0, 0), width=4)
        draw.ellipse((x - 9, y - 9, x + 9, y + 9), outline=HIGHLIGHT, width=2)
        draw.ellipse((x - 4, y - 4, x + 4, y + 4), fill=HIGHLIGHT, outline=(0, 0, 0))
    length = TRIAD_SIZE * float(max(extent))  # mm: each axis about 12% of the view's extent
    for _, frame in scene.frames:
        _draw_frame(draw, view, frame, length)
    _draw_triad(draw, right, up, h, font)
    draw.text((8, 6), name, fill=EDGE, font=font)
    if scene.caption:
        draw.text((8, 8 + FONT_SIZE + 2), scene.caption, fill=EDGE, font=font)

    out = BytesIO()
    picture.save(out, format="PNG")  # PIL writes no timestamp
    return RenderedView(name, out.getvalue(), w, h, camera, markers, legend, ids if debug else None)


FADED = (214, 214, 210)  # `--field`: a part or face with no value is drawn this light grey...
FADED_MIX = 0.25  # ...keeping this share of its own colour
FIELD_PANEL = 118  # px on the right for the field's colour bar
TRAIL = (214, 30, 170)  # a leak's path: magenta, over any body colour


def _field_colours(scene: _Scene, body: np.ndarray, world: np.ndarray, tol: float) -> np.ndarray:
    """(n, 3) colours of the field at `world` points (n, 3) on bodies `body` (n,), NaN where it has no value."""
    out = np.full((len(world), 3), np.nan)
    for b, span in enumerate(scene.body_spans):
        if span is None:
            continue
        mine = body == b
        if not mine.any():
            continue
        pts = world[mine]
        if span.placement is not None:
            m = span.placement.Inverted()
            rot = np.array([[m.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)])
            pts = pts @ rot.T + np.array([m.Value(i, 4) for i in (1, 2, 3)])
        values = span.values(pts[:, :2], tol)
        out[mine] = scene.colour_field.colours(values)
    return out


def _draw_field_bar(draw, fld, box, font) -> tuple:
    """The field's colour bar in `box` (its top the name and unit, its ticks the values) and its legend lines."""
    x0, y0, x1, y1 = box
    top, bottom = y0 + 40, y1 - 40
    bx = x0 + 12
    for y in range(top, bottom + 1):  # high at the top
        c = fld.colours(np.array([fld.hi - (fld.hi - fld.lo) * (y - top) / max(bottom - top, 1)]))[0]
        draw.line((bx, y, bx + 16, y), fill=tuple(int(round(v)) for v in c))
    draw.rectangle((bx, top, bx + 16, bottom), outline=EDGE)
    draw.text((x0 + 8, y0 + 8), fld.name, fill=EDGE, font=font)
    draw.text((x0 + 8, y0 + 8 + FONT_SIZE + 2), fld.unit, fill=EDGE, font=font)
    for k in range(5):
        y = bottom - (bottom - top) * k / 4
        value = fld.lo + (fld.hi - fld.lo) * k / 4
        draw.line((bx + 16, y, bx + 21, y), fill=EDGE)
        draw.text((bx + 24, y), f"{value:.3g}", fill=EDGE, font=font, anchor="lm")
    return (f"{fld.name} ({fld.unit}): {fld.lo:.3g} to {fld.hi:.3g}", fld.peak, fld.note)


def _draw_trail(draw, view: RenderedView, trail, z2: np.ndarray, d, scale: float) -> None:
    """A world polyline over the picture: solid where nothing drawn stands in front of it, dashed where something
    does; a dot at each end."""
    pts = np.asarray(trail, dtype=float)
    if len(pts) < 2:
        return
    hh, hw = z2.shape  # the depth buffer, `k` samples a pixel each way
    k = hw // view.width
    xy = [view.to_pixel(p) for p in pts]
    depth = pts @ d
    tol = 3.0 / scale
    for (xa, ya), (xb, yb), za, zb in zip(xy[:-1], xy[1:], depth[:-1], depth[1:]):
        n = max(2, int(math.hypot(xb - xa, yb - ya) / 3) + 1)
        for k in range(n - 1):
            f0, f1 = k / (n - 1), (k + 1) / (n - 1)
            fm = (f0 + f1) / 2
            xm, ym, zm = xa + (xb - xa) * fm, ya + (yb - ya) * fm, za + (zb - za) * fm
            col, row = int((xm + 0.5) * k), int((ym + 0.5) * k)
            hidden = 0 <= col < hw and 0 <= row < hh and z2[row, col] < zm - tol
            if hidden and k % 2:
                continue
            seg = (xa + (xb - xa) * f0, ya + (yb - ya) * f0, xa + (xb - xa) * f1, ya + (yb - ya) * f1)
            if not hidden:
                draw.line(seg, fill=EDGE, width=6)
            draw.line(seg, fill=TRAIL, width=2 if hidden else 4)
    for x, y in (xy[0], xy[-1]):
        draw.ellipse((x - 5, y - 5, x + 5, y + 5), fill=TRAIL, outline=EDGE, width=2)


def _inside_depth(ids: np.ndarray, limit: int = 64) -> np.ndarray:
    """For each pixel, how many 4-neighbour erosion steps its face survives:
    a pixel at depth k has only its own face within k pixels (city-block)
    of it, the image border counting as outside. Background is 0."""
    depth = np.zeros(ids.shape, dtype=np.int64)
    inside = ids >= 0
    padded_ids = np.pad(ids, 1, constant_values=-2)
    same = inside.copy()
    for di, dj in ((0, 1), (2, 1), (1, 0), (1, 2)):
        same &= padded_ids[di:di + ids.shape[0], dj:dj + ids.shape[1]] == ids
    inside = same
    for _ in range(limit):
        if not inside.any():
            break
        depth += inside
        padded = np.pad(inside, 1, constant_values=False)
        inside = (
            inside & padded[:-2, 1:-1] & padded[2:, 1:-1] & padded[1:-1, :-2] & padded[1:-1, 2:]
        )
    return depth


def deepest_spots(groups: np.ndarray, order, gap: int, min_pixels: int = LABEL_MIN_PIXELS,
                  min_depth: int = LABEL_MIN_DEPTH) -> list:
    """For each group index in `order` (`groups`: an (h, w) array of group indices per pixel, -1 none), in that
    order, the pixel `(x, y)` a marker goes on: its visible pixel deepest inside the group's own outline (the next
    deepest if that would come within `gap` px of an earlier spot), or None when the group has under `min_pixels`
    visible pixels, none `min_depth` px inside its outline, or none clear. An entry of `order` may be a tuple of
    group indices, the alternatives for one marker: the first with a spot gives it, and only that one keeps the
    others clear (the assembly drawing's instances of one BOM row). The z-buffer label placement `labels`, `steps`
    (X1) and the assembly drawing's balloons (M9 spec §12) share."""
    w = groups.shape[1]
    depth = _inside_depth(groups).ravel()
    flat = groups.ravel()
    pix = np.nonzero(flat >= 0)[0]
    group = flat[pix]
    by = np.argsort(group, kind="stable")
    group, pix = group[by], pix[by]
    out, taken = [], []
    for entry in order:
        spot = None
        for g in (entry if isinstance(entry, tuple) else (entry,)):
            lo, hi = np.searchsorted(group, [g, g + 1])
            cand = pix[lo:hi]
            dd = depth[cand]
            ok = dd >= min_depth
            spot = None if len(cand) < min_pixels or not ok.any() else _spot(cand, dd, ok, w, taken, gap)
            if spot is not None:
                break
        out.append(spot)
        if spot is not None:
            taken.append(spot)
    return out


def _labels(scene: _Scene, ids: np.ndarray) -> tuple[tuple, tuple]:
    """`(markers, legend)`: a numbered marker for each labelled face with
    room for one, at its visible pixel deepest inside its own outline (the
    next deepest if that would overlap an earlier marker), in face order;
    then a `not visible` legend line for each other labelled tag."""
    order = [i for i, record in enumerate(scene.faces) if record.label]
    markers: list[LabelMarker] = []
    hidden: list[str] = []
    for i, spot in zip(order, deepest_spots(ids, order, MARKER_GAP)):
        record = scene.faces[i]
        if spot is None:
            hidden.append(record.label)
            continue
        markers.append(LabelMarker(len(markers) + 1, record.label, *spot, i))
    shown = {m.text for m in markers}
    unseen = list(dict.fromkeys(t for t in hidden if t not in shown))
    legend = [f"{m.number}  {m.text}" for m in markers] + [f"\u2013 {t} {NOT_VISIBLE}" for t in unseen]
    return tuple(markers), tuple(legend)


def _spot(cand, dd, ok, w: int, taken, gap: int) -> tuple[int, int] | None:
    """The pixel a marker goes on among `cand` (flat pixel indices, `dd` their depths inside their outline, `ok` the
    deep enough ones): clear of every spot `(x, y)` in `taken` by `gap`, of the deepest pixels left (a strip's whole
    centre line) the one nearest their middle; None if no pixel is clear."""
    xs, ys = cand % w, cand // w
    for x, y in taken:
        ok &= (xs - x) ** 2 + (ys - y) ** 2 >= gap ** 2
    if not ok.any():
        return None
    deepest = ok & (dd == dd[ok].max())
    mx, my = xs[deepest].mean(), ys[deepest].mean()
    k = int(np.argmin(np.where(deepest, (xs - mx) ** 2 + (ys - my) ** 2, np.inf)))
    return int(xs[k]), int(ys[k])


def _step_labels(scene: _Scene, ids: np.ndarray, font) -> tuple[tuple, tuple]:
    """`(markers, legend)` of an exploded view's steps (`steps=True`): a marker numbered as its step (`3`, `2.3`) on
    each step unit with room for one, at its visible pixel deepest inside the unit's own outline (all its bodies'),
    in step order, clear of the markers before it; a legend line `N  <part>  <way off>` each, and one with no marker
    for each legend-only unit (`N  <part>  stays (base)`), in number order, then `– N  <part> (not visible in this
    view)` for the units with no room for a marker."""
    body_unit = np.array([scene.body_units[f.body] for f in scene.faces] + [-1], dtype=np.int64)
    units = np.where(ids >= 0, body_unit[ids], -1)
    gap = 2 * _marker_radius(max((u.number for u in scene.steps), key=len, default="0"), font) + 1
    order = [i for i, u in enumerate(scene.steps) if u.marked]
    spots = dict(zip(order, deepest_spots(units, order, gap)))
    markers: list[LabelMarker] = []
    shown, unseen = [], []
    for i, u in enumerate(scene.steps):
        if not u.marked:
            shown.append(u)
            continue
        spot = spots[i]
        if spot is None:
            unseen.append(u)
            continue
        markers.append(LabelMarker(u.number, u.path, *spot, -1))
        shown.append(u)
    shown.sort(key=lambda u: _number_key(u.number))
    unseen.sort(key=lambda u: _number_key(u.number))
    legend = [f"{u.number}  {u.text}" for u in shown] + [f"\u2013 {u.number}  {u.path} {NOT_VISIBLE}" for u in unseen]
    return tuple(markers), tuple(legend)


def _number_key(number: str) -> tuple:
    """A step number's sort key: `2.10` after `2.9`, `10` after `9`."""
    return tuple(int(x) if x.isdigit() else 0 for x in number.split("."))


def _marker_radius(number, font) -> int:
    """A marker's radius: `MARKER_RADIUS`, or wide enough for a step number like `2.3` (a label's is a whole number:
    its markers are drawn as they always were)."""
    if not isinstance(number, str):
        return MARKER_RADIUS
    return max(MARKER_RADIUS, int(_widths(font).length(number) / 2 + 0.999) + 3)


def _draw_markers(draw, markers, font) -> None:
    for m in markers:
        r = _marker_radius(m.number, font)
        draw.ellipse((m.x - r, m.y - MARKER_RADIUS, m.x + r, m.y + MARKER_RADIUS), fill=(255, 255, 238), outline=EDGE,
                     width=1)
        draw.text((m.x + 0.5, m.y + 0.5), str(m.number), fill=EDGE, font=font, anchor="mm")


class _Widths:
    """`ImageDraw.textlength` of a string in `font`, from cached character
    advances and pair kernings: the bundled font is laid out one glyph after
    another (Pillow's basic layout), so a string's length is the sum of its
    characters' plus each adjacent pair's kerning, exactly. Measuring every
    prefix of a legend line through FreeType instead cost 29s on a labelled
    gearbox render."""

    def __init__(self, font):
        self._draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        self.font, self._advance, self._kerning = font, {}, {}

    def _measured(self, text: str) -> float:
        return self._draw.textlength(text, font=self.font)

    def advance(self, ch: str) -> float:
        if ch not in self._advance:
            self._advance[ch] = self._measured(ch)
        return self._advance[ch]

    def step(self, before: str, ch: str) -> float:
        """What `ch` adds after `before` (its advance and their kerning)."""
        if not before:
            return self.advance(ch)
        pair = before[-1] + ch
        if pair not in self._kerning:
            self._kerning[pair] = self._measured(pair) - self.advance(before[-1]) - self.advance(ch)
        return self.advance(ch) + self._kerning[pair]

    def length(self, text: str) -> float:
        return sum(self.step(text[:i], ch) for i, ch in enumerate(text))


@lru_cache(maxsize=4)
def _widths(font) -> _Widths:
    return _Widths(font)


def _wrap(text: str, width: float, font) -> list[str]:
    """`text` broken into lines no wider than `width` (continuations indented)."""
    widths = _widths(font)
    lines, line, length = [], "", 0.0
    for ch in text:
        added = length + widths.step(line, ch)
        if line and added > width:
            lines.append(line)
            line = "    "
            length = widths.length(line)
            added = length + widths.step(line, ch)
        line += ch
        length = added
    return lines + [line]


def _draw_legend(draw, legend, box, font) -> None:
    if not legend:
        return
    x0, y0, x1, y1 = box
    step = FONT_SIZE + 4
    rows = [row for line in legend for row in _wrap(line, x1 - x0 - 16, font)]
    fit = max(1, (y1 - y0 - 16) // step)
    if len(rows) > fit:
        rows = rows[:fit - 1] + [f"\u2026 {len(rows) - fit + 1} more lines"]
    draw.rectangle((x0 + 2, y0 + 2, x1 - 3, y0 + 10 + step * len(rows)), fill=(255, 255, 250), outline=(150, 150, 150))
    for n, row in enumerate(rows):
        # the bundled font has no en dash: draw it as a hyphen (`legend` keeps the real text)
        draw.text((x0 + 8, y0 + 7 + n * step), row.replace("\u2013", "-"), fill=EDGE, font=font)


def _legend_width(scene: _Scene, w: int, font) -> int:
    """Pixels to keep free on the right for the legend: wide enough for its
    longest possible line, at most 40% of the image."""
    texts = [f.label for f in scene.faces if f.label] + [f"{name}  {TRIAD_KEY}" for name, _ in scene.frames]
    if scene.numbering and not scene.steps:
        return int(min(0.4 * w, _widths(font).length(NO_STEPS) + 20))
    if scene.steps:  # a step's line is numbered already
        widths = _widths(font)
        longest = max([max(widths.length(f"{u.number}  {u.text}"), widths.length(f"\u2013 {u.number}  {u.path} "
                                                                                     f"{NOT_VISIBLE}"))
                       for u in scene.steps] + [widths.length(scene.step_note or ""), widths.length(NO_STEPS)])
        return int(min(0.4 * w, longest + 20))
    if not texts:
        return 0
    widths = _widths(font)
    longest = max(
        max(widths.length(f"{len(texts)}  {t}"), widths.length(f"\u2013 {t} {NOT_VISIBLE}"))
        for t in texts
    )
    return int(min(0.4 * w, longest + 20))


TRIAD_KEY = "triad: u red, v green, n blue"


def _triad_labels(scene: _Scene, view: RenderedView, markers: tuple, legend: tuple) -> tuple[tuple, tuple]:
    """`markers` and `legend` with a numbered marker beside each
    highlighted frame's origin (up and right of it, clear of the axes'
    root; moved down past any marker already there, so frames at one
    point read apart) and its legend line, `N  <path>  triad: u red, v
    green, n blue`, after the numbered faces' lines and before the `not
    visible` ones; its marker's `face` is -1."""
    placed, extra = list(markers), []
    for name, frame in scene.frames:
        x, y = view.to_pixel(frame.origin)
        mx, my = int(round(x + MARKER_GAP)), int(round(y - MARKER_GAP))
        while any((mx - m.x) ** 2 + (my - m.y) ** 2 < MARKER_GAP ** 2 for m in placed):
            my += MARKER_GAP
        marker = LabelMarker(len(markers) + len(extra) + 1, name, mx, my, -1)
        extra.append(marker)
        placed.append(marker)
    numbered = [line for line in legend if not line.startswith("\u2013 ")]
    hidden = [line for line in legend if line.startswith("\u2013 ")]
    lines = numbered + [f"{m.number}  {m.text}  {TRIAD_KEY}" for m in extra] + hidden
    return tuple(markers) + tuple(extra), tuple(lines)


def _draw_frame(draw, view: RenderedView, frame, length: float) -> None:
    """A highlighted frame: its u, v and n axes from its origin, `length`
    mm each, u red, v green, n blue, with a dark outline so they read over
    any body colour; a dot at the origin."""
    x0, y0 = view.to_pixel(frame.origin)
    ends = [view.to_pixel(np.add(frame.origin, np.multiply(axis, length))) for axis in (frame.u, frame.v, frame.n)]
    for (x, y), colour in zip(ends, FRAME_AXES):
        draw.line((x0, y0, x, y), fill=EDGE, width=5)
        draw.line((x0, y0, x, y), fill=colour, width=3)
    draw.ellipse((x0 - 3, y0 - 3, x0 + 3, y0 + 3), fill=EDGE)


def _draw_triad(draw, right, up, h: int, font) -> None:
    ox, oy, length = 30, h - 30, 20
    draw.ellipse((ox - 2, oy - 2, ox + 2, oy + 2), fill=EDGE)
    # far axes first, so the nearest is on top
    axes = sorted(TRIAD, key=lambda a: -float(np.cross(right, up) @ np.array(a[:3], dtype=float)))
    for x, y, z, colour, name in axes:
        v = np.array((x, y, z), dtype=float)
        dx, dy = float(v @ right) * length, -float(v @ up) * length
        if abs(dx) + abs(dy) < 3:  # pointing at (or away from) the viewer
            draw.ellipse((ox - 4, oy - 4, ox + 4, oy + 4), outline=colour, width=2)
            draw.text((ox + 6, oy - 14), name, fill=colour, font=font)
            continue
        draw.line((ox, oy, ox + dx, oy + dy), fill=colour, width=2)
        draw.text((ox + dx * 1.35, oy + dy * 1.35), name, fill=colour, font=font, anchor="mm")


# --- entry point --------------------------------------------------------------------------------


def _relative(units: list, root: str) -> list:
    """The step units with their parts named from the rendered root (`y.carriages[0]`, not
    `router.y.carriages[0]`), in the legend and on the markers: the router's legend fits."""
    import re

    head = re.compile(r"(?<![\w.\[\]])" + re.escape(root + "."))
    return [replace(u, path=head.sub("", u.path), text=head.sub("", u.text)) for u in units]


def check_args(*, part=None, views=("iso", "front", "top"), size=(800, 600), highlight=None, labels=False,
               section=None, print_pose=False, explode=None, explode_depth=None, show_flexible=False,
               steps=False, field=None) -> tuple[list, int, int]:
    """`(view names, width, height)`: `render`'s arguments checked as far as they can be without the build, each
    refusal `bad-render-args` (X1: the render action calls it before it runs the deferred build orders, so a refused
    request never waits for them)."""
    if print_pose and part is None:
        raise AicadError("print_pose renders one part in its print pose: name it with part= (--part)",
                         code=BAD_ARGS_CODE)
    if print_pose and highlight is not None:
        raise AicadError("print_pose renders the part alone; highlight a part as built instead", code=BAD_ARGS_CODE)
    if explode is not None:  # the factor and depth as `explode.offsets` takes them, before anything is built or run
        if (isinstance(explode, bool) or not isinstance(explode, (int, float)) or not math.isfinite(explode)
                or explode < 0):
            raise AicadError(f"explode factor must be a finite number >= 0, not {explode!r}", code=BAD_ARGS_CODE)
        if explode_depth is not None and (isinstance(explode_depth, bool) or not isinstance(explode_depth, int)
                                          or explode_depth < 1):
            raise AicadError(f"explode depth must be a whole number >= 1, or none for every level; not "
                             f"{explode_depth!r}", code=BAD_ARGS_CODE)
    if explode is not None and section is not None:
        raise AicadError("explode and section don't combine: render the exploded view or the section",
                         code=BAD_ARGS_CODE)
    if explode is not None and explode != 0 and highlight is not None:
        raise AicadError("explode and highlight don't combine: the highlighted faces, markers and triads stay where "
                         "the parts were; highlight the assembled view instead", code=BAD_ARGS_CODE)
    if explode is None and (explode_depth is not None or show_flexible):
        raise AicadError("explode_depth and show_flexible shape an exploded view: give explode too",
                         code=BAD_ARGS_CODE)
    if steps and explode is None:
        raise AicadError("steps numbers the parts of an exploded view: give explode too", code=BAD_ARGS_CODE)
    if steps and labels:
        raise AicadError("steps and labels don't combine: number the build steps or the faces", code=BAD_ARGS_CODE)
    if explode is not None and print_pose:
        raise AicadError("explode and print_pose don't combine: the print pose is one part alone", code=BAD_ARGS_CODE)
    if field is not None:
        from aicad.kernel.fields import NAMES

        if field not in NAMES:
            raise AicadError(f"unknown field {field!r}; fields: {', '.join(NAMES)} (from the flex kit's mechanisms)",
                             code=BAD_ARGS_CODE)
        for key, given in (("explode", explode is not None), ("labels", labels), ("print_pose", print_pose)):
            if given:
                raise AicadError(f"field and {key} don't combine: the field's colour bar takes the legend's place, "
                                 f"and it is read on the parts as built", code=BAD_ARGS_CODE)
    names = [views] if isinstance(views, str) else list(views)
    for name in names:
        if view_direction(name) is None:
            raise AicadError(f"unknown view {name!r}; use {VIEW_SPELLINGS}", code=BAD_ARGS_CODE)
    try:
        w, h = (int(c) for c in size)
    except (TypeError, ValueError):
        raise AicadError(f"size must be (width, height) in pixels, got {size!r}", code=BAD_ARGS_CODE) from None
    if not (16 <= w <= 8192 and 16 <= h <= 8192):
        raise AicadError(f"size must be between 16 and 8192 pixels each way, got {size!r}", code=BAD_ARGS_CODE)
    return names, w, h


@timed("render")
def render(
    result,
    *,
    part=None,
    views=("iso", "front", "top"),
    size=(800, 600),
    highlight=None,
    labels: bool = False,
    section=None,
    debug: bool = False,
    fit=None,
    print_pose: bool = False,
    explode=None,
    explode_depth=None,
    show_flexible: bool = False,
    plans=None,
    steps: bool = False,
    step_numbers=None,
    step_ids=None,
    field=None,
) -> list[RenderedView]:
    """PNG pictures of a build: one `RenderedView` per name in `views`.

    `result` is a `BuildResult` (or a `Built`); `part` narrows the picture
    to one part of the tree (a `Part` or its dotted path) and its children.
    See the module docstring for `highlight`, `labels` and `section`;
    `debug` adds each view's `face_ids`. `fit` (x, y and z sizes, mm) fits
    each view to a box of that size instead of to what it shows (when the
    box is the larger), so pictures of several builds share one scale
    (`aicad compare` passes the largest option's box). `print_pose` (L1,
    `render --print`) draws `part`'s own body alone, in its print pose, as
    `export --each` writes it (its print direction up, on z = 0, centred):
    it needs `part` and takes no `highlight`. `explode`, `explode_depth`,
    `show_flexible`, `steps`: the module docstring; `plans` the build orders
    (`build_order.Plan`s) to explode by (None: `orders_of(result)`; render
    never runs a build order itself). `step_numbers` (None:
    `exploded.number_steps`, the numbers `build-order.md` gives) and
    `step_ids` (the fab pack's: `exploded.step_units`' `numbers` and `ids`)
    number the steps and head them with their BOM ids. `field` (`kernel.fields.NAMES`: `stress`, `deflection`)
    colours the parts that have it by its value, with a colour bar on the right (its range, peak and what it reads
    are the view's `legend`), every other part faded."""
    built = result if isinstance(result, Built) else getattr(result, "built", None)
    if built is None:
        raise AicadError("nothing to render: the build failed before any geometry was made", code="needs-body")
    root = built
    if part is not None:
        built = _find(root, part)
        if built is None:
            raise AicadError(f"{part if isinstance(part, str) else part.path}: no such part in this build",
                             code="bad-target")
    names, w, h = check_args(part=part, views=views, size=size, highlight=highlight, labels=labels,
                             section=section, print_pose=print_pose, explode=explode, explode_depth=explode_depth,
                             show_flexible=show_flexible, steps=steps, field=field)

    bodies = _print_bodies(result, built) if print_pose else _bodies(built)
    not_exploded: tuple = ()
    crossed: tuple = ()
    unchecked: tuple = ()
    note = None
    if explode is not None:
        from aicad.kernel.exploded import exploded_bodies, number_steps

        if steps and step_numbers is None:  # numbered as build-order.md numbers them, one run across the tree
            if plans is None:
                from aicad.kernel.build_order import orders_of

                plans = orders_of(result) if not isinstance(result, Built) else []
            step_numbers, note = number_steps(root, plans, built.part.path)
        got = exploded_bodies(built, bodies, explode, explode_depth, plans,
                              None if isinstance(result, Built) else result, show_flexible, steps=steps,
                              overlaps=explode != 0, numbers=step_numbers, ids=step_ids)
        bodies, skipped = got[0], got[1]
        crossed, unchecked = got[-1] if explode != 0 else ((), ())
        units, body_units = (_relative(got[2], built.part.path), got[3]) if steps else ([], [])
        not_exploded = tuple(skipped) if explode != 0 else ()  # at 0 nothing moves: nothing to say stayed
    else:
        units, body_units = [], []
    if not bodies:
        raise AicadError(f"{built.part.path}: nothing to render: no part in it has a body", code="needs-body")
    maps = _face_maps(bodies)
    highlighted: set = set()
    markers: list = []
    frames: list = []
    if isinstance(highlight, str) and highlight == "diagnostics":
        box = _union_bounds([body.shape for _, body in bodies])
        tol = max(0.05, 1e-4 * float(np.linalg.norm(np.subtract(box[3:], box[:3]))))
        for point in _locations(result):
            markers.append(point)
            highlighted |= _nearest_faces(bodies, point, tol)
        for c in getattr(result, "checks", ()):  # L1: a failed check's faces (an overlap's), highlighted, unnumbered
            if not c.passed:
                for point in getattr(c, "marks", ()):
                    highlighted |= _nearest_faces(bodies, point, tol)
    elif highlight is not None:
        items = [highlight] if isinstance(highlight, (str, Ref, Port, FaceSet, Feature, Part, DatumRef)) else highlight
        highlighted = _highlight(root, bodies, maps, items, frames)

    trails = [c.trail for c in getattr(result, "checks", ()) if not c.passed and getattr(c, "trail", ())] \
        if isinstance(highlight, str) and highlight == "diagnostics" else []
    fld, spans = None, []
    if field is not None:
        from aicad.kernel.fields import field_of

        fld = field_of(built, field, getattr(result, "profile", None))
        by_path = {span.path: span for span in fld.spans}
        spans = [by_path.get(node.part.path) for node, _ in bodies]

    font = ImageFont.load_default(size=FONT_SIZE)  # Pillow's bundled scalable font: no system lookup
    cut = None if section is None else _section_args(section)
    if cut is not None:
        _require_crossing(bodies, *cut[:2])
    scenes: dict = {}
    out = []
    for name in names:
        side = None if cut is None else _removed_plus(cut[0], name, cut[2])
        if side not in scenes:
            scene = _scene(bodies, highlighted, None if cut is None else (cut[0], cut[1], side), labels)
            scene.markers = markers
            scene.frames = frames
            scene.labels = labels
            scene.steps, scene.body_units, scene.numbering = units, body_units, steps
            scene.step_note = note if units else None
            scene.colour_field, scene.body_spans, scene.trails = fld, spans, trails
            if trails:  # a leak's way out reaches past the bodies: the view takes it in
                scene.fit_points = np.concatenate([np.asarray(t, dtype=float) for t in trails])
            scenes[side] = (scene, _legend_width(scene, w, font) if labels or steps else
                            FIELD_PANEL if fld is not None else 0)
        scene, panel = scenes[side]
        view = _draw_view(scene, name, (w, h), font, panel, debug, fit)
        out.append(replace(view, not_exploded=not_exploded, overlaps=crossed, overlaps_unchecked=unchecked)
                   if not_exploded or crossed or unchecked else view)
    return out
