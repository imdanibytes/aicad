"""What joins an assembly's children (E1 spec §2): screws (the holes of the children and their descendants
on one axis, within 0.2mm and parallel, read along it: a screw from a `hole.clearance` that starts a run of bores
(each within 0.5mm of the next), through any clearance plies, into the first screw-taking hole (an insert, a pilot, a
nut trap, a tapped hole) a stock screw reaches, or, through a run of clearance holes alone, a bolt with a nut
beyond), contacts (planar faces of two
children facing each other, within 0.01mm of coplanar, their common area at least 0.5mm²: one-way, in compression),
a rod in a bore (coaxial cylinders whose radii differ by at most 0.1mm: a press fit, kept beside any contact), and
`joint()`s (two children joined with none of these). Screws are found once for the assembly; the rest pair by pair,
boxes first, all memoised for one `run_checks` (`graph`): measured while planning, every pair of the probe plotter's
56 children took 0.30s (94 pairs whose boxes touch: 68 screws, 63 contacts)."""
from dataclasses import dataclass, field, replace

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_Transform
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepTools import BRepTools
from OCP.Bnd import Bnd_Box
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane
from OCP.TopAbs import TopAbs_OUT
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Pnt, gp_Trsf, gp_Vec

from aicad.catalog import Bolt
from aicad.kernel.common import moved_xyz
from aicad.kernel.nondestructive import nd_common
from aicad.errors import AicadError

from aicad.kernel.evaluate import Built
from aicad.kernel.faces import faces_of, plane_normal, vertices_of
from aicad.structure.kernel.sections_solved import _boundary, props
from aicad.kernel.units import uname, unit_of
from aicad.thread.spec import ThreadSpec
from aicad.traits import capable, has

# numeric tolerances (design choice: geometric tolerances, not sourced engineering data)
COAXIAL = 0.2  # mm: a screw's holes on one axis within this (screw_fits' own)
PARALLEL = 0.999  # their axes' cosine
SPAN_GAP = 0.5  # mm: one hole's bore ends this near where the next one's starts along the axis: one screw's way
FLUSH = 0.01  # mm: two planar faces this close are in contact
LEAST = 0.5  # mm²: the least common area a contact counts
TOUCH = 0.1  # mm: a rod and a bore whose radii differ by this at most touch: a press bore (modelled 0.05mm clear a
# side), not a slide bore (0.2)
SLIDE = 0.5  # mm: a rod and a bore whose radii differ by more than TOUCH and at most this slide: a slide bore (0.2 a
# side on FDM), not a clearance hole
AIR = 10.0  # mm: the most air a screw crosses between two plies (a tensioner's screw its slider's 7mm gap; a shelf
# 20mm over a base's insert is not screwed to it, though a stock screw would reach)
TAKES = ("insert", "pilot", "nut_trap", "tapped", "clinch_thread")  # hardware spec §5: a PEM nut's or standoff's  # the holes a screw is driven into (a clearance: a nut beyond)


@dataclass(frozen=True)
class ScrewConnection:
    """One screw between children `a` (its head's: the clearance hole's) and `b` (the hole it is driven into), any
    clearance plies between them clamped: the `point` (world) where it enters b's hole and the unit `axis` from a
    into b; the `screw` (a catalog `Bolt`), its `kind` (the into hole's purpose: insert, pilot, nut_trap, tapped;
    clearance: a nut beyond), `slot` (a side pocket), the two `Holes` (`through`, `into`), and the other children it
    `clamped` between (each `(name, the middle of its bore on the axis)`: its shank holds them too)."""

    a: str
    b: str
    point: tuple
    axis: tuple
    screw: object
    kind: str
    slot: bool
    through: object
    into: object
    clamped: tuple = ()


@dataclass(frozen=True)
class PlanarContact:
    """Children `a` and `b` touching on planar faces: the common faces' `centre` (world), the unit `normal` out of a
    into b, their common `area` (mm²), and the common `faces` (OCCT, world: what a screw's point is tested in)."""

    a: str
    b: str
    centre: tuple
    normal: tuple
    area: float
    faces: tuple = field(compare=False, repr=False)


@dataclass(frozen=True)
class Touch:
    """Children `a` and `b` held radially by a rod in a bore (a press fit): the `point` on the axis at the middle of
    their overlap and the unit `axis` (None: a point touch, not found today)."""

    a: str
    b: str
    point: tuple
    axis: tuple | None


@dataclass(frozen=True)
class Jointed:
    """Children `a` and `b` joined by a `joint()` with no screw, contact or touch: the anchor's `point` (world). R1
    or a T-nut in an extrusion's slot however placed (`how`, what `holds` says carries the load; `unknown`,
    why its capacity is not rated)."""

    a: str
    b: str
    point: tuple
    how: str = "a joint() alone"
    unknown: str = "no data for a press fit or glue"


SLOT_HOLD = ("a T-nut in its slot", "Misumi rates a bracket with its screws and T-nuts, not a T-nut's hold in its slot "
             "alone: a bracket's stiffness is tip_ok's (R2), its strength unrated")


