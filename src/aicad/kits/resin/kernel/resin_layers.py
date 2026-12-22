"""A body read layer by layer in the way it prints from resin: `read(shape, direction, ...)`.

The body is turned so `direction` (its print direction, in its own axes) is up, meshed, and cut into cubes: its
`Layers.solid[k, j, i]` says whether the cube `k` layers up is material, sampled at its centre. The first layer is the
one on the build plate; the film lies on each layer in turn as it is cured, so while layer `k` cures, the layers over
it do not exist yet. From that come:

- **ledges** (`LayerReading.ledges`): material whose underside is flatter than `max_overhang` and starts over nothing,
  measured by how far it reaches from the material beside it that holds it (half a ceiling's span; a cantilever's
  whole length; without end for an island) and, where material holds it on both sides, by its span between them.
  Material that spans no more than `max_bridge` holds what lies beside it, as the walls do (the rim of a hole through
  a ceiling). Further than `max_ledge` from all that holds it, it needs a support. The support is `inside` where it would
  stand on the part, or where the layer below closes round it;
- **cups** (`LayerReading.cups`): resin with no way out while a layer cures: a hollow the part (or the build plate) closes
  behind and all round, its mouth on the film. Each is followed up the layers and joined to what it opens into, so a
  vent counts from the layer it opens in, not before. A hollow that no layer ever opens, and that does not open onto
  the plate either (taking the part off opens it), is `closed`;
- **the largest layer** (`LayerReading.largest`), and the size it takes on the printer.

A part with a flat face lying lowest prints on the plate (`on_plate`), which then closes what opens onto it; any other
stands on supports, clear of it. A cube is the body's longest side over `cells`, no finer than `FINEST`: a vent or a
gap narrower than a cube can be missed, as can a wall."""
import math
from dataclasses import dataclass

import numpy as np
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepExtrema import BRepExtrema_SupportType
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Pnt
from scipy import ndimage

from aicad.core.vec import face_axes
from aicad.errors import AicadError
from aicad.kernel.common import np_unit
from aicad.kernel.faces import centroid, edges_of, faces_of, is_planar, plane_normal, vertices_of
from aicad.kernel.triangulate import face_triangles

CELLS = 320  # cubes along the body's longest side, for the lints' own reading
DEFLECTION = 0.05  # mm: the mesh's chord error, half the finest cube
FINEST = 0.1  # mm: the finest cube
FLAT = 1e-6  # how far off straight down a face lying on the plate may look (1 less its normal's cosine)
# where a cube's centre lies on its grid, off the round numbers models are drawn to, so no sample falls on an edge
OFF_GRID = (0.4871, 0.5113)
LEAST = 1.0  # mm²: a ledge or a cup smaller than this is not read
LINES = ((0, 1), (1, 0), (1, 1), (1, -1), (1, 2), (2, 1), (1, -2), (2, -1))  # the ways a span is measured, in cells
ALL_ROUND = np.ones((3, 3, 3), dtype=bool)


@dataclass(frozen=True)
class Ledge:
    """Material that needs supports: `area` (mm², seen from below) of it past `max_ledge`, its furthest `reach` (mm,
    inf for an island), the `span` (mm) of most of it, held on both sides (inf where most is not), whether its supports would stand `inside` the part, and its `point` (the part's own axes)."""

    area: float
    reach: float
    span: float
    inside: bool
    point: tuple


@dataclass(frozen=True)
class Cup:
    """A hollow with no way out while its widest layer cures: its mouth's `area` (mm²) there, its `depth` behind it
    (mm), whether it stays `closed` in the finished part, and a `point` in it (the part's own axes)."""

    area: float
    depth: float
    closed: bool
    point: tuple


@dataclass(frozen=True)
class LayerReading:
    """What `read` finds (the module docstring): `size` is the footprint's two sides, the longer first, and the
    height (mm); `largest` the largest layer's area (mm²), `largest_at` how far up it is (mm)."""

    on_plate: bool
    size: tuple
    largest: float
    largest_at: float
    ledges: tuple
    cups: tuple


class _Hollows:
    """The layers' voids joined upward into hollows (a union-find over their labels). Each root's record is
    `[vented, first layer, last layer, widest area, its layer, its depth there (layers), a cell of it]`."""

    def __init__(self):
        self.parent, self.record = [], []

    def new(self, vented: bool, k: int) -> int:
        self.parent.append(len(self.parent))
        self.record.append([vented, k, k, 0, k, 0, None])
        return len(self.parent) - 1

    def root(self, i: int) -> int:
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def join(self, a: int, b: int) -> None:
        a, b = self.root(a), self.root(b)
        if a == b:
            return
        self.parent[b] = a
        mine, theirs = self.record[a], self.record[b]
        widest = max(mine, theirs, key=lambda r: r[3])
        self.record[a] = [mine[0] or theirs[0], min(mine[1], theirs[1]), max(mine[2], theirs[2]), *widest[3:]]


