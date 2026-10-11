"""Local frames on planar faces, used to place features and parts and to joint parts."""
import math
from dataclasses import dataclass

from OCP.gp import gp_Ax2, gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf

from aicad.errors import AicadError
from aicad.kernel.faces import centroid, is_planar, plane_normal

Vec = tuple[float, float, float]


def _cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a: Vec) -> Vec:
    n = sum(x * x for x in a) ** 0.5
    return tuple(x / n for x in a)


@dataclass(frozen=True)
class Frame:
    """Right-handed frame on a face: origin at the face centre, `n` the
    outward normal, `v` "up" (world +Z projected onto the face, or world +Y
    for horizontal faces), `u = v x n` (so u, v, n is right-handed)."""

    origin: Vec
    u: Vec
    v: Vec
    n: Vec

    def point(self, du: float = 0.0, dv: float = 0.0, dn: float = 0.0) -> Vec:
        return tuple(o + du * a + dv * b + dn * c for o, a, b, c in zip(self.origin, self.u, self.v, self.n))

    def ax2(self, du: float = 0.0, dv: float = 0.0, dn: float = 0.0) -> gp_Ax2:
        """OCCT frame at an offset point: local Z = n, local X = u."""
        return gp_Ax2(gp_Pnt(*self.point(du, dv, dn)), gp_Dir(*self.n), gp_Dir(*self.u))

    def ax3(self) -> gp_Ax3:
        return gp_Ax3(gp_Pnt(*self.origin), gp_Dir(*self.n), gp_Dir(*self.u))

    def flipped(self) -> "Frame":
        """Same origin, facing the other way (normal and u reversed)."""
        return Frame(self.origin, tuple(-x for x in self.u), self.v, tuple(-x for x in self.n))

    def moved_along(self, dn: float) -> "Frame":
        """The same axes, the origin moved `dn` along n."""
        return Frame(self.point(dn=dn), self.u, self.v, self.n)

    def turned(self, deg: float) -> "Frame":
        """The same origin and n, u and v turned `deg` about n: right-handed,
        counterclockwise as you face the frame from the n side."""
        if deg == 0:
            return self
        a = math.radians(deg)
        c, s = math.cos(a), math.sin(a)
        u = tuple(c * x + s * y for x, y in zip(self.u, self.v))
        v = tuple(-s * x + c * y for x, y in zip(self.u, self.v))
        return Frame(self.origin, u, v, self.n)

    def placed(self, offset: tuple[float, float] = (0.0, 0.0), lift: float = 0.0, turn: float = 0.0,
               axes: tuple | None = None) -> "Frame":
        """The frame a placement puts a thing in (spec §3.3): the origin
        moved `offset` along u and v and `lift` along n; with `axes` (G2b,
        `.at(..., axis=)`), its u, v, n laid on those directions given in
        this frame's (u, v, n); then turned `turn` degrees about n."""
        if offset == (0.0, 0.0) and lift == 0 and turn == 0 and axes is None:
            return self
        frame = Frame(self.point(offset[0], offset[1], lift), self.u, self.v, self.n)
        if axes is not None:
            basis = (self.u, self.v, self.n)
            u, v, n = (tuple(sum(a[i] * basis[i][k] for i in range(3)) for k in range(3)) for a in axes)
            frame = Frame(frame.origin, u, v, n)
        return frame.turned(turn)

    def transformed(self, trsf: gp_Trsf) -> "Frame":
        """This frame carried by the rigid motion `trsf`: the origin moves as
        a point, u, v and n turn as directions."""
        p = gp_Pnt(*self.origin).Transformed(trsf)
        u, v, n = (gp_Dir(*d).Transformed(trsf) for d in (self.u, self.v, self.n))
        return Frame((p.X(), p.Y(), p.Z()), (u.X(), u.Y(), u.Z()), (v.X(), v.Y(), v.Z()), (n.X(), n.Y(), n.Z()))


