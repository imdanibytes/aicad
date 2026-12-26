"""A sliced file held against the part it is of, layer by layer (`read_laid`): what of the part it leaves out, what it lays past the
part, what starts or reaches out in mid-air, where its supports touch the part, and which of them no straight tool gets to.

The part's own section at each layer comes from the design, never from the slicer. Pure Python and numpy."""
from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage

from aicad.kits.slicing.laid_layers import CellGrid, LaidLayer

BLOCKS = 6e6  # at most, in the model the supports' way out is read on
ROUND = np.ones((3, 3), bool)
WAYS = [(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if (x, y, z) != (0, 0, 0)]
NOTHING, PART, SUPPORT = 0, 1, 2  # what a cell's topmost layer so far is


@dataclass(frozen=True)
class PrintRules:
    """What a print is held to (mm): `wide`, the band inside an outline that must be laid (0: all of the section); `near`, how far off a
    cell may lie along either axis; `gap`, the air left between a support and what it holds; `reach`, how far a layer may run from what
    holds it; `tool`, the width of what the supports are taken off with."""

    wide: float
    near: float
    gap: float
    reach: float
    tool: float


@dataclass(eq=False)
class Fault:
    """One thing wrong: how much of it (mm², mm³ or mm, as its field says), the worst place (mm) and how bad it is there."""

    much: float = 0.0
    at: tuple | None = None
    worst: float = 0.0

    def add(self, much: float, worst: float, at: tuple) -> None:
        self.much += much
        if worst > self.worst:
            self.worst, self.at = worst, at


@dataclass(eq=False)
class LaidFound:
    """What `read_laid` found: `missing` (mm³ of the part not laid), `past` (mm³ laid as the part outside it), `adrift` (mm² laid
    on nothing), `reaching` (mm out from what holds it, where that is too far), `hangs` (mm: the farthest out anywhere), `stuck` (mm³ of
    support no tool gets to); `touches` (n, 3), the middles of the part's cells a support holds or stands on, each `cell` mm² of it; the
    part's and its supports' volume (mm³)."""

    missing: Fault = field(default_factory=Fault)
    past: Fault = field(default_factory=Fault)
    adrift: Fault = field(default_factory=Fault)
    reaching: Fault = field(default_factory=Fault)
    stuck: Fault = field(default_factory=Fault)
    hangs: float = 0.0
    touches: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))
    cell: float = 0.0
    part: float = 0.0
    support: float = 0.0

    @property
    def touch(self) -> float:
        """How much of the part supports touch (mm²)."""
        return len(self.touches) * self.cell


def grown(cells: np.ndarray, far: float) -> np.ndarray:
    """`cells` and those within `far` cells of them along either axis."""
    wide = 2 * round(far) + 1
    out = cells.astype(np.uint8)
    for axis in (0, 1):
        out = ndimage.maximum_filter1d(out, wide, axis, mode="constant")
    return out.astype(bool)


def shrunk(cells: np.ndarray, far: float) -> np.ndarray:
    return ~grown(~np.pad(cells, 1), far)[1:-1, 1:-1]


class SectionCells:
    """The part's section in cells at one height after another: `inside`, `loose` (it and all `near` it) and `band` (what of it
    must be laid). Worked out once for the layers that share a section."""

    def __init__(self, grid: CellGrid, rules: PrintRules):
        self.grid, self.rules, self.region = grid, rules, None

    def turn_to(self, region) -> None:
        if region is self.region:
            return
        self.region, near = region, self.rules.near / self.grid.size
        self.inside = self.grid.filled(region)
        self.loose = grown(self.inside, near)
        self.band = self.inside & ~shrunk(self.inside, self.rules.wide / self.grid.size) if self.rules.wide else self.inside


def _largest(cells: np.ndarray, grid: CellGrid, z: float) -> tuple:
    """`(its area (mm²), its middle (mm))` of the largest patch of `cells`."""
    marks, count = ndimage.label(cells, ROUND)
    sizes = np.bincount(marks.ravel())[1:]
    k = int(sizes.argmax())
    rows, columns = np.nonzero(marks == k + 1)
    pick = len(rows) // 2
    x, y = grid.centres(rows[pick], columns[pick])
    return float(sizes[k]) * grid.size**2, (float(x), float(y), z)