class Layers:
    """A body turned print direction up and cut into cubes (the module docstring)."""

    def __init__(self, shape, direction, cells: int = CELLS):
        self.shape = shape
        up = np_unit(direction)
        self.axes = np.array([*face_axes(tuple(up)), up])  # rows: across, across, up
        faces = faces_of(shape)
        mesh = face_triangles(faces, deflection=DEFLECTION)
        if mesh is None:
            raise AicadError("the body could not be meshed to read it layer by layer", code="feature-failed")
        corners = np.concatenate(mesh) @ self.axes.T
        self.low, high = corners.min(axis=(0, 1)), corners.max(axis=(0, 1))
        self.extent = high - self.low
        self.cell = max(FINEST, float(self.extent.max()) / cells)
        self.on_plate = any(is_planar(f) and float(np.dot(plane_normal(f), up)) < FLAT - 1 and
                            abs(self._height(f) - self.low[2]) < 1e-4 for f in faces)
        self._cut(corners)

    def _height(self, face) -> float:
        return float(np.dot(centroid(face), self.axes[2]))

    def _cut(self, corners: np.ndarray) -> None:
        """Fill `solid` and `under` (the cells whose underside is a face, each to that face's normal's part down)."""
        h = self.cell
        across = np.ceil(self.extent[:2] / h).astype(int) + 3  # a ring of cells clear of the body on every side
        self.origin = np.array([*(self.low[:2] - h * (1 + np.array(OFF_GRID))), self.low[2]])
        self.shape3 = (max(1, math.ceil(self.extent[2] / h - 0.5)), int(across[1]), int(across[0]))
        column, z, down = _crossings((corners - self.origin) / h - np.array([0.5, 0.5, 0.0]), self.shape3[2])
        k = np.clip(np.ceil(z - 0.5).astype(np.int64), 0, self.shape3[0])
        kept = k < self.shape3[0]
        at, down = k[kept] * (self.shape3[1] * self.shape3[2]) + column[kept], down[kept]
        flips = np.zeros(math.prod(self.shape3), dtype=bool)
        cells, times = np.unique(at, return_counts=True)
        flips[cells[times % 2 == 1]] = True  # two faces in one cube's height: a sliver, no material at its centre
        self.solid = np.logical_xor.accumulate(flips.reshape(self.shape3), axis=0)
        flat = self.solid.reshape(-1)
        starts = (down > 0) & flat[at]
        layer = self.shape3[1] * self.shape3[2]
        starts &= (at < layer) | ~flat[np.maximum(at - layer, 0)]
        self.under = at[starts], down[starts]

    def point(self, k: int, j: int, i: int) -> tuple:
        """The centre of a cell's underside, in the part's own axes."""
        p = self.origin + self.cell * np.array([i + 0.5, j + 0.5, k])
        return tuple(float(c) for c in p @ self.axes)

    def hollows(self) -> tuple:
        """`(cups, outside)`: every hollow that is a cup on some layer, and the cells of each layer's void that reach
        round the part's outside in that layer."""
        found, outside = _Hollows(), np.zeros(self.shape3, dtype=bool)
        labels = names = None  # the layer below's void labels, and each label's hollow
        for k, material in enumerate(self.solid):
            if k and np.array_equal(material, self.solid[k - 1]):
                outside[k] = outside[k - 1]
            else:
                below, before = labels, names
                labels, count = ndimage.label(~material)
                outside[k] = labels == labels[0, 0]
                # clear of the plate, resin reaches the first layer's voids from below
                names = [found.new(n == labels[0, 0] or (k == 0 and not self.on_plate), k) for n in range(1, count + 1)]
                if below is not None:
                    both = (below > 0) & (labels > 0)
                    pairs = np.unique(below[both].astype(np.int64) * (count + 1) + labels[both])
                    for pair in pairs:
                        a, b = divmod(int(pair), count + 1)
                        found.join(before[a - 1], names[b - 1])
                sizes = np.bincount(labels.ravel(), minlength=count + 1)[1:]
            areas: dict = {}  # hollow -> its cells in this layer, and its label there
            for n, name in enumerate(names):
                root = found.root(name)
                area, _ = areas.get(root, (0, n))
                areas[root] = area + int(sizes[n]), n
            for root, (area, n) in areas.items():
                record = found.record[root]
                record[2] = k
                if not record[0] and area >= record[3]:
                    record[3:] = area, k, k + 1 - record[1], (labels, n + 1)
        cups = []
        for name in range(len(found.parent)):
            if found.root(name) != name or found.record[name][6] is None:
                continue
            vented, first, last, area, k, depth, (where, label) = found.record[name]
            mouth = area * self.cell ** 2
            if mouth < LEAST:
                continue
            j, i = np.argwhere(where == label)[0]
            cups.append(Cup(mouth, depth * self.cell, not vented and 0 < first and last < self.shape3[0] - 1,
                            self.point(k, int(j), int(i))))
        return tuple(cups), outside

    def ledges(self, max_overhang: float, max_ledge: float, max_bridge: float, outside: np.ndarray) -> tuple:
        """Every ledge past `max_ledge` and, held on both sides, `max_bridge` (mm), of the undersides flatter than `max_overhang` (deg from vertical)."""
        at, down = self.under
        layer = self.shape3[1] * self.shape3[2]
        flat = at[(down > math.sin(math.radians(max_overhang)) + 1e-3) & ((at >= layer) | (not self.on_plate))]
        marked = np.zeros(self.shape3, dtype=bool)
        marked.reshape(-1)[flat] = True
        labels, _ = ndimage.label(marked, ALL_ROUND)
        lowest = np.where(self.solid.any(axis=0), self.solid.argmax(axis=0), self.shape3[0])
        out = []
        margin = math.ceil(max_ledge / self.cell) + 3
        for n, (ks, js, is_) in enumerate(ndimage.find_objects(labels), start=1):
            js = slice(max(0, js.start - margin), js.stop + margin)
            is_ = slice(max(0, is_.start - margin), is_.stop + margin)
            mine = labels[ks, js, is_] == n
            over = mine.any(axis=0)
            level = np.where(over, ks.start + mine.argmax(axis=0), 0)
            reach = self._reach(over, level, (js, is_))
            far = over & (reach > max_ledge + self.cell / 2)
            if far.any():
                span = self._span(over, level, (js, is_))
                far &= ~self._beside(over & (span <= max_bridge + self.cell), over, max_ledge)
            if far.sum() * self.cell ** 2 < LEAST:
                continue
            below = np.maximum(level - 1, 0)
            j, i = np.ogrid[js.start:js.start + over.shape[0], is_.start:is_.start + over.shape[1]]
            closed = (level > 0) & ~outside[below, j, i]
            inside = far & ((lowest[js, is_] < level) | closed)
            for cells, within in ((inside, True), (far & ~inside, False)):
                area = float(cells.sum()) * self.cell ** 2
                if area < LEAST:
                    continue
                a, b = np.unravel_index(np.argmax(np.where(cells, reach, -1.0)), over.shape)
                out.append(Ledge(area, float(reach[cells].max()), float(np.median(span[cells])), within,
                                 self.point(int(level[a, b]), js.start + int(a), is_.start + int(b))))
        return tuple(out)

    def _reach(self, over: np.ndarray, level: np.ndarray, window: tuple) -> np.ndarray:
        """How far (mm) each cell of a ledge (`over`, starting at layer `level`) lies from the nearest cell beside it
        whose material is there a layer sooner, which holds it; inf where nothing does."""
        held = np.zeros_like(over)
        solid = self.solid[(slice(None), *window)]
        rows, columns = np.nonzero(over & (level > 0))
        for dj, di in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            j, i = rows + dj, columns + di
            ok = (j >= 0) & (j < over.shape[0]) & (i >= 0) & (i < over.shape[1])
            j, i, k = j[ok], i[ok], level[rows[ok], columns[ok]] - 1
            holds = ~over[j, i] & solid[k, j, i]
            held[j[holds], i[holds]] = True
        if not held.any():
            return np.where(over, math.inf, 0.0)
        return ndimage.distance_transform_edt(~held) * self.cell

    def _beside(self, held: np.ndarray, over: np.ndarray, far: float) -> np.ndarray:
        """The cells of a ledge within `far` (mm) of those `held`, measured through the ledge: not across a gap."""
        for step in range(round(far / self.cell)):  # square and cross by turns: near enough a circle
            held = ndimage.binary_dilation(held, ALL_ROUND[0] if step % 2 else None, mask=over)
        return held

    def _span(self, over: np.ndarray, level: np.ndarray, window: tuple) -> np.ndarray:
        """The shortest straight line (mm) over a ledge through each of its cells that ends on material there a layer
        sooner at both ends, of the lines along `LINES`; inf where none does."""
        pad = 2  # the longest step of `LINES`
        solid = np.pad(self.solid[(slice(None), *window)], ((0, 0), (pad, pad), (pad, pad)))
        j, i = np.nonzero(np.pad(over, pad))
        every = np.arange(len(j))
        index = np.full(solid.shape[1:], -1)
        index[j, i] = every
        below = level[j - pad, i - pad] - 1
        best = np.full(len(j), math.inf)
        for dj, di in LINES:
            cells, held = np.ones(len(j), dtype=int), np.ones(len(j), dtype=bool)
            for s in (1, -1):
                y, x = j + s * dj, i + s * di
                beyond = index[y, x]
                last = beyond < 0  # the line leaves the ledge here: is what it meets there holding it?
                holds = last & (below >= 0) & solid[np.maximum(below, 0), y, x]
                end, steps = np.where(last, every, beyond), (~last).astype(int)
                while not np.array_equal(further := end[end], end):  # twice as far each time
                    steps, end = steps + steps[end], further
                cells += steps
                held &= holds[end]
            best = np.where(held, np.minimum(best, cells * math.hypot(dj, di) * self.cell), best)
        out = np.zeros(over.shape)
        out[over] = best
        return out


