"""Distances between placed solids (`aicad.kernel.measure`): OCCT's extrema and their nearest points, and the
measuring units (`_Unit`, `_Pieces`, `_Prism`) that the part-distance check and the sweeps read their distances
through, nearest faces first; and `PartDistance` (`mech.meshes_ok`), each pair's smallest distance as placed."""

import math
from dataclasses import dataclass

from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.Bnd import Bnd_Box
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_SurfaceOfExtrusion
from OCP.gp import gp_Pnt, gp_Trsf, gp_Vec
from OCP.ShapeUpgrade import ShapeUpgrade_ShapeDivideArea
from OCP.TopAbs import TopAbs_IN, TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS_Compound

from aicad.kernel.nondestructive import nd_common
from aicad.check_run import memo
from aicad.checks import FAIL, PASS, CheckResult, PartDistance
from aicad.timing import timed
from aicad.core.units import mm
from aicad.kernel.evaluate import Built
from aicad.kernel.faces import edges_of, faces_of, plane_normal, solids_of, vertices_of, volume_props
from aicad.kernel.measure.base import _EPS, _KernelFailure, _result, _shape, _units
from aicad.kernel.common import compound as _compound
from aicad.kernel.common import bnd_box as _loose_box  # noqa: F401  (re-exported)


# --- OCCT's overlaps and distances, and the nearest points they give --------------------------------------------


def _common(a, b) -> tuple[float, tuple | None]:
    """`(volume, centroid)` of the overlap of `a` and `b`; centroid None
    when there is no overlap."""
    props = volume_props(nd_common(a, b).Shape())  # exact on a freeform overlap
    v = max(props.Mass(), 0.0)
    if v <= _EPS:
        return 0.0, None
    c = props.CentreOfMass()
    return v, (c.X(), c.Y(), c.Z())


def _extrema(a, b) -> BRepExtrema_DistShapeShape:
    """`BRepExtrema_DistShapeShape` of `a` and `b`, performed over OCCT's threads (B2, sweep speed), for a reader of
    its value alone (`IsDone`, `Value`): the same sub-shape pairs measured, so the same value as a single thread's
    (`tests/kernel/test_fuzz_b_sweep_speed.py`). Its solutions are not: where the shapes touch, the threads can
    report more of them than one thread does, so `_solutions`, whose pairs a check reads, stays single-threaded."""
    dist = BRepExtrema_DistShapeShape()
    dist.SetMultiThread(True)
    dist.LoadS1(a)
    dist.LoadS2(b)
    dist.Perform()
    return dist


_TIE_DIGITS = 6  # decimals (mm) a closest pair's points are rounded to when ordering tied pairs (`_pair_key`)


def _pair_key(pair) -> tuple:
    """The order tied closest pairs are put in (`_solutions`, `_midpoint`): their points' coordinates, point on a
    first, each rounded to `_TIE_DIGITS` decimals (-0 as 0), so float noise never reorders two."""
    return tuple(round(c, _TIE_DIGITS) + 0.0 for point in pair for c in point)


def _canonical(pairs: list) -> list:
    """`pairs` (closest pairs, all at one distance) in `_pair_key` order: OCCT reports tied solutions (a nut's
    equal gaps around its hole, a chain's touch along a line) in an order that differs between machines (the same
    build gave a check's location as either of two equally near points on two hosts), so a reader of the first pair
    (a check's location) would differ with it."""
    return sorted(pairs, key=_pair_key)


@timed("check.distance")
def _solutions(a, b) -> tuple[float, list[tuple[tuple, tuple]]]:
    """`(distance, [(point on a, point on b), ...])` for every closest pair, in `_canonical` order (the first pair a
    check's location: the same on every machine). OCCT sometimes reports an on-edge solution's point as the origin;
    pairs whose points are not `distance` apart are dropped as bogus."""
    dist = BRepExtrema_DistShapeShape(a, b)
    if not dist.IsDone() or dist.NbSolution() < 1:
        raise _KernelFailure("distance computation did not finish")
    pairs = solution_pairs(dist)
    if not pairs:
        raise _KernelFailure("distance computation gave no consistent closest points")
    return dist.Value(), pairs


def _xyz(p) -> tuple:
    return (p.X(), p.Y(), p.Z())