def read_laid(layers, section_at, grid: CellGrid, rules: PrintRules, tall: float, lift: float = 0.0) -> LaidFound:
    """`layers` (`LaidLayer`, the first up) held against the part, `tall` mm, whose own bottom is `lift` over what the print stands on;
    `section_at(z)` gives its section, a shapely region, `z` over its bottom. A place found is `(x, y, z over its bottom)`."""
    found, own, cell = LaidFound(cell=grid.size**2), SectionCells(grid, rules), grid.size**2
    top, kind = np.full((grid.ny, grid.nx), -np.inf), np.zeros((grid.ny, grid.nx), np.uint8)
    blocks, touches, whole, before = SupportBlocks(grid, rules), [], 0.0, grid.empty
    for laid in layers:
        low, high = laid.low - lift, laid.high - lift
        own.turn_to(section_at((low + high) / 2))
        part, support = _told_apart(laid, own)
        thick = high - low
        if part.any():
            _left_out(found, section_at, whole, low, thick, grid, rules.near)
            before = _against(found, own, part, laid.support is None, thick, high, grid, before)
            whole = high
        both, floor = part | support, laid.low <= 1e-6
        if not floor and both.any():
            held = top >= low - rules.gap - thick / 2
            _in_the_air(found, both, part, held, low, rules, grid)
            for cells, on in ((part, SUPPORT), (support, PART)):
                rows, columns = np.nonzero(cells & held & (kind == on))
                if len(rows):
                    touches.append(np.column_stack((*grid.centres(rows, columns), np.full(len(rows), low))))
        top[both], kind[part], kind[support] = high, PART, SUPPORT
        found.part += part.sum() * cell * thick
        found.support += support.sum() * cell * thick
        blocks.add(low, high, own.inside, support)
    _left_out(found, section_at, whole, tall, 2 * rules.near, grid, rules.near)
    if touches:
        found.touches = np.concatenate(touches)
    blocks.read(found.stuck)
    return found


def _left_out(found, section_at, low: float, high: float, thick: float, grid, near: float) -> None:
    """The part between `low` and `high`, where no layer lays any of it, unless that is less than half a layer, or about one of an edge
    thinning out to nothing."""
    section = section_at((low + high) / 2) if high > low + thick / 2 else None
    if section is None or section.is_empty:
        return
    cells = grid.filled(section)
    if high < low + 1.5 * thick and not shrunk(cells, near / grid.size).any():
        return
    area, at = _largest(cells, grid, high) if cells.any() else (section.area, (*section.centroid.coords[0], high))
    found.missing.add(section.area * (high - low), area, at)


def _told_apart(laid: LaidLayer, own: SectionCells) -> tuple:
    if laid.support is not None:
        return laid.part, laid.support
    return laid.part & own.loose, laid.part & ~own.loose  # a resin's supports are what is not the part


def _against(found, own, part, by_place: bool, thick, z, grid, before) -> np.ndarray:
    """The layer against the part's section: what is laid outside it, and what of it is not laid, here nor in the layer under it
    (`before`, what that one missed), as a slope's edge thins out to nothing within one layer. What this one misses."""
    missing = own.band & ~part
    if missing.any():
        missing &= ~grown(part, own.rules.near / grid.size)
    past = np.zeros_like(part) if by_place else part & ~own.loose
    for fault, cells in ((found.missing, missing & before), (found.past, past)):
        if cells.any():
            area, at = _largest(cells, grid, z)
            fault.add(cells.sum() * grid.size**2 * thick, area, at)
    return missing


def _in_the_air(found, both, part, held, z, rules, grid) -> None:
    """What of the layer has nothing under it, and how far what has runs out from there."""
    if held[both].all():
        return
    marks, count = ndimage.label(both, ROUND)
    stands = np.zeros(count + 1, bool)
    stands[np.unique(marks[held & both])] = True
    adrift = both & ~stands[marks]
    if adrift.any():
        area, at = _largest(adrift, grid, z)
        found.adrift.add(adrift.sum() * grid.size**2, area, at)
    held = held & both
    out = part & ~held & ~adrift
    if out.any() and (out & ~grown(held, 0.7 * found.hangs / grid.size)).any():
        far = ndimage.distance_transform_edt(~held) * out * grid.size
        j, i = np.unravel_index(int(far.argmax()), far.shape)
        found.hangs = max(found.hangs, float(far[j, i]))
        if far[j, i] > max(rules.reach, found.reaching.worst):
            x, y = grid.centres(j, i)
            found.reaching.add(0.0, float(far[j, i]), (float(x), float(y), z))


