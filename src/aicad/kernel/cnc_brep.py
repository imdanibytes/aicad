"""The CNC lints read from the B-rep (R2 spec §6 as amended by the feasibility study's items 24–28), on one `cnc`
part's body as modelled (local coordinates), graded by `aicad.kits.machining.cnc_rules`; a pocket's depth and a
holder's reach by the reach rules it is read with (`read(node, reach)`, an `aicad.process.CutterReach`: the part's process's,
`aicad.process.reach_of`; the machining kit's are Hubs' 4 x and a Ø16 holder). Setup directions are the part's six local
axes (the machining STEP is in the part's own axes).

- **CutterReach** (`_Reach`): a face is reached from a direction d when none of its samples' normals faces away from d and a
  ray from each sample (nudged 0.01mm off the face and along d) along d leaves the part (Regli et al.; the spec's ray
  rule). A face no one direction reaches whole is shared between setups when each of its samples is reached along some
  axis (`shares`: a ball). `cnc-undercut` (error): a face some of which no direction reaches. A slot open at both ends
  reads as reached along it, so a T-slot cutter must be named (the allow says which). `cnc-setups` (info): the fewest directions that reach every
  reached face, an exact set cover of at most 6, when more than 2 (a design choice, labelled).
- **Inside corners** (`corners`): a concave line edge along a setup axis between two faces parallel to it is sharp
  (r = 0, an error: no dog-bone or T-bone leaves one); a concave cylinder along an axis spanning under half a turn (a
  fillet) gives its radius (a warning under max(h/3, 1.25·r_tool) with `[cnc] cutter=`, else under h/3, h its own
  height along the axis). One of half a turn or more is a slot's end or a bore, never a corner: its radius is half
  the cavity's width, so the depth rule grades it (T11 I3: an M5 adjustment slot cannot be rounded wider than it is).
  The turn is the whole cylindrical surface's (`_turn`: every concave face on its axis line and radius over the same
  height), so a bore a slit or a keyway interrupts (a split collar, a keyed hub) is a bore (F2 I2).
  A concave edge one of whose faces, near it, is reached along its own normal (an axis) is a floor edge for that
  setup, not a corner, when the pocket over that face along it is within the depth rule (the study's filter: it drops
  an open notch's back corners, which the notch's open side's setup cuts); the corner then needs one of those setups,
  which `cnc-setups` counts (`required_setups`; the study's verdict 6). Past the depth rule along it, the corner stays
  a sharp corner, its message naming that reach. A fillet beside such a floor is that floor's edge too
  (`_fillet_floor`, final review I2: a deep channel's r1 floor fillets read as corners along the channel, "round it
  to r ≥ 20mm" in a 3mm channel): within the depth rule its setup is needed; past it, where the pocket rule reports
  the floor, that is the one message. `Holes` faces are never corners: holes come from their specs.
- **Pockets** (`pockets`, `cnc-pocket-depth`, a warning past the reach's ratio, 4 x): a floor is a planar face facing a setup axis,
  below the part's top along it, some of whose samples (of 5 x 5) leave along it (a floor partly under a lip is one),
  not made by `Holes`. Its cavity is read in the section halfway between the floor and the next level facing the axis
  (the next floor, or the top): the air there, the component over the floor (`_cavity`). Its width is the least of the
  double-normal chords across it between its walls (`BRepExtrema_DistShapeShape` of each pair of wall faces, a chord
  kept when it leaves each end inside that end's normal cone: a face's normal, an edge's or a vertex's adjacent faces'
  cone, `_in_cone`), a concave cylinder's own diameter where it spans half a turn or more (a dog-bone, a slot's end),
  and the diameter of the largest circle inscribed in the cavity within the part's box (`_inscribed`: a pocket with no
  facing walls, a triangle or a taper, has a width; and where the double normal reads a length, the inscribed circle
  is the smaller). `Holes` faces are never walls or chord ends. Its depth runs from the floor to the cavity's rim
  (`_rim`, T11 I1): the top of the cavity's own walls, those of the section's that the floor reaches through concave
  or smooth edges (`_own_walls`; a wall rising beside the cavity, an upright the slot is cut against, counts: the
  holder stays above it; a leg of a plan-L, U or T outline rising from below the slot's level faces the floor across
  the outside air but bounds no part of the slot, F2 I1), then on up through each step above that a holder
  (the reach's `holder`, Ø16, aicad's choice) centred over the floor does not fit in, to the top of the walls that stop
  it (`_blocked_to`): a stepped pocket's narrow slot is as deep as the tool reaches through the steps, a groove in a
  wide pocket's floor only its own depth, a slot on a part with something tall elsewhere (a bracket's upright, a boss)
  only its own, and one 2mm from a wall as deep as the wall's top, not a taller tower further off. A floor that is
  also a wall reached along a setup axis it lies along (the blind end of a slot open at its side) is read along the
  better axis (T11 I2): skipped when that axis machines it within the rule (its adjacent floor there passes, or it
  runs through along that axis no further than the rule times its width: final review I2, a 3mm channel through
  60mm is read along its floor's own axis); where several axes fail, the message names each, the least first. A
  round-bottomed cavity (a concave cylinder square to a setup axis that reaches it, holding its lowest line along it:
  a full round or a shallow arc) has that line for a floor (`round_floors`), and is read as a floor's fillet is. A cut through the part (no floor) is not depth-checked, a
  limitation (F2 m3): from both faces its reach halves, which can still be past the rule (a 3mm slot through 40mm is
  6.7 x from each face); a sharp-cornered one gets the corner rule, a round-ended one nothing.
- **Walls** (`_walls`, `cnc-thin-wall`): the double-normal chords through material between every pair of faces whose
  boxes lie within the warn line (faces sharing an edge or a vertex skipped; a pair with a freeform face, B-spline or
  swept, only where their sampled surfaces may come within the line (`_near`, a lower bound): a helical gear's
  twisted tooth faces have boxes that overlap their neighbours' across every tooth space, and `BRepExtrema` takes
  about 40ms a pair on them, so the reducer's 67-tooth wheel paid 100s for 2500 pairs and found nothing), each end
  in its normal cone; a tapped
  hole's wall grown to its thread's major diameter (the study's checker: the router base's taps leave 0.076mm), over
  the drill's whole length (conservative: the unthreaded relief below a thread grows too). Metal warns under 0.8mm
  and errs under 0.5mm; plastic (and wood, assumed) 1.5 and 1.0 (Hubs). A drafted wall (two tapered faces, no double
  normal between them) is not read, as curved ones were not in the study.
- **Knife edges** (`_acute`, `cnc-acute-edge`, an info): an edge whose material angle is under 45°, from its two faces'
  normals at its middle (exact for planes and cylinders).
- **Stock** (`cnc-stock`, an info, metal only): the part's box against Gleich C250's cast-plate grid, 5 to 80mm
  (thickness on the grid: the plate as it comes; else faced from the next size past it plus Hubs' 3mm; past 80mm a
  block), with the part's mass against its blank's.

`BRepExtrema_DistShapeShape` puts a face pair's minimum on their vertices or edges (documented semantics, the study's
item 6): an end is judged by the cone of the faces at its support, never by the support's type alone."""
import itertools
import math
from dataclasses import dataclass, field

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeVertex
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape, BRepExtrema_SupportType
from OCP.BRepGProp import BRepGProp_Face
from OCP.BRepTools import BRepTools
from OCP.Bnd import Bnd_Box
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cylinder, GeomAbs_Line, GeomAbs_Plane
from OCP.IntTools import IntTools_FClass2d
from OCP.ShapeAnalysis import ShapeAnalysis_Surface
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_IN, TopAbs_ON, TopAbs_OUT, TopAbs_VERTEX
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Dir, gp_Lin, gp_Pln, gp_Pnt, gp_Pnt2d, gp_Vec

from aicad.errors import AicadError
from aicad.kernel.nondestructive import nd_common, nd_cut
from aicad.kernel.faces import FaceKey, SafeIntersector, faces_of, plane_normal, point_inside, ray_inside
from aicad.kernel.common import bnd_box as _box, xyz_array

AXES = ((0.0, 0.0, 1.0), (0.0, 0.0, -1.0), (1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, -1.0, 0.0))
AXIS_NAMES = ("+z", "-z", "+x", "-x", "+y", "-y")
GRID = 3  # samples a side on a face for the reach rays (a 3 x 3 grid, refined to 5 x 5 when none lands on it)
SHARED = 5  # samples a side on a face no one axis reaches whole: each is reached on its own
NUDGE = 0.01  # mm: a reach ray starts this far off its face and along its direction
COS = 0.9999  # a direction this close to another is it (0.8deg)
CONE_TOL = 1e-4
BIG = 1e4


