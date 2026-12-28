"""Where a brush can't get into a print to clean it: `unwashed`.

The resin that stays on a print sits where it is walled in: in a sunk letter, in the loop of a raised one, at the closed end
of a narrow slot. A brush is read as a disc as wide as the space it needs, `[sla] brush_gap`, slid over each flat face:

- beside the walls that fall away from the face, into its holes and the slots cut in from its edges;
- on a floor whose walls rise all round it, between those walls.

What the disc can't cover is a pocket, or a curve too tight for it. Where that place is open to one side, it counts if it goes
in further than it is wide there: a slot cut in from an edge does, and a deep groove across the part, whose bottom is such a
slot's closed end. A corner does not, since a brush works into it from its open side. A pocket too shallow to hold much
(`SHALLOW`) passes, and so does the space between two ridges that stand on a face.

It reads flat faces: a letter on a round one, or a floor rounded into its walls, is not read."""
from dataclasses import dataclass

import numpy as np
import shapely
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.TopoDS import TopoDS_Shape

from aicad.core.vec import face_axes
from aicad.kernel.faces import FaceKey, faces_of, is_planar, plane_normal
from aicad.kernel.surfaces import concave, edge_faces
from aicad.kernel.triangulate import face_triangles

SHALLOW = 0.25  # of its width: a pocket no deeper than this is brushed from above (a guess)
NEAR = 0.05  # mm: how far off a place's outline an edge that bounds it lies at most, the mesh being that coarse
SAMPLES = 33  # points read along an edge


@dataclass(frozen=True)
class Pocket:
    """A place a brush can't get into: its `walls`, `floor` (None where it was read at its mouth), how `wide` and `deep` it is
    (mm), and a `point` in it."""

    walls: tuple
    floor: object
    wide: float
    deep: float
    point: tuple


def unwashed(shape: TopoDS_Shape, gap: float) -> list[Pocket]:
    """The places on `shape` too narrow for a brush that needs `gap` mm, the narrowest first; none where OCCT can't mesh it."""
    faces = faces_of(shape)
    meshes = face_triangles(faces) if gap > 0 else None
    if meshes is None:
        return []
    mesh = {FaceKey(f): m for f, m in zip(faces, meshes)}
    beside: dict = {}
    for edge, a, b in edge_faces(shape):
        if is_planar(a) or is_planar(b):
            rises = concave(a, b, edge)
            for face, other in ((a, b), (b, a)):
                beside.setdefault(FaceKey(face), []).append((edge, other, rises))
    flat = [_Flat(f, mesh, beside.get(FaceKey(f), ())) for f in faces if is_planar(f)]
    found, walls = [], set()
    for places in ([p for f in flat for p in f.floor(gap)], [p for f in flat for p in f.mouths(gap)]):
        new = [p for p in places if walls.isdisjoint(map(FaceKey, p.walls))]
        walls.update(FaceKey(w) for p in new for w in p.walls)
        found += new
    return sorted(found, key=lambda p: p.wide)


class _Flat:
    """A flat face in its own plane, and the walls that rise from it and fall away from it."""

    def __init__(self, face, mesh: dict, beside):
        n = plane_normal(face)
        self.face, self.frame = face, np.array([*face_axes(n), n])
        points = mesh[FaceKey(face)] @ self.frame.T
        self.level = float(points[..., 2].mean())
        self.area = shapely.union_all(shapely.polygons(points[..., :2]), grid_size=1e-5)
        self.up, self.down = [], []  # (its line, the wall, how tall)
        for edge, wall, rises in beside:
            if rises is not None:
                tall = float(np.abs((mesh[FaceKey(wall)] @ self.frame[2]) - self.level).max())
                (self.up if rises else self.down).append((self._line(edge), wall, tall))

    def _line(self, edge) -> shapely.LineString:
        curve = BRepAdaptor_Curve(edge)
        at = (curve.Value(t) for t in np.linspace(curve.FirstParameter(), curve.LastParameter(), SAMPLES))
        return shapely.LineString((np.array([(p.X(), p.Y(), p.Z()) for p in at]) @ self.frame.T)[:, :2])

    def floor(self, gap: float) -> list[Pocket]:
        """The places between the walls that rise all round the face."""
        if not self.up or self.area.geom_type != "Polygon":
            return []
        fallen = shapely.union_all([line for line, _, _ in self.down]).buffer(NEAR)
        if self.area.exterior.intersects(fallen):
            return []
        room = shapely.Polygon(self.area.exterior, [h for h in self.area.interiors if not h.intersects(fallen)])
        return self._pockets(room, room, self.up, gap, self.face)

    def mouths(self, gap: float) -> list[Pocket]:
        """The places beside the face, between the walls that fall away from it."""
        if not self.down:
            return []
        whole = self.area.buffer(gap / 2).buffer(-gap / 2)
        return self._pockets(whole.difference(self.area), None, self.down, gap, None)

    def _pockets(self, where, room, walls: list, gap: float, floor) -> list[Pocket]:
        """The pockets of `where` between `walls`: with a `room`, what of it the disc can't cover; else `where` is that."""
        left = where if room is None else room.difference(room.buffer(-gap / 2).buffer(gap / 2))
        lines = shapely.union_all([line for line, _, _ in walls]).buffer(NEAR)
        out = []
        for piece in shapely.get_parts(left):
            wide = 2 * shapely.length(shapely.maximum_inscribed_circle(piece, tolerance=0.01)) if piece.area > NEAR**2 else 0.0
            if wide <= 2 * NEAR or piece.area <= piece.exterior.difference(lines).length ** 2:  # the side it opens to
                continue
            edge = piece.exterior.buffer(NEAR)
            by = [(wall, tall) for line, wall, tall in walls if line.intersection(edge).length > NEAR * 3]
            deep = max((tall for _, tall in by), default=0.0)
            if deep > SHALLOW * wide:
                middle = piece.representative_point()
                at = np.array([middle.x, middle.y, self.level]) @ self.frame
                out.append(Pocket(tuple(w for w, _ in by), floor, wide, deep, tuple(map(float, at))))
        return out


__all__ = ["Pocket", "unwashed"]
