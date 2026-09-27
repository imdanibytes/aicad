"""Local frames on planar faces, used to place features and mate parts."""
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

    def transformed(self, trsf: gp_Trsf) -> "Frame":
        """This frame carried by the rigid motion `trsf`: the origin moves as
        a point, u, v and n turn as directions."""
        p = gp_Pnt(*self.origin).Transformed(trsf)
        u, v, n = (gp_Dir(*d).Transformed(trsf) for d in (self.u, self.v, self.n))
        return Frame((p.X(), p.Y(), p.Z()), (u.X(), u.Y(), u.Z()), (v.X(), v.Y(), v.Z()), (n.X(), n.Y(), n.Z()))


WORLD = Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def face_frame(face) -> Frame:
    if not is_planar(face):
        raise AicadError("face_frame() needs a planar face", code="not-planar")
    n = plane_normal(face)
    up = (0.0, 1.0, 0.0) if abs(n[2]) > 0.9 else (0.0, 0.0, 1.0)
    u = _unit(_cross(up, n))
    v = _cross(n, u)
    return Frame(centroid(face), u, v, n)


def mate_transform(anchor: Frame, moving: Frame) -> gp_Trsf:
    """Rigid motion taking `moving` onto `anchor.flipped()`: the moving face
    centre lands on the anchor centre and the two faces point at each other."""
    trsf = gp_Trsf()
    trsf.SetDisplacement(moving.ax3(), anchor.flipped().ax3())
    return trsf