def _unit(v) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n > 0 else v


@dataclass(eq=False)
class _Face:
    """One face of the body: its `kind` ("plane", "cyl", "other"), outward `n` (a plane's), a cylinder's `axis`,
    `centre` (a point on the axis) and `r`, whether it is `concave` (its axis on the material's outside: a fillet, a
    bore), its `box`, whether a `Holes` feature made it (`hole`) and how much its wall grows at a thread's major
    diameter (`grow`, a tapped hole's P/2-ish: (d - drill)/2)."""

    face: object
    kind: str
    n: np.ndarray | None
    axis: np.ndarray | None
    centre: np.ndarray | None
    r: float
    concave: bool
    box: Bnd_Box
    hole: bool
    grow: float
    index: int
    offset: float = 0.0  # a plane's: its outward normal dotted with a point on it


@dataclass(eq=False)
class CncBody:
    """A `cnc` body as the B-rep lints read it, made once (`read`): its faces, edge and vertex adjacency, rays, a
    classifier, its box, and the reach rules its pockets and setups are graded by (`rules`, an `aicad.process.CutterReach`;
    None: only what needs none is read, `reached`, `thin_walls`, `samples`)."""

    shape: object
    faces: list
    by_key: dict
    edge_faces: dict  # FaceKey(edge) -> the records of the faces it bounds
    vertex_faces: dict  # FaceKey(vertex) -> the records of the faces at it
    edges: list  # each edge once
    rays: object
    classifier: object
    lo: np.ndarray
    hi: np.ndarray
    rules: object = None
    _reach: dict = field(default_factory=dict)
    _shares: dict = field(default_factory=dict)
    _pockets: dict = field(default_factory=dict)  # (face index, axis) -> pocket_width's reading at the lints' ratio

    def face_of(self, face) -> "_Face | None":
        return self.by_key.get(FaceKey(face))

    @property
    def adjacent(self) -> set:
        """`(i, j)`, i < j: the faces sharing an edge or a vertex (they touch: no chord between them), made once."""
        if "_adjacent" not in self.__dict__:
            found = set()
            for m in (self.edge_faces, self.vertex_faces):
                for group in m.values():
                    found.update(itertools.combinations(sorted({g.index for g in group}), 2))
            self.__dict__["_adjacent"] = found
        return self.__dict__["_adjacent"]

    def inside(self, p) -> int:
        """The point's state: IN or OUT by its rays' crossings (`faces.ray_inside`), else the classifier's (ON too)."""
        if "_votes" not in self.__dict__:  # its own intersector: `rays` serves `first`, whose callers read it after
            self.__dict__["_votes"] = SafeIntersector()
            self.__dict__["_votes"].Load(self.shape, 1e-7)
        found = ray_inside(self.__dict__["_votes"], p)
        if found is not None:
            return TopAbs_IN if found else TopAbs_OUT
        self.classifier.Perform(gp_Pnt(*map(float, p)), 1e-6)
        return self.classifier.State()

    def first(self, p, d, grazing: bool = True) -> float | None:
        """The distance along the ray from `p` along `d` to the first face it meets; `grazing=False` leaves out a
        meeting on a face's boundary (OCCT's `TopAbs_ON`: within its edges' tolerance, which a boolean's section edge
        on a B-spline grows to a tenth of a mm: the mouse's slits)."""
        self.rays.Perform(gp_Lin(gp_Pnt(*map(float, p)), gp_Dir(*map(float, d))), 1e-7, 1e9)
        if not self.rays.IsDone() or self.rays.NbPnt() == 0:
            return None
        found = [self.rays.WParameter(i) for i in range(1, self.rays.NbPnt() + 1)
                 if grazing or self.rays.State(i) != TopAbs_ON]
        return min(found) if found else None

    def leaves(self, p, d, n=None, grazing: bool = True) -> bool:
        q = np.asarray(p, float) + NUDGE * np.asarray(d, float)
        if n is not None:
            q = q + NUDGE * np.asarray(n, float)
        return self.first(q, d, grazing) is None


def read(node, reach=None) -> CncBody:
    """The body of `node` as modelled, with its faces' kinds and their `Holes` tags (a face a `Holes` feature made, or
    a clip's mount cut: W2's `MountCut`, a tapped or clearance hole from the clip's row), read with the reach rules
    `reach` (an `aicad.process.CutterReach`: what `corners`, `pockets` and the setups grade by; None, a reading that needs
    none: `reached`, `thin_walls`)."""
    from aicad.core.boolean import MountCut
    from aicad.core.features import Holes

    shape = node.local_body.shape
    table = node.local_body.table.faces
    faces, by_key = [], {}
    for i, f in enumerate(faces_of(shape)):
        s = BRepAdaptor_Surface(f)
        kind, n, axis, centre, r, concave = "other", None, None, None, 0.0, False
        offset = 0.0
        if s.GetType() == GeomAbs_Plane:
            kind, n = "plane", np.array(plane_normal(f))
            offset = float(n @ xyz_array(s.Plane().Location()))
        elif s.GetType() == GeomAbs_Cylinder:
            c = s.Cylinder()
            kind, r = "cyl", c.Radius()
            axis, centre = xyz_array(c.Axis().Direction()), xyz_array(c.Axis().Location())
            u0, u1, v0, v1 = BRepTools.UVBounds_s(f)
            p, nn = normal_uv(f, (u0 + u1) / 2, (v0 + v1) / 2)
            radial = p - centre - float((p - centre) @ axis) * axis
            concave = nn is not None and float(nn @ radial) < 0  # the outward normal points at the axis
        hole, grow = False, 0.0
        for tag in table.get(FaceKey(f), ()):
            feature = tag.feature
            if isinstance(feature, MountCut):
                hole = True
            if isinstance(feature, Holes):
                hole = True
                spec = feature.spec
                if spec is not None and spec.purpose == "tapped" and kind == "cyl":
                    major = spec.item.d.value if hasattr(spec.item, "d") else spec.item.major_d.value
                    grow = max(grow, (major - 2 * r) / 2)
        rec = _Face(f, kind, n, axis, centre, r, concave, _box(f), hole, max(grow, 0.0), i, offset)
        faces.append(rec)
        by_key[FaceKey(f)] = rec
    efm, vfm, edges = {}, {}, []  # by exploring each face (OCCT's ancestor map is slow to read from Python)
    for rec in faces:
        for kind, store in ((TopAbs_EDGE, efm), (TopAbs_VERTEX, vfm)):
            explorer = TopExp_Explorer(rec.face, kind)
            while explorer.More():
                key = FaceKey(explorer.Current())
                found = store.setdefault(key, [])
                if not found and kind == TopAbs_EDGE:
                    edges.append(TopoDS.Edge(explorer.Current()))
                if rec not in found:
                    found.append(rec)
                explorer.Next()
    rays = SafeIntersector()
    rays.Load(shape, 1e-6)
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    lo, hi = xyz_array(box.CornerMin()), xyz_array(box.CornerMax())
    return CncBody(shape, faces, by_key, efm, vfm, edges, rays, BRepClass3d_SolidClassifier(shape), lo, hi, reach)


def _rules(body: CncBody):
    """The reach rules `body` was read with (`read(node, reach)`); refused where it was read with none."""
    if body.rules is None:
        raise AicadError("this reading grades pockets and steps: read the body with its reach rules, "
                         "cnc_brep.read(node, reach) (aicad.process.reach_of)", code="error")
    return body.rules


def normal_uv(face, u, v):
    p, n = gp_Pnt(), gp_Vec()
    BRepGProp_Face(face).Normal(u, v, p, n)
    m = n.Magnitude()
    return xyz_array(p), (np.array((n.X(), n.Y(), n.Z())) / m if m > 0 else None)


def normal_at(face, p, rec=None) -> np.ndarray | None:
    """The outward unit normal of `face` at the point `p` on it: a plane's own, a cylinder's radial (inward when it is
    concave), any other surface's by projecting `p` on it (its analysis made once, on `rec`)."""
    if rec is not None and rec.kind == "plane":
        return rec.n
    if rec is not None and rec.kind == "cyl":
        q = np.asarray(p, float) - rec.centre
        radial = _unit(q - float(q @ rec.axis) * rec.axis)
        return -radial if rec.concave else radial
    analysis = getattr(rec, "analysis", None) if rec is not None else None
    if analysis is None:
        analysis = ShapeAnalysis_Surface(BRep_Tool.Surface_s(face))
        if rec is not None:
            rec.analysis = analysis
    uv = analysis.ValueOfUV(gp_Pnt(*map(float, p)), 1e-7)
    return normal_uv(face, uv.X(), uv.Y())[1]


