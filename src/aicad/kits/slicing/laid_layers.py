"""What a sliced file really lays down, layer by layer, read from the file itself: a filament printer's G-code (`read_gcode`) or a
resin printer's stack of pictures (`read_pictures`), each as `LaidLayer` layers on one grid of small cells.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import io
import math
import re
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from itertools import batched

import numpy as np
from PIL import Image, ImageDraw

from aicad.analysis.program import ProgramError
from aicad.fab.gcode_words import gcode_lines

SUPPORT, OUTSIDE = ("Support material", "Support material interface"), ("Skirt/Brim", "Wipe tower", "Custom", "")
FINEST, MOST = 0.1, 800  # mm, cells: the size of a cell, and how many the part's longer side may take


@dataclass(frozen=True)
class CellGrid:
    """`nx` by `ny` square cells of `size` mm in plan, the first one's corner at (`x`, `y`)."""

    x: float
    y: float
    size: float
    nx: int
    ny: int

    @classmethod
    def round(cls, low, high, margin: float) -> "CellGrid":
        """The grid over the plan box from `low` to `high` and `margin` mm round it."""
        span = max(high[0] - low[0], high[1] - low[1]) + 2 * margin
        size = max(FINEST, span / MOST)
        nx, ny = (math.ceil((high[i] - low[i] + 2 * margin) / size) for i in (0, 1))
        return cls(low[0] - margin, low[1] - margin, size, nx, ny)

    @property
    def empty(self) -> np.ndarray:
        return np.zeros((self.ny, self.nx), bool)

    def cells(self, points) -> np.ndarray:
        """`points` (mm, in plan) in cells, a cell's centre at a whole number."""
        return (np.asarray(points, float)[..., :2] - (self.x, self.y)) / self.size - 0.5

    def centres(self, rows, columns) -> tuple:
        """The middles (mm) of those cells, `(x, y)`."""
        return self.x + (columns + 0.5) * self.size, self.y + (rows + 0.5) * self.size

    def filled(self, region) -> np.ndarray:
        """The cells whose middle is in `region`, a shapely polygon or several."""
        turns = np.zeros((self.ny, self.nx + 1), np.int32)
        rings = [r for p in getattr(region, "geoms", [region]) if not p.is_empty for r in (p.exterior, *p.interiors)]
        for ring in rings:  # along a row, each line of an outline that is passed goes in or out
            at = self.cells(ring.coords)
            (x0, y0), (x1, y1) = at[:-1].T, at[1:].T
            first = np.clip(np.ceil(np.minimum(y0, y1)), 0, self.ny).astype(int)
            count = np.clip(np.ceil(np.maximum(y0, y1)), 0, self.ny).astype(int) - first
            line = np.repeat(np.arange(len(count)), count)
            row = np.arange(len(line)) - np.repeat(np.cumsum(count) - count, count) + first[line]
            passed = x0[line] + (row - y0[line]) * (x1 - x0)[line] / (y1 - y0)[line]
            np.add.at(turns, (row, np.clip(np.ceil(passed), 0, self.nx).astype(int)), 1)
        return np.cumsum(turns, axis=1)[:, :-1] % 2 == 1


@dataclass(frozen=True, eq=False)
class LaidLayer:
    """What is laid between the heights `low` and `high` (mm over what the part stands on): the cells of the `part` and of the
    `support`. A resin picture shows both alike: its `support` is None."""

    low: float
    high: float
    part: np.ndarray
    support: np.ndarray | None


@dataclass(eq=False)
class BeadLines:
    """The lines of filament laid at one height, `thick` (mm): their ends (mm), widths, and kind (0 the part, 1 its support)."""

    thick: float
    ends: list = field(default_factory=list)
    widths: list = field(default_factory=list)
    kinds: list = field(default_factory=list)


@dataclass(frozen=True, eq=False)
class GcodeRead:
    """A G-code file read: `heights`, `{top of a layer: BeadLines}`; the `filament` its moves push out, the start code's
    purge with it, and what the slicer `said` it was (both mm); the `seconds` it said it takes, and how much of the filament is
    the part and its support (mm³); `reach`, the lowest and highest corner (mm, on the bed) of all it lays."""

    heights: dict
    filament: float
    said: float
    seconds: float
    part: float
    support: float
    reach: tuple


def _said(text: str, what: str, form: str) -> str:
    found = re.search(rf"^; {what} = {form}$", text, re.M)
    if found is None:
        raise ProgramError(f"PrusaSlicer's G-code does not say its {what.replace(chr(92), '')}", code="program-unsettled")
    return found.group(1)


def seconds_of(said: str) -> float:
    """`"1d 2h 3m 4s"` in seconds."""
    return sum(float(n) * {"d": 86400, "h": 3600, "m": 60, "s": 1}[u] for n, u in re.findall(r"(\d+)([dhms])", said))


