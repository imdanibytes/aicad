"""How a `thermal.network`'s parts lie, off the B-rep: each body in slabs along its three axes (`thermal_nodes.Slabs`)
and each contact's place on it (`thermal_nodes.TouchArea`), which `thermal_split` reads a part's temperature fall from.

A body is read from its triangles. The skin and the volume below a plane follow in closed form from each triangle's
three heights, so slabs of any body cost one pass over its triangles and no cut. A pattern's instances share one
reading, moved."""
import numpy as np

from aicad.kernel.connections import PlanarContact
from aicad.kernel.members import body_axes
from aicad.kernel.triangulate import body_mesh, face_triangles
from aicad.kits.thermal.kernel.thermal_openings import openings
from aicad.kits.thermal.thermal_nodes import TouchArea, Slabs
from aicad.kits.thermal.thermal_split import STATIONS

COARSE = 0.2  # mm: the chord error of a body's triangles here (heat needs no finer)
TURN = 0.5  # rad: the most a curve turns between two of them
MOST = 24  # points along a contact patch's longer side, at most
MM = 1e-3


def _below(tri: np.ndarray, axis: np.ndarray, planes: np.ndarray) -> tuple:
    """The skin and the volume of a closed body below each of `planes` (heights along `axis`): `tri` `(m, 3, 3)`, its
    triangles wound outward. A triangle's area below a height is a quadratic between its corners' heights, and the
    volume is that area's integral up to the plane against the outward normal (the divergence theorem)."""
    normals = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]) / 2
    whole = np.linalg.norm(normals, axis=1)
    facing = normals @ axis
    a, b, c = np.sort(tri @ axis, axis=1).T
    skin, volume = [], []
    with np.errstate(divide="ignore", invalid="ignore"):
        for h in planes:
            low, high = (h > a) & (h <= b), (h > b) & (h < c)
            share = np.where(h >= c, 1.0, 0.0)
            share = np.where(low, (h - a) ** 2 / ((b - a) * (c - a)), share)
            share = np.where(high, 1 - (c - h) ** 2 / ((c - b) * (c - a)), share)
            depth = np.where(h >= c, h - (a + b + c) / 3, 0.0)
            depth = np.where(low, (h - a) ** 3 / (3 * (b - a) * (c - a)), depth)
            depth = np.where(high, h - (a + b + c) / 3 + (c - h) ** 3 / (3 * (c - b) * (c - a)), depth)
            skin.append(float(whole @ share))
            volume.append(float(-(facing @ depth)))
    return np.array(skin), np.array(volume)


def _slabs(tri: np.ndarray, axis: np.ndarray) -> Slabs:
    heights = tri @ axis
    lo, hi = float(heights.min()), float(heights.max())
    planes = np.linspace(lo, hi, STATIONS + 1)
    skin, volume = _below(tri, axis, planes)
    least = 1e-9 * max(abs(volume[-1]), 1e-12)
    volumes = np.diff(volume)
    return Slabs(tuple(float(x) for x in axis), lo * MM, (hi - lo) / STATIONS * MM,
                 tuple(float(v) * MM ** 3 if v > least else 0.0 for v in volumes),
                 tuple(max(float(s), 0.0) * MM ** 2 for s in np.diff(skin)))