def _normal(body, face, p) -> np.ndarray | None:
    return normal_at(face, p, body.face_of(face))


def _adjacent(m: dict, shape) -> list:
    """The records of the faces an edge or a vertex bounds (`CncBody.edge_faces`, `vertex_faces`)."""
    return m.get(FaceKey(shape), [])


def _in_cone(w, normals, tangent=None) -> bool:
    """Whether the unit direction `w` lies in the convex cone of the unit `normals` (one: within 0.8deg of it; an
    edge's two: square to its `tangent` and a non-negative sum of them; a vertex's: in the cone of some three)."""
    if not normals:
        return False
    if any(float(w @ n) > COS for n in normals):
        return True
    if len(normals) == 1:
        return False
    if tangent is not None and abs(float(w @ tangent)) > 1e-3:
        return False
    for k in (2, 3):
        for group in itertools.combinations(normals, k):
            a = np.array(group).T
            coef, *_ = np.linalg.lstsq(a, w, rcond=None)
            if (coef >= -CONE_TOL).all() and float(np.linalg.norm(a @ coef - w)) < 1e-3:
                return True
    return False


def _end_ok(body: CncBody, ext, k: int, which: int, face, w, sign: float) -> bool:
    """Whether a chord leaving solution `k`'s point on shape `which` (`face`) along `w` is normal to the boundary
    there: `sign` 1 for a chord into the air (a pocket's width: `w` in the outward cone), -1 into the material (a
    wall: `-w` in it). The cone is the face's normal, or at an edge or a vertex the normals there of every face it
    bounds."""
    st = ext.SupportTypeShape1(k) if which == 1 else ext.SupportTypeShape2(k)
    p = xyz_array(ext.PointOnShape1(k) if which == 1 else ext.PointOnShape2(k))
    target = sign * w
    n = _normal(body, face, p)
    if n is not None and float(n @ target) > COS:
        return True
    if st == BRepExtrema_SupportType.BRepExtrema_IsInFace:
        return False
    support = ext.SupportOnShape1(k) if which == 1 else ext.SupportOnShape2(k)
    tangent = None
    if st == BRepExtrema_SupportType.BRepExtrema_IsOnEdge:
        edge = TopoDS.Edge(support)
        recs = _adjacent(body.edge_faces, edge)
        curve = BRepAdaptor_Curve(edge)
        t = ext.ParOnEdgeS1(k) if which == 1 else ext.ParOnEdgeS2(k)
        t = t[0] if isinstance(t, tuple) else t  # OCP returns the out-parameter in a tuple
        d1 = gp_Vec()
        pnt = gp_Pnt()
        curve.D1(t, pnt, d1)
        tangent = _unit(np.array((d1.X(), d1.Y(), d1.Z())))
    else:
        recs = _adjacent(body.vertex_faces, TopoDS.Vertex(support))
    normals = [m for m in (normal_at(r.face, p, r) for r in recs) if m is not None]
    return _in_cone(target, normals, tangent)


def _chords(body: CncBody, fa: _Face, fb: _Face, sign: float, band=None, axis=None) -> list:
    """The double-normal chords between faces `fa` and `fb` that `BRepExtrema_DistShapeShape` finds: `[(length, mid,
    p, q)]`; `sign` 1 across air (its middle not in the material), -1 through material (its middle in it). `axis` and
    `band`: a chord square to the axis, its middle within the band along it."""
    ext = BRepExtrema_DistShapeShape(fa.face, fb.face)
    if not ext.IsDone():
        return []
    out = []
    for k in range(1, ext.NbSolution() + 1):
        p, q = xyz_array(ext.PointOnShape1(k)), xyz_array(ext.PointOnShape2(k))
        length = float(np.linalg.norm(q - p))
        if length < 1e-6:
            continue
        w = (q - p) / length
        if axis is not None and abs(float(w @ axis)) > 0.02:
            continue
        mid = (p + q) / 2
        if band is not None and not (band[0] - 1e-6 <= float(mid @ axis) <= band[1] + 1e-6):
            continue
        if not (_end_ok(body, ext, k, 1, fa.face, w, sign) and _end_ok(body, ext, k, 2, fb.face, -w, sign)):
            continue
        state = body.inside(mid)
        if (sign > 0 and state == TopAbs_IN) or (sign < 0 and state == TopAbs_OUT):
            continue
        out.append((length, mid, p, q))
    return out


# --- reach: undercuts and setups ---------------------------------------------------------------------------------


def samples(face, n: int = GRID) -> list:
    """Up to n x n points inside `face` (a UV grid classified against its own boundary) with the outward normal at
    each; a finer grid when none lands on it, and one point of its own where none does still."""
    from OCP.TopAbs import TopAbs_IN as IN

    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    cls = IntTools_FClass2d(face, 1e-7)
    for m in (n, 5, 9):
        out = []
        for i in range(m):
            for j in range(m):
                u, v = u0 + (u1 - u0) * (i + 0.5) / m, v0 + (v1 - v0) * (j + 0.5) / m
                if cls.Perform(gp_Pnt2d(u, v)) == IN:
                    p, nn = normal_uv(face, u, v)
                    if nn is not None:
                        out.append((p, nn))
        if out:
            return out
    # a thin ring or a sliver the grid steps over: one point OpenCascade finds inside it
    found = point_inside(face)
    p, nn = normal_uv(face, *found[1]) if found else (None, None)
    return [] if nn is None else [(p, nn)]


def reached(body: CncBody, f: _Face) -> tuple:
    """The axes (indices into `AXES`) from which face `f` is reached, made once per face."""
    if f.index in body._reach:
        return body._reach[f.index]
    pts = samples(f.face)
    body._reach[f.index] = tuple(k for k in range(len(AXES)) if pts and _leaves_along(body, pts, k))
    return body._reach[f.index]


def _leaves_along(body: CncBody, pts, k: int) -> bool:
    """Whether every one of `pts` (`samples`) is reached along axis k: none faces away from it, and a ray from each
    leaves the part."""
    d = np.array(AXES[k])
    return all(float(n @ d) >= -1e-6 for _, n in pts) and all(body.leaves(p, d, n) for p, n in pts)


def shares(body: CncBody, f: _Face) -> tuple:
    """The axes that reach face `f`, as one set per piece of it setups may share: the whole face's (`reached`) where one
    axis reaches it all, else each of its samples' (5 x 5: a ball, a dome's underside, a rounded handle, cut from
    several sides). () where some of it is reached along none (an undercut), and where the part has no flat or round
    face to be held by again for the next setup (`holds`). Made once per face."""
    if f.index not in body._shares:
        whole = reached(body, f)
        pieces = {whole: None} if whole else {}
        for sample in () if whole or not holds(body) else samples(f.face, SHARED):
            found = tuple(k for k in range(len(AXES)) if _leaves_along(body, [sample], k))
            if not found:  # an undercut there: the rest of the face can't undo it
                pieces = {}
                break
            pieces[found] = None
        body._shares[f.index] = tuple(pieces)
    return body._shares[f.index]


def holds(body: CncBody) -> bool:
    """Whether the part has a face a vice or a chuck holds it by again, a plane or a cylinder's outside (a ball has
    none)."""
    return any(f.kind == "plane" or (f.kind == "cyl" and not f.concave) for f in body.faces)


def setups(body: CncBody, mine=lambda *faces: True) -> tuple:
    """The fewest axes (indices) that reach every piece of every face some axis reaches, and cut each floor edge
    (`required_setups`), of those `mine(*faces)` keeps."""
    return setup_cover([s for f in body.faces if mine(f.face) for s in shares(body, f)]
                       + [axes for axes, by in zip(required_setups(body), required_faces(body)) if mine(*by)])


def setup_cover(sets: list) -> tuple:
    """The fewest axes (indices) whose union covers every face's reaching set in `sets` (an exact set cover over the
    six axes); () when there is none to cover."""
    sets = [s for s in sets if s]
    if not sets:
        return ()
    for k in range(1, len(AXES) + 1):
        for combo in itertools.combinations(range(len(AXES)), k):
            chosen = set(combo)
            if all(chosen & set(s) for s in sets):
                return combo
    return tuple(range(len(AXES)))


# --- corners ---------------------------------------------------------------------------------------------------------


