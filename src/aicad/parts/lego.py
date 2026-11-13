"""LEGO System bricks (the Lego example): the bricks, plates, slopes and baseplate as parts with their real geometry
(studs on top; tubes, pins and walls underneath), and a `Layout` that places them on the stud grid and reads which
brick holds which.

The geometry (`PITCH` and the rest, `LEGO_SIZES`): a stud every 8mm, a brick 9.6mm tall and a plate a third of that,
each brick 0.2mm short of its studs' span (0.1mm of play each side), a stud Ø4.8 x 1.7mm, walls 1.2mm and the top
1.0mm. Under a brick two or more studs wide, a tube sits between each four studs: its outside Ø6.51mm is the gap the
four studs leave (2·(4√2 − 2.4) = 6.514mm), so a stud pressed in from below touches the tube and is held between it
and the wall's rib. Under a brick one stud wide, a Ø3.2mm pin between each two studs touches the studs either side
(8 − 4.8 = 3.2). LEGO's own drawings are not open: these are the commonly published measurements, and the fit is
the nominal line contact (the clutch is the plastic's give, which aicad does not model).

`Layout` places bricks by stud and level (a level is a plate, 3.2mm), checks they sit on the grid with no two in the
same cell, and reads the clutch: brick B holds brick A where one of A's studs is under B (A's top level is B's
bottom). `held_from(base)` lists the bricks no chain of clutches reaches from the base: a model whose every brick is
reached stays together when lifted by its baseplate.

Each part is bought (process "none", ABS at 1.04g/cm³): its `designation` is LEGO's design number and name, so the
BOM groups by part and colour, as a LEGO parts list does. `Layout.add(..., colour="Red")` gives an element its LEGO
colour (`LEGO_COLOURS`, Rebrickable's sRGB values), which the renders draw and the BOM's colour column lists.

Pure Python apart from the parts' `build()`: never imports OCP or `aicad.kernel`."""
import re
from dataclasses import dataclass, field

from aicad.cards._core import Source
from aicad.core.features import Box, Cylinder, Extrude, Holes
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import deg, mm
from aicad.errors import AicadError

LEGO_SIZES = Source("LEGO brick dimensions, as commonly published", "pitch 8.0mm, brick 9.6mm, plate 3.2mm, stud "
                    "Ø4.8 x 1.7mm, wall 1.2mm, top 1.0mm, tube Ø6.51/Ø4.8mm, pin Ø3.2mm, 0.1mm play each side",
                    "typical", note="LEGO's own drawings are not open; the tube's and the pin's sizes follow from "
                    "the stud grid (the four-stud gap and the two-stud gap)")
LEGO_PARTS = Source("LEGO design numbers (as BrickLink and LDraw list them)", "3001 Brick 2 x 4 and the rest",
                    "public", note="the design number names the shape; the colour is a separate element number")

PITCH = 8.0  # mm, stud to stud
PLATE = 3.2  # mm, a plate's height: a level
BRICK = 3  # levels: a brick is three plates (9.6mm)
PLAY = 0.1  # mm, each side: a brick is 0.2mm short of its studs' span
STUD_R, STUD_H = 2.4, 1.7  # mm
WALL, TOP = 1.2, 1.0  # mm
TUBE_R = 6.51 / 2  # mm, outside
TUBE_BORE = 4.8  # mm
PIN_R = 1.6  # mm
BASE_T = 1.6  # mm, a baseplate's thickness under its studs (assumed: thin, as LDraw draws it)


class LegoError(AicadError):
    """A layout that is not one: a brick off the stud grid, two bricks in one cell, a size LEGO does not make."""

    code = "bad-feature-args"


def _studs(nx: int, ny: int) -> list[tuple[float, float]]:
    """The stud centres of an nx x ny footprint, about its centre (mm)."""
    return [((i - (nx - 1) / 2) * PITCH, (j - (ny - 1) / 2) * PITCH) for j in range(ny) for i in range(nx)]


