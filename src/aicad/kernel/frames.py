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

    def placed(self, offset: tuple[float, float] = (0.0, 0.0), lift: float = 0.0, turn: float = 0.0) -> "Frame":
        """The frame a placement puts a thing in (spec §3.3): the origin
        moved `offset` along u and v and `lift` along n, then turned `turn`
        degrees about n (`turned`)."""
        if offset == (0.0, 0.0) and lift == 0 and turn == 0:
            return self
        return Frame(self.point(offset[0], offset[1], lift), self.u, self.v, self.n).turned(turn)

    def transformed(self, trsf: gp_Trsf) -> "Frame":
        """This frame carried by the rigid motion `trsf`: the origin moves as
        a point, u, v and n turn as directions."""
        p = gp_Pnt(*self.origin).Transformed(trsf)
        u, v, n = (gp_Dir(*d).Transformed(trsf) for d in (self.u, self.v, self.n))
        return Frame((p.X(), p.Y(), p.Z()), (u.X(), u.Y(), u.Z()), (v.X(), v.Y(), v.Z()), (n.X(), n.Y(), n.Z()))


WORLD = Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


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