WORLD = Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def cap_frame(section: Frame, solid_on_plus_n: bool) -> Frame:
    """The cap-frame rule (spec §5.2, M2b): a sweep's cap (a revolve's or a
    loft's `start` or `end`) has its section's frame as its nominal frame,
    `flipped()` when the solid lies on that frame's +n side, so its n
    always points out of the solid. `sweeps` re-exports it."""
    return section.flipped() if solid_on_plus_n else section


def _axes(n: Vec) -> tuple[Vec, Vec]:
    """(u, v) for the unit normal `n` by the face-frame rule: v is +z
    projected onto the plane, or +y when n is (nearly) along z; u = v x n."""
    up = (0.0, 1.0, 0.0) if abs(n[2]) > 0.9 else (0.0, 0.0, 1.0)
    u = _unit(_cross(up, n))
    return u, _cross(n, u)


def face_frame(face) -> Frame:
    if not is_planar(face):
        raise AicadError("face_frame() needs a planar face", code="not-planar")
    n = plane_normal(face)
    u, v = _axes(n)
    return Frame(centroid(face), u, v, n)


def frame_from_normal(origin: Vec, n: Vec, turn_deg: float = 0.0) -> Frame:
    """The frame at `origin` whose n is `n` (normalised), with u and v by the
    face-frame rule (spec §5.2) in the node's own axes, then turned
    `turn_deg` about n (`Datum.frame`)."""
    n = _unit(tuple(float(c) for c in n))
    u, v = _axes(n)
    return Frame(tuple(float(c) for c in origin), u, v, n).turned(turn_deg)


def joint_target(anchor: Frame, offset: Vec = (0.0, 0.0, 0.0), turn: float = 0.0, flip: bool = False) -> Frame:
    """The frame a joint puts the moving port's frame on (spec §3.6): its
    origin at `anchor`'s point `offset` = (u, v, n), its u and v turned
    `turn` degrees about the anchor's n (counterclockwise seen from n), and
    facing the anchor (n -> -n, v kept, u -> -u) unless `flip`, which makes
    it coincide with the anchor instead."""
    target = Frame(anchor.point(*offset), anchor.u, anchor.v, anchor.n).turned(turn)
    return target if flip else target.flipped()


def joint_transform(anchor: Frame, moving: Frame, offset: Vec = (0.0, 0.0, 0.0), turn: float = 0.0,
                    flip: bool = False) -> gp_Trsf:
    """Rigid motion taking `moving` onto `joint_target(anchor, offset,
    turn, flip)`."""
    trsf = gp_Trsf()
    trsf.SetDisplacement(moving.ax3(), joint_target(anchor, offset, turn, flip).ax3())
    return trsf


def mate_transform(anchor: Frame, moving: Frame) -> gp_Trsf:
    """A 1d mate: the plain joint, the moving face centre on the anchor
    centre and the two faces pointing at each other."""
    return joint_transform(anchor, moving)


def placement_transform(target: Frame) -> gp_Trsf:
    """Rigid motion taking a child's origin frame (`WORLD` in its own
    coordinates) onto `target`, co-directed (spec §3.3): its origin lands on
    `target.origin` and its +x, +y, +z on `target`'s u, v, n. Unlike
    `mate_transform`, nothing is flipped: `.on()` builds in the frame, a
    joint sets faces against each other."""
    trsf = gp_Trsf()
    trsf.SetDisplacement(WORLD.ax3(), target.ax3())
    return trsf


# --- pattern joints (spec §3.6) ------------------------------------------------------------------

Point2 = tuple[float, float]

# A pattern joint's point tolerance (spec §3.6): each moving hole centre must
# land within this of an anchor hole centre.
PATTERN_TOL = 1e-3


def facing_points(points: list[Point2], flip: bool = False) -> list[Point2]:
    """A moving pattern's points, given in its own port frame, in the
    anchor frame at `turn=0`: facing, the moving u is the anchor's -u and v
    its v, so (u, v) -> (-u, v); with `flip` the frames coincide."""
    return list(points) if flip else [(-u, v) for u, v in points]