class SupportBlocks:
    """The part and its supports in coarser blocks, to read which supports a straight tool as wide as `rules.tool` gets to from
    outside, along one of 26 ways, past the part. Other supports don't stop it: they come off first."""

    def __init__(self, grid: CellGrid, rules: PrintRules):
        self.grid, self.rules, self.layers = grid, rules, []

    def add(self, low, high, part, support) -> None:
        self.layers.append((low, high, np.packbits(part), np.packbits(support)))

    def read(self, stuck: Fault) -> None:
        grid, shape = self.grid, (self.grid.ny, self.grid.nx)
        if not any(s.any() for *_, s in self.layers):
            return
        bottom, top = self.layers[0][0], max(high for _, high, *_ in self.layers)
        size = max(self.rules.tool / 4, (grid.nx * grid.ny * grid.size**2 * (top - bottom) / BLOCKS) ** (1 / 3))
        k = max(1, round(size / grid.size))
        size = k * grid.size
        ny, nx, nz = -(-grid.ny // k), -(-grid.nx // k), int(np.ceil((top - bottom) / size)) + 1
        part, support, solid = np.zeros((nz, ny, nx), bool), np.zeros((nz, ny, nx), bool), np.zeros((nz, ny, nx), np.float32)
        at = np.arange(0, grid.ny, k), np.arange(0, grid.nx, k)
        for low, high, p, s in self.layers:
            z = int(((low + high) / 2 - bottom) / size)
            for packed, block in ((p, part), (s, support)):
                cells = np.unpackbits(packed, count=grid.ny * grid.nx).reshape(shape)
                counts = np.add.reduceat(np.add.reduceat(cells, at[0], 0, dtype=np.int32), at[1], 1)
                block[z] |= counts > (k * k / 2 if block is part else 0)
                if block is support:
                    solid[z] += counts * grid.size**2 * (high - low)
        cut = support & ~part
        r = self.rules.tool / 2 / size
        room = np.pad(ndimage.distance_transform_edt(~np.pad(part, 1))[1:-1, 1:-1, 1:-1] >= r, 1, constant_values=True)
        open_ = np.zeros_like(room)
        for way in WAYS:
            open_ |= clear_along(room, way)
        got = ndimage.distance_transform_edt(~open_)[1:-1, 1:-1, 1:-1] <= r + 1.5  # a block, and its corner, of play
        left = cut & ~got
        if left.any():
            marks, count = ndimage.label(left, np.ones((3, 3, 3)))
            volumes = np.bincount(marks.ravel(), solid.ravel())[1:]
            n = int(volumes.argmax())
            z, j, i = np.argwhere(marks == n + 1)[np.count_nonzero(marks == n + 1) // 2]
            stuck.add(float(volumes.sum()), float(volumes[n]),
                      (float(grid.x + (i + 0.5) * size), float(grid.y + (j + 0.5) * size), float(bottom + (z + 0.5) * size)))


def clear_along(room: np.ndarray, way: tuple) -> np.ndarray:
    """The blocks of `room` (z, y, x) from which going `way` (x, y, z) leaves it through nothing but room."""
    step = way[::-1]
    axis = next(a for a in range(3) if step[a])
    turned, others = np.moveaxis(room, axis, 0), [step[a] for a in range(3) if a != axis]
    out, last = np.zeros_like(turned), np.ones(turned.shape[1:], bool)
    order = range(len(turned)) if step[axis] < 0 else range(len(turned) - 1, -1, -1)
    for n in order:
        beyond = np.ones_like(last)
        to, from_ = [], []
        for d in others:
            to.append(slice(None, -1) if d > 0 else slice(1, None) if d < 0 else slice(None))
            from_.append(slice(1, None) if d > 0 else slice(None, -1) if d < 0 else slice(None))
        beyond[tuple(to)] = last[tuple(from_)]
        last = out[n] = turned[n] & beyond
    return np.moveaxis(out, 0, axis)


__all__ = ["Fault", "LaidFound", "PrintRules", "clear_along", "read_laid"]