class LegoPart(Part):
    """A LEGO element: `nx` x `ny` studs, `levels` plates tall. Its origin is the centre of its underside; +x along
    `nx`. A subclass sets the sizes, `number` (LEGO's design number) and `title`."""

    process = "none"
    material = "abs"
    nx, ny, levels = 1, 1, BRICK
    number, title = "", ""
    bought_source = LEGO_PARTS

    @property
    def designation(self) -> str:
        return f"LEGO {self.number} {self.title}"

    @property
    def height(self) -> float:
        return self.levels * PLATE

    def stud_top(self, body) -> None:
        """Studs on `body`'s top, one per cell."""
        h = self.height
        self.studs = Cylinder(STUD_R * mm, STUD_H * mm).at_each([(x * mm, y * mm, h * mm) for x, y in _studs(self.nx, self.ny)])

    def underside(self) -> None:
        """The tubes (two or more studs wide) or pins (one wide) under the top, `TOP` below it."""
        nx, ny, inside = self.nx, self.ny, self.height - TOP
        if nx >= 2 and ny >= 2:
            at = [(x * mm, y * mm, 0 * mm) for x, y in _studs(nx - 1, ny - 1)]
            self.tubes = Cylinder(TUBE_R * mm, inside * mm).at_each(at)
            self.bores = Holes(TUBE_BORE * mm, inside * mm).through(self.tubes.bottom)
        elif max(nx, ny) >= 2:
            n = max(nx, ny)
            at = [((x if nx > 1 else 0) * mm, (x if ny > 1 else 0) * mm, 0 * mm) for x, _ in _studs(n - 1, 1)]
            self.pins = Cylinder(PIN_R * mm, inside * mm).at_each(at)


class Brick(LegoPart):
    """A brick or plate: a box `levels` plates tall, hollow from below to `TOP` under its top, with studs on top and
    tubes or pins under it."""

    def build(self):
        nx, ny, h = self.nx, self.ny, self.height
        self.body = Box((nx * PITCH - 2 * PLAY) * mm, (ny * PITCH - 2 * PLAY) * mm, h * mm)
        self.hollow = Extrude(Sketch.rect((nx * PITCH - 2 * PLAY - 2 * WALL) * mm, (ny * PITCH - 2 * PLAY - 2 * WALL) * mm)
                              .on(self.body.bottom), (h - TOP) * mm, cut=True)
        self.stud_top(self.body)
        self.underside()




class Slope(LegoPart):
    """A 45° slope (LEGO's name: the face rises one brick over one stud, about 50°): `ny` rows deep, the back row
    (+y) flat with studs, the rest falling toward -y to a lip `LIP` high. Hollow from below: walls `WALL` thick, the
    sloped roof `DROP` thick measured straight down (thinner than the walls, so a stud pressed in under the low row
    clears it), with tubes or pins cut short where the slope comes down to them, joining its roof."""

    LIP = 1.6  # mm: the low edge's height (assumed: half a plate, as LDraw draws it)
    DROP = 1.3  # mm, straight down through the sloped roof: a stud under the low row clears it by 0.1mm (assumed)

    def outer(self, y: float) -> float:
        """The top's height (mm) at `y`, about the slope's centre."""
        b = self.ny * PITCH / 2 - PLAY
        crest = b - (PITCH - 2 * PLAY)
        return self.height if y >= crest else max(self.height - (crest - y), self.LIP)

    def build(self):
        nx, ny, h = self.nx, self.ny, self.height
        a, b = nx * PITCH / 2 - PLAY, ny * PITCH / 2 - PLAY
        crest = b - (PITCH - 2 * PLAY)  # y where the back row's flat meets the slope
        outer = [(-b, 0.0), (b, 0.0), (b, h), (crest, h), (-b, self.outer(-b))]
        self.body = Extrude(Sketch.polygon(points=[(v * mm, z * mm) for v, z in outer])
                            .at(-a * mm, 0 * mm, 0 * mm, axis="+x"), 2 * a * mm)
        w = b - WALL
        ceiling = h - TOP
        knee = crest - TOP + self.DROP  # where the inside's flat ceiling meets its slope
        inner = [(-w, 0.0), (w, 0.0), (w, ceiling), (knee, ceiling), (-w, self.outer(-w) - self.DROP)]
        self.hollow = Extrude(Sketch.polygon(points=[(v * mm, z * mm) for v, z in inner])
                              .at((a - WALL) * mm, 0 * mm, 0 * mm, axis="+x"), 2 * (a - WALL) * mm, cut=True)
        top = [(x, y) for x, y in _studs(nx, ny) if y > crest]
        self.studs = Cylinder(STUD_R * mm, STUD_H * mm).at_each([(x * mm, y * mm, h * mm) for x, y in top])
        if nx >= 2 and ny >= 2:
            at = _studs(nx - 1, ny - 1)
            # up into the sloped roof where it is lowest over the tube, 0.2mm: fused, and its top edge 1.1mm under
            # the slope's face, where a render's edge test cannot see it through the roof
            tall = min(self.outer(y - TUBE_R) for _, y in at) - self.DROP + 0.2
            self.tubes = Cylinder(TUBE_R * mm, tall * mm).at_each([(x * mm, y * mm, 0 * mm) for x, y in at])
            self.bores = Holes(TUBE_BORE * mm, tall * mm).through(self.tubes.bottom)
        elif ny >= 2:
            at = [(0.0, y) for y, _ in _studs(ny - 1, 1)]
            tall = min(self.outer(y - PIN_R) for _, y in at) - self.DROP + 0.2
            self.pins = Cylinder(PIN_R * mm, tall * mm).at_each([(x * mm, y * mm, 0 * mm) for x, y in at])

    @classmethod
    def stud_cells(cls) -> list[tuple[int, int]]:
        """Its local cells with a stud: the back row."""
        return [(i, cls.ny - 1) for i in range(cls.nx)]