def _in_slot(x: Built, y: Built) -> tuple | None:
    """(carry-over 11): where a T-nut sits in an extrusion's slot (the nut's box centre, world) when one of
    `x`, `y` is an `cnc.TNut` whose centre lies in the other, an `Extrusion`; else None. Its core is drawn
    0.2mm clear of the channel, so no contact finds it: its wings under the lip hold it, clamped by its screw."""
    if capable(x.part, "t-slot") and capable(y.part, "slot-clamp"):
        x, y = y, x
    if not (capable(x.part, "slot-clamp") and capable(y.part, "t-slot")):
        return None
    lo, hi = _box(x.shape).CornerMin(), _box(x.shape).CornerMax()
    centre = gp_Pnt((lo.X() + hi.X()) / 2, (lo.Y() + hi.Y()) / 2, (lo.Z() + hi.Z()) / 2)
    if _box(y.shape, TOUCH).IsOut(centre):
        return None
    return (centre.X(), centre.Y(), centre.Z())


def _box(shape, grow: float = 0.0) -> Bnd_Box:
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    if grow:
        box.Enlarge(grow)
    return box


def _vec(v) -> tuple:
    return (v.X(), v.Y(), v.Z())


@dataclass
class _Bore:
    """One hole of a child (or a descendant's): the child's `kid` name, the `holes`, the `mouth` and unit `d` into the
    material (world), and its bore's span along d from the mouth (`lo`, `hi`: the faces its feature cut round this
    hole, a nut's pocket and a counterbore included)."""

    kid: str
    holes: object
    mouth: np.ndarray
    d: np.ndarray
    lo: float
    hi: float
    slot: tuple | None = None  # a slotted clearance hole's (unit direction, half length), world

    @property
    def purpose(self) -> str:
        return self.holes.spec.purpose


def _leaves(kid: Built):
    """`kid` and its descendants that carry material (not tools)."""
    yield kid
    for c in kid.children.values():
        if c.part.kind != "tool":
            yield from _leaves(c)


def _round_faces(shape) -> list:
    """Cylinders and cones of `shape` (world): (a point on the axis, its unit direction, radius, the face's span
    along the axis from that point)."""
    out = []
    for f in faces_of(shape):
        s = BRepAdaptor_Surface(f)
        kind = s.GetType()
        if kind not in (GeomAbs_Cylinder, GeomAbs_Cone):
            continue
        u0, u1, v0, v1 = BRepTools.UVBounds_s(f)
        if kind == GeomAbs_Cylinder:
            g = s.Cylinder()
            scale, r = 1.0, g.Radius()
        else:
            g = s.Cone()
            scale, r = float(np.cos(g.SemiAngle())), g.RefRadius()
        ax = g.Axis()
        out.append((np.asarray(_vec(ax.Location())), np.asarray(_vec(ax.Direction())), r,
                    sorted((v0 * scale, v1 * scale))))
    return out


def _cut_span(points, mouth, d, reach: float) -> tuple[float, float] | None:
    """The span along `d` from `mouth` of the hole feature's face vertices within `reach` of this hole's axis (a
    pattern's other holes lie farther), with the mouth; None when there are none."""
    if not len(points):
        return None
    v = points - mouth
    along = v @ d
    near = np.linalg.norm(v - np.outer(along, d), axis=1) <= reach
    if not near.any():
        return None
    return min(0.0, float(along[near].min())), max(0.0, float(along[near].max()))


def _span(rounds, mouth, d) -> tuple[float, float]:
    """The bore's span along `d` from `mouth`: the coaxial round faces' spans joined, the run that starts at the
    mouth (0, 0 when none: a hole read by its mouth alone)."""
    pieces = []
    for o, a, _, (v0, v1) in rounds:
        cos = float(a @ d)
        if abs(cos) < PARALLEL:
            continue
        v = mouth - o
        if np.linalg.norm(v - (v @ a) * a) > COAXIAL:
            continue
        s0, s1 = sorted(((o - mouth) @ d + v0 * cos, (o - mouth) @ d + v1 * cos))
        pieces.append((float(s0), float(s1)))
    lo = hi = 0.0
    for s0, s1 in sorted(pieces):
        if s0 <= hi + 0.05 and s1 >= lo - 0.05:
            lo, hi = min(lo, s0), max(hi, s1)
    return lo, hi