def _along(t) -> int | None:
    """The axis (an index into AXES, the + one) a unit vector runs along, or None."""
    for k in (0, 2, 4):
        if abs(float(t @ np.array(AXES[k]))) > COS:
            return k
    return None


def _parallel_to(f: _Face, t) -> bool:
    if f.kind == "plane":
        return abs(float(f.n @ t)) < 1e-6
    if f.kind == "cyl":
        return abs(float(f.axis @ t)) > COS
    return False


def _axis_of(n) -> int | None:
    """The index into AXES of the axis a unit vector points along (its sign too), or None."""
    for k, d in enumerate(AXES):
        if float(n @ np.array(d)) > COS:
            return k
    return None


def _span(f: _Face) -> float:
    """A cylinder face's angle round its axis (rad)."""
    u0, u1, _, _ = BRepTools.UVBounds_s(f.face)
    return abs(u1 - u0)


def _heights(f: _Face, axis) -> tuple[float, float]:
    """A cylinder face's run along `axis` (its own axis, either way): its v-range, which is in mm along the axis from
    its location."""
    _, _, v0, v1 = BRepTools.UVBounds_s(f.face)
    base, sign = float(f.centre @ axis), (1.0 if float(f.axis @ axis) > 0 else -1.0)
    a, b = base + sign * v0, base + sign * v1
    return min(a, b), max(a, b)


def _turn(body: CncBody, f: _Face) -> float:
    """A concave cylinder's angle round its axis over its whole surface (rad): the spans of every concave cylinder face
    on its axis line and radius whose run along it overlaps its own (F2 I2: a bore a slit or a keyway interrupts along
    its length, or one OCCT splits at its seam, is one surface, and half a turn of it is a bore, never a corner). Made
    once per face."""
    turns = body.__dict__.setdefault("_turns", {})
    if f.index not in turns:
        lo, hi = _heights(f, f.axis)
        total = 0.0
        for g in body.faces:
            if g.kind != "cyl" or not g.concave or abs(g.r - f.r) > 1e-5 or abs(float(g.axis @ f.axis)) < COS:
                continue
            q = g.centre - f.centre
            if float(np.linalg.norm(q - float(q @ f.axis) * f.axis)) > 1e-5:
                continue  # another axis line
            glo, ghi = _heights(g, f.axis)
            if min(hi, ghi) - max(lo, glo) > 1e-6:
                total += _span(g)
        turns[f.index] = total
    return turns[f.index]


def corners(body: CncBody) -> list:
    """`[(r, h, axis, faces, point, via)]`: each inside corner along a setup axis (see the module's docstring), r 0 for a
    sharp one, h its depth along the axis; `via` None, or for a sharp corner that one face's own axis would cut as a
    floor's edge but for its reach, `(axis, depth, width)` of that pocket. Made once per body; the setups the dropped
    floor edges need are `required_setups`."""
    if "_corners" in body.__dict__:
        return body.__dict__["_corners"]
    out, required, by = [], [], []
    for f in body.faces:
        if f.kind == "cyl" and f.concave and not f.hole:
            k = _along(f.axis)
            if k is None or not {k, k + 1} & set(reached(body, f)):
                continue  # a floor's fillet along another axis: the tool along this one never meets it
            if _turn(body, f) >= math.pi - 1e-6:
                continue  # a slot's end or a bore (half a turn or more, over its whole surface): the depth rule's
            beside = _fillet_floor(body, f, k)  # a floor's fillet is that floor's edge
            if beside is not None:
                if beside:
                    required.append(beside)
                    by.append((f.face,))
                continue
            _, _, v0, v1 = BRepTools.UVBounds_s(f.face)  # a cylinder's v runs along its axis, in mm: its own height
            out.append((f.r, abs(v1 - v0), k, (f.face,), f.centre, None))
    for edge in body.edges:
        curve = BRepAdaptor_Curve(edge)
        if curve.GetType() != GeomAbs_Line:
            continue
        t = xyz_array(curve.Line().Direction())
        k = _along(t)
        if k is None:
            continue
        recs = _adjacent(body.edge_faces, edge)
        if len(recs) != 2 or any(r.hole or not _parallel_to(r, t) for r in recs):
            continue
        faces = [r.face for r in recs]
        u0, u1 = curve.FirstParameter(), curve.LastParameter()
        mid = xyz_array(curve.Value((u0 + u1) / 2))
        n1, n2 = normal_at(faces[0], mid, recs[0]), normal_at(faces[1], mid, recs[1])
        if n1 is None or n2 is None or float(n1 @ n2) > math.cos(math.radians(1.0)):
            continue  # a smooth edge: a fillet's tangent line
        if not (body.inside(mid + 0.01 * n1 - 0.01 * n2) == TopAbs_IN
                and body.inside(mid + 0.01 * n2 - 0.01 * n1) == TopAbs_IN):
            continue  # convex
        if not any({k, k + 1} & set(reached(body, r)) for r in recs):
            continue  # neither wall is reached along the edge: not a corner a cutter along it makes
        # a floor edge for another setup: one face, near the edge, reached along its own normal (an axis), its pocket
        # there within the lints' reach; the corner then needs that setup (the study's verdict 6)
        options, via = set(), None
        for rec, n, other in ((recs[0], n1, n2), (recs[1], n2, n1)):
            k2 = _axis_of(n)
            if k2 is None or not body.leaves(mid + 0.05 * other, n):
                continue
            deep = _too_deep(body, rec, k2)
            if deep is None:
                options.add(k2)
            elif via is None:
                via = (k2, *deep)
        if options:
            required.append(tuple(sorted(options)))
            by.append(tuple(faces))
            continue
        out.append((0.0, abs(u1 - u0), k, tuple(faces), mid, via))
    body.__dict__["_corners"] = out
    body.__dict__["_required"] = required
    body.__dict__["_required_by"] = by
    return out


def _fillet_floor(body: CncBody, f: _Face, k: int) -> tuple | None:
    """For a concave cylinder `f` along axis k (a fillet), the setups that cut it as a floor's edge, or () when the
    depth rule reads that floor instead, or None (it is a corner): a plane beside it (across an edge) that is a floor
    along an axis k2 square to k is cut along k2 with the fillet as its edge (a ball or bull-nose end), as a sharp
    floor edge is (a deep channel's r1 floor fillets read as corners along the channel, 60mm deep,
    "round it to r ≥ 20mm" in a 3mm channel). Within the depth rule along k2, that setup is needed (`required_setups`);
    past it, where `pockets` reports that floor along k2, the depth rule's message is the one; else it stays a
    corner."""
    options, reported = set(), False
    for k2 in range(len(AXES)):  # itself a round bottom's floor (a shallow arc groove: its lowest line)
        entry = _round_floor_at(body, f, k2)
        if entry is None:
            continue
        got = pocket_width(body, f, k2, *entry, ratio=_rules(body).ratio)
        if got is None:
            options.add(k2)
        elif not _better_axis(body, f, k2, got[0]):
            reported = True
    for e in _edges_of(f.face):
        for g in _adjacent(body.edge_faces, e):
            if g is f or g.kind != "plane" or g.hole:
                continue
            k2 = _axis_of(g.n)
            if k2 is None or k2 // 2 == k // 2 or _floor_at(body, g, k2) is None:
                continue
            deep = _too_deep(body, g, k2)
            if deep is None:
                options.add(k2)
            elif not _better_axis(body, g, k2, deep[1]):
                reported = True
    if options:
        return tuple(sorted(options))
    return () if reported else None


def required_setups(body: CncBody) -> list:
    """Each floor edge `corners` dropped, as the axes that cut it (one of them must be a setup)."""
    corners(body)
    return body.__dict__["_required"]


def required_faces(body: CncBody) -> list:
    """The faces of each floor edge `required_setups` lists, in its order (`cnc-setups` names what forces a setup)."""
    corners(body)
    return body.__dict__["_required_by"]


def forced(body: CncBody, cover, mine=lambda *faces: True) -> dict:
    """`{axis index: [face, ...]}`: for each axis of `cover` (a setup cover), the faces only it reaches among the
    cover's axes, and the floor edges only it cuts (after-probe stuck point 5: `cnc-setups` named its axes, not what
    needs each, so a base's -y could not be traced to a face), of those `mine(*faces)` keeps. Every axis of a least cover has one at least."""
    chosen = set(cover)
    out: dict = {}
    for f in body.faces:
        if not mine(f.face):
            continue
        for k in {k for s in shares(body, f) if len(got := set(s) & chosen) == 1 for k in got}:
            out.setdefault(k, []).append(f.face)
    for options, faces in zip(required_setups(body), required_faces(body)):
        got = set(options) & chosen
        if len(got) == 1 and mine(*faces):
            out.setdefault(next(iter(got)), []).extend(faces)
    return out