def solution_pairs(dist, inverse: gp_Trsf | None = None) -> list[tuple[tuple, tuple]]:
    """A performed `BRepExtrema_DistShapeShape`'s closest pairs `[(point on its first shape, point on its second),
    ...]` in `_canonical` order, those whose points are not its value apart dropped (OCCT's bogus on-edge origins);
    `inverse` (when given) moves each point on the first shape back first (a shape measured turned). For any reader
    of a solution's points (a check's location, a message's nearest point): `PointOnShape1(1)` alone is whichever
    tied solution OCCT listed first, which differs between machines."""
    value, pairs = dist.Value(), []
    for i in range(1, dist.NbSolution() + 1):
        p, q = dist.PointOnShape1(i), dist.PointOnShape2(i)
        if abs(p.Distance(q) - value) <= _EPS:
            if inverse is not None:
                p = p.Transformed(inverse)
            pairs.append(((p.X(), p.Y(), p.Z()), (q.X(), q.Y(), q.Z())))
    return _canonical(pairs)


# --- the measuring units and the part-distance check (G1): what the rigid sweep reads its distances through ----


def _pairs(a: Built, b: Built) -> list[tuple[Built, Built]]:
    """Each unit of `a` against each of `b` (`_units`); one pattern against
    itself, each pair of its instances once."""
    ua, ub = _units(a), _units(b)
    same = a.part is b.part
    return [(x, y) for i, x in enumerate(ua) for j, y in enumerate(ub) if not same or i < j]


def _midpoint(pairs) -> tuple:
    """The middle of the first closest pair in `_canonical` order (pairs moved or swapped since `_solutions` put them
    in it, a cable's memo replayed turned, are ordered again)."""
    p, q = min(pairs, key=_pair_key)
    return tuple((i + j) / 2 for i, j in zip(p, q))


_NEAR = 1.0  # mm: `_nearest` first measures only the faces whose boxes lie this close to the other side's
_PARALLEL = 1 - 1e-12  # |cos| at least this: parallel to an axis
_LEVEL = 1e-9  # mm: two heights along an axis this close are one


@dataclass(frozen=True)
class _Prism:
    """A unit swept along an axis between two ends: its heights along the
    axis (`low`, `high`, as placed), its top end's edges in short pieces,
    each with its box, and one point on each loop of its top end's boundary
    (`marks`) (`_prism`)."""

    low: float
    high: float
    edges: tuple
    marks: tuple


def _height(p, axis) -> float:
    return p.X() * axis[0] + p.Y() * axis[1] + p.Z() * axis[2]


def _end_height(face, surface, axis) -> float | None:
    """The height along `axis` of `face` (on `surface`, its adaptor) when it
    is a plane square to `axis`, else None."""
    if surface.GetType() != GeomAbs_Plane or abs(sum(n * a for n, a in zip(plane_normal(face), axis))) < _PARALLEL:
        return None
    return _height(surface.Plane().Location(), axis)


