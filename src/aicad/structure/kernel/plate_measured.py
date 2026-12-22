"""R3 (spec §1, plan Task 4): a plate on `tip_ok`'s loop as a Ritz superelement. The kernel's half of
`aicad.structure.plates`: the plate's mid-plane, domain and thickness read from the B-rep, its patches from what the
loop attaches to it (the connection graph's screws), its condensed stiffness at both band ends kept in the solve store,
and its place in the frame (`PlateMember`: a node at each attach point, one `Super` over the nodes whose patches
differ, the rest riding on them by rigid arms).

**The gate** (`gate`): a part is a plate when its two largest planar faces face away from each other and cover at
least `COVER` of its planar area, and its volume over its outline's area times their distance (its nominal thickness)
is at most `RATIO`. The foot brackets (angles: the study's 1.72) fail it, and so does a printed part (its walls over a
core are no uniform plate), each keeping R2's band with its reason.

**The domain** (the plate feasibility study's `from_solid`): the mid-plane between those two faces, the solid
triangulated (`BRepMesh_IncrementalMesh` at `DEFLECTION`, on a copy: the part's own mesh stays as it is) and its
boundary triangles facing away from the largest face projected onto it (a pocket's floor and a boss's top are the
domain there, through-holes are its holes), each column once (`_domain`: over a void inside the plate, a hole drilled in
from its edge, two such layers lie one over the other). The thickness at a point is the solid's chord along the normal,
the lengths its line runs inside (pockets, bosses and inner voids; `structure.plates` caps it at 2·t).

**The patches** (spec §1 "Its attachments"), one a distinct attach point, by what attaches there (`PlateAttachment`):
- a screw group's joint: its screws (kind "screws": rigid at its screw centres at the stiff end when three or more
  are off one line, the stiff end's coupling, not a proven bound: a clamped washer and its contact may be stiffer,
  said in the term's words; a group of one or two mean over washer rings, `structure.plates`);
- a carriage's plate: the carriage's screws into it, mean; a rail's holder at a pose: the rail's screws within
  `RAIL_NEAR` of the carriage there in the plate's plane (at least the nearest `RAIL_MIN`), mean;
- a drive's holder: its fixed support's or its nut's screws into it, mean;
- the tip's point, a press fit's, a sliding joint's or a `joint()`'s: a footprint (`FOOTPRINT`, assumed), mean: a
  ring of points round the point's foot on the plate and the foot itself, those on the plate; where the foot falls in
  a bore, the ring grows (doubling, to a quarter of the plate's span) until three points off one line hold.
A screw point further off the plate than `structure.plates`' reach is left out of its patch (a group's screw into
another part's face); a patch left with none takes the footprint at its node's foot. Nodes whose patches are the very
same points (a drive's nut seen at each pose, a carriage's plate at each) ride on the first by a rigid arm.

**The band**: the stiff end `structure.plates.condense(..., "stiff")`, the soft end `"soft"`, the centre the middle of
their compliance (`compliance_mean`, R2's members' rule) on the motions that strain it; the outer bounds the stiff ("rigid") and soft ("pinned") ends. Both ends are stored (`solve_store`, `plates/`) under a
key over the plate's geometry (its frame, its domain's and its facing triangles, its thickness), its patches, E, ν,
`structure.plates.DEGREE` and `VERSION`: a rebuild reads them back, never condensing again."""
import math
from dataclasses import dataclass, field

import numpy as np

from aicad.structure import plates as sp