class Baseplate(LegoPart):
    """A baseplate: a thin plate `BASE_T` thick with studs, no underside. Its top is level 0 of a `Layout`."""

    levels = 0

    @property
    def height(self) -> float:
        return BASE_T

    def build(self):
        self.body = Box((self.nx * PITCH - 2 * PLAY) * mm, (self.ny * PITCH - 2 * PLAY) * mm, BASE_T * mm)
        self.stud_top(self.body)


# the elements (LEGO_PARTS): bricks, plates, slopes and the baseplate
class Brick1x1(Brick):
    number, title, nx, ny = "3005", "Brick 1 x 1", 1, 1


class Brick1x2(Brick):
    number, title, nx, ny = "3004", "Brick 1 x 2", 1, 2


class Brick1x3(Brick):
    number, title, nx, ny = "3622", "Brick 1 x 3", 1, 3


class Brick1x4(Brick):
    number, title, nx, ny = "3010", "Brick 1 x 4", 1, 4


class Brick1x6(Brick):
    number, title, nx, ny = "3009", "Brick 1 x 6", 1, 6


class Brick2x2(Brick):
    number, title, nx, ny = "3003", "Brick 2 x 2", 2, 2


class Brick2x4(Brick):
    number, title, nx, ny = "3001", "Brick 2 x 4", 2, 4


class Plate1x1(Brick):
    number, title, nx, ny, levels = "3024", "Plate 1 x 1", 1, 1, 1


class Plate1x2(Brick):
    number, title, nx, ny, levels = "3023", "Plate 1 x 2", 1, 2, 1


class Plate1x4(Brick):
    number, title, nx, ny, levels = "3710", "Plate 1 x 4", 1, 4, 1


class Plate2x2(Brick):
    number, title, nx, ny, levels = "3022", "Plate 2 x 2", 2, 2, 1


class Plate2x4(Brick):
    number, title, nx, ny, levels = "3020", "Plate 2 x 4", 2, 4, 1


class Slope1x2(Slope):
    number, title, nx, ny = "3040", "Slope 45 2 x 1", 1, 2


class Slope2x2(Slope):
    number, title, nx, ny = "3039", "Slope 45 2 x 2", 2, 2


class Slope4x2(Slope):
    number, title, nx, ny = "3037", "Slope 45 2 x 4", 4, 2


class Baseplate32(Baseplate):
    number, title, nx, ny = "3811", "Baseplate 32 x 32", 32, 32


# ---- placing them -------------------------------------------------------------------------------------------------

TURNS = (0, 90, 180, 270)