def _prism(shape, axis, pieces) -> _Prism | None:
    """`shape` as one prism along `axis`, or None: every face an end (a plane
    square to `axis`) at one of two heights, or swept along it (a plane, a
    cylinder or a surface of extrusion parallel to it), and every vertex at
    one of those heights, so no side stops short of an end. Its sections
    across `axis` are then all one, the top end's. Its edges are those of
    the top end's pieces in `pieces` (`(face, box)`, `shape`'s faces
    divided, `_divided`), so each edge's box is local (a ring gear's outer
    circle, whole, has a box over every planet): the pieces' split edges lie
    inside the end, and a point inside a section is further than its
    boundary from anything outside it, so they change no distance between
    sections apart, and reach it only at their ends, on the boundary: the
    closest points are the boundary's."""
    ends = []
    for face in faces_of(shape):
        surface = BRepAdaptor_Surface(face)
        kind = surface.GetType()
        if kind == GeomAbs_Plane:
            h = _end_height(face, surface, axis)
            if h is not None:
                ends.append((face, h))
                continue
            if abs(sum(n * a for n, a in zip(plane_normal(face), axis))) > 1 - _PARALLEL:
                return None
        elif kind in (GeomAbs_Cylinder, GeomAbs_SurfaceOfExtrusion):
            d = surface.Cylinder().Axis().Direction() if kind == GeomAbs_Cylinder else surface.Direction()
            if abs(d.X() * axis[0] + d.Y() * axis[1] + d.Z() * axis[2]) < _PARALLEL:
                return None
        else:
            return None
    if not ends:
        return None
    low, high = min(h for _, h in ends), max(h for _, h in ends)
    at_end = lambda h: min(abs(h - low), abs(h - high)) <= _LEVEL  # noqa: E731
    if high - low <= _LEVEL or not all(at_end(h) for _, h in ends):
        return None
    if not all(min(abs(_height(BRep_Tool.Pnt_s(v), axis) - low), abs(_height(BRep_Tool.Pnt_s(v), axis) - high))
               <= 1e-6 for v in vertices_of(shape)):
        return None
    marks = []
    for face, h in ends:
        if abs(h - high) <= _LEVEL:
            explorer = TopExp_Explorer(face, TopAbs_WIRE)
            while explorer.More():
                marks.append(BRep_Tool.Pnt_s(vertices_of(explorer.Current())[0]))
                explorer.Next()
    tops = []
    for face, _ in pieces:
        h = _end_height(face, BRepAdaptor_Surface(face), axis)
        if h is not None and abs(h - high) <= _LEVEL:
            tops.append(face)
    edges = []
    for edge in edges_of(_compound(tops)) if tops else ():
        box = Bnd_Box()
        BRepBndLib.Add_s(edge, box, False)
        edges.append((edge, box))
    if not edges or not marks:
        return None
    return _Prism(low, high, tuple(edges), tuple(marks))


def _planar_about(trsf: gp_Trsf | None, axis) -> bool:
    """Whether `trsf` (None: no motion) keeps every point's height along
    `axis`: it turns about an axis parallel to it, never over, and shifts
    across it (a rigid sweep's motions do; a slack shift between origins at
    different heights does not)."""
    if trsf is None:
        return True
    d = gp_Vec(*axis).Transformed(trsf)
    t = trsf.TranslationPart()
    return (d.X() * axis[0] + d.Y() * axis[1] + d.Z() * axis[2] >= _PARALLEL
            and abs(t.X() * axis[0] + t.Y() * axis[1] + t.Z() * axis[2]) <= _LEVEL)


def _moved(items, trsf: gp_Trsf | None) -> list:
    """`(shape, box)` items moved by `trsf` (None: as they are)."""
    if trsf is None:
        return list(items)
    loc = TopLoc_Location(trsf)
    return [(s.Moved(loc), b.Transformed(trsf)) for s, b in items]


def _node_axis(node: Built) -> tuple:
    """The checking part's own z axis in world: what its motions turn about."""
    z = gp_Vec(0, 0, 1) if node.placement is None else gp_Vec(0, 0, 1).Transformed(node.placement)
    return (z.X(), z.Y(), z.Z())


