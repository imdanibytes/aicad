"""What joins an assembly's children (E1 spec §2, Task 4): screws (a `hole.clearance` Holes of one child coaxial with
a screw-taking Holes of another, within 0.2mm and parallel: a joint and its fastener), contacts (planar faces of two
children facing each other, coplanar within 0.01mm, their common area at least 0.5mm²: one-way, in compression), a
rod touching a bore (a cylindrical touch within 0.02mm), and `joint()`s (two children joined with neither). Found
pair by pair, boxes first, and memoised for one `run_checks` (`graph`): measured while planning, every pair of the
probe plotter's 56 children took 0.47s (94 pairs whose boxes touch: 68 screws, 63 contacts)."""
from contextvars import ContextVar
from dataclasses import dataclass, field

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepTools import BRepTools
from OCP.Bnd import Bnd_Box
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCP.TopAbs import TopAbs_OUT
from OCP.gp import gp_Pnt

from aicad.kernel.evaluate import Built
from aicad.kernel.faces import faces_of, plane_normal
from aicad.kernel.sections import props

COAXIAL = 0.2  # mm: a screw's two holes on one axis within this (screw_fits' own)
PARALLEL = 0.999  # their axes' cosine
FLUSH = 0.01  # mm: two planar faces this close are in contact
LEAST = 0.5  # mm²: the least common area a contact counts
TOUCH = 0.1  # mm: two bodies this close touch: a rod in a press bore (modelled 0.05mm clear), not a slide bore (0.2)
INTO = ("insert", "pilot", "nut_trap", "tapped", "clearance")  # a clearance into a clearance: a nut beyond


@dataclass(frozen=True)
class Screw:
    """One screw between children `a` (its head's: the clearance hole's) and `b` (the hole it is driven into): the
    into hole's mouth `point` (world) and the unit `axis` from a into b; the `screw` (a catalog `Bolt`), its `kind`
    (the into hole's purpose: insert, pilot, nut_trap, tapped; clearance: a nut beyond), `slot` (a side pocket), and
    the two `Holes` (`through`, `into`)."""

    a: str
    b: str
    point: tuple
    axis: tuple
    screw: object
    kind: str
    slot: bool
    through: object
    into: object


@dataclass(frozen=True)
class Contact:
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
    """Children `a` and `b` touching but not on facing planes (a rod pressed in a bore): the closest `point` and, for
    a cylinder, its unit `axis` (None: a point touch)."""

    a: str
    b: str
    point: tuple
    axis: tuple | None


@dataclass(frozen=True)
class Jointed:
    """Children `a` and `b` joined by a `joint()` with no screw, contact or touch: the anchor's `point` (world)."""

    a: str
    b: str
    point: tuple


def _box(shape, grow: float = 0.0) -> Bnd_Box:
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    if grow:
        box.Enlarge(grow)
    return box


def _vec(v) -> tuple:
    return (v.X(), v.Y(), v.Z())


def screws(a: Built, b: Built) -> list[Screw]:
    """Screws between `a` and `b`, either way round: each clearance hole of one coaxial with a screw-taking hole of
    the other (`hole_checks.hole_axes`, as placed)."""
    from aicad.kernel.hole_checks import _world, hole_axes

    out = []
    for x, y in ((a, b), (b, a)):
        for hx in x.part.features:
            sx = getattr(hx, "spec", None)
            if sx is None or sx.purpose != "clearance":
                continue
            heads = [_world(x, ax) for ax in hole_axes(x, hx)]
            for hy in y.part.features:
                sy = getattr(hy, "spec", None)
                if sy is None or sy.purpose not in INTO:
                    continue
                for ip, idr, _ in (_world(y, ax) for ax in hole_axes(y, hy)):
                    for tp, td, _ in heads:
                        if abs(float(np.dot(td, idr))) < PARALLEL:
                            continue
                        v = np.subtract(ip, tp)
                        off = np.linalg.norm(v - np.dot(v, td) * np.asarray(td))
                        if off <= COAXIAL:
                            item = sy.item.bolt if sy.purpose == "insert" else sy.item
                            out.append(Screw(x.part.name, y.part.name, tuple(ip), tuple(td), item, sy.purpose,
                                             bool(getattr(sy, "slot", None)), hx, hy))
    return out


def _planes(shape) -> list:
    out = []
    for f in faces_of(shape):
        if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane:
            out.append((f, np.asarray(plane_normal(f)), props(f)[1], _box(f, FLUSH * 2)))
    return out