def read_gcode(text: str, thick: float) -> GcodeRead:
    """`text`, of filament `thick` mm across, as PrusaSlicer writes it: its `;TYPE:`, `;WIDTH:` and `;HEIGHT:` notes say what
    each move lays, its words where and how much. A move it does not know (an arc, another unit) is refused, never skipped."""
    notes = {i: line for i, line in enumerate(text.splitlines(), 1) if line.startswith((";TYPE:", ";WIDTH:", ";HEIGHT:"))}
    told = iter(sorted(notes))
    after, kind, width, height = next(told, None), "", 0.0, 0.0
    low, high = [math.inf] * 2, [-math.inf] * 2
    at, pushed, most, far, relative_e, heights = [0.0, 0.0, 0.0], 0.0, 0.0, 0.0, False, {}
    solid, section = {0: 0.0, 1: 0.0}, math.pi * thick * thick / 4
    for number, line, words in gcode_lines(text):
        while after is not None and after < number:
            name, value = notes[after][1:].split(":", 1)
            if name == "TYPE":
                kind = value.strip()
            elif name == "WIDTH":
                width = float(value)
            else:
                height = float(value)
            after = next(told, None)
        if not words or words[0][0] != "G":
            if words and words[0][0] == "M" and int(float(words[0][1])) in (82, 83):
                relative_e = words[0][1] == "83"
            continue
        code, args = float(words[0][1]), {k: float(v) for k, v in words[1:]}
        if code == 92:
            far = args.get("E", far)
            continue
        if code in (2, 3, 20, 91) and kind != "Custom":
            raise ProgramError(f"line {number} of the G-code, {line!r}, is not a straight move in mm from the bed's zero: it is not read",
                               code="program-unsettled")
        if code not in (0, 1):
            continue
        to = [args.get(axis, was) for axis, was in zip("XYZ", at)]
        push = args.get("E", 0.0) if relative_e else args.get("E", far) - far
        far = args.get("E", far)
        pushed += push
        most = max(most, pushed)  # but for the last pull back
        if kind != "Custom":
            if push > 0 and to[:2] != at[:2]:
                low = [min(v, a - width / 2, b - width / 2) for v, a, b in zip(low, at, to)]
                high = [max(v, a + width / 2, b + width / 2) for v, a, b in zip(high, at, to)]
            if push > 0 and to[:2] != at[:2] and kind not in OUTSIDE:
                held = int(kind in SUPPORT)
                layer = heights.setdefault(round(to[2], 4), BeadLines(height))
                layer.thick = min(layer.thick, height)
                layer.ends.append((*at[:2], *to[:2]))
                layer.widths.append(width)
                layer.kinds.append(held)
                solid[held] += push * section
        at = to
    said = sum(map(float, _said(text, r"filament used \[mm\]", r"([\d., ]+)").split(",")))  # one figure for each tool
    seconds = seconds_of(_said(text, r"estimated printing time \(normal mode\)", r"([\ddhms ]+)"))
    before = 0.0
    for top, layer in sorted(heights.items()):  # a bridge's threads are thicker than its layer
        if 0 in layer.kinds:
            layer.thick, before = min(layer.thick, top - before), top
    return GcodeRead(dict(sorted(heights.items())), most, said, seconds, solid[0], solid[1], (low, high))


def bead_layers(read: GcodeRead, grid: CellGrid, shift: tuple):
    """The `LaidLayer` layers of a G-code, moved by `shift` (mm, in plan) onto the grid."""
    for high, layer in read.heights.items():
        pictures = [Image.new("1", (grid.nx, grid.ny)) for _ in range(2)]
        draws = [ImageDraw.Draw(p) for p in pictures]
        ends = np.array(layer.ends).reshape(-1, 2, 2) + shift
        ends = grid.cells(ends).reshape(-1, 4).tolist()
        for (x0, y0, x1, y1), width, held in zip(ends, layer.widths, layer.kinds):
            wide = width / grid.size
            draws[held].line((x0, y0, x1, y1), fill=1, width=max(1, round(wide)))
            r = max(wide / 2 - 0.5, 0)
            for x, y in ((x0, y0), (x1, y1)):  # round ends, as a bead's are
                draws[held].ellipse((x - r, y - r, x + r, y + r), fill=1)
        part, support = (np.array(p) for p in pictures)
        yield LaidLayer(max(high - layer.thick, 0.0), high, part, support & ~part)


@dataclass(frozen=True, eq=False)
class PictureRead:
    """A resin printer's file read: its `archive`, the `names` of its pictures from the first layer up, each `layer` mm thick; the
    `seconds` and the resin (mm³) its slicer `said` it takes; the screen's `size` and that of one `pixel` (x, y; mm), and
    how its pictures are stored: `upright`, on their side; `mirrored` (x, y); the `exposure` (s) of a layer and of the first ones."""

    archive: bytes
    names: tuple
    layer: float
    seconds: float
    said: float
    pixel: tuple
    size: tuple
    upright: bool
    mirrored: tuple
    exposure: tuple