class _Unit:
    """A unit's solids as placed, ready to be measured again and again,
    moved rigidly: each face with its bounding box, and one point on each
    solid. Measured once per check, never per step. `divide` False keeps its
    faces whole (E1: a belt's band, re-solved at each step, whose faces are
    many and local already; dividing them was most of a cold `turns`)."""

    def __init__(self, built: Built, divide: bool = True):
        self.built, self.shape = built, _outward(_shape(built))
        self.whole = faces_of(self.shape)  # its faces themselves, which its mesh is of (`triangles.mesh_of`)
        self._divide, self._faces = divide, None
        self.solids = solids_of(self.shape)
        self.points = [BRep_Tool.Pnt_s(vertices_of(solid)[0]) for solid in self.solids]
        self.origin = gp_Pnt(*built.to_world((0.0, 0.0, 0.0)))
        self._classifiers = None  # one per solid as placed, loaded on first use (`holds`)
        self._prisms: dict = {}
        self._box = None  # the faces' boxes' union, made on first use (`box_at`)

    @property
    def faces(self) -> list:
        """`(piece, box)` of its faces, the larger ones in pieces (`_divided`), made on first use."""
        if self._faces is None:
            self._faces = []
            for face in faces_of(_divided(self.shape)) if self._divide else self.whole:
                box = Bnd_Box()
                BRepBndLib.Add_s(face, box, False)
                self._faces.append((face, box))
        return self._faces

    def holds(self, points, trsf: gp_Trsf | None = None) -> bool:
        """Whether any of `points` (world) lies inside one of the unit's
        solids moved by `trsf` (None: as placed), not on it: each point is
        moved back by `trsf`'s inverse and classified against the solids as
        placed, whose classifiers are loaded once."""
        if self._classifiers is None:
            self._classifiers = []
            for solid in self.solids:
                classifier = BRepClass3d_SolidClassifier()
                classifier.Load(solid)
                box = Bnd_Box()
                BRepBndLib.Add_s(solid, box, False)
                box.Enlarge(_EPS)
                self._classifiers.append((classifier, box))
        back = None if trsf is None else trsf.Inverted()
        for p in points:
            q = p if back is None else p.Transformed(back)
            for classifier, box in self._classifiers:
                # OCCT-045: a point off the solid's box is outside it, asked or not. The classifier
                # skips its own box test for a solid it loads as a hole in space, and calls every such point IN
                if box.IsOut(q):
                    continue
                classifier.Perform(q, _EPS)
                if classifier.State() == TopAbs_IN:
                    return True
        return False

    def at(self, trsf: gp_Trsf | None):
        """`([(face, box)], points, origin)` moved by `trsf` (None: as
        placed); a box moved is the box of the moved box, so it still holds
        its face."""
        if trsf is None:
            return self.faces, self.points, self.origin
        loc = TopLoc_Location(trsf)
        return ([(f.Moved(loc), b.Transformed(trsf)) for f, b in self.faces],
                [p.Transformed(trsf) for p in self.points], self.origin.Transformed(trsf))

    def prism(self, axis) -> _Prism | None:
        """`_prism` of the unit as placed, along `axis`, made once per axis."""
        key = tuple(round(c, 12) for c in axis)
        if key not in self._prisms:
            self._prisms[key] = _prism(self.shape, axis, self.faces)
        return self._prisms[key]

    def _across(self, other: "_Unit", mine, theirs, axis):
        """`(distance, pairs, marks_x, marks_y)` of two prisms along `axis`
        moved across it: `_nearest` between their top ends' edges brought
        into one plane (their sections are the same at every height they
        share), with the closest points put halfway up the heights they
        share, and each prism's `marks` moved there and by its own motion.
        Sections whose boundaries do not cross overlap only if a boundary
        loop of one lies inside the other, so past the edges' distance one
        inside test per loop at a shared height decides it (`distance`).
        None when they are not such a pair: not both prisms, a motion that
        changes heights, or no height in common (one above the other)."""
        px, py = self.prism(axis), other.prism(axis)
        if px is None or py is None or not (_planar_about(mine, axis) and _planar_about(theirs, axis)):
            return None
        low, high = max(px.low, py.low), min(px.high, py.high)
        if high - low <= _EPS:
            return None
        lift = gp_Trsf()
        lift.SetTranslation(gp_Vec(*(c * (px.high - py.high) for c in axis)))
        value, pairs = _nearest(_moved(px.edges, mine),
                                _moved(py.edges, lift if theirs is None else lift.Multiplied(theirs)))
        middle = (low + high) / 2
        drop = middle - px.high
        pairs = [tuple(tuple(c + drop * a for c, a in zip(p, axis)) for p in pair) for pair in pairs]
        marks = []
        for prism, trsf in ((px, mine), (py, theirs)):
            down = gp_Vec(*(c * (middle - prism.high) for c in axis))
            moved = [m.Translated(down) for m in prism.marks]
            marks.append(moved if trsf is None else [m.Transformed(trsf) for m in moved])
        return value, pairs, marks[0], marks[1]

    def distance(self, other: "_Unit", mine: gp_Trsf | None = None, theirs: gp_Trsf | None = None, axis=None,
                 held: list | None = None):
        """`_solutions` of the two units, each moved (None: as placed): with
        `axis`, a prism pair moved across it on its ends' edges (`_across`:
        a gear's teeth, about 15 times faster), else between the faces near
        each other (`_nearest`); both exact. A unit wholly inside the other
        (no faces touching, whatever their distance;
        `BRepExtrema_DistShapeShape` reads the gap between their faces) is
        0: one of its points (a vertex per solid; across, a point per loop of
        its section, halfway up the shared heights) lies inside the other. A
        reading set to 0 so (by the classifier, not the faces' distance) puts
        True in `held` when given: OCCT-045's path, which a sweep confirms."""
        if isinstance(other, _Pieces):  # W1: a cable's pieces, measured one by one
            value, pairs = other.distance(self, theirs, mine, axis, held)
            return value, [(q, p) for p, q in pairs]
        found = None if axis is None else self._across(other, mine, theirs, axis)
        if found is None:
            fx, points_x, _ = self.at(mine)
            fy, points_y, _ = other.at(theirs)
            whole = tuple(unit.shape if trsf is None else unit.shape.Moved(TopLoc_Location(trsf))
                          for unit, trsf in ((self, mine), (other, theirs)))
            value, pairs = _nearest(fx, fy, whole)
        else:
            value, pairs, points_x, points_y = found
        if value > _EPS and (other.holds(points_x, theirs) or self.holds(points_y, mine)):
            value = 0.0
            if held is not None:
                held.append(True)
        return value, pairs

    def box_at(self, trsf: gp_Trsf | None) -> Bnd_Box:
        """The unit's box (its faces' boxes, which hold them), moved by `trsf` (None: as placed): the box of the
        moved box, so it still holds the unit."""
        if self._box is None:
            self._box = Bnd_Box()
            for _, box in self.faces:
                self._box.Add(box)
        return self._box if trsf is None else self._box.Transformed(trsf)

    def origin_at(self, trsf: gp_Trsf | None) -> gp_Pnt:
        """The unit's origin (its part's frame's), moved by `trsf`."""
        return self.origin if trsf is None else self.origin.Transformed(trsf)