def _bores(kids: dict) -> list[_Bore]:
    """Every screw hole (clearance or one a screw takes) of each child in `kids` (name -> Built) and its
    descendants, as placed."""
    from aicad.core.features import Holes
    from aicad.hole.kernel.hole_checks import _world, hole_axes, slot_world

    out = []
    for name, kid in kids.items():
        for leaf in _leaves(kid):
            # a Holes made from a hole spec only: a modelled Thread has a spec too, a ThreadSpec, with no purpose
            holes = [h for h in leaf.part.features
                     if isinstance(h, Holes) and h.spec is not None and h.spec.purpose in ("clearance", *TAKES)]
            if not holes or leaf.body is None:
                continue
            rounds = None
            table = leaf.body.table.faces
            for h in holes:
                points = np.array([_vec(BRep_Tool.Pnt_s(v)) for key, tags in table.items()
                                   if any(t.feature is h for t in tags) for v in vertices_of(key.face)])
                found = hole_axes(leaf, h)
                axes = [(np.asarray(m, float), np.asarray(d, float)) for m, d, _ in
                        (_world(leaf, ax) for ax in found)]
                slots = [slot_world(leaf, ax, h.spec) if getattr(h.spec, "slot_length", None) else None
                         for ax in found]
                for i, (mouth, d) in enumerate(axes):
                    others = [np.linalg.norm((m - mouth) - ((m - mouth) @ d) * d) for k, (m, _) in enumerate(axes)
                              if k != i]
                    reach = min(others) / 2 if others else np.inf
                    span = _cut_span(points, mouth, d, reach)
                    if span is None:  # no faces tagged: the coaxial cylinders and cones of its body
                        rounds = _round_faces(leaf.body.shape) if rounds is None else rounds
                        span = _span(rounds, mouth, d)
                    slot = slots[i]
                    out.append(_Bore(name, h, mouth, d, *span,
                                     None if slot is None else (np.asarray(slot[0], float), slot[1])))
    return out


def _apart(w: np.ndarray, *bores: _Bore) -> float:
    """How far two bores' axes lie apart, `w` their offset across them, a slotted bore's free length along its slot
    taken as on the axis (W3: its screw sits anywhere along it)."""
    for b in bores:
        if b.slot is not None:
            v, half = b.slot
            along = float(w @ v)
            w = w - max(-half, min(half, along)) * v  # the part of the offset the slot's free length takes
    return float(np.linalg.norm(w))


def _same_size(bolt: Bolt, bare: ThreadSpec) -> bool:
    """Whether catalog screw `bolt` fits the bare thread `bare` (its nominal diameter and pitch): the screw a
    clearance hole names, driven into a tap of that thread."""
    return abs(bolt.d.value - bare.d.value) <= 1e-9 and abs(bolt.pitch.value - bare.pitch.value) <= 1e-9


def _screw(head: _Bore, into: _Bore, e: np.ndarray, at: float, kind: str) -> ScrewConnection:
    """A screw from `head`'s part into `into`'s, along `e`, entering `into`'s bore at `at` along `e`."""
    spec = into.holes.spec
    item = spec.item.bolt if spec.purpose in ("insert", "clinch_thread") else spec.item
    if isinstance(item, ThreadSpec) and head.holes.spec is not None:  # a tap of a bare thread (hole.tapped(
        given = head.holes.spec.item  # thread.metric("M6"))): the screw is the clearance hole's, where it is that size
        if isinstance(given, Bolt) and _same_size(given, item):
            item = given
    point = into.mouth + (at - float(into.mouth @ e)) * e
    return ScrewConnection(head.kid, into.kid, tuple(float(x) for x in point), tuple(float(x) for x in e), item, kind,
                 bool(getattr(spec, "slot", None)), head.holes, into.holes)


def _clamped(plies: list, e: np.ndarray, on: _Bore, ends: set) -> tuple:
    """The children of `plies` (other than the screw's own two, `ends`) and the middle of each one's bore on the axis
    `e` through `on`'s mouth."""
    out: dict = {}
    for s0, s1, kid, _ in plies:
        if kid not in ends and kid not in out:
            out[kid] = tuple(float(x) for x in on.mouth + ((s0 + s1) / 2 - float(on.mouth @ e)) * e)
    return tuple(out.items())


def _reach(spec) -> float:
    """The least thread a screw engages in a hole of `spec` (mm): `hole.checks.min_engagement`."""
    from aicad.hole.checks import min_engagement

    return float(min_engagement(spec)[0].value)


def _longest(spec) -> float:
    """The longest stock screw (mm) that goes into a hole of `spec`: the longest of `hole.checks.stock_lengths` for its
    screw (a wood screw's to 76.2mm, a thread-forming screw's own), `STOCK_MM`'s 50mm when it names none."""
    from aicad.hole.checks import STOCK_MM, stock_lengths

    item = getattr(spec, "item", None)
    screw = getattr(item, "bolt", None) if spec.purpose in ("insert", "clinch_thread") else item
    own = stock_lengths(screw) if isinstance(getattr(screw, "name", None), str) else ()
    return float(max(own or STOCK_MM))