DEFLECTION = 0.5  # mm: the domain's mesh (the study's; its fixtures agreed with the tensor rectangle to every digit)
ANGULAR = 0.5  # rad: the mesh's angular deflection (the study's)
COVER = 0.8  # the two largest planar faces' share of the planar area (spec §1's gate)
RATIO = 1.2  # volume over (outline area x nominal thickness) at most this (spec §1's gate; the study's angle 1.72)
ANTI = 0.999  # two faces face away from each other when their normals' dot is under -this
FOOTPRINT = 8.0  # mm: a point's footprint radius on the plate (assumed: the study's disc of 8mm round a node's foot)
RAIL_NEAR = 45.0  # mm: a rail's screws this near a carriage's place in the plate's plane hold it there (the study's)
RAIL_MIN = 4  # at least this many of the rail's screws, the nearest (the study's)
OVERLAP = 1e-6  # triangles sharing more than this of their area lie one over the other (less: the mesh's rounding)
SAME = 1e-6  # mm: attach points this near are one point (the members' rule)
SPREAD = 0.01  # the couplings' Ks differing by over this (relative, Jacobi-scaled) make the term uncertain (spec)


def _version() -> str:
    """The store's version: a hash of this module's source and `structure.plates`', whole, so a change to anything a K
    is made by reads none of the old ones back (a list of the functions that count goes stale)."""
    import hashlib
    from pathlib import Path

    text = b"".join(Path(f).read_bytes() for f in (sp.__file__, __file__))
    return "aicad.structure.kernel.plate_measured 3: " + hashlib.sha256(text).hexdigest()[:20]


VERSION = _version()
spent = {"condensations": 0, "seconds": 0.0, "cpu": 0.0}  # this process's condensations (store misses), wall and CPU


class KernelPlateError(sp.PlateError):
    """A part the superelement can't model: R2's band stands, with these words (`structure.plates.PlateError`'s, or
    the kernel's own: the gate, a printed part)."""


@dataclass(frozen=True, eq=False)
class PlateAttachment:
    """What attaches to a plate at a point: `kind` "joint" (a screw group: rigid at its screws at the stiff end when
    it can be), "screws" (a carriage's, a drive's support's or nut's: their mean), "rail" (a rail's screws, the ones
    near the point), or "point" (a footprint); `screws` the connection graph's `Screw`s; `what` in words."""

    kind: str
    screws: tuple = ()
    what: str = ""


@dataclass(eq=False)
class PlateGeometry:
    """A gated plate: its mid-plane frame (`origin`, `e1`, `e2`, `normal`, world), nominal thickness `t`, its domain
    `up` (k, 3, 2) in plate coordinates, the boundary triangles that face along the normal either way `facing` (m, 3, 3,
    plate coordinates) and their `signs`, its outline's `area`, its `volume`, the gate's `cover` and `ratio`, its
    outline's `size` (long, short side) and `holes` (through-holes)."""

    origin: np.ndarray
    e1: np.ndarray
    e2: np.ndarray
    normal: np.ndarray
    t: float
    up: np.ndarray
    facing: np.ndarray
    signs: np.ndarray
    area: float
    volume: float
    cover: float
    ratio: float
    size: tuple
    holes: int

    def local(self, p) -> np.ndarray:
        """A world point in plate coordinates (x along e1, y along e2, z off the mid-plane)."""
        return np.array([self.e1, self.e2, self.normal]) @ (np.asarray(p, float) - self.origin)

    def chord(self, x, y) -> np.ndarray:
        """The solid's thickness along the normal at plate coordinates (x, y): the lengths each point's line runs
        inside it, between the facing triangles it crosses (`signs`: an exit +, an entry −). Between two crossings in
        a row the line is outside only from an exit to an entry, so a line through an edge two triangles share, or
        down a pocket's wall, which crosses one surface twice, reads what the lines beside it do."""
        x, y = np.asarray(x, float).ravel(), np.asarray(y, float).ravel()
        at, heights, ways = [np.zeros(0, int)], [np.zeros(0)], [np.zeros(0)]
        order = np.argsort(x)
        xs = x[order]
        for T, sg in zip(self.facing, self.signs):
            lo, hi = np.searchsorted(xs, [T[:, 0].min() - 1e-9, T[:, 0].max() + 1e-9])
            if hi <= lo:
                continue
            idx = order[lo:hi]
            py = y[idx]
            idx = idx[(py >= T[:, 1].min() - 1e-9) & (py <= T[:, 1].max() + 1e-9)]
            if not idx.size:
                continue
            a, b, c = T
            d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(d) < 1e-14:
                continue
            X, Y = x[idx], y[idx]
            l1 = ((b[1] - c[1]) * (X - c[0]) + (c[0] - b[0]) * (Y - c[1])) / d
            l2 = ((c[1] - a[1]) * (X - c[0]) + (a[0] - c[0]) * (Y - c[1])) / d
            l3 = 1 - l1 - l2
            hit = (l1 > -1e-12) & (l2 > -1e-12) & (l3 > -1e-12)
            at.append(idx[hit])
            heights.append((l1 * a[2] + l2 * b[2] + l3 * c[2])[hit])
            ways.append(np.full(int(hit.sum()), sg))
        at, z, way = np.concatenate(at), np.concatenate(heights), np.concatenate(ways)
        order = np.lexsort((z, at))
        at, z, way = at[order], z[order], way[order]
        inside = (at[1:] == at[:-1]) & ~((way[:-1] > 0) & (way[1:] < 0))
        return np.bincount(at[1:][inside], weights=(z[1:] - z[:-1])[inside], minlength=x.size)

    def plate(self, e: float, nu: float) -> sp.Plate:
        return sp.Plate(self.origin, self.e1, self.e2, self.up, self.t, e, nu, thickness_at=self.chord)

    def fingerprint(self) -> list:
        """What the condensed K depends on in the geometry, as bytes (the store's key)."""
        r = lambda a, d=6: np.ascontiguousarray(np.round(np.asarray(a, float), d) + 0.0).tobytes()
        return [r(self.origin, 9), r(self.e1, 12), r(self.e2, 12), r(self.up), r(self.facing), r(self.signs),
                r(self.t, 9)]

    def words(self) -> str:
        holes = "no holes" if not self.holes else "1 hole" if self.holes == 1 else f"{self.holes} holes"
        return f"a {self.size[0]:.0f} x {self.size[1]:.0f} x {self.t:.3g}mm outline with {holes}"