def _too_deep(body: CncBody, rec: _Face, k: int) -> tuple[float, float] | None:
    """`(depth, width)` when the pocket over `rec` along axis k fails the lints' depth rule, else None (no pocket, a
    step, or within it)."""
    entry = _floor_at(body, rec, k)
    if entry is None:
        return None
    got = pocket_width(body, rec, k, *entry, ratio=_rules(body).ratio)
    return None if got is None else (got[4], got[0])


# --- pockets ---------------------------------------------------------------------------------------------------------


def _extent(body: CncBody, d) -> tuple[float, float]:
    corners_ = np.array([[x, y, z] for x in (body.lo[0], body.hi[0]) for y in (body.lo[1], body.hi[1])
                         for z in (body.lo[2], body.hi[2])])
    h = corners_ @ np.asarray(d, float)
    return float(h.min()), float(h.max())


def floors(body: CncBody) -> list:
    """`[(face record, axis index, height, top)]`: each planar face facing a setup axis, below the part's top along it,
    some of whose samples (of 5 x 5) leave along it (a floor partly under a lip is a floor: the study's rule), not made
    by `Holes`."""
    out = []
    for f in body.faces:
        if f.kind != "plane" or f.hole:
            continue
        for k in range(len(AXES)):
            entry = _floor_at(body, f, k)
            if entry is not None:
                out.append((f, k, *entry))
    return out


def _exact(f: _Face, dd) -> tuple[float, float]:
    """`(lowest, highest)` of face `f` along the axis direction `dd`, from its exact box (`AddOptimal`, no tolerance
    added: F2 m2, a pocket exactly 4 x its width read 4 x and 1e-7), made once per face."""
    box = getattr(f, "exact", None)
    if box is None:
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(f.face, box, False, False)
        f.exact = box
    h = [float(c @ dd) for c in _box_corners(xyz_array(box.CornerMin()), xyz_array(box.CornerMax()))]
    return min(h), max(h)


def _floor_at(body: CncBody, f: _Face, k: int) -> tuple[float, float] | None:
    """`(height, top)` when plane `f` is a floor along axis k (see `floors`), else None."""
    dd = np.array(AXES[k])
    if f.kind != "plane" or f.hole or float(f.n @ dd) < COS:
        return None
    top = _extent(body, dd)[1]
    h = _exact(f, dd)[0]
    if h >= top - 1e-3:
        return None
    if k not in reached(body, f) and not any(body.leaves(p, dd, n) for p, n in samples(f.face, 5)):
        return None
    return h, top


def _levels(body: CncBody, k: int) -> list:
    dd = np.array(AXES[k])
    hs = set()
    for f in body.faces:
        if f.kind == "plane" and float(f.n @ dd) > COS:
            hs.add(round(_exact(f, dd)[0], 6))
    return sorted(hs)


def _probe(f: _Face):
    """A point inside floor `f` (its first sample), or None."""
    for p, _ in samples(f.face, 5):
        return p
    return None


def _cavity(body: CncBody, f: _Face, k: int, h0: float, top: float):
    """`(level, air face, plane frame)`: the air in the section halfway between the floor and the next level facing
    the axis, the component over a point of the floor; None when the point lies in material."""
    above = [x for x in _levels(body, k) if x > h0 + 1e-4] + [top]
    level = (h0 + min(above)) / 2
    p = _probe(f)
    if p is None:
        return None
    got = _section(body, k, level, p)
    return None if got is None else (level, *got)


def _section(body: CncBody, k: int, level: float, p):
    """`(air face, plane frame)`: the air in the section square to axis k at `level`, the component over the point `p`
    (projected onto it); None when `p` lies in material there."""
    dd = np.array(AXES[k])
    plane = gp_Pln(gp_Pnt(*(level * dd)), gp_Dir(*dd))
    big = BRepBuilderAPI_MakeFace(plane, -BIG, BIG, -BIG, BIG).Face()
    material = nd_common(body.shape, big).Shape()
    margin = 5.0
    lo, hi = body.lo - margin, body.hi + margin
    # the plane's own axes: a face made on it takes its (u, v) bounds in them (its location projects to 0 on each)
    u, v = xyz_array(plane.Position().XDirection()), xyz_array(plane.Position().YDirection())
    us = [float(c @ u) for c in _box_corners(lo, hi)]
    vs = [float(c @ v) for c in _box_corners(lo, hi)]
    frame = BRepBuilderAPI_MakeFace(plane, min(us), max(us), min(vs), max(vs)).Face()
    cut = nd_cut(frame, material)
    probe = np.asarray(p, float) - float(np.asarray(p, float) @ dd) * dd + level * dd
    explorer = TopExp_Explorer(cut.Shape(), TopAbs_FACE)
    while explorer.More():
        air = TopoDS.Face(explorer.Current())
        explorer.Next()
        surface = BRep_Tool.Surface_s(air)
        uv = ShapeAnalysis_Surface(surface).ValueOfUV(gp_Pnt(*probe), 1e-7)
        state = BRepClass_FaceClassifier(air, uv, 1e-6).State()
        if state in (TopAbs_IN, TopAbs_ON):
            return air, (u, v, dd)
    return None


def _box_corners(lo, hi):
    return [np.array((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]


def _walls_of(body: CncBody, air, axis) -> tuple[list, bool]:
    """`(walls, open)`: the body's faces bounding the air face `air` (each boundary edge's middle on the face), but
    `Holes` faces; `open` when some boundary edge lies on no face of the body (the stock frame round an open
    cavity)."""
    out, is_open = [], False
    explorer = TopExp_Explorer(air, TopAbs_EDGE)
    while explorer.More():
        edge = TopoDS.Edge(explorer.Current())
        explorer.Next()
        c = BRepAdaptor_Curve(edge)
        mid = xyz_array(c.Value((c.FirstParameter() + c.LastParameter()) / 2))
        point = BRepBuilderAPI_MakeVertex(gp_Pnt(*mid)).Vertex()
        found = None
        for f in body.faces:
            box = Bnd_Box()
            box.Add(f.box)
            box.Enlarge(1e-4)
            if box.IsOut(gp_Pnt(*mid)):
                continue
            ext = BRepExtrema_DistShapeShape(point, f.face)
            if ext.IsDone() and ext.Value() < 1e-5:
                found = f
                break
        if found is None:
            is_open = True
        elif not found.hole and found not in out:
            out.append(found)
    return out, is_open


def _segments(air, walls, frame) -> list:
    """The air face's boundary on the walls as 2D pieces in the frame (u, v): `("line", a, b)` and `("arc", c, x, y,
    r, u0, u1)` (a circle's centre, its own x and y axes in the plane, radius and parameter range), each on a wall face
    (a `Holes` face's or the frame's are not obstacles to an inscribed circle)."""
    return [piece for _, piece in _pieces(air, walls, frame)]


def _pieces(air, walls, frame) -> list:
    """`_segments`' pieces as `(wall, piece)`, each with the wall it lies on."""
    u, v, _ = frame
    out = []
    explorer = TopExp_Explorer(air, TopAbs_EDGE)
    while explorer.More():
        edge = TopoDS.Edge(explorer.Current())
        explorer.Next()
        c = BRepAdaptor_Curve(edge)
        u0, u1 = c.FirstParameter(), c.LastParameter()
        mid = xyz_array(c.Value((u0 + u1) / 2))
        vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*mid)).Vertex()
        wall = next((w for w in walls if _touches(vertex, w.face)), None)
        if wall is None:
            continue
        two = lambda p: np.array((float(p @ u), float(p @ v)))  # noqa: E731
        if c.GetType() == GeomAbs_Line:
            out.append((wall, ("line", two(xyz_array(c.Value(u0))), two(xyz_array(c.Value(u1))))))
        elif c.GetType() == GeomAbs_Circle:
            circ = c.Circle()
            out.append((wall, ("arc", two(xyz_array(circ.Location())), two(xyz_array(circ.XAxis().Direction())),
                               two(xyz_array(circ.YAxis().Direction())), circ.Radius(), u0, u1)))
        else:  # any other curve: a fine polyline (a chord lies inside a convex arc: the distance errs short)
            pts = [two(xyz_array(c.Value(u0 + (u1 - u0) * i / 64))) for i in range(65)]
            out += [(wall, ("line", a, b)) for a, b in zip(pts, pts[1:])]
    return out