def _chained(bores: list[_Bore]) -> list[ScrewConnection]:
    """The screws of coaxial bores (see the module's docstring). On each axis the bores in order are plies (a child's
    bores that follow on, one ply); a run is plies each within `SPAN_GAP` of the next. Walking the axis each way, a
    clearance ply that starts a run is a head; the first ply after it that takes a screw is its into hole, when a
    stock screw (the longest of `hole.checks.stock_lengths` for the screw it takes: `_longest`) reaches from where its
    head bears (the ply's outer face, or its seat's floor: `hole.checks.bearing_depth`) through the gap to its least
    engagement there, across no more than `AIR` between any two plies (a tensioner's screw across its slide's gap;
    not a hole 20mm away). A run of clearance plies no screw went into is a bolt with a nut beyond."""
    from aicad.hole.checks import bearing_depth

    groups: list[list[_Bore]] = []
    for b in bores:
        for g in groups:
            r = g[0]
            v = b.mouth - r.mouth
            if abs(float(b.d @ r.d)) >= PARALLEL and _apart(v - (v @ r.d) * r.d, b, r) <= COAXIAL:
                g.append(b)
                break
        else:
            groups.append([b])
    out = []
    for g in groups:
        if len({b.kid for b in g}) < 2:
            continue
        e = g[0].d
        spans = []
        for b in g:
            t = float(b.mouth @ e)
            s0, s1 = (t + b.lo, t + b.hi) if b.d @ e > 0 else (t - b.hi, t - b.lo)
            spans.append([s0, s1, b])
        spans.sort(key=lambda x: (x[0], x[1]))
        plies: list[list] = []  # [start, end, kid, bores]
        for s0, s1, b in spans:
            if plies and plies[-1][2] == b.kid and s0 <= plies[-1][1] + SPAN_GAP:
                plies[-1][1] = max(plies[-1][1], s1)
                plies[-1][3].append(b)
            else:
                plies.append([s0, s1, b.kid, [b]])

        def takes(ply):
            return next((b for b in ply[3] if b.purpose in TAKES), None)

        used: set = set()
        for way in (+1, -1):
            order = plies if way > 0 else plies[::-1]
            head = None
            for i, ply in enumerate(order):
                prev = order[i - 1] if i else None
                starts = prev is None or (ply[0] - prev[1] if way > 0 else prev[0] - ply[1]) > SPAN_GAP
                hit = takes(ply)
                if hit is None:
                    if starts:
                        head = ply
                    continue
                if head is not None:
                    face = outer = head[0] if way > 0 else -head[1]
                    hb = head[3][-1] if way > 0 else head[3][0]
                    if float(hb.d @ e) * way > 0:  # its head bears on its seat's floor, not the ply's face (E1 final
                        # an M3x50 counterbored down a 47mm bridge was no screw, though screw_fits passed it)
                        outer += max(bearing_depth(hb.holes.spec), 0.0)
                    entry = ply[0] if way > 0 else -ply[1]
                    walk = order[order.index(head):i + 1]
                    air = max((q[0] - p[1] if way > 0 else p[0] - q[1]) for p, q in zip(walk, walk[1:]))
                    reach = entry - outer + _reach(hit.holes.spec)
                    if reach <= _longest(hit.holes.spec) + 1e-9 and air <= AIR + 1e-9:
                        between = order[order.index(head) + 1:i]
                        mids = _clamped(between, e, hb, {head[2], ply[2]})
                        if head[2] != ply[2]:
                            out.append(replace(_screw(hb, hit, e * way, entry, hit.purpose), clamped=mids))
                        else:  # a U clamping a part on one bolt: the bolt joins the U to each part it clamps
                            out += [_screw(hb, x[3][0], e * way, x[0] if way > 0 else -x[1], "clearance")
                                    for x in between if x[2] != head[2]]
                        used |= {id(x) for x in order if (face <= (x[0] if way > 0 else -x[1]) <= entry)}
                head = None
        # runs of clearance plies alone: a bolt and a nut beyond, its head at the end drilled from outside the run
        run: list = []
        for ply in plies + [None]:
            if ply is not None and run and ply[0] - run[-1][1] <= SPAN_GAP:
                run.append(ply)
                continue
            if len(run) >= 3 and not any(takes(p) or id(p) in used for p in run) and run[0][2] == run[-1][2]:
                # a U bolted through the part it clamps, a nut beyond: the bolt joins the U to each part between
                first = run[0][3][0]
                out += [_screw(first, x[3][0], e, x[0], "clearance") for x in run[1:-1] if x[2] != run[0][2]]
            elif len(run) >= 2 and not any(takes(p) or id(p) in used for p in run) and run[0][2] != run[-1][2]:
                first, last = run[0][3][0], run[-1][3][-1]
                inward = [k for k, b, way in ((0, first, +1), (-1, last, -1)) if float(b.d @ e) * way > 0]
                k = inward[0] if len(inward) == 1 else min((0, -1), key=lambda i: run[i][2])
                mids = _clamped(run[1:-1], e, first, {run[0][2], run[-1][2]})
                if k == 0:
                    out.append(replace(_screw(first, run[-1][3][0], e, run[-1][0], "clearance"), clamped=mids))
                else:
                    out.append(replace(_screw(last, run[0][3][-1], -e, -run[0][1], "clearance"), clamped=mids))
            run = [ply] if ply is not None else []
    return out


def screws(a: Built, b: Built) -> list[ScrewConnection]:
    """Screws between `a` and `b` (and their descendants), either way round (named by their parts)."""
    na, nb = uname(a), uname(b)
    return [s for s in _chained(_bores({na: a, nb: b})) if {s.a, s.b} == {na, nb}]


def _planes(shape) -> list:
    out = []
    for f in faces_of(shape):
        if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane:
            out.append((f, np.asarray(plane_normal(f)), props(f)[1], _box(f, FLUSH * 2)))
    return out


def _direction(v, trsf) -> tuple:
    q = gp_Vec(*v).Transformed(trsf)
    return (q.X(), q.Y(), q.Z())