def _planes(shape) -> list:
    """`(area, outward normal, a point)` for each planar face."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface

    from aicad.kernel.faces import area, faces_of, is_planar, plane_normal

    out = []
    for f in faces_of(shape):
        if not is_planar(f):
            continue
        o = BRepAdaptor_Surface(f).Plane().Location()
        out.append((area(f), np.asarray(plane_normal(f), float), np.array((o.X(), o.Y(), o.Z())), f))
    return out


def _triangles(shape) -> np.ndarray:
    """Every boundary triangle of the solid (k, 3, 3), world, outward (a copy meshed at `DEFLECTION`)."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.TopLoc import TopLoc_Location

    from aicad.kernel.faces import faces_of

    shape = BRepBuilderAPI_Copy(shape, True, False).Shape()
    BRepMesh_IncrementalMesh(shape, DEFLECTION, False, ANGULAR, True)
    out = []
    for f in faces_of(shape):
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(f, loc)
        if tri is None:
            continue
        tr = loc.Transformation()
        nodes = np.array([(p.X(), p.Y(), p.Z()) for p in (tri.Node(i).Transformed(tr)
                                                          for i in range(1, tri.NbNodes() + 1))])
        idx = np.array([tri.Triangle(i).Get() for i in range(1, tri.NbTriangles() + 1)]) - 1
        if f.Orientation() == TopAbs_REVERSED:
            idx = idx[:, [0, 2, 1]]
        out.append(nodes[idx])
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