def turned_points(points: list[Point2], deg: float) -> list[Point2]:
    """`points` turned `deg` about the frame's origin, counterclockwise as
    you face it from n (as `Frame.turned` turns a frame's axes)."""
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return [(c * u - s * v, s * u + c * v) for u, v in points]


def _matched(anchor: list[Point2], moving: list[Point2], tol: float) -> bool:
    """Whether each of `moving` lies within `tol` of its own anchor point
    (a one-to-one pairing, nearest first)."""
    if len(anchor) != len(moving):
        return False
    free = list(range(len(anchor)))
    for p in moving:
        best = min(free, key=lambda i: math.dist(p, anchor[i]), default=None)
        if best is None or math.dist(p, anchor[best]) > tol:
            return False
        free.remove(best)
    return True


def any_turn(anchor_pts: list[Point2], moving_pts: list[Point2], tol: float = PATTERN_TOL) -> bool:
    """Whether every turn fits: the same number of points, all within `tol`
    of the centre (a single hole, spec §3.6)."""
    return (len(anchor_pts) == len(moving_pts) > 0
            and all(math.hypot(*p) <= tol for p in list(anchor_pts) + list(moving_pts)))


def turn_fits(anchor_pts: list[Point2], moving_pts: list[Point2], deg: float, tol: float = PATTERN_TOL) -> bool:
    """Whether turning `moving_pts` (already in the anchor frame,
    `facing_points`) by `deg` lands each within `tol` of an anchor point."""
    return _matched(list(anchor_pts), turned_points(moving_pts, deg), tol)


def _pair(anchor: list[Point2], moving: list[Point2], loose: float) -> tuple[int, ...] | None:
    """Each of `moving` paired with its nearest anchor point, when that is
    within `loose` (below half the smallest anchor spacing, so the pairing
    is unambiguous) and one-to-one; else None."""
    pairing = []
    for p in moving:
        best = min(range(len(anchor)), key=lambda i: math.dist(p, anchor[i]))
        if math.dist(p, anchor[best]) > loose:
            return None
        pairing.append(best)
    return tuple(pairing) if len(set(pairing)) == len(pairing) else None


def _worst(anchor: list[Point2], moving: list[Point2], pairing: tuple[int, ...], deg: float) -> float:
    """The largest distance from a moving point, turned `deg`, to its paired anchor point."""
    return max(math.dist(p, anchor[i]) for p, i in zip(turned_points(moving, deg), pairing))


def _best_turn(anchor: list[Point2], moving: list[Point2], pairing: tuple[int, ...], tol: float) -> float:
    """The turn that best lands `moving` on its paired anchor points: the
    closed-form least-squares turn `atan2(sum m x a, sum m . a)`, refined
    to the minimax turn (the smallest largest error) by golden-section
    search when the least-squares one leaves a point beyond `tol`. The
    error of each point is `C - 2 rho cos(turn - phi)`, one-humped, so
    their maximum is too, over any window narrower than half a turn."""
    cross = sum(m[0] * anchor[i][1] - m[1] * anchor[i][0] for m, i in zip(moving, pairing))
    dot = sum(m[0] * anchor[i][0] + m[1] * anchor[i][1] for m, i in zip(moving, pairing))
    turn = math.degrees(math.atan2(cross, dot))
    if _worst(anchor, moving, pairing, turn) <= tol:
        return turn
    radius = max(math.hypot(*p) for p in moving)
    width = min(90.0, math.degrees(4 * tol / radius) + 1e-6)
    lo, hi = turn - width, turn + width
    g = (math.sqrt(5) - 1) / 2
    while hi - lo > 1e-10:
        x1, x2 = hi - g * (hi - lo), lo + g * (hi - lo)
        if _worst(anchor, moving, pairing, x1) <= _worst(anchor, moving, pairing, x2):
            hi = x2
        else:
            lo = x1
    return (lo + hi) / 2