def _depth(tri: np.ndarray, point: np.ndarray, into: np.ndarray) -> float | None:
    """How deep the body is behind `point` (on its skin) going `into` it, mm: to where that line first leaves it."""
    e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    leaves = np.cross(e1, e2) @ into > 1e-12  # through a triangle that faces the way the line goes
    e1, e2, s = e1[leaves], e2[leaves], point - tri[leaves, 0]
    p, q = np.cross(into, e2), np.cross(s, e1)
    det = (e1 * p).sum(axis=1)
    u, v, t = (s * p).sum(axis=1) / det, (q @ into) / det, (e2 * q).sum(axis=1) / det
    out = (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (t > 1e-3)
    return float(t[out].min()) if out.any() else None


class BodyReader:
    """The bodies of one scope's parts (`built`: name -> its `Built`), each read once."""

    def __init__(self, built: dict):
        self.built = built
        self._read: dict = {}  # name -> (triangles, slabs)
        self._faces: dict = {}  # (body, its turn) -> its `openings`
        self._alike: dict = {}  # (body, its turn) -> [(its name, where it stands)]

    def _of(self, name: str) -> tuple:
        if name not in self._read:
            self._read[name] = self._moved(name) or self._fresh(name)
        return self._read[name]

    def _moved(self, name: str) -> tuple | None:
        """`name`'s from another instance of its body turned the same way, moved; None for the first."""
        shape = self.built[name].shape
        t = shape.Location().Transformation()
        turn = tuple(round(t.Value(i, j), 12) for i in (1, 2, 3) for j in (1, 2, 3))
        at = np.array([t.Value(i, 4) for i in (1, 2, 3)])
        for other, where in self._alike.setdefault((shape.TShape(), turn), []):
            tri, slabs = self._read[other]
            by = at - where
            return tri + by, tuple(Slabs(s.axis, s.lo + float(by @ np.array(s.axis)) * MM, s.pitch, s.volumes,
                                         s.surfaces) for s in slabs)
        self._alike[shape.TShape(), turn].append((name, at))
        return None

    def _fresh(self, name: str) -> tuple:
        b = self.built[name]
        nodes, corners, whole = body_mesh(b.shape, COARSE, TURN)
        if not whole:  # a face with no triangles: the body does not close, and is not read
            return np.zeros((0, 3, 3)), ()
        tri = nodes[corners]
        return tri, tuple(_slabs(tri, axis) for axis in body_axes(b))

    def slabs(self, name: str) -> tuple:
        """`name`'s body along each of its three axes; () where it is not read."""
        return self._of(name)[1]

    def openings(self, name: str) -> tuple:
        """What `name`'s skin faces of itself (`thermal_openings`): the same for every instance turned the same way."""
        shape = self.built[name].shape
        t = shape.Location().Transformation()
        key = shape.TShape(), tuple(round(t.Value(i, j), 12) for i in (1, 2, 3) for j in (1, 2, 3))
        if key not in self._faces:
            self._faces[key] = openings(self._of(name)[0])
        return self._faces[key]

    def patch(self, contact: PlanarContact, a: str, b: str) -> TouchArea:
        """`contact` between `a` and `b` as points spread evenly over it, no nearer than the finest slab of either."""
        normal = np.asarray(contact.normal, float) * (1.0 if contact.a == a else -1.0)
        pitches = [s.pitch / MM for name in (a, b) for s in self.slabs(name)]
        points = _spread(contact, normal, min(pitches, default=np.inf))
        depths = []
        for name, into in ((a, -normal), (b, normal)):
            tri = self._of(name)[0]
            some = points[:: max(1, len(points) // 5)]
            found = [d for d in (_depth(tri, p, into) for p in some) if d is not None] if len(tri) else []
            depths.append(float(np.median(found)) * MM if found else None)
        return TouchArea(contact.area * MM ** 2, tuple(tuple(float(x) for x in p) for p in points * MM),
                     tuple(float(x) for x in normal), tuple(depths))


def _spread(contact: PlanarContact, normal: np.ndarray, pitch: float) -> np.ndarray:
    """Points of equal shares of `contact`, mm: a grid over it `pitch` apart (`MOST` along its longer side), those on
    it; its centre alone where it is smaller than that."""
    faces = face_triangles(list(contact.faces), deflection=COARSE)
    centre = np.asarray(contact.centre, float)[None]
    if faces is None:
        return centre
    tri = np.concatenate(faces)
    edges = (tri[:, [1, 2, 0]] - tri).reshape(-1, 3)
    u = edges[int(np.argmax((edges ** 2).sum(axis=1)))]
    u = u / np.linalg.norm(u)
    v = np.cross(normal, u)
    flat = np.stack([tri @ u, tri @ v], axis=-1)
    lo, hi = flat.min(axis=(0, 1)), flat.max(axis=(0, 1))
    step = max(pitch, float((hi - lo).max()) / MOST)
    counts = np.ceil((hi - lo) / step - 1e-9).astype(int).clip(1)
    if counts.max() == 1:
        return centre
    grid = np.stack(np.meshgrid(*(l + (np.arange(n) + 0.5) * (h - l) / n for l, h, n in zip(lo, hi, counts)),
                                indexing="ij"), axis=-1).reshape(-1, 2)
    a, b, c = (flat[:, i][None] for i in range(3))
    p = grid[:, None]

    def side(s, t):
        return (t[..., 0] - s[..., 0]) * (p[..., 1] - s[..., 1]) - (t[..., 1] - s[..., 1]) * (p[..., 0] - s[..., 0])

    turns = np.stack([side(a, b), side(b, c), side(c, a)])
    on = ((turns >= -1e-9).all(axis=0) | (turns <= 1e-9).all(axis=0)).any(axis=1)
    kept = grid[on]
    if not len(kept):
        return centre
    height = float(np.asarray(contact.centre) @ normal)
    return kept[:, :1] * u + kept[:, 1:] * v + height * normal


__all__ = ["BodyReader"]