def _through(face, geom_up, frame, origin) -> int:
    """The inner wires of `face` (the largest) whose middle the domain doesn't cover: its through-holes."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepTools import BRepTools
    from OCP.TopAbs import TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer

    outer = BRepTools.OuterWire_s(face)
    mids = []
    ex = TopExp_Explorer(face, TopAbs_WIRE)
    while ex.More():
        w = ex.Current()
        if not w.IsSame(outer):
            box = Bnd_Box()
            BRepBndLib.Add_s(w, box)
            lo, hi = box.CornerMin(), box.CornerMax()
            mids.append(((lo.X() + hi.X()) / 2, (lo.Y() + hi.Y()) / 2, (lo.Z() + hi.Z()) / 2))
        ex.Next()
    if not mids:
        return 0
    loc = (np.array(mids) - origin) @ frame.T
    return int((sp._distance(geom_up, loc[:, :2]) > 1e-6).sum())


def faces(b) -> tuple:
    """`(normal, t, (largest face, its point, the other's point))`: the first half of the gate, from the B-rep's planar
    faces alone (no mesh), or `KernelPlateError` saying why the part is no plate."""
    planes = sorted(_planes(b.shape), key=lambda p: -p[0])
    if len(planes) < 2:
        raise KernelPlateError("it has no two flat faces to be a plate between")
    a1, n1, o1, f1 = planes[0]
    opp = [p for p in planes[1:] if float(p[1] @ n1) < -ANTI]
    if not opp:
        raise KernelPlateError("its largest flat face has no flat face facing away from it")
    a2, _, o2, _ = opp[0]
    cover = (a1 + a2) / sum(p[0] for p in planes)
    if cover < COVER:
        raise KernelPlateError(f"its two largest flat faces cover {cover:.0%} of its flat area, under {COVER:.0%}: an angle "
                         f"or a folded part, not one plate (a folded-plate superelement is a carry-over)")
    n = n1 / np.linalg.norm(n1)
    t = abs(float((o1 - o2) @ n))
    if t <= 0:
        raise KernelPlateError("its two largest flat faces lie in one plane")
    return n, t, cover, (f1, o1, o2)


def _domain(tris: np.ndarray) -> np.ndarray:
    """The plate's domain (k, 3, 2) from its triangles facing the far side (`tris`, plate coordinates): each column
    once. As they are where none lies over another; else, over a void inside the plate, the layer nearest the largest
    face, whose triangles follow the void's shape, and the layers under it only where it isn't."""
    import shapely

    flat = tris[:, :, :2]
    polys = shapely.polygons(flat)
    total = float(shapely.area(polys).sum())
    if total - shapely.union_all(polys).area <= OVERLAP * total:
        return flat
    i, j = shapely.STRtree(polys).query(polys, predicate="intersects")
    i, j = i[i < j], j[i < j]
    shared = shapely.intersection(polys[i], polys[j])
    over = shapely.area(shared) > OVERLAP * np.minimum(shapely.area(polys[i]), shapely.area(polys[j]))
    i, j = i[over], j[over]
    mid = shapely.get_coordinates(shapely.point_on_surface(shared[over]))

    def height(k):
        """Triangles k's heights over the points `mid` they each cover."""
        a, e1, e2 = tris[k, 0], tris[k, 1] - tris[k, 0], tris[k, 2] - tris[k, 0]
        n = np.cross(e1, e2)
        return a[:, 2] - ((mid - a[:, :2]) * n[:, :2]).sum(axis=1) / n[:, 2]

    first = height(i) >= height(j)
    upper, lower = np.where(first, i, j), np.where(first, j, i)
    kept = [flat[np.setdiff1d(np.arange(len(tris)), lower)]]
    for k in np.unique(lower):
        left = shapely.difference(polys[k], shapely.union_all(polys[upper[lower == k]]))
        areas = [p for p in shapely.get_parts(left) if p.geom_type == "Polygon"]
        cut = shapely.get_parts(shapely.constrained_delaunay_triangles(areas))
        kept.append(shapely.get_coordinates(shapely.get_parts(cut)).reshape(-1, 4, 2)[:, :3])
    return np.concatenate(kept)