def _normal(deg: float) -> float:
    """`deg` in [0, 360); within 1e-9 below 360 is 0."""
    deg %= 360.0
    return 0.0 if 360.0 - deg < 1e-9 else deg + 0.0


def _snapped(anchor: list[Point2], moving: list[Point2], pairing: tuple[int, ...], deg: float, tol: float) -> float:
    """`deg` snapped to the roundest value that still lands every point
    within `tol`: a whole degree, a half, then 1e-6 degrees; else as is."""
    for step in (1.0, 0.5, 1e-6):
        snap = round(deg / step) * step
        if _worst(anchor, moving, pairing, snap) <= tol:
            return snap
    return deg


def candidate_turns(anchor_pts: list[Point2], moving_pts: list[Point2], tol: float = PATTERN_TOL) -> list[float]:
    """Every turn (degrees in [0, 360), ascending) about the frame origin
    that maps `moving_pts` (in the anchor frame, `facing_points`) onto
    `anchor_pts`, each point within `tol` of its own anchor point (spec
    §3.6), one per way of pairing the points. A rectangle has 2, a square
    4, an asymmetric pattern 1; different counts, or a spacing change
    beyond what one turn can absorb, have none.

    The moving point farthest from the centre is put on each anchor point
    in turn, only to pair the points (each with its nearest anchor point,
    within half the smallest anchor spacing). For each pairing the best
    turn (`_best_turn`: least squares, else minimax) is kept when every
    point lands within `tol`, and reported as the roundest turn that also
    fits (`_snapped`: 180deg, not 179.99975deg).

    When every point is at the centre every turn fits (`any_turn`); this
    returns `[0.0]` then, and a caller asks `any_turn` first."""
    anchor, moving = list(anchor_pts), list(moving_pts)
    if len(anchor) != len(moving) or not moving:
        return []
    far = max(moving, key=lambda p: math.hypot(*p))
    if math.hypot(*far) <= tol:
        return [0.0] if _matched(anchor, moving, tol) else []
    spacing = min((math.dist(p, q) for i, p in enumerate(anchor) for q in anchor[i + 1:]), default=math.inf)
    loose = spacing / 2 * 0.999
    base = math.degrees(math.atan2(far[1], far[0]))
    turns: dict[tuple[int, ...], float] = {}
    for a in anchor:
        pinned = math.degrees(math.atan2(a[1], a[0])) - base
        pairing = _pair(anchor, turned_points(moving, pinned), loose)
        if pairing is None or pairing in turns:
            continue
        turn = _best_turn(anchor, moving, pairing, tol)
        if _worst(anchor, moving, pairing, turn) > tol:
            continue
        turns[pairing] = _normal(_snapped(anchor, moving, pairing, turn, tol))
    return sorted(turns.values())


def _mm(value: float) -> str:
    return f"{round(value, 3) + 0.0:g}"


def spacing_text(points: list[Point2]) -> str:
    """A pattern as a message names it: its count and its extents along u
    and v (`4 holes 43 x 23mm`, `1 hole`)."""
    n = len(points)
    if n == 1:
        return "1 hole"
    us, vs = [p[0] for p in points], [p[1] for p in points]
    return f"{n} holes {_mm(max(us) - min(us))} x {_mm(max(vs) - min(vs))}mm"


def turn_text(deg: float) -> str:
    """`turn=90deg`, rounded to 1e-6 degrees."""
    return f"turn={_normal(round(_normal(deg), 6)):g}deg"


def turns_text(turns: list[float]) -> str:
    """`turn=0deg or turn=180deg`; `turn=0deg, turn=90deg, ... or turn=270deg`."""
    shown = [turn_text(t) for t in turns]
    return shown[0] if len(shown) == 1 else f"{', '.join(shown[:-1])} or {shown[-1]}"