def _touches(vertex, face) -> bool:
    ext = BRepExtrema_DistShapeShape(vertex, face)
    return ext.IsDone() and ext.Value() < 1e-5


def _distance(points, pieces) -> np.ndarray:
    """Each 2D point's distance to the nearest piece: a segment's, or an arc's (to its circle where the point's angle
    lies in its range, else to its nearer end)."""
    best = np.full(len(points), np.inf)
    for piece in pieces:
        if piece[0] == "line":
            _, a, b = piece
            e = b - a
            L2 = float(e @ e)
            t = np.clip(((points - a) @ e) / L2, 0.0, 1.0) if L2 > 0 else np.zeros(len(points))
            d = np.linalg.norm(points - (a + t[:, None] * e), axis=1)
        else:
            _, c, x, y, r, u0, u1 = piece
            q = points - c
            angle = np.mod(np.arctan2(q @ y, q @ x) - u0, 2 * math.pi)
            on = angle <= (u1 - u0) + 1e-12
            ends = [c + r * (math.cos(t) * x + math.sin(t) * y) for t in (u0, u1)]
            d_end = np.minimum(*(np.linalg.norm(points - p, axis=1) for p in ends))
            d = np.where(on, np.abs(np.linalg.norm(q, axis=1) - r), d_end)
        best = np.minimum(best, d)
    return best


def _inscribed(body: CncBody, air, walls, frame) -> float | None:
    """The diameter of the largest circle in the air face within the part's box, touching no wall (`_segments`): a
    24 x 24 grid over the box, then its three best points each refined on finer grids until the step is 1µm."""
    u, v, dd = frame
    pieces = _segments(air, walls, frame)
    if not pieces:
        return None
    us = [float(c @ u) for c in _box_corners(body.lo, body.hi)]
    vs = [float(c @ v) for c in _box_corners(body.lo, body.hi)]
    lo, hi = np.array((min(us), min(vs))), np.array((max(us), max(vs)))
    explorer = TopExp_Explorer(air, TopAbs_VERTEX)
    level = float(xyz_array(BRep_Tool.Pnt_s(TopoDS.Vertex(explorer.Current()))) @ dd)
    analysis = ShapeAnalysis_Surface(BRep_Tool.Surface_s(air))
    memo = {}

    def inside(p2) -> bool:
        key = (round(float(p2[0]), 9), round(float(p2[1]), 9))
        if key not in memo:
            p3 = p2[0] * u + p2[1] * v + level * dd
            uv = analysis.ValueOfUV(gp_Pnt(*p3), 1e-7)
            memo[key] = BRepClass_FaceClassifier(air, uv, 1e-6).State() == TopAbs_IN
        return memo[key]

    def best_of(grid, floor):
        grid = grid[(grid >= lo - 1e-9).all(axis=1) & (grid <= hi + 1e-9).all(axis=1)]
        if not len(grid):
            return []
        dist = _distance(grid, pieces)
        out = []
        for i in np.argsort(-dist):
            if dist[i] <= floor:
                break
            if inside(grid[i]):
                out.append((float(dist[i]), grid[i]))
                if len(out) == 3:
                    break
        return out

    n = 24
    xs, ys = np.linspace(lo[0], hi[0], n), np.linspace(lo[1], hi[1], n)
    seeds = best_of(np.array([(x, y) for x in xs for y in ys]), 0.0)
    step = (hi - lo) / (n - 1)
    best = 0.0
    for r, at in seeds:
        size = step.copy()
        while size.max() > 1e-3:
            xs = np.linspace(at[0] - size[0], at[0] + size[0], 9)
            ys = np.linspace(at[1] - size[1], at[1] + size[1], 9)
            found = best_of(np.array([(x, y) for x in xs for y in ys]), r - 1e-12)
            if found:
                r, at = found[0]
            size = size / 4
        best = max(best, r)
    return 2 * best if best > 0 else None


def _top_of(walls, dd) -> float:
    """The highest point of the faces `walls` along `dd` (their exact boxes)."""
    return max(_exact(w, dd)[1] for w in walls)


def _width(body: CncBody, air, frame, walls, is_open, band, limit: float):
    """`(width, how)` of the cavity whose section is the air face `air` bounded by `walls` (see the module's
    docstring), or None: an open one with no two walls facing (a step), or no width under `limit`."""
    dd = frame[2]
    best, how = limit, None
    for i, fa in enumerate(walls):
        if fa.kind == "cyl" and fa.concave and abs(float(fa.axis @ dd)) > COS:
            if _turn(body, fa) >= math.pi - 1e-6 and 2 * fa.r < best:
                best, how = 2 * fa.r, "its own diameter (a dog-bone or a slot's end)"
        for fb in walls[i + 1:]:
            gap = fa.box.Distance(fb.box)
            if gap >= best or tuple(sorted((fa.index, fb.index))) in body.adjacent or not _facing(fa, fb) \
                    or not _facing(fb, fa):
                continue
            for length, *_ in _chords(body, fa, fb, 1.0, band, dd):
                if length < best:
                    best, how = length, "across its walls (a double normal)"
    if is_open and how is None:
        return None  # open, no two walls facing (under the limit): a step, not a pocket
    inscribed = _inscribed(body, air, walls, frame)
    if inscribed is not None and inscribed < best - 1e-3:  # within 1µm of a double normal, the double normal
        best, how = inscribed, "its largest inscribed circle"
    return None if how is None else (best, how)


def _toward(walls, points) -> list:
    """The faces of `walls` that face some of `points` (a floor's samples): a plane with one of them in front of it, a
    concave cylinder, a convex one with one of them outside its radius, any other face. An open cavity's section
    reaches round the part's outside: its outer faces, facing away, are not the cavity's walls. (`_rim`'s fallback,
    where the floor reaches none of the section's walls through its own edges.)"""
    out = []
    for w in walls:
        if w.kind == "plane":
            if any(float((p - w.offset * w.n) @ w.n) > 1e-6 for p in points):
                out.append(w)
        elif w.kind == "cyl" and not w.concave:
            q = [p - w.centre for p in points]
            if any(float(np.linalg.norm(v - float(v @ w.axis) * w.axis)) > w.r + 1e-6 for v in q):
                out.append(w)
        else:
            out.append(w)
    return out


def _inside_edge(body: CncBody, edge, a: _Face, b: _Face) -> bool:
    """Whether the edge between faces `a` and `b` is concave or smooth (a cavity's own corner, or a fillet's tangent
    line), at its middle: never a convex one, an outside corner past which the part's outside begins."""
    if BRep_Tool.Degenerated_s(TopoDS.Edge(edge)):
        return False
    curve = BRepAdaptor_Curve(TopoDS.Edge(edge))
    mid = xyz_array(curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2))
    n1, n2 = normal_at(a.face, mid, a), normal_at(b.face, mid, b)
    if n1 is None or n2 is None:
        return False
    if float(n1 @ n2) > math.cos(math.radians(1.0)):
        return True
    return (body.inside(mid + 0.01 * n1 - 0.01 * n2) == TopAbs_IN
            and body.inside(mid + 0.01 * n2 - 0.01 * n1) == TopAbs_IN)


def _own_walls(body: CncBody, f: _Face, walls, dd, level: float) -> list:
    """The walls (of `walls`, a section's at `level` along `dd`) that bound floor `f`'s own cavity: those the floor
    reaches through concave or smooth edges (`_inside_edge`), face to face, by way of the walls and of faces wholly
    below the section (a fillet or a chamfer at the floor, the floor's other faces). F2 I1: an open slot's section is
    the part's outside air, so a leg rising from below the slot's level faces its floor; but the floor reaches it only
    past the slot's outside corners, so it never sets the slot's depth."""
    ids = {w.index for w in walls}
    seen, queue, own = {f.index}, [f], []
    while queue:
        c = queue.pop()
        for e in _edges_of(c.face):
            for g in _adjacent(body.edge_faces, e):
                if g.index in seen or g.hole:
                    continue
                if g.index not in ids and _exact(g, dd)[1] > level + 1e-6:
                    continue
                if not _inside_edge(body, e, c, g):
                    continue
                seen.add(g.index)
                queue.append(g)
                if g.index in ids:
                    own.append(g)
    return own