def gate(b) -> PlateGeometry:
    """A placed child read as a plate (the module's docstring), or `KernelPlateError` saying why it is none."""
    from aicad.kernel.faces import volume

    shape = b.shape
    n, t, cover, (f1, o1, o2) = faces(b)
    tris = _triangles(shape)
    normals = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    size2 = np.linalg.norm(normals, axis=1)
    ok = size2 > 1e-12
    tris, normals = tris[ok], normals[ok] / size2[ok][:, None]
    # the frame: e1 along a world axis where one lies in the plane, else any
    e1 = next((ax for ax in np.eye(3) if abs(float(ax @ n)) < 1e-9), None)
    if e1 is None:
        e1 = np.cross(n, (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0))
        e1 /= np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    frame = np.vstack([e1, e2, n])
    pts = tris.reshape(-1, 3)
    mid = (float(o1 @ n) + float(o2 @ n)) / 2
    c = pts.mean(axis=0)
    origin = c + (mid - float(c @ n)) * n
    local = (tris - origin) @ frame.T
    cos = normals @ n
    far = cos < -1e-6
    facing = np.abs(cos) > 1e-6
    if not far.any():
        raise KernelPlateError("its mesh has no face toward the plate's far side")
    up = _domain(local[far])
    e = up[:, 1] - up[:, 0], up[:, 2] - up[:, 0]
    area = float(np.abs(e[0][:, 0] * e[1][:, 1] - e[0][:, 1] * e[1][:, 0]).sum() / 2)
    vol = volume(shape)
    ratio = vol / (area * t)
    if ratio > RATIO:
        raise KernelPlateError(f"its volume over its outline's area times its {t:.3g}mm thickness is {ratio:.2f}, over "
                         f"{RATIO:g}: a rib, an angle or a boss, not one plate")
    _, _, hx, hy = sp._box(up)
    holes = _through(f1, up, frame, origin)
    return PlateGeometry(origin, e1, e2, n, t, up, local[facing], np.sign(cos[facing]), area, vol, cover, ratio,
                         (2 * hx, 2 * hy), holes)


# --- the patches ------------------------------------------------------------------------------------------------------


def _screws(screws) -> tuple:
    """`(points, d, axes)` of screws, world."""
    return (np.array([s.point for s in screws], float), np.array([float(s.screw.d.value) for s in screws]),
            np.array([s.axis for s in screws], float))


def _on(geom: PlateGeometry, span: float, xy: np.ndarray, d) -> np.ndarray:
    """Which plate-coordinate points lie on the plate within `structure.plates`' reach (its own rule, so a point kept
    here is never refused there)."""
    reach = np.maximum(sp.REACH * span, d)
    return sp._distance(geom.up, xy) <= reach


def _footprint(geom: PlateGeometry, span: float, p) -> np.ndarray:
    """A point's footprint on the plate, world: its foot and a ring of `structure.plates.RING` round it at
    `FOOTPRINT`, those on the plate; doubled while fewer than three off one line are (a foot in a bore)."""
    foot = geom.local(p)[:2]
    turn = np.arange(sp.RING) * 2 * math.pi / sp.RING
    r = FOOTPRINT
    while r <= span / 4:
        xy = np.vstack([foot, foot + r * np.c_[np.cos(turn), np.sin(turn)]])
        xy = xy[sp._distance(geom.up, xy) <= 1e-9 * span]
        if len(xy) >= 3 and not sp._collinear(xy, span):
            return geom.origin + xy[:, :1] * geom.e1 + xy[:, 1:] * geom.e2
        r *= 2
    raise KernelPlateError(f"a point it is held at ({_xyz(p)}) lies off the plate, or in a hole wider than half its span")


def _xyz(p) -> str:
    return ", ".join(f"{v:.1f}" for v in p)


def _patch(geom: PlateGeometry, span: float, p, sources: list) -> tuple:
    """`(Patch, words)` at attach point `p` for what attaches there."""
    joints = [s for s in sources if s.kind == "joint"]
    screws = [x for s in sources if s.kind in ("joint", "screws") for x in s.screws]
    for s in sources:
        if s.kind == "rail" and s.screws:  # the rail's screws near the point
            pts, _, _ = _screws(s.screws)
            dist = np.linalg.norm((pts - p) @ np.array([geom.e1, geom.e2]).T, axis=1)
            near = [x for x, dd in zip(s.screws, dist) if dd <= RAIL_NEAR]
            if len(near) < RAIL_MIN:
                near = [s.screws[i] for i in np.argsort(dist)[:RAIL_MIN]]
            screws += near
    what = "; ".join(dict.fromkeys(s.what for s in sources if s.what))
    if screws:
        pts, d, axes = _screws(screws)
        xy = (pts - geom.origin) @ np.array([geom.e1, geom.e2]).T
        keep = _on(geom, span, xy, d)
        if keep.any():
            kind = "screws" if len(sources) == 1 and joints else "mean"
            return sp.Patch(p, pts[keep], kind, d=d[keep], axes=axes[keep]), what
    return sp.Patch(p, _footprint(geom, span, p), "mean"), what or "a point"