class _Pieces(_Unit):
    """A cable's free spans at a step (W1): one `_Unit` per piece of its path (an arc's or a line's pipe), so a pair
    is measured against the pieces near it, nearest box first, and a piece whose box lies farther than the best
    distance found is never measured (a long cable's box holds half the machine). Exact: a box's distance is a lower
    bound on its piece's. A piece measured before against the same unit, both where they were or both shifted alike,
    is not measured again (`keys`: each piece's geometry; the memo is the other unit's): a cable is re-solved at every
    step, and most of its spans (the ones on the frame, the ones on one carriage) are where they were. `spans` (a
    sweep's): each piece's free span's index, so a pair reads only the spans cables_ok's clear doesn't
    read against its other part (`without`, `_Bands.cleared`)."""

    def __init__(self, built: Built, pieces: list | None, keys: list, spans: list | None = None, units=None):
        # `units` (W3 speed pass): the pieces' units, made already (a pipe drawn again: `_Bands.placed`)
        self._made(built, None, [_Unit(p, divide=False) for p in pieces] if units is None else list(units), keys,
                   spans)

    def _made(self, built: Built, shape, parts: list, keys: list, spans: list | None) -> None:
        # `shape` None: the built's own, outward (`_outward`), made on first use (W3 speed pass: a sweep reads the
        # pieces, and the whole cable's solids only for a reading again)
        self.built, self._whole = built, shape
        self.parts = parts
        self.keys = keys  # per piece, its points (start, end, an arc's middle) and the pipe's radius, as solved
        self.spans = spans  # per piece, its free span's index (None: not known, `kernel.cable_common._pipes`')
        self.whole = [face for u in self.parts for face in u.whole]
        self._faces = [fb for u in self.parts for fb in u.faces]
        self.solids = [s for u in self.parts for s in u.solids]
        self.points = [p for u in self.parts for p in u.points]
        self.origin = gp_Pnt(*built.to_world((0.0, 0.0, 0.0)))
        self._classifiers = None
        self._prisms: dict = {}
        self._box = None
        self._views: dict = {}

    def without(self, spans) -> "_Pieces":
        """The cable less the pieces of the free spans `spans` (their indices), as a `_Pieces` of its own (W1 fix
        a span is never swept against the parts its own two stops sit on, which cables_ok's clear reads it
        against; the cable's other spans are: `_Bands.cleared`), made once per set; itself when none of its pieces is
        in them."""
        if not spans or self.spans is None:
            return self
        keep = tuple(i for i, s in enumerate(self.spans) if s not in spans)
        if len(keep) == len(self.parts):
            return self
        if keep not in self._views:
            view = _Pieces.__new__(_Pieces)
            parts = [self.parts[i] for i in keep]
            view._made(self.built, _compound([u.shape for u in parts]), parts, [self.keys[i] for i in keep],
                       [self.spans[i] for i in keep])
            self._views[keep] = view
        return self._views[keep]

    @property
    def shape(self):
        if self._whole is None:
            self._whole = _outward(_shape(self.built))
        return self._whole

    def prism(self, axis):
        return None

    def distance(self, other, mine=None, theirs=None, axis=None, held=None):
        if not self.parts:  # every free piece under the drawing floor (ends at a chain's mouths): nothing to meet
            return math.inf, []
        around = other.box_at(theirs)
        a, b = _shift(mine), _shift(theirs)
        memo = other.__dict__.setdefault("_piece_memo", {})
        if a is None or b is None:  # either turns (a linkage's sweep): read in the other's own frame instead
            return self._turned(other, mine, theirs, held, around, memo)
        best = None
        for gap, i, u in sorted(((u.box_at(mine).Distance(around), i, u) for i, u in enumerate(self.parts)),
                                key=lambda g: g[:2]):
            if best is not None and gap > best[0]:
                break
            key = None if memo is None else (self.keys[i][-1], tuple(
                tuple(round(c + a[k] - b[k], 6) + 0.0 for k, c in enumerate(p)) for p in self.keys[i][:-1]))
            hit = None if key is None else memo.get(key)
            if hit is not None:  # where it was against the other, up to a common shift: the same reading, shifted
                value, pairs, was_held = hit
                found = (value, [(tuple(c + d for c, d in zip(p, b)), tuple(c + d for c, d in zip(q, b)))
                                 for p, q in pairs])
                if was_held and held is not None:
                    held.append(True)
            else:
                mark = [] if held is not None else None
                found = u.distance(other, mine, theirs, None, mark)
                if held is not None and mark:
                    held.append(True)
                if key is not None:
                    memo[key] = (found[0], [(tuple(c - d for c, d in zip(p, b)), tuple(c - d for c, d in zip(q, b)))
                                            for p, q in found[1]], bool(mark))
            if best is None or found[0] < best[0]:
                best = found
        return best

    def _turned(self, other, mine, theirs, held, around, memo):
        """`distance` when either is turned (lamp after-probe speed): a piece measured before against the same unit
        where the two lay alike (its points in the other's own frame, `theirs`⁻¹·`mine`, the same) is not measured
        again: a rigid move of both changes no distance, and its closest points move with the other (the lamp's
        upper arm and its cable carried alike along the lower arm's sweep)."""
        back = gp_Trsf() if theirs is None else theirs.Inverted()
        rel = back if mine is None else back.Multiplied(mine)
        best = None
        for gap, i, u in sorted(((u.box_at(mine).Distance(around), i, u) for i, u in enumerate(self.parts)),
                                key=lambda g: g[:2]):
            if best is not None and gap > best[0]:
                break
            points = tuple(_xyz_round(gp_Pnt(*p).Transformed(rel)) for p in self.keys[i][:-1])
            key = ("turned", self.keys[i][-1], points)
            hit = memo.get(key)
            if hit is not None:
                value, pairs, was_held = hit
                found = (value, [tuple(_moved_point(c, theirs) for c in pair) for pair in pairs])
                if was_held and held is not None:
                    held.append(True)
            else:
                mark = [] if held is not None else None
                found = u.distance(other, mine, theirs, None, mark)
                if held is not None and mark:
                    held.append(True)
                memo[key] = (found[0], [tuple(_moved_point(c, back) for c in pair) for pair in found[1]], bool(mark))
            if best is None or found[0] < best[0]:
                best = found
        return best