def contacts(a: Built, b: Built) -> list[Contact]:
    """`a`'s and `b`'s planar faces that face each other flush, as `Contact`s (normal out of a)."""
    out = []
    pb = _planes(b.shape)
    for fa, na, ca, ba in _planes(a.shape):
        for fb, nb, cb, bb in pb:
            if na @ nb > -0.9999 or ba.IsOut(bb) or abs((cb - ca) @ na) > FLUSH:
                continue
            common = faces_of(BRepAlgoAPI_Common(fa, fb).Shape())
            if not common:
                continue
            parts = [props(c) for c in common]
            area = sum(p[0] for p in parts)
            if area < LEAST:
                continue
            centre = sum(p[0] * p[1] for p in parts) / area
            out.append(Contact(a.part.name, b.part.name, tuple(centre), tuple(na), float(area), tuple(common)))
    return out


def touch(a: Built, b: Built) -> Touch | None:
    """A touch between `a` and `b` that is not a planar contact: within `TOUCH`, on a cylinder (a rod in a press bore,
    a shaft in a pulley): its point and the cylinder's axis; else None (two parts meeting only along an edge or at a
    corner hold nothing)."""
    dist = BRepExtrema_DistShapeShape(a.shape, b.shape)
    if not dist.IsDone() or dist.NbSolution() < 1 or dist.Value() > TOUCH:
        return None
    p = dist.PointOnShape1(1)
    axis = None
    for shape in (a.shape, b.shape):
        for f in faces_of(shape):
            s = BRepAdaptor_Surface(f)
            if s.GetType() == GeomAbs_Cylinder:
                cyl = s.Cylinder()
                o, d = cyl.Axis().Location(), cyl.Axis().Direction()
                v = np.subtract(_vec(p), _vec(o))
                dv = np.asarray(_vec(d))
                if abs(np.linalg.norm(v - (v @ dv) * dv) - cyl.Radius()) <= TOUCH:
                    axis = tuple(dv)
                    break
        if axis is not None:
            break
    return Touch(a.part.name, b.part.name, _vec(p), axis) if axis is not None else None


def on_face(contact: Contact, point, axis, tol: float = 0.05) -> bool:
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


@dataclass
class Link:
    """What joins two children: its screws, contacts, touch (or None) and `joint()` (or None)."""

    screws: list
    contacts: list
    touch: Touch | None
    jointed: Jointed | None

    def __bool__(self) -> bool:
        return bool(self.screws or self.contacts or self.touch or self.jointed)


class Graph:
    """The children of an evaluated assembly `node` and what joins them, found pair by pair on demand (boxes first)
    and kept: `link(a, b)`, `neighbours(a)`."""

    def __init__(self, node: Built):
        self.node = node
        self.kids = {name: c for name, c in node.children.items()
                     if c.part.kind != "tool" and c.solids()}
        self.boxes = {name: _box(c.shape, TOUCH * 2) for name, c in self.kids.items()}
        self._links: dict = {}
        self._joints = _joined(node)

    def link(self, a: str, b: str) -> Link:
        key = tuple(sorted((a, b)))
        if key not in self._links:
            x, y = self.kids[key[0]], self.kids[key[1]]
            if self.boxes[key[0]].IsOut(self.boxes[key[1]]):
                found = Link([], [], None, None)
            else:
                sc, ct = screws(x, y), contacts(x, y)
                tc = None if (sc or ct) else touch(x, y)
                found = Link(sc, ct, tc, None)
            if not found and key in self._joints:
                found.jointed = Jointed(key[0], key[1], self._joints[key])
            self._links[key] = found
        return self._links[key]

    def neighbours(self, a: str) -> list[str]:
        return [b for b in self.kids if b != a and self.link(a, b)]


def _joined(node: Built) -> dict:
    """`(a, b)` (sorted names of two direct children) -> the anchor's world point, for each `joint()` recorded by
    `node`'s part between ports of two direct children."""
    from aicad.core.part import Port
    from aicad.kernel.evaluate import port_frame

    def child_of(part):
        while part is not None and part.__dict__.get("_owner") is not node.part:
            part = part.__dict__.get("_owner")
        return part.name if part is not None and part.name in node.children else None

    out = {}
    for j in node.part.joints:
        if not isinstance(j.anchor, Port) or not isinstance(j.moving, Port):
            continue
        a, b = child_of(j.anchor.owner), child_of(j.moving.owner)
        if a is None or b is None or a == b:
            continue
        try:
            point = tuple(port_frame(node, j.anchor).origin)
        except Exception:  # builtin-ok: a joint whose frame cannot be read joins nothing here; its own checks say why
            continue
        out[tuple(sorted((a, b)))] = point
    return out


_GRAPHS: ContextVar[dict | None] = ContextVar("aicad_structure_graphs", default=None)


def graph(node: Built) -> Graph:
    """`node`'s `Graph`, made once per `run_checks` (`kernel.measure` sets the store), else fresh."""
    store = _GRAPHS.get()
    if store is None:
        return Graph(node)
    if id(node) not in store:
        store[id(node)] = (node, Graph(node))
    return store[id(node)][1]