@dataclass(eq=False)
class PlateMember:
    """A plate on the loop as a superelement: `name`, `built`, `e`, its `geometry`, the band's Ks (`stiff`, `soft`,
    over the masters' nodes in order), `points` (each attach point and the master it rides on, or itself), `patches`
    (the masters'), `rigid` (the patches held rigidly at the stiff end), `capped` and `t_max` (`structure.plates`'),
    `stored` (read from the solve store). Placed (`place`): `nodes` (point key -> frame node), its `super` and its
    `index` in `frame.supers`. `beams` none: a bounded joint into it reads its `turn` instead (`joint_springs.member_turn`'s)."""

    name: str
    built: object
    e: float
    geometry: PlateGeometry
    stiff: np.ndarray
    soft: np.ndarray
    points: list
    patches: list
    rigid: tuple
    capped: float
    t_max: float
    stored: bool = False
    one_or_two: int = 0
    nodes: dict = field(default_factory=dict)
    super: object = None
    index: int = -1
    beams: list = field(default_factory=list)
    _centre: object = field(default=None, repr=False)

    @property
    def centre(self) -> np.ndarray:
        """The band's centre: the middle of the two ends' compliance (R2's members' rule, `member_bands.MemberBand
        .factor`), on the motions that strain it (the six rigid motions at its nodes, both ends' null space, kept its
        null space): between the two ends."""
        if self._centre is None:
            self._centre = compliance_mean(self.stiff, self.soft, np.array([q.node_point for q in self.patches]))
        return self._centre

    def k(self, end: str) -> np.ndarray:
        """Its K at a band end ("stiff", "centre", "soft") or an outer bound ("rigid" the stiff, "pinned" the soft)."""
        end = {"rigid": "stiff", "pinned": "soft"}.get(end, end)
        return self.stiff if end == "stiff" else self.soft if end == "soft" else self.centre

    @property
    def spread(self) -> float:
        """The two couplings' difference, relative (Jacobi-scaled by the stiff end's diagonal)."""
        d = np.sqrt(np.maximum(np.diag(self.stiff), 1e-300))
        s = 1 / d[:, None] / d[None, :]
        return float(np.linalg.norm((self.stiff - self.soft) * s) / np.linalg.norm(self.stiff * s))

    def place(self, frame) -> None:
        """A frame node at each attach point, the riders on their masters by rigid arms, and its `Super`."""
        from aicad.structure.frame import Super, Tie

        for p, _ in self.points:
            self.nodes[_key(p)] = frame.node(p)
        masters = []
        for p, m in self.points:
            if m is None:
                masters.append(self.nodes[_key(p)])
            else:
                frame.ties.append(Tie(self.nodes[_key(m)], self.nodes[_key(p)], arm=True, tag=("arm", self.name)))
        self.super = Super(tuple(masters), self.centre, tag=self.name)
        self.index = len(frame.supers)
        frame.supers.append(self.super)

    def turn(self, p, rows) -> tuple:
        """Its own rotational stiffness at attach point `p` about each of `rows` (N·mm/rad), what
        `joint_springs.member_turn` reads off a beam: the soft end's K at that point's node with its other nodes
        held, a moment there turning it (its translation free, as a cantilever's E·I/L). `p` None (or a point it
        isn't held at: a joint between two other parts scaled by the loop's softest member): the softest of its
        nodes about each row."""
        masters = [q for q, m in self.points if m is None]
        at = next((m if m is not None else q for q, m in self.points if p is not None and _key(q) == _key(p)), None)
        which = range(len(masters)) if at is None else [next(k for k, q in enumerate(masters)
                                                             if _key(q) == _key(at))]
        out = []
        for r in rows:
            r = np.asarray(r, float)
            ks = []
            for i in which:
                q = float(r @ np.linalg.inv(self.soft[6 * i:6 * i + 6, 6 * i:6 * i + 6])[3:, 3:] @ r)
                ks.append(math.inf if q <= 0 else 1.0 / q)
            out.append(min(ks))
        return tuple(out)

    def attach(self, frame, p, tag=None) -> int:
        """The frame node at attach point `p` (every point the loop attaches here has one)."""
        got = self.nodes.get(_key(p))
        if got is not None:
            return got
        near = min(self.nodes.items(), key=lambda kv: float(np.linalg.norm(np.subtract(frame.nodes[kv[1]], p))))
        if float(np.linalg.norm(np.subtract(frame.nodes[near[1]], p))) < SAME:
            return near[1]
        raise sp.PlateInvariant(f"{self.name}: no plate node at {_xyz(p)}: every attach point is given to plate_member")

    def words(self) -> str:
        """Its model in words (spec §1 "Its term")."""
        n, m = len(self.patches), len(self.rigid)
        out = (f"Ritz, degree {sp.DEGREE}, {self.geometry.words()}, {n} patches ({m} held rigid at "
               f"{'its' if m == 1 else 'their'} screw centres at the stiff end (a clamped washer may be stiffer), "
               f"the rest mean)" if m else
               f"Ritz, degree {sp.DEGREE}, {self.geometry.words()}, {n} patches (each mean at both ends: no group of "
               f"three or more screws off one line)")
        if self.capped > 0:
            out += (f"; its thickness capped at {sp.CAP:g}·t ({sp.CAP * self.geometry.t:.3g}mm) over {self.capped:.0%}"
                    f" of its area, its thickest {self.t_max:.3g}mm (a boss read as a stiffening, not rigid: assumed)")
        if self.one_or_two:
            out += (f"; {self.one_or_two} group{'s' if self.one_or_two > 1 else ''} of one or two screws (or on one "
                    f"line) held over "
                    f"{'their' if self.one_or_two > 1 else 'its'} washers: a moment there doesn't converge in degree "
                    f"(a log singularity), its rotation read at degree {sp.DEGREE}")
        return out + "; bent about its mid-plane (a one-sided pocket's offset not modelled)"