class _PlaneTable:
    """`_planes` of a shape and its faces' normals, centres and boxes as arrays: `contacts` finds the pairs of faces
    that may be flush at once (the Lego example: a baseplate of a thousand stud tops against each brick on it), then
    reads those pairs as the double loop reads them."""

    def __init__(self, shape):
        self.planes = _planes(shape)
        self.n = np.array([p[1] for p in self.planes], dtype=float).reshape(-1, 3)
        self.c = np.array([p[2] for p in self.planes], dtype=float).reshape(-1, 3)
        boxes = [p[3] for p in self.planes]
        self.void = any(b.IsVoid() for b in boxes)
        if not self.void:
            lo, hi = [b.CornerMin() for b in boxes], [b.CornerMax() for b in boxes]
            self.lo = np.array([[q.X(), q.Y(), q.Z()] for q in lo]).reshape(-1, 3)
            self.hi = np.array([[q.X(), q.Y(), q.Z()] for q in hi]).reshape(-1, 3)


_SLACK = 1e-6  # mm: the array prefilter keeps pairs this near its tests' edges, which the double loop's own reads settle


def _candidates(ta: _PlaneTable, tb: _PlaneTable):
    """The `(i, j)` pairs of `ta`'s and `tb`'s faces that may be flush, in the double loop's order (a superset of the
    pairs `contacts` keeps: each is read again exactly)."""
    if not ta.planes or not tb.planes:
        return []
    if ta.void or tb.void:
        return [(i, j) for i in range(len(ta.planes)) for j in range(len(tb.planes))]
    keep = ta.n @ tb.n.T <= -0.9999 + _SLACK
    gap = np.einsum("ijk,ik->ij", tb.c[None, :, :] - ta.c[:, None, :], ta.n)
    keep &= np.abs(gap) <= FLUSH + _SLACK
    keep &= np.all(ta.lo[:, None, :] <= tb.hi[None, :, :] + _SLACK, axis=2)
    keep &= np.all(tb.lo[None, :, :] <= ta.hi[:, None, :] + _SLACK, axis=2)
    return zip(*(map(int, x) for x in np.nonzero(keep)))


def contacts(a: Built, b: Built, tables: tuple | None = None) -> list[PlanarContact]:
    """`a`'s and `b`'s planar faces that face each other flush, as `PlanarContact`s (normal out of a). `tables`: their
    `_PlaneTable`s, made once by a caller that reads a part against many (`Graph`)."""
    out = []
    ta, tb = tables if tables is not None else (_PlaneTable(a.shape), _PlaneTable(b.shape))
    for i, j in _candidates(ta, tb):
        (fa, na, ca, ba), (fb, nb, cb, bb) = ta.planes[i], tb.planes[j]
        gap = float((cb - ca) @ na)
        if na @ nb > -0.9999 or ba.IsOut(bb) or abs(gap) > FLUSH:
            continue
        if abs(gap) > 1e-9:  # within FLUSH, not coplanar: b's face carried onto a's plane (Common needs it)
            shift = gp_Trsf()
            shift.SetTranslation(gp_Vec(*(-gap * na)))
            fb = BRepBuilderAPI_Transform(fb, shift, True).Shape()
        common = faces_of(nd_common(fa, fb).Shape())
        if not common:
            continue
        parts = [props(c) for c in common]
        area = sum(p[0] for p in parts)
        if area < LEAST:
            continue
        centre = sum(p[0] * p[1] for p in parts) / area
        out.append(PlanarContact(uname(a), uname(b), tuple(centre), tuple(na), float(area), tuple(common)))
    return out


def touch(a: Built, b: Built) -> Touch | None:
    """A rod in a bore between `a` and `b` (a press fit, a shaft in a pulley): a cylinder of each on one axis
    (parallel, within `TOUCH`), their radii within `TOUCH`, overlapping along it by more than `TOUCH`: the middle of
    the longest overlap on the axis and the axis; else None (a slide bore, or parts meeting on a plane, an edge or a
    corner, hold nothing radially)."""
    best = _coaxial(a, b, TOUCH)
    if best is None:
        return None
    return Touch(uname(a), uname(b), tuple(float(x) for x in best[1]), tuple(float(x) for x in best[2]))


@dataclass(frozen=True)
class Slid:
    """A sliding joint between children `a` and `b` (A1 spec §5): a rod in a slide bore, or a linear bearing on its
    rod. It holds force and moment across its `axis` and nothing along it or about it; `point` the middle of the
    overlap, `length` the overlap along the axis (mm), `d` the rod's diameter (mm), `bearing` the linear bearing's
    name when one carries it (else ""), `spec` its catalogue name (`LM8UU`)."""

    a: str
    b: str
    point: tuple
    axis: tuple
    length: float
    d: float
    bearing: str = ""
    spec: str = ""


def _rides(a: Built, b: Built) -> bool:
    """A linear bearing and a rod, either way round: the bearing slides along it (A1 spec §5)."""
    return ((capable(a.part, "rod-runner") and capable(b.part, "guide-rod"))
            or (capable(b.part, "rod-runner") and capable(a.part, "guide-rod")))