LEGO_COLOURS_SOURCE = Source("Rebrickable's LEGO colours", "each solid colour's sRGB value, as Rebrickable and LDraw "
                             "list them", "public", url="https://rebrickable.com/colors/",
                             note="LEGO publishes no sRGB values: these are the community's, from the moulded parts")
# LEGO's solid colours by their common (BrickLink) names, sRGB (`LEGO_COLOURS_SOURCE`)
LEGO_COLOURS = {
    "White": "#FFFFFF", "Black": "#05131D", "Red": "#C91A09", "Blue": "#0055BF", "Yellow": "#F2CD37",
    "Green": "#237841", "Bright Green": "#4B9F4A", "Orange": "#FE8A18", "Tan": "#E4CD9E", "Dark Red": "#720E0F",
    "Reddish Brown": "#582A12", "Light Bluish Gray": "#A0A5A9", "Dark Bluish Gray": "#6C6E68",
}


def lego_colour(name: str | None) -> str | None:
    """A LEGO colour's `colour` text (`aicad.colour`'s name-and-value form, `"Red #C91A09"`) from its name in
    `LEGO_COLOURS`; any other colour aicad reads is passed on as it is; None stays None (no colour)."""
    if name is None:
        return None
    return f"{name} {LEGO_COLOURS[name]}" if name in LEGO_COLOURS else name


@dataclass(frozen=True)
class PlacedElement:
    """One element of a `Layout`: `kind` (its class) with its footprint's low corner at stud cell (`i`, `j`), its
    underside at `level` (plates above the baseplate's top), turned `turn` degrees about +z, in `colour` (a name of
    `LEGO_COLOURS`, or any colour `aicad.colour` reads; None: none)."""

    kind: type
    i: int
    j: int
    level: int
    turn: int = 0
    colour: str | None = None

    @property
    def size(self) -> tuple[int, int]:
        """Its footprint in cells along x and y, as turned."""
        nx, ny = self.kind.nx, self.kind.ny
        return (nx, ny) if self.turn in (0, 180) else (ny, nx)

    @property
    def top(self) -> int:
        return self.level + self.kind.levels

    def _cell(self, ci: int, cj: int) -> tuple[int, int]:
        """The grid cell of local cell (ci, cj) (local +x along nx, +y along ny), turned about +z within the
        footprint."""
        nx, ny = self.kind.nx, self.kind.ny
        u, v = {0: (ci, cj), 90: (ny - 1 - cj, ci), 180: (nx - 1 - ci, ny - 1 - cj), 270: (cj, nx - 1 - ci)}[self.turn]
        return (self.i + u, self.j + v)

    def cells(self) -> list[tuple[int, int]]:
        return [self._cell(ci, cj) for cj in range(self.kind.ny) for ci in range(self.kind.nx)]

    def stud_cells(self) -> list[tuple[int, int]]:
        local = (self.kind.stud_cells() if hasattr(self.kind, "stud_cells")
                 else [(ci, cj) for cj in range(self.kind.ny) for ci in range(self.kind.nx)])
        return [self._cell(ci, cj) for ci, cj in local]

    def centre(self) -> tuple[float, float, float]:
        """Its origin (the centre of its underside), mm."""
        fx, fy = self.size
        return ((self.i + fx / 2) * PITCH, (self.j + fy / 2) * PITCH, BASE_T + self.level * PLATE)

    def __str__(self) -> str:
        return f"{self.kind.number} {self.kind.title} at stud ({self.i}, {self.j}) level {self.level}" + (
            f" turned {self.turn}deg" if self.turn else "")