def compliance_mean(stiff: np.ndarray, soft: np.ndarray, nodes: np.ndarray) -> np.ndarray:
    """The K whose compliance is the middle of `stiff`'s and `soft`'s (6n x 6n over `nodes`, both with the six rigid
    motions as their null space): on the motions orthogonal to those (an orthonormal complement P), (P'·K·P)⁻¹ of each
    averaged and inverted back (Jacobi-scaled), P·K·P' again: the same null space, between the two ends."""
    q, _ = np.linalg.qr(sp._rigid(np.asarray(nodes, float)), mode="complete")
    p = q[:, 6:]
    a, b = p.T @ stiff @ p, p.T @ soft @ p
    d = 1.0 / np.sqrt(np.maximum(np.diag(a), 1e-300))
    s = d[:, None] * d[None, :]
    mean = (np.linalg.inv(a * s) + np.linalg.inv(b * s)) / 2
    k = np.linalg.inv((mean + mean.T) / 2) / s  # back from the scaled motions
    out = p @ ((k + k.T) / 2) @ p.T
    return (out + out.T) / 2


def _key(p) -> tuple:
    return tuple(np.round(np.asarray(p, float) / SAME).astype(np.int64))


def plate_member(b, attach: list, e: float, nu: float, name: str = "") -> PlateMember:
    """`b` (a placed child) as a plate superelement held at `attach` (`(point, Source)` each, world): gated, its
    patches made, condensed at both band ends (or read from the solve store); `KernelPlateError` (with its words) where it
    can't be, and R2's band stands. Not yet in a frame (`PlateMember.place`)."""
    from aicad.kernel import solve_store

    geom = gate(b)
    _, _, hx, hy = sp._box(geom.up)
    span = 2 * math.hypot(hx, hy)  # `structure.plates`' span: its outline's box's diagonal
    grouped: list = []
    for p, src in attach:
        p = np.asarray(p, float)
        for q, srcs in grouped:
            if float(np.linalg.norm(q - p)) < SAME:
                srcs.append(src)
                break
        else:
            grouped.append((p, [src]))
    points, patches, seen, joined = [], [], {}, []
    for p, srcs in grouped:
        patch, _ = _patch(geom, span, p, srcs)
        key = (patch.kind,) + tuple(b"-" if v is None else (np.round(np.asarray(v, float), 3) + 0.0).tobytes()
                                    for v in (patch.points, patch.d, patch.axes, patch.weights))  # + 0.0: -0.0 is 0.0
        if key in seen:
            points.append((p, seen[key]))
            continue
        seen[key] = p
        points.append((p, None))
        patches.append(patch)
        joined.append(any(s.kind == "joint" for s in srcs))
    if len(patches) < 2:
        raise KernelPlateError("it is held at fewer than two places on the loop: it carries nothing between them")
    key = solve_store.digest(VERSION, *geom.fingerprint(), repr((float(e), float(nu))).encode(),
                             *(_patch_bytes(p) for p in patches))
    got = solve_store.get("plates", key)
    if got is not None and got.get("stiff") is not None and np.shape(got["stiff"]) == (6 * len(patches),) * 2:
        stiff, soft = np.asarray(got["stiff"], float), np.asarray(got["soft"], float)
        rigid = tuple(int(i) for i in np.atleast_1d(got["rigid"]))
        capped, t_max, stored = float(got["capped"]), float(got["t_max"]), True
    else:
        import time

        t0, c0 = time.perf_counter(), time.process_time()
        plate = geom.plate(e, nu)
        hi = sp.condense(plate, patches, "stiff")
        lo = hi if not hi.rigid else sp.condense(plate, patches, "soft")
        spent["condensations"] += 1 + (lo is not hi)
        spent["seconds"] += time.perf_counter() - t0
        spent["cpu"] += time.process_time() - c0
        stiff, soft, rigid, capped, t_max, stored = hi.K, lo.K, hi.rigid, hi.capped, hi.t_max, False
        solve_store.put("plates", key, {"stiff": stiff, "soft": soft, "rigid": np.array(rigid, int),
                                        "capped": capped, "t_max": t_max})
    # a joint's group held over washers: one of screws not rigid at the stiff end (one or two, or on one line, its
    # in-plane screws' axial points counted, `structure.plates`' own rule), or a mean one whose points lie on a line
    plane = np.array([geom.e1, geom.e2]).T
    ones = sum(1 for i, (patch, j) in enumerate(zip(patches, joined)) if j and (
        i not in rigid if patch.kind == "screws" else sp._collinear((patch.points - geom.origin) @ plane, span)))
    return PlateMember(name or getattr(b, "unit", None) or b.part.name, b, e, geom, stiff, soft, points, patches,
                       rigid, capped, t_max, stored, ones)


def _patch_bytes(p: sp.Patch) -> bytes:
    r = lambda a: np.ascontiguousarray(np.round(np.asarray(a, float), 6) + 0.0).tobytes()
    # the node exactly, never rounded: a K read back for a node a nanometre off resists its rigid motions over
    # `frame.SUPER_RIGID` (the fuzz found it: a node under 1e-6mm off another's, one key)
    exact = np.ascontiguousarray(np.asarray(p.node_point, float) + 0.0).tobytes()
    parts = [p.kind.encode(), exact, r(p.points)]
    for v in (p.d, p.axes, p.weights):
        parts.append(b"-" if v is None else r(v))
    return b"|".join(parts)