def _xyz_round(p) -> tuple:
    return (round(p.X(), 6) + 0.0, round(p.Y(), 6) + 0.0, round(p.Z(), 6) + 0.0)


def _moved_point(c, trsf) -> tuple:
    """The point `c` (x, y, z) moved by `trsf` (None: not moved)."""
    if trsf is None:
        return tuple(c)
    q = gp_Pnt(*c).Transformed(trsf)
    return (q.X(), q.Y(), q.Z())


def _shift(trsf) -> tuple | None:
    """`trsf`'s translation when it is one (None: as placed, no shift), else None (it turns: no memo)."""
    if trsf is None:
        return (0.0, 0.0, 0.0)
    for i in (1, 2, 3):
        for j in (1, 2, 3):
            if abs(trsf.Value(i, j) - (1.0 if i == j else 0.0)) > 1e-12:
                return None
    return (trsf.Value(1, 4), trsf.Value(2, 4), trsf.Value(3, 4))


def _box_gap(ux: _Unit, uy: _Unit, tx, ty) -> float:
    """The distance between two units' moved boxes, a lower bound on theirs; a cable's (W1, `_Pieces`) its nearest
    piece's box's, infinite when it has none (every free piece under the drawing floor)."""
    for a, b, ta, tb in ((ux, uy, tx, ty), (uy, ux, ty, tx)):
        if isinstance(a, _Pieces):
            around = b.box_at(tb)
            return min((u.box_at(ta).Distance(around) for u in a.parts), default=math.inf)
    return ux.box_at(tx).Distance(uy.box_at(ty))