def _slid(a: Built, b: Built, t: Touch) -> Slid:
    """A linear bearing's touch on its rod as the sliding joint it is: its length the bearing's, its d the rod's."""
    bearing = a if capable(a.part, "rod-runner") else b
    spec = bearing.part.spec
    return Slid(t.a, t.b, t.point, t.axis, spec.length.value, spec.bore.value, uname(bearing), spec.name)


def sliding(a: Built, b: Built) -> list[Slid]:
    """The sliding joints between `a` and `b` (A1 spec §5), one per bore (empty: none): a rod in a slide bore, coaxial
    cylinders whose radii differ by more than `TOUCH` and at most `SLIDE` (a press bore touches, `touch`)."""
    return [] if touch(a, b) is not None else _slides(a, b)


def _slides(a: Built, b: Built) -> list[Slid]:
    """`sliding` once `touch` found none: each overlap of a cylinder of `a` and one of `b` on one axis, within
    `SLIDE`, its own joint (two bosses bored for one rod, 40mm apart, hold its moment as a couple: the Task 8 review's
    I2), the overlaps on one line along it merged (a bore's two half faces are one bore)."""
    found = sorted(_overlaps(a, b, SLIDE), key=lambda o: float(o[2] @ o[3]) + o[0])  # by where each starts
    runs: list = []  # [lo, hi, a point on the axis, the axis, r]
    for lo, hi, on, axis, r, *_ in found:
        for run in runs:
            v = on - run[2]
            if abs(float(axis @ run[3])) >= PARALLEL and np.linalg.norm(v - (v @ run[3]) * run[3]) <= TOUCH:
                s = float(v @ run[3])  # this overlap along the run's axis
                lo2, hi2 = sorted((s + lo * float(axis @ run[3]), s + hi * float(axis @ run[3])))
                if lo2 <= run[1] + TOUCH and hi2 >= run[0] - TOUCH:
                    run[0], run[1], run[4] = min(run[0], lo2), max(run[1], hi2), min(run[4], r)
                    break
        else:
            runs.append([lo, hi, on, axis, r])
    return [Slid(uname(a), uname(b), tuple(float(x) for x in run[2] + (run[0] + run[1]) / 2 * run[3]),
                 tuple(float(x) for x in run[3]), float(run[1] - run[0]), 2 * float(run[4])) for run in runs]


def _coaxial(a: Built, b: Built, tol: float):
    """The longest overlap of a cylinder of `a` and one of `b` on one axis (parallel, within `TOUCH`), their radii
    within `tol`: `(its length, its middle on the axis, the axis, the smaller radius)`, else None."""
    best = None
    for lo, hi, oa, da, r, *_ in _overlaps(a, b, tol):
        if best is None or hi - lo > best[0]:
            best = (hi - lo, oa + (lo + hi) / 2 * da, da, r)
    return best


def _overlaps(a: Built, b: Built, tol: float) -> list:
    """Every overlap longer than `TOUCH` of a cylinder of `a` and one of `b` on one axis (parallel, within `TOUCH`),
    their radii within `tol`: `(lo, hi, a's axis origin, its direction, the smaller radius, a's radius, b's radius)`, lo
    and hi along it. The shared reading of two parts' rounds (a relation's, `kernel.related`)."""
    out = []
    rb = [r for r in _round_faces(b.shape)]
    for oa, da, ra, (a0, a1) in _round_faces(a.shape):
        for ob, db, r2, (b0, b1) in rb:
            cos = float(da @ db)
            if abs(cos) < PARALLEL or abs(ra - r2) > tol:
                continue
            v = ob - oa
            if np.linalg.norm(v - (v @ da) * da) > TOUCH:
                continue
            t = float(v @ da)  # b's span along a's axis
            c0, c1 = sorted((t + b0 * cos, t + b1 * cos))
            lo, hi = max(a0, c0), min(a1, c1)
            if hi - lo > TOUCH:
                out.append((lo, hi, oa, da, min(ra, r2), ra, r2))
    return out


def on_face(contact: PlanarContact, point, axis, tol: float = 0.05) -> bool:
    """Whether a screw at `point` along `axis` passes through `contact`'s common area: the patch square to the screw,
    the point carried along the axis onto its plane inside it (its holes filled: the screw passes through one)."""
    n = np.asarray(contact.normal, float)
    a = np.asarray(axis, float)
    if abs(float(n @ a)) < 0.9:
        return False
    p = np.asarray(point, float)
    p = p - a * float((p - np.asarray(contact.centre)) @ n) / float(a @ n)
    for f in contact.faces:
        filled = BRepBuilderAPI_MakeFace(BRepTools.OuterWire_s(f), True).Face()
        if BRepClass_FaceClassifier(filled, gp_Pnt(*p), tol).State() != TopAbs_OUT:
            return True
    return False