def _crossings(corners: np.ndarray, width: int) -> tuple:
    """`(column, z, down)`: where each column of cells, a line up through its centre, crosses the triangles `corners`
    (`(n, 3, 3)`, in cells, a column's centre on whole numbers): the column's index (row by row of `width`), the
    height, and how far the triangle's outward normal looks down (1 straight down, negative up)."""
    a, b, c = corners[:, 0], corners[:, 1], corners[:, 2]
    normal = np.cross(b - a, c - a)
    size = np.linalg.norm(normal, axis=1)
    keep = np.abs(normal[:, 2]) > 1e-9 * np.maximum(size, 1e-12)  # an upright triangle crosses no column
    corners, normal, size = corners[keep], normal[keep], size[keep]
    ys = corners[:, :, 1]
    first = np.ceil(ys.min(axis=1)).astype(np.int64)
    tri, row = _spread(first, np.ceil(ys.max(axis=1)).astype(np.int64) - first)
    # the two sides of the triangle its row crosses, each at one x
    x = np.full((len(tri), 3), np.nan)
    for e in range(3):
        p, q = corners[tri, e], corners[tri, (e + 1) % 3]
        cut = (p[:, 1] < row) != (q[:, 1] < row)
        x[cut, e] = p[cut, 0] + (row[cut] - p[cut, 1]) * (q[cut, 0] - p[cut, 0]) / (q[cut, 1] - p[cut, 1])
    if not len(tri):
        return np.empty(0, np.int64), np.empty(0), np.empty(0)
    start = np.ceil(np.nanmin(x, axis=1)).astype(np.int64)
    line, column = _spread(start, np.ceil(np.nanmax(x, axis=1)).astype(np.int64) - start)
    tri, row = tri[line], row[line]
    n, p = normal[tri], corners[tri, 0]
    z = p[:, 2] - (n[:, 0] * (column - p[:, 0]) + n[:, 1] * (row - p[:, 1])) / n[:, 2]
    z = np.clip(z, corners[tri, :, 2].min(axis=1), corners[tri, :, 2].max(axis=1))
    return row * width + column, z, -n[:, 2] / size[tri]