def _outward(shape):
    """`shape` with each inside-out solid (a negative volume: its faces turned in) reversed to the solid it bounds
    (OCCT-045): a classifier reads an inside-out solid as a hole in space, everything outside it IN, and
    `BRepExtrema_DistShapeShape` reads 0 to anything outside it; a sweep read two solids 168mm apart as touching."""
    solids = solids_of(shape)
    flipped = []
    for solid in solids:
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(solid, props)
        flipped.append(props.Mass() < 0)
    if not any(flipped):
        return shape
    builder, out = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(out)
    for solid, inside_out in zip(solids, flipped):
        builder.Add(out, solid.Reversed() if inside_out else solid)
    return out


_PIECES = 16  # `_divided`: the largest face is cut into about this many pieces


@timed("check.divide-faces")
def _divided(shape):
    """`shape` with its larger faces cut into pieces of at most 1/`_PIECES`
    of its largest face's area (`ShapeUpgrade_ShapeDivideArea`: the same
    surfaces, so every distance is the same). A ring gear's flat ends are
    one face each with 253 edges, whose box holds every planet: measured
    whole, `BRepExtrema_DistShapeShape` takes 1.9s per planet (12/15/42 at
    module 1.5) classifying points against them; in pieces, the pieces
    beside the planet alone are near it, and the distance takes 0.08s
    (`docs/occt-issues.md`, "Quirks that are handled"). A
    division that fails leaves `shape` as it was. The pieces are for exact distances only: OCCT-870 triangulates
    some of them wrongly."""
    largest = 0.0
    for face in faces_of(shape):
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        largest = max(largest, props.Mass())
    try:
        divide = ShapeUpgrade_ShapeDivideArea(shape)
        divide.MaxArea = largest / _PIECES
        if largest <= 0 or not divide.Perform():
            return shape
        out = divide.Result()
    except Exception:  # builtin-ok: a division OCCT refuses leaves the faces whole, measured exactly all the same
        return shape
    return out if not out.IsNull() and faces_of(out) else shape


def _union(boxed) -> Bnd_Box:
    out = Bnd_Box()
    for _, box in boxed:
        out.Add(box)
    return out


def _nearest(xs: list, ys: list, whole: tuple | None = None) -> tuple[float, list[tuple[tuple, tuple]]]:
    """`_solutions` between the shapes of `xs` and `ys` (each `(shape, box)`,
    the box holding its shape), measuring only those whose boxes lie within
    a reach of the other side's: first `_NEAR` (a planet against the few ring
    teeth beside it, not all 42). A box's distance is a lower bound on its
    shape's, so a distance found within the reach is exact (every shape left
    out is further); one found beyond it is measured again over the shapes
    within it, which then hold every closer pair; a reach that holds none
    doubles from the boxes' own distance. Once the reach has widened past
    `_NEAR` and the shapes within it are over half of either side's, `whole`
    (the two undivided shapes) is measured instead, when given: exact too,
    and quicker than hundreds of face pieces (a gearbox's shaft against its
    ring: 1.9s over 480 pieces, 0.4s whole). A planet 3mm off a ring is
    2.1s whole, 0.09s over its near teeth."""
    if not xs or not ys:
        raise _KernelFailure("nothing to measure")
    reach = _NEAR
    while True:
        around_x = _union(xs)
        near_y = [(s, b) for s, b in ys if b.Distance(around_x) <= reach]
        around_y = _union(near_y)
        near_x = [(s, b) for s, b in xs if near_y and b.Distance(around_y) <= reach]
        if near_x and near_y:
            if whole is not None and reach > _NEAR and (2 * len(near_x) > len(xs) or 2 * len(near_y) > len(ys)):
                return _solutions(*whole)
            value, pairs = _solutions(_compound(s for s, _ in near_x), _compound(s for s, _ in near_y))
            if value <= reach:
                return value, pairs
            reach = value
        else:
            reach = 2 * max(reach, around_x.Distance(_union(ys)))