@dataclass
class Layout:
    """Elements on a baseplate's stud grid: cell (i, j) spans x 8i..8i+8mm, y 8j..8j+8mm, and level k is k plates
    above the baseplate's top. `add` places one; `place(assembly)` makes the baseplate and a pattern per element
    class on the assembly; `clashes()` and `unheld()` read the layout."""

    base: type = Baseplate32
    items: list = field(default_factory=list)
    base_colour: str | None = None  # the baseplate's (a name of `LEGO_COLOURS`, or any colour)

    def add(self, kind: type, i: int, j: int, level: int, turn: int = 0, colour: str | None = None) -> PlacedElement:
        if not (isinstance(kind, type) and issubclass(kind, LegoPart)) or issubclass(kind, Baseplate):
            raise LegoError(f"Layout.add places a LEGO element class (Brick2x4, Slope2x2 ...), got {kind!r}")
        if turn not in TURNS:
            raise LegoError(f"Layout.add turn is one of {TURNS} (degrees), got {turn!r}")
        for v, what in ((i, "i"), (j, "j"), (level, "level")):
            if not isinstance(v, int) or isinstance(v, bool):
                raise LegoError(f"Layout.add {what} is a whole number of studs or plates (the grid), got {v!r}")
        if colour is not None:
            from aicad.colour import parse

            parse(lego_colour(colour))  # bad-colour where it is added, not at the build
        placed = PlacedElement(kind, i, j, level, turn, colour)
        self.items.append(placed)
        return placed

    def counts(self) -> dict:
        """`{class: count}`, in the order first added."""
        out: dict = {}
        for p in self.items:
            out[p.kind] = out.get(p.kind, 0) + 1
        return out

    def clashes(self) -> list[str]:
        """Two elements in one cell at one level (a slope fills its whole footprint), and anything off the baseplate
        or under its top."""
        seen: dict = {}
        out = []
        for p in self.items:
            off = [c for c in p.cells() if not (0 <= c[0] < self.base.nx and 0 <= c[1] < self.base.ny)]
            if off or p.level < 0:
                out.append(f"{p} is off the baseplate" + (f" at cell {off[0]}" if off else " (under its top)"))
                continue
            for c in p.cells():
                for k in range(p.level, p.top):
                    other = seen.setdefault((c, k), p)
                    if other is not p:
                        out.append(f"{p} and {other} both fill cell {c} at level {k}")
        return out

    def holds(self) -> dict:
        """`{index: [indices]}`: the elements each one is clutched to, both ways (a stud of one in the underside of
        the other); the baseplate is index -1."""
        studs: dict = {(0, (i, j)): -1 for i in range(self.base.nx) for j in range(self.base.ny)}
        for n, p in enumerate(self.items):
            for c in p.stud_cells():
                studs[(p.top, c)] = n
        links: dict = {-1: []}
        for n, p in enumerate(self.items):
            links.setdefault(n, [])
            for c in p.cells():
                m = studs.get((p.level, c))
                if m is not None and m not in links[n]:
                    links[n].append(m)
                    links.setdefault(m, []).append(n)
        return links

    def unheld(self) -> list:
        """The elements no chain of clutches reaches from the baseplate: they fall off when it is lifted."""
        links, seen, todo = self.holds(), {-1}, [-1]
        while todo:
            for m in links.get(todo.pop(), []):
                if m not in seen:
                    seen.add(m)
                    todo.append(m)
        return [p for n, p in enumerate(self.items) if n not in seen]

    def place(self, assembly: Part, prefix: str = "") -> None:
        """Make `assembly.<prefix>base` (the baseplate, its corner at the origin) and one pattern per element class and
        colour, `assembly.<prefix><class name, lower case>s` (`brick1x4s`) where the class comes in one colour, else
        `..._<colour>` (`brick1x4s_red`), each in the order added."""
        from aicad.core.pattern import Pose

        base = self.base
        plate = base(colour=lego_colour(self.base_colour)) if self.base_colour is not None else base()
        setattr(assembly, f"{prefix}base", plate.at(base.nx * PITCH / 2 * mm, base.ny * PITCH / 2 * mm, 0 * mm))
        groups: dict = {}
        for p in self.items:
            groups.setdefault((p.kind, p.colour), []).append(p)
        hues: dict = {}
        for kind, colour in groups:
            hues.setdefault(kind, []).append(colour)
        for (kind, colour), items in groups.items():
            poses = [Pose(x * mm, y * mm, z * mm, p.turn * deg) for p in items for x, y, z in [p.centre()]]
            name = f"{prefix}{kind.__name__.lower()}s"
            if len(hues[kind]) > 1:
                name += "_" + ("_".join(re.findall(r"[a-z0-9]+", colour.lower())) if colour else "plain")
            one = kind(colour=lego_colour(colour)) if colour is not None else kind()
            setattr(assembly, name, one.at_each(poses))