def read_pictures(data: bytes) -> PictureRead:
    """An SL1 file, as PrusaSlicer writes it: one picture of the whole screen a layer."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = tuple(sorted(n for n in archive.namelist() if n.endswith(".png") and "/" not in n))
        said = dict(line.split(" = ", 1) for file in ("config.ini", "prusaslicer.ini")
                    for line in archive.read(file).decode().splitlines() if " = " in line)
    dots = [int(said[f"display_pixels_{a}"]) for a in "xy"]
    size = [float(said["display_width"]), float(said["display_height"])]
    return PictureRead(data, names, float(said["layerHeight"]), float(said["printTime"]), 1000 * float(said["usedMaterial"]),
                       (size[0] / dots[0], size[1] / dots[1]), tuple(size), said["display_orientation"] == "portrait",
                       tuple(said[f"display_mirror_{a}"] == "1" for a in "xy"),
                       tuple(float(said.get(k, "0")) for k in ("expTime", "expTimeFirst")))


def picture_layers(read: PictureRead, grid: CellGrid, shift: tuple, tally: list):
    """The `LaidLayer` layers of a resin file, moved by `shift` onto the grid. `tally` gets each picture's `(cured area (mm²), whether it
    runs to the screen's edge)`."""
    x, y = grid.centres(np.arange(grid.ny), np.arange(grid.nx))
    (wide, high), (flip_x, flip_y) = read.size, read.mirrored
    x, y = x - shift[0], y - shift[1]
    if read.upright:  # stored on its side: the bed's y runs along a picture's rows
        x, y = (y if flip_x else high - y), (x if flip_y else wide - x)
    else:
        x, y = (wide - x if flip_x else x), (y if flip_y else high - y)
    pitch = read.pixel[::-1] if read.upright else read.pixel
    i, j = np.floor(x / pitch[0]).astype(int), np.floor(y / pitch[1]).astype(int)
    dot = read.pixel[0] * read.pixel[1] / 255
    for k, (box, cured, at_edge) in enumerate(lit_pictures(read)):
        left, upper, tall, long = *box, *cured.shape
        tally.append((float(cured.sum(dtype=np.int64)) * dot, at_edge))
        column, row = i - left, j - upper
        seen = cured[np.ix_(np.clip(row, 0, tall - 1), np.clip(column, 0, long - 1))] > 127
        seen &= ((row >= 0) & (row < tall))[:, None] & ((column >= 0) & (column < long))[None, :]
        yield LaidLayer(k * read.layer, (k + 1) * read.layer, seen.T if read.upright else seen, None)


def lit_pictures(read: PictureRead, only=None):
    """Each picture's lit part, `((its left, its top), its dots, whether it runs to the screen's edge)`: a screen has millions, and a part lights few.
    `only`: the numbers of those wanted."""
    def lit(data: bytes) -> tuple:
        picture = Image.open(io.BytesIO(data))
        picture = picture if picture.mode == "L" else picture.convert("L")
        found = picture.getbbox()
        box = found or (0, 0, 1, 1)
        at_edge = found is not None and (0 in found[:2] or found[2] == picture.width or found[3] == picture.height)
        return box[:2], np.asarray(picture.crop(box)), at_edge
    with zipfile.ZipFile(io.BytesIO(read.archive)) as archive, ThreadPoolExecutor(max_workers=4) as pool:
        for some in batched(read.names if only is None else [read.names[k] for k in only], 32):
            yield from pool.map(lit, [archive.read(n) for n in some])


def pictures_apart(one: PictureRead, other: PictureRead) -> int:
    """How many layers of two files have pictures that differ, by more than the grey some forms round off (1 in 255)."""
    def same(a: tuple, b: tuple) -> bool:
        (left, upper), (wide, high) = np.minimum(a[0], b[0]), np.maximum(*(np.add(at, cured.shape[::-1]) for at, cured, _ in (a, b)))
        both = np.zeros((2, high - upper, wide - left), np.int16)  # what is lit least may be dark in the other, and out of its box
        for whole, ((x, y), cured, _) in zip(both, (a, b)):
            whole[y - upper:y - upper + cured.shape[0], x - left:x - left + cured.shape[1]] = cured
        return np.abs(both[0] - both[1]).max() <= 1
    alike = sum(same(a, b) for a, b in zip(lit_pictures(one), lit_pictures(other)))
    return max(len(one.names), len(other.names)) - alike


__all__ = ["BeadLines", "CellGrid", "GcodeRead", "LaidLayer", "PictureRead", "bead_layers", "lit_pictures", "picture_layers", "pictures_apart",
           "read_gcode", "read_pictures", "seconds_of"]