def _unit(units: dict, built: Built) -> _Unit:
    """`built`'s `_Unit`, made once per `run_checks` run (each placed body's
    faces divided once, however many checks measure it), else once per
    check (`units`)."""
    shared = memo("units")  # the run's: `id(built) -> (built, _Unit)`, the Built kept so its id is never reused
    store = shared if shared is not None else units
    if id(built) not in store:
        store[id(built)] = (built, _Unit(built))
    return store[id(built)][1]


def _part_distance(node: Built, decl: PartDistance, a: Built, b: Built) -> CheckResult:
    """Each pair's smallest distance (0 when they touch or overlap) against
    `expected` ± `tol`; the measured value and location are the pair
    furthest from `expected`. A pair that touches must part under a shift of
    `slack` along the line of their origins, or along `slack_along` in b's
    own frame (`_parted_by_slack`), else it overlaps: at an expected 0mm
    (gears at zero backlash) a distance cannot tell a touch from a misphased
    tooth."""
    want, tol = decl.expected.value, decl.tol.value
    off, worst, units = [], None, {}
    axis = _node_axis(node)
    for x, y in _pairs(a, b):
        ux, uy = _unit(units, x), _unit(units, y)
        value, pairs = ux.distance(uy, axis=axis)
        value = 0.0 if value <= _EPS else value
        where = _midpoint(pairs)
        if value == 0.0 and not _parted_by_slack(ux, uy, None, None, decl.slack.value, _EPS, axis,
                                                 decl.slack_along):
            line = "their line of centres" if decl.slack_along is None else "the slack's direction"
            off.append(f"{x.part.path} and {y.part.path} touch or overlap, beyond a {decl.slack} shift along {line}")
        elif abs(value - want) > tol + _EPS:
            off.append(f"{x.part.path} and {y.part.path} are {value * mm} apart")
        if worst is None or abs(value - want) > abs(worst[0] - want):
            worst = (value, where)
    expected = f"{decl.expected} ± {decl.tol}"
    if off:
        return _result(node, decl, FAIL, f"{'; '.join(off)}; expected {expected}: {decl.fix}", worst[0] * mm,
                       expected, code=decl.code, location=worst[1])
    return _result(node, decl, PASS, f"{a.part.path} and {b.part.path} are {expected} apart", worst[0] * mm,
                   expected, location=worst[1])


def _parted_by_slack(ux: _Unit, uy: _Unit, tx: gp_Trsf | None, ty: gp_Trsf | None, slack: float,
                     clear: float, axis=None, along: tuple | None = None) -> bool:
    """Whether shifting `uy` by `slack` (mm), either way along the line from
    `ux`'s origin to its own (each moved by its motion; None: as placed),
    moves it more than `clear` from `ux`; with `along` (G2a), along that
    direction in `uy`'s own frame (as placed, then moved by its motion)
    instead: a rack's pitch-line normal, where the line between the origins
    runs along the rack. False with no slack, or when the origins coincide
    (no line)."""
    if along is not None:
        line = gp_Vec(*along)
        for trsf in (uy.built.placement, ty):
            if trsf is not None:
                line = line.Transformed(trsf)
    else:
        line = gp_Vec(ux.origin_at(tx), uy.origin_at(ty))
    if slack <= 0 or line.Magnitude() <= _EPS:
        return False
    line.Normalize()
    for sign in (1, -1):
        shift = gp_Trsf()
        shift.SetTranslation(line.Multiplied(sign * slack))
        if ux.distance(uy, tx, shift if ty is None else shift.Multiplied(ty), axis)[0] > clear:
            return True
    return False