def _rim(body: CncBody, f: _Face, k: int, walls, top: float, level: float) -> float:
    """The height along axis k of the rim of the cavity over floor `f` whose section at `level` meets `walls`: the top
    of the cavity's own walls (`_own_walls`; where the floor reaches none, those facing it, `_toward`), then on up
    through each step above that a holder cannot enter over the floor, to the top of what stops it there
    (`_blocked_to`: the tool reaches through it); never past the part's top."""
    dd = np.array(AXES[k])
    points = [p for p, _ in samples(f.face, 5)]
    own = _own_walls(body, f, walls, dd, level) or _toward(walls, points) or walls
    rim = min(top, _top_of(own, dd))
    p = _probe(f)
    while p is not None and rim < top - 1e-3:
        level = (rim + min([x for x in _levels(body, k) if x > rim + 1e-4] + [top])) / 2
        got = _section(body, k, level, p)
        if got is None:
            break
        air, frame = got
        walls, _ = _walls_of(body, air, dd)
        higher = _blocked_to(air, walls, frame, points, dd, _rules(body).holder)
        if higher is None or higher <= rim + 1e-6:
            break
        rim = min(top, higher)
    return rim


def _blocked_to(air, walls, frame, points, dd, holder: float) -> float | None:
    """Where a holder (`holder` across, mm: the reach rules') centred over the floor's `points` gets into the section `air`: None
    when it fits over one of them (at least half of it from every wall there), else the lowest, over the points, of
    the top of the walls within half of it of each (F2 I1: a wall that stops it, never one elsewhere in the section,
    such as a tower 50mm off)."""
    u, v, _ = frame
    pieces = _pieces(air, walls, frame)
    if not pieces or not points:
        return None
    two = np.array([(float(p @ u), float(p @ v)) for p in points])
    near = {}
    for wall, piece in pieces:
        d = _distance(two, [piece])
        near[wall.index] = (wall, np.minimum(near[wall.index][1], d) if wall.index in near else d)
    best = None
    for i in range(len(two)):
        stops = [w for w, d in near.values() if d[i] < holder / 2 - 1e-9]
        if not stops:
            return None  # the holder fits over this point
        top = max(_exact(w, dd)[1] for w in stops)
        best = top if best is None else min(best, top)
    return best


def pocket_width(body: CncBody, f: _Face, k: int, h0: float, top: float, limit: float = math.inf,
                 ratio: float | None = None):
    """`(width, how, level, cavity, depth)` of the pocket over floor `f` along axis k (see the module's docstring),
    `cavity` a signature of its air (the axis, the level and its area: floors of one pocket read one cavity), `depth`
    from the floor to the cavity's rim (`_rim`), or None: no cavity, an open one with no two walls facing (a step, not
    a pocket), or no width under `limit`, or with `ratio` (the lints') no width under depth/ratio: wall pairs further
    apart are never measured. With `ratio`, made once per floor and axis."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    key = (f.index, k)
    if ratio is not None and key in body._pockets:
        return body._pockets[key]
    found = _cavity(body, f, k, h0, top)
    got = None
    if found is not None:
        level, air, frame = found
        dd = frame[2]
        walls, is_open = _walls_of(body, air, dd)
        if walls:
            band = (min(h0, level), max(h0, level) + abs(level - h0))
            if ratio is not None:  # the deepest it could be first: most floors pass on that alone
                limit = min(limit, (top - h0) / ratio)
            width = _width(body, air, frame, walls, is_open, band, limit)
            if width is not None:
                depth = _rim(body, f, k, walls, top, level) - h0
                if ratio is None or width[0] < depth / ratio - 1e-6:  # F2 m2: exactly 4 x passes
                    props = GProp_GProps()
                    BRepGProp.SurfaceProperties_s(air, props)
                    got = (*width, level, (k, round(level, 4), round(props.Mass(), 2)), depth)
    if ratio is not None:
        body._pockets[key] = got
    return got


def pockets(body: CncBody) -> list:
    """`[(face record, axis, depth, width, how, cavity)]`: each floor whose pocket is deeper than the reach rules' ratio
    times its width, read along the better axis: a floor that is also a wall reached along a setup axis it lies along
    (the blind end of a slot open at its side) is skipped when that axis machines it within the ratio (its adjacent
    floor there passes, or it runs through along that axis)."""
    out = []
    for f, k, h0, top in floors(body) + round_floors(body):
        got = pocket_width(body, f, k, h0, top, ratio=_rules(body).ratio)
        if got is None or _better_axis(body, f, k, got[0]):
            continue
        width, how, _, cavity, depth = got
        out.append((f, k, depth, width, how, cavity))
    return out


def _better_axis(body: CncBody, f: _Face, k: int, width: float) -> bool:
    """Whether floor `f` along axis k (its pocket `width` wide) is machined within the ratio as a wall along another
    axis that reaches it: its adjacent floor along that axis passes, or, with none (it runs through along it), its run
    along it is within the ratio times `width` (a 3mm channel running 60mm through the part is never
    cut along its run within 4 x; a 3mm slot through a 10mm lug is)."""
    for k2 in reached(body, f):
        if k2 // 2 == k // 2:
            continue
        beside = []  # across its concave edges: a blind end's wall, never an outside face past a convex edge
        for e in _edges_of(f.face):
            beside += [g for g in _adjacent(body.edge_faces, e) if g is not f and g not in beside
                       and _inside_edge(body, e, f, g)]
        floors2 = [g for g in beside if _floor_at(body, g, k2) is not None]
        if floors2:
            if any(_too_deep(body, g, k2) is None for g in floors2):
                return True
            continue
        lo, hi = _exact(f, np.array(AXES[k2]))
        if hi - lo <= _rules(body).ratio * width + 1e-6:
            return True
    return False


def _round_floor_at(body: CncBody, f: _Face, k: int) -> tuple[float, float] | None:
    """`(height, top)` when concave cylinder `f` (not a `Holes`', along a setup axis square to axis k) is reached along
    k and holds its own lowest line along k, below the part's top: a round bottom's floor (`round_floors`), else
    None."""
    if f.kind != "cyl" or not f.concave or f.hole:
        return None
    a = _along(f.axis)
    if a is None or a // 2 == k // 2 or k not in reached(body, f):
        return None
    dd = np.array(AXES[k])
    h = float(f.centre @ dd) - f.r
    top = _extent(body, dd)[1]
    if abs(_exact(f, dd)[0] - h) > 1e-4 or h >= top - 1e-3:
        return None
    return h, top


def round_floors(body: CncBody) -> list:
    """`[(face record, axis index, height, top)]`, as `floors` gives them, for a cavity whose bottom is round (final
    a full-round-bottomed channel has no planar floor, and read nothing; a shallow arc read as a corner
    along the channel, "round it to r ≥ 20mm"): a concave cylinder, not made by `Holes`, along a setup axis, reached
    along an axis k square to its own whose lowest line along k lies on it, below the part's top: its height that
    line's (`_round_floor_at`). A floor's fillet is one too, reading its floor's cavity."""
    out = []
    for f in body.faces:
        for k in range(len(AXES)):
            entry = _round_floor_at(body, f, k)
            if entry is not None:
                out.append((f, k, *entry))
    return out


def _edges_of(face) -> list:
    out = []
    explorer = TopExp_Explorer(face, TopAbs_EDGE)
    while explorer.More():
        out.append(explorer.Current())
        explorer.Next()
    return out


def _facing(fa: _Face, fb: _Face) -> bool:
    """Whether some of `fb` lies in front of the plane `fa` (its box past it along its outward normal): no chord across
    air leaves a plane toward what is behind it. A face that is not a plane faces everything."""
    if fa.kind != "plane":
        return True
    corners_ = _box_corners(xyz_array(fb.box.CornerMin()), xyz_array(fb.box.CornerMax()))
    return max(float(c @ fa.n) for c in corners_) > fa.offset + 1e-6


# --- walls -----------------------------------------------------------------------------------------------------------


def thin_walls(body: CncBody, limit: float) -> list:
    """`[(thickness, fa, fb, mid, grown)]`: each double-normal chord through material thinner than `limit` (mm), a
    tapped hole's wall grown to its thread's major diameter where the chord leaves it radially (`grown`, mm: how much
    that took off; see the module's docstring)."""
    grow_max = max((f.grow for f in body.faces), default=0.0)
    reach = limit + 2 * grow_max
    adjacent = body.adjacent  # faces sharing an edge or a vertex touch: their distance is 0, no wall between them
    out = []
    faces = body.faces
    lo = np.array([xyz_array(f.box.CornerMin()) for f in faces])
    hi = np.array([xyz_array(f.box.CornerMax()) for f in faces])
    for i, fa in enumerate(faces):  # the boxes' gaps, a face against every later one at once
        gap = np.maximum(0.0, np.maximum(lo[i + 1:] - hi[i], lo[i] - hi[i + 1:]))
        for j in np.nonzero(np.linalg.norm(gap, axis=1) <= reach)[0]:
            fb = faces[i + 1 + int(j)]
            if (fa.index, fb.index) in adjacent:
                continue
            if (fa.kind == "other" or fb.kind == "other") and not _near(body, fa, fb, reach):
                continue
            for length, mid, p, q in _chords(body, fa, fb, -1.0):
                w = (q - p) / length
                grown = _grown(fa, w) + _grown(fb, w)
                if length - grown < limit - 1e-9:
                    out.append((length - grown, fa, fb, mid, grown))
    return out


def tall_walls(body: CncBody, ratio: float) -> list:
    """`[(tall, thickness, fa, fb, point)]`: each flat wall that stands free, `tall` more than `ratio` x its thickness:
    how far the farthest point of its free edges (`point`) is from where the wall joins the rest. Both its faces must
    rise from something (a concave edge or a fillet each): a plate or a bracket's leg has a whole face to lie on while
    the other is cut. A floor held all round has no free edge. Curved walls are not read."""
    planes = [f for f in body.faces if f.kind == "plane"]
    held: dict = {}  # face index -> its edges, (joining the rest, free)

    def edges_of(f):
        if f.index not in held:
            joins, free = [], []
            for edge in _edges_of(f.face):
                for g in body.edge_faces.get(FaceKey(edge), ()):
                    if g is not f:
                        joined = (g.concave or g.kind != "cyl") and _inside_edge(body, edge, f, g)
                        (joins if joined else free).append(edge)
            held[f.index] = joins, free
        return held[f.index]

    out = []
    for fa, fb in itertools.combinations(planes, 2):
        t = fa.offset + fb.offset
        if t < 1e-6 or float(fa.n @ fb.n) > -COS or _span(fa) <= ratio * t or _span(fb) <= ratio * t:
            continue
        if not edges_of(fa)[0] or not edges_of(fb)[0]:
            continue
        joins = [e for f in (fa, fb) for e in edges_of(f)[0]]
        best = None
        for p in (p for e in edges_of(fa)[1] for p in _points_on(e)):
            near = [BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*p)).Vertex(), e) for e in joins]
            d = min(near, key=lambda x: x.Value())
            tall = d.Value()
            if tall <= ratio * t or (best is not None and tall <= best[0]):
                continue
            within = p + 0.05 * _unit(xyz_array(d.PointOnShape2(1)) - p) - NUDGE * fa.n  # just inside the wall, by its edge
            through = body.first(within, -fa.n) if body.inside(within) == TopAbs_IN else None
            if through is not None and abs(through + NUDGE - t) < 0.01:
                best = (tall, t, fa, fb, p)
        if best is not None:
            out.append(best)
    return out