def corners(contact: PlanarContact) -> list[tuple]:
    """Where a contact patch bears when it tips (E1 Fix B): its outline's points farthest along eight directions in its
    plane, every 45° (each turned 0.01 rad so a straight side gives its corner): a rectangle's corners, a disc's
    eight points, an L's outer corners; one apart from another by `FLUSH` at least."""
    n = np.asarray(contact.normal, float)
    a = np.cross(n, (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0))
    a /= np.linalg.norm(a)
    b = np.cross(n, a)
    pts = np.array([p for f in contact.faces for p in _boundary(f)], float)
    out: list = []
    for k in range(8):
        t = k * np.pi / 4 + 0.01
        p = pts[int(np.argmax(pts @ (np.cos(t) * a + np.sin(t) * b)))]
        if all(np.linalg.norm(p - q) > FLUSH for q in out):
            out.append(p)
    return [tuple(float(x) for x in p) for p in out]


@dataclass
class Link:
    """What joins two children: its screws, contacts, touch (or None), `joint()` (or None) and sliding joints."""

    screws: list
    contacts: list
    touch: Touch | None
    jointed: Jointed | None
    slides: list = field(default_factory=list)  # A1: its sliding joints (`Slid`)

    def __bool__(self) -> bool:
        return bool(self.screws or self.contacts or self.touch or self.jointed or self.slides)


class Graph:
    """The children of an evaluated assembly `node` and what joins them, found pair by pair on demand (boxes first)
    and kept: `link(a, b)`, `neighbours(a)`. A cable is none of them (W1): it carries no load between parts."""

    def __init__(self, node: Built):
        self.node = node
        from aicad.cables.kernel.solve import is_wiring

        # W1: a cable joins nothing (its end cap on a port's face would read as a contact in compression); W2: nor a
        # clip (it carries no load between parts, and its mount is cut for it)
        self.kids = {name: c for name, c in node.children.items()
                     if c.part.kind != "tool" and c.solids() and not is_wiring(c.part) and not has(c.part, "clip")}
        self.boxes = {name: _box(c.shape, TOUCH * 2) for name, c in self.kids.items()}
        self._links: dict = {}
        self._tables: dict = {}  # each child's `_PlaneTable`, made once (`contacts`)
        self._sorted: tuple | None = None
        self._placed = None  # `measure.PlacedPairs` of the contacts read, made on first use
        self._joints = _joined(node)
        self._screws: list | None = None
        self._related: dict | None = None  # W1: the relations between two children, by their sorted names

    @property
    def all_screws(self) -> list[ScrewConnection]:
        """Every screw between the children, found once (a screw through a stack joins plies whose boxes are apart)."""
        if self._screws is None:
            self._screws = _chained(_bores(self.kids))
        return self._screws

    def link(self, a: str, b: str) -> Link:
        """What joins children `a` and `b` (nothing for a name that is not a child: a tool, a part with no
        solids)."""
        key = tuple(sorted((a, b)))
        if key[0] not in self.kids or key[1] not in self.kids:
            return Link([], [], None, None)
        if key not in self._links:
            x, y = self.kids[key[0]], self.kids[key[1]]
            sc = [s for s in self.all_screws if {s.a, s.b} == set(key)]
            slot = None
            if self.boxes[key[0]].IsOut(self.boxes[key[1]]):
                found = Link(sc, [], None, None)
            else:
                t = touch(x, y)
                found = Link(sc, self._contacts(key), t, None, [] if t is not None else _slides(x, y))
                if found.touch is not None and _rides(x, y):  # a linear bearing on its rod slides along it
                    found.touch, found.slides = None, [_slid(x, y, found.touch)]
                slot = _in_slot(x, y)
            if not found and slot is not None:  # a T-nut in its slot, by joint() or .at()
                found.jointed = Jointed(key[0], key[1], self._joints.get(key, slot), *SLOT_HOLD)
            elif not found and key in self._joints:
                found.jointed = Jointed(key[0], key[1], self._joints[key])
            self._links[key] = found
        return self._links[key]

    def _contacts(self, key: tuple) -> list[PlanarContact]:
        """`contacts` of children `key`, read once for each pair of bodies in one relative place (`PlacedPairs`: a
        1 x 4 brick on another two studs on, the Lego example's hundreds) and carried to where the pair stands."""
        from aicad.kernel.measure import PlacedPairs

        if self._placed is None:
            self._placed = PlacedPairs()
        x, y = self.kids[key[0]], self.kids[key[1]]
        bodies = [c.body.shape if not c.children and c.body is not None else None for c in (x, y)]
        place = None if None in bodies else self._placed.key(*bodies)
        if place is None:
            return contacts(x, y, (self._table(key[0]), self._table(key[1])))
        at = bodies[0].Location().Transformation()
        if place not in self._placed.values:  # kept in x's own axes
            back = at.Inverted()
            loc = TopLoc_Location(back)
            self._placed.values[place] = [
                (moved_xyz(c.centre, back), _direction(c.normal, back), c.area,
                 tuple(TopoDS.Face(f.Moved(loc)) for f in c.faces))
                for c in contacts(x, y, (self._table(key[0]), self._table(key[1])))]
        loc = TopLoc_Location(at)
        return [PlanarContact(uname(x), uname(y), moved_xyz(centre, at), _direction(normal, at), area,
                        tuple(TopoDS.Face(f.Moved(loc)) for f in faces))
                for centre, normal, area, faces in self._placed.values[place]]

    def sorted_boxes(self) -> tuple:
        """`(names, boxes, arrays)`: the children sorted, their boxes and `boxes.bnd_arrays` of them, made once."""
        if self._sorted is None:
            from aicad.kernel.boxes import bnd_arrays

            names = sorted(self.kids)
            boxes = [self.boxes[n] for n in names]
            self._sorted = (names, boxes, bnd_arrays(boxes))
        return self._sorted

    def _table(self, name: str) -> _PlaneTable:
        if name not in self._tables:
            self._tables[name] = _PlaneTable(self.kids[name].shape)
        return self._tables[name]

    def joined(self, a: str, b: str) -> bool:
        """Whether a `joint()` joins children `a` and `b`, whatever their link reads it as (faces that touch: a
        contact)."""
        return tuple(sorted((a, b))) in self._joints

    def related(self, a: str, b: str) -> list:
        """W1 (relations spec §5.4): the relations of the tree between children `a` and `b`
        (`kernel.related.relations`, of the node as evaluated: each end's part one child or below it), each
        `(Related, flipped)`, `flipped` True where `a` holds the relation's end b; read once per graph."""
        if self._related is None:
            from aicad.kernel.related import relations

            self._related = {}
            for r in relations(self.node.whole or self.node):
                ka, kb = unit_of(self.node, r.a), unit_of(self.node, r.b)
                if ka is None or kb is None or ka == kb or ka not in self.kids or kb not in self.kids:
                    continue
                key = tuple(sorted((ka, kb)))
                self._related.setdefault(key, []).append((r, ka != key[0]))
        key = tuple(sorted((a, b)))
        got = self._related.get(key, ())
        return list(got) if a == key[0] else [(r, not flipped) for r, flipped in got]

    def related_to(self, a: str) -> list:
        """The children related to child `a` (`related`), sorted."""
        self.related(a, a)
        return sorted({k[1] if k[0] == a else k[0] for k in self._related if a in k})

    def joins(self, a: str, b: str) -> list:
        """The relations between children `a` and `b` (`related`) of a joined kind (`RelationKind.joined`: pressed,
        screwed, glued, a kit's): a build order's join, its step's verb from the kind."""
        from aicad.core.relations import KINDS

        return [(r, f) for r, f in self.related(a, b) if KINDS.get(r.kind) is not None and KINDS[r.kind].joined]

    def neighbours(self, a: str) -> list[str]:
        return [b for b in self.kids if b != a and self.link(a, b)]