def _spread(start: np.ndarray, count: np.ndarray) -> tuple:
    """`(which, value)`: each of `start`'s runs of `count` whole numbers laid end to end."""
    count = np.maximum(count, 0)
    which = np.repeat(np.arange(len(start)), count)
    return which, start[which] + np.arange(len(which)) - np.repeat(np.cumsum(count) - count, count)


def read(shape, direction, *, max_overhang: float, max_ledge: float, max_bridge: float,
         cells: int = CELLS) -> LayerReading:
    """`shape` read layer by layer, printed with `direction` (its own axes) up: the module docstring says how.
    `max_overhang` in degrees from vertical, `max_ledge` and `max_bridge` in mm."""
    layers = Layers(shape, direction, cells)
    areas = layers.solid.sum(axis=(1, 2)) * layers.cell ** 2
    cups, outside = layers.hollows()
    across = sorted((float(e) for e in layers.extent[:2]), reverse=True)
    k = int(areas.argmax())
    return LayerReading(layers.on_plate, (*across, float(layers.extent[2])), float(areas[k]), k * layers.cell,
                   layers.ledges(max_overhang, max_ledge, max_bridge, outside), cups)


def face_near(shape, point):
    """The face of `shape` nearest `point` (a face of an edge or a corner that is nearest), None where OCCT cannot
    say."""
    found = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex(), shape)
    if not found.IsDone() or found.NbSolution() < 1:
        return None
    for i in range(1, found.NbSolution() + 1):
        if found.SupportTypeShape2(i) == BRepExtrema_SupportType.BRepExtrema_IsInFace:
            return TopoDS.Face(found.SupportOnShape2(i))
    near = found.SupportOnShape2(1)
    return next((f for f in faces_of(shape) if any(near.IsSame(s) for s in _pieces(f))), None)


def _pieces(face) -> list:
    return [*edges_of(face), *vertices_of(face)]