def _points_on(edge, n: int = 5) -> list:
    """`n` points along `edge`, its ends among them."""
    curve = BRepAdaptor_Curve(TopoDS.Edge(edge))
    a, b = curve.FirstParameter(), curve.LastParameter()
    return [xyz_array(curve.Value(a + (b - a) * i / (n - 1))) for i in range(n)]


SAMPLE_STEP = 0.5  # mm: the most a freeform face's samples for `_near` lie apart along its surface
SAMPLE_SLACK = 1.25  # a sample cell's half diagonal, times this, bounds how far its surface lies from its samples


def _sampled(body: CncBody, f: _Face) -> tuple:
    """`(points, radius)` (made once per face): a grid of points on `f`'s whole underlying surface over its UV
    bounds, spaced at most about `SAMPLE_STEP` apart, and a radius within which every point of the face lies of one
    of them (its cells' largest half diagonal, with `SAMPLE_SLACK` for the surface's bulge between samples)."""
    memo = body.__dict__.setdefault("_sampled", {})
    if f.index in memo:
        return memo[f.index]
    surface = BRepAdaptor_Surface(f.face)
    u0, u1, v0, v1 = BRepTools.UVBounds_s(f.face)

    def grid(nu: int, nv: int) -> np.ndarray:
        return np.array([[xyz_array(surface.Value(u0 + (u1 - u0) * i / (nu - 1), v0 + (v1 - v0) * j / (nv - 1)))
                          for j in range(nv)] for i in range(nu)])

    coarse = grid(5, 5)
    along_u = np.linalg.norm(np.diff(coarse, axis=0), axis=2).sum(axis=0).max()
    along_v = np.linalg.norm(np.diff(coarse, axis=1), axis=2).sum(axis=1).max()
    nu = min(200, max(2, math.ceil(along_u / SAMPLE_STEP) + 1))
    nv = min(200, max(2, math.ceil(along_v / SAMPLE_STEP) + 1))
    pts = grid(nu, nv)
    diag = max(np.linalg.norm(pts[1:, 1:] - pts[:-1, :-1], axis=2).max(),
               np.linalg.norm(pts[1:, :-1] - pts[:-1, 1:], axis=2).max())
    memo[f.index] = (pts.reshape(-1, 3), SAMPLE_SLACK * diag / 2)
    return memo[f.index]


def _near(body: CncBody, fa: _Face, fb: _Face, reach: float) -> bool:
    """Whether faces `fa` and `fb` may come within `reach` (mm): the nearest of their samples (`_sampled`) less both
    radii, a lower bound on their distance, within it. A plane or a cylinder is read exactly by the chords."""
    if fa.kind != "other" and fb.kind != "other":
        return True
    pa, ra = _sampled(body, fa)
    pb, rb = _sampled(body, fb)
    lo = np.maximum(pa.min(axis=0), pb.min(axis=0)) - reach - ra - rb  # only the samples near the other's box
    hi = np.minimum(pa.max(axis=0), pb.max(axis=0)) + reach + ra + rb
    pa = pa[np.all((pa >= lo) & (pa <= hi), axis=1)]
    pb = pb[np.all((pb >= lo) & (pb <= hi), axis=1)]
    if len(pa) == 0 or len(pb) == 0:
        return False
    within = reach + ra + rb
    for k in range(0, len(pa), 512):  # in blocks: a 200 x 200 grid against another is 1.6e9 pairs at once
        block = pa[k:k + 512]
        # a block of a grid's rows is a strip of its surface: only the other's samples near the strip's box can be
        # within reach of it (the COPV's revolved liner walls: 1.6e9 pairs a pair of faces, 60s, without)
        near = pb[np.all((pb >= block.min(axis=0) - within) & (pb <= block.max(axis=0) + within), axis=1)]
        if len(near) and float(np.linalg.norm(block[:, None, :] - near[None, :, :], axis=2).min()) <= within:
            return True
    return False


def _grown(f: _Face, w) -> float:
    """How far a tapped hole's wall `f` moves toward a chord along `w` at its thread's major diameter: its growth when
    the chord runs radially from it (square to its axis), else none (a chord from its floor's edge along the axis)."""
    if f.grow <= 0 or f.axis is None or abs(float(w @ f.axis)) > 1e-3:
        return 0.0
    return f.grow


# --- knife edges -----------------------------------------------------------------------------------------------------


def acute_edges(body: CncBody, limit_deg: float = 45.0) -> list:
    """`[(angle_deg, faces, mid)]`: each edge whose material angle at its middle is under `limit_deg`."""
    out = []
    for edge in body.edges:
        if BRep_Tool.Degenerated_s(edge):
            continue
        recs = _adjacent(body.edge_faces, edge)
        if len(recs) != 2:
            continue
        faces = tuple(r.face for r in recs)
        c = BRepAdaptor_Curve(edge)
        mid = xyz_array(c.Value((c.FirstParameter() + c.LastParameter()) / 2))
        n1, n2 = normal_at(faces[0], mid, recs[0]), normal_at(faces[1], mid, recs[1])
        if n1 is None or n2 is None:
            continue
        between = math.degrees(math.acos(max(-1.0, min(1.0, float(n1 @ n2)))))
        if 180.0 - between >= limit_deg - 1e-6:
            continue  # a material angle under the limit needs normals more than 180 - limit apart (a convex edge)
        convex = body.inside(mid - 0.01 * _unit(n1 + n2)) == TopAbs_IN
        material = 180.0 - between if convex else 180.0 + between
        if material < limit_deg - 1e-6:
            out.append((material, tuple(faces), mid))
    return out


def first_sample(brep, f):
    """A point on face `f`: the first of its samples, or None when it has none."""
    found = brep.samples(f.face)
    return tuple(found[0][0]) if found else None