def service_temp(g: Graph, name: str, part, profile) -> tuple[float, str]:
    """E1's service temperature of `part`, the child `name` of `g`'s node: `(°C, why)`, why "declared" (its own
    `service_temp`, or an ancestor's), "stepper" (it touches a stepper's case: 50°C, the middle of the research's
    40-60°C, assumed) or "room" (the profile's 25°C). One rule for `holds`' members and W2's clip hosts (Decision 20);
    each caller words its why. Read as the `temperature` facet (analysis layer spec §2.6): by default the part's
    `service_temp`; a solved temperature counts as declared."""
    from aicad.analysis.kernel.backbone_reader import part_temperature
    from aicad.structure import data as d

    value, origin = part_temperature(part, profile)
    if origin != "project":
        return value, "declared"
    if name in g.kids and any(has(g.kids[nb].part, "motor") for nb in g.neighbours(name)):
        return d.STEPPER_TEMP, "stepper"
    return value, "room"


def _joined(node: Built) -> dict:
    """`(a, b)` (sorted names of two direct children) -> the anchor's world point, for each `joint()` recorded by
    `node`'s part between ports of two direct children."""
    from aicad.core.part import Port
    from aicad.kernel.evaluate import port_frame

    def child_of(part):
        return unit_of(node, part)

    out = {}
    for j in (j for part in _assemblies(node) for j in part.joints):
        if not isinstance(j.anchor, Port) or not isinstance(j.moving, Port):
            continue
        a, b = child_of(j.anchor.owner), child_of(j.moving.owner)
        if a is None or b is None or a == b:
            continue
        try:
            point = tuple(port_frame(node, j.anchor).origin)
        except AicadError:  # a joint whose frame cannot be read joins nothing here; its own checks say why
            continue
        out[tuple(sorted((a, b)))] = point
    return out


def _assemblies(node: Built) -> list:
    """The parts whose joints join `node`'s children: its own, and in a flat view (A1) the sub-assemblies its
    units came from."""
    out, seen = [node.part], {id(node.part)}
    for b in node.children.values():
        p = b.part.__dict__.get("_owner")
        while p is not None and p is not node.part and id(p) not in seen:
            seen.add(id(p))
            out.append(p)
            p = p.__dict__.get("_owner")
    return out


def graph(node: Built) -> Graph:
    """`node`'s `Graph`, made once per check run (`CheckRun.graphs`), else fresh."""
    from aicad.check_run import memo

    store = memo("graphs")
    if store is None:
        return Graph(node)
    if id(node) not in store:
        store[id(node)] = (node, Graph(node))
    return store[id(node)][1]
