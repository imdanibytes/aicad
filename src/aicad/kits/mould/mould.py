"""Moulds (the tire example): how a `mould` part's mould opens, the pieces its faces are drawn by. A part's class sets
`mould = Mould.segmented(...)` or `Mould.two_plate(...)` (inherited, as `pull_direction` is); without one it is a
two-plate mould drawn along `[mould] pull_direction` (+z by default). The moulding lints (`aicad.kits.mould.kernel.mould_lints`)
read each moulded face against the piece that draws it (`Mould.piece`).

- `Mould.two_plate(pull="+z")`: two halves parted across `pull`, one drawn along it and one against it, as a casting's
  cope and drag are. A face facing along the pull is the first half's, one facing against it the second's, and an
  upright one either's.
- `Mould.segmented(axis="+z", split=..., segments=9, start=0*deg)`: a tire's container mould. Round `axis` (through
  the part's origin), the tread is formed by `segments` sectors that open radially outward, each along its own centre
  line (sector i spans `start + i·360deg/segments` to the next), and everything within `split` of the axis by two side
  plates drawn up and down the axis. `segments=None` reads the idealised mould of very many segments: each face is
  drawn out along its own radial line. Angles are read right-handed about `axis` from the part's +x made square to it
  (+y for an axis along x): with `axis="-z"`, `start=10*deg` turns clockwise seen from +z. Beyond `split` every face is
  a segment's, whatever way it faces: a face there facing in (a tire's crown inside) reads a back draft unless a core
  forms it (`Part.cored()`).

Faces a core forms (a tire's bladder, a collapsible or lost core) are named with `Part.cored(...)`: no draft or way out
is read for them. Faces a side action forms are named with `Part.mould_slide(..., toward=)`, a lifter's with
`Part.mould_lifter(..., toward=, angle=)`: each is read against its own way out (`way_out`).

**The parting surface** (mould tooling, 2026-10-28): `Mould.two_plate(pull, parting=...)` with `parting=` a height
along the pull (`12*mm`, the plane square to it there), `Parting.plane(at=)`, or `Parting.stepped(at=, steps=[
Parting.step(points, at=), ...])`: the plane at `at`, raised or lowered to each step's height over the step's region, a
polygon of (a, b) lengths in the part's two axes other than the pull's (x, y for a pull along z; x, z along y; y, z
along x). With one, the lints read a face by its place against the surface (`Mould.parting_height`), not its facing;
the fab pack cuts the mould's halves along it (`aicad.kits.mould.kernel.fab_mould`).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.core.directions import direction, direction_name
from aicad.core.graph import ModelError
from aicad.core.units import Quantity, deg, mm, require, to_mm, value_text
from aicad.errors import AicadError, caller_source

from aicad.process import ResolvedValue, _origin, _setter_source
from aicad.core.vec import dot as _dot
from aicad.core.vec import unit as _unit

Vec = tuple[float, float, float]


@dataclass(frozen=True)
class PartingStep:
    """One step of a stepped parting surface: the region `points` ((a, b) in mm, the part's two axes other than the
    pull's) at height `at` (mm along the pull)."""

    points: tuple
    at: float


@dataclass(frozen=True)
class Parting:
    """A two-plate mould's parting surface (the module's docstring): the plane at `at` (mm along the pull), with
    `steps` raising or lowering it over their regions."""

    at: float = 0.0
    steps: tuple = ()
    source: str | None = None

    @classmethod
    def plane(cls, at: Quantity = 0 * mm) -> "Parting":
        """The plane square to the pull at `at` along it."""
        source = caller_source()
        return cls(to_mm(at, "Parting.plane at", source), (), source)

    @staticmethod
    def step(points: object, *, at: Quantity) -> PartingStep:
        """A step's region (a polygon of at least three (a, b) lengths, in order round it) and its height."""
        source = caller_source()
        if not isinstance(points, (list, tuple)) or len(points) < 3 or not all(
                isinstance(p, (list, tuple)) and len(p) == 2 for p in points):
            raise ModelError(f"Parting.step points must be at least three (a, b) pairs of lengths, round the step's "
                             f"region, got {value_text(points)}", code="bad-feature-args", source=source)
        pts = tuple((to_mm(a, f"Parting.step point {i} a", source), to_mm(b, f"Parting.step point {i} b", source))
                    for i, (a, b) in enumerate(points))
        if abs(_area(pts)) < 1e-9:
            raise ModelError("Parting.step points enclose no area: give the corners of the step's region in order",
                             code="bad-feature-args", source=source)
        if _crosses(pts):
            raise ModelError("Parting.step points cross themselves: give the corners of the step's region in order "
                             "round it", code="bad-feature-args", source=source)
        return PartingStep(pts, to_mm(at, "Parting.step at", source))

    @classmethod
    def stepped(cls, at: Quantity = 0 * mm, *, steps: object) -> "Parting":
        """The plane at `at`, each `Parting.step` region raised or lowered to its own height."""
        source = caller_source()
        if not isinstance(steps, (list, tuple)) or not steps or not all(isinstance(s, PartingStep) for s in steps):
            raise ModelError(f"Parting.stepped steps must be a list of Parting.step(points, at=...), got "
                             f"{value_text(steps) if isinstance(steps, (str, int, float)) else type(steps).__name__}",
                             code="bad-feature-args", source=source)
        for i, a in enumerate(steps):
            for b in steps[i + 1:]:
                if _overlap(a.points, b.points):
                    raise ModelError("Parting.stepped steps overlap: each point of the parting plane is in at most "
                                     "one step's region", code="bad-feature-args", source=source)
        return cls(to_mm(at, "Parting.stepped at", source), tuple(steps), source)

    def height(self, a: float, b: float) -> float:
        """The surface's height (mm along the pull) over the point (a, b) of the parting plane: a step's on its region
        (its boundary included), else `at`."""
        for s in self.steps:
            if _inside(s.points, a, b):
                return s.at
        return self.at

    def describe(self) -> str:
        if not self.steps:
            return f"the plane {self.at:g}mm along the pull"
        heights = ", ".join(f"{s.at:g}mm" for s in self.steps)
        n = len(self.steps)
        return f"the plane {self.at:g}mm along the pull, stepped to {heights} over {n} region{'s' if n > 1 else ''}"


def _area(pts) -> float:
    return 0.5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))


def _segments_cross(p, q, r, s) -> bool:
    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    d1, d2, d3, d4 = orient(r, s, p), orient(r, s, q), orient(p, q, r), orient(p, q, s)
    return d1 * d2 < 0 and d3 * d4 < 0


def _crosses(pts) -> bool:
    n = len(pts)
    edges = [(pts[i], pts[(i + 1) % n]) for i in range(n)]
    return any(_segments_cross(*edges[i], *edges[j]) for i in range(n) for j in range(i + 2, n)
               if not (i == 0 and j == n - 1))


def _on_segment(a, b, p, eps=1e-9) -> bool:
    cross = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    if abs(cross) > eps * max(1.0, math.dist(a, b)):
        return False
    return min(a[0], b[0]) - eps <= p[0] <= max(a[0], b[0]) + eps and min(a[1], b[1]) - eps <= p[1] <= max(a[1], b[1]) + eps


def _inside(pts, a, b) -> bool:
    """Whether (a, b) lies in the polygon `pts` or on its boundary (even-odd)."""
    n = len(pts)
    if any(_on_segment(pts[i], pts[(i + 1) % n], (a, b)) for i in range(n)):
        return True
    inside = False
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        if (y0 > b) != (y1 > b) and a < x0 + (b - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


def _overlap(p, q) -> bool:
    """Whether two polygons share area: a sweep across x. Between each pair of neighbouring vertex xs (of either
    polygon) the edges do not cross, so a shared region of any area holds a point at the strip's middle x, half way
    between two neighbouring crossings of that line with the polygons' edges; each such point is tested strictly
    inside both (on neither's boundary)."""
    xs = sorted({x for x, _ in (*p, *q)})

    def crossings(pts, x):
        k, out = len(pts), []
        for i in range(k):
            (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % k]
            if (x0 - x) * (x1 - x) < 0:
                out.append(y0 + (x - x0) * (y1 - y0) / (x1 - x0))
        return out

    def strictly(pts, pt):
        k = len(pts)
        return _inside(pts, *pt) and not any(_on_segment(pts[i], pts[(i + 1) % k], pt) for i in range(k))

    for x0, x1 in zip(xs, xs[1:]):
        x = (x0 + x1) / 2
        ys = sorted(set(crossings(p, x) + crossings(q, x)))
        for y0, y1 in zip(ys, ys[1:]):
            pt = (x, (y0 + y1) / 2)
            if strictly(p, pt) and strictly(q, pt):
                return True
    return False


def parting_axes(pull: Vec) -> tuple[int, int, int] | None:
    """`(k, i, j)`: the part's axis the pull runs along and the two others, in order (x, y for z; x, z for y; y, z for
    x); None for a pull along none of them."""
    for k in range(3):
        if abs(abs(pull[k]) - 1.0) < 1e-9:
            others = [i for i in range(3) if i != k]
            return k, others[0], others[1]
    return None


@dataclass(frozen=True)
class Mould:
    """A mould (the module's docstring): `kind` "two_plate" (`pull`, a unit vector) or "segmented" (`axis`, a unit
    vector through the part's origin; `split`, mm; `segments`, a whole number or None; `start`, degrees)."""

    kind: str
    pull: Vec = (0.0, 0.0, 1.0)
    axis: Vec = (0.0, 0.0, 1.0)
    split: float = 0.0
    segments: int | None = None
    start: float = 0.0
    source: str | None = None
    parting: Parting | None = None

    def __post_init__(self):
        if self.kind not in ("two_plate", "segmented"):
            raise ModelError(f"a Mould is Mould.two_plate(...) or Mould.segmented(...), got kind "
                             f"{value_text(self.kind)}", code="bad-feature-args", source=self.source)

    @classmethod
    def two_plate(cls, pull: object = "+z", *, parting: object = None) -> "Mould":
        """Two halves parted across `pull` (`"+x"` ... `"-z"` or a non-zero (x, y, z), in the part's own axes), along
        the parting surface `parting` (a height along the pull, a `Parting`, or None: each face read by its facing)."""
        source = caller_source()
        d = direction(pull, "Mould.two_plate pull", source)
        if parting is not None and not isinstance(parting, Parting):
            if isinstance(parting, Quantity):
                parting = Parting(to_mm(parting, "Mould.two_plate parting", source), (), source)
            else:
                raise ModelError(f"Mould.two_plate parting must be a height along the pull (12*mm), "
                                 f"Parting.plane(at=...) or Parting.stepped(...), got "
                                 f"{value_text(parting) if isinstance(parting, (str, int, float)) else type(parting).__name__}",
                                 code="bad-feature-args", source=source)
        if parting is not None and parting.steps and parting_axes(d) is None:
            raise ModelError(f"a stepped parting surface needs a pull along one of the part's axes (\"+x\" ... "
                             f"\"-z\"), got {direction_name(d)}: its steps' regions are drawn in the other two",
                             code="bad-feature-args", source=source)
        return cls("two_plate", pull=d, source=source, parting=parting)

    @classmethod
    def segmented(cls, axis: object = "+z", *, split: Quantity, segments: int | None = 9,
                  start: Quantity = 0 * deg) -> "Mould":
        """A tire's container mould round `axis`: sectors beyond `split` (a radius) open outward, the side plates
        inside it are drawn along the axis (the module's docstring)."""
        source = caller_source()
        a = direction(axis, "Mould.segmented axis", source)
        r = to_mm(split, "Mould.segmented split", source)
        if not r > 0:
            raise ModelError(f"Mould.segmented split is the radius the tread segments start at, more than 0mm, got "
                             f"{r:g}mm", code="bad-feature-args", source=source)
        if segments is not None and (isinstance(segments, bool) or not isinstance(segments, int) or not 2 <= segments
                                     <= 360):
            raise ModelError(f"Mould.segmented segments must be a whole number from 2 to 360, or None (a segment per "
                             f"face), got {value_text(segments)}", code="bad-feature-args", source=source)
        a0 = float(require(start, "angle", "Mould.segmented start", source).value)
        return cls("segmented", axis=a, split=r, segments=segments, start=a0, source=source)

    def describe(self) -> str:
        if self.kind == "two_plate":
            parted = f", parted on {self.parting.describe()}" if self.parting is not None else ""
            return f"a two-plate mould drawn along {direction_name(self.pull)}{parted}"
        n = "a segment per face" if self.segments is None else f"{self.segments} segments"
        return (f"a segmented mould round {direction_name(self.axis)}: {n} beyond r {self.split:g}mm, side plates "
                f"inside it")

    def parting_height(self, p) -> tuple[float, float] | None:
        """`(h, H)`: point `p`'s height along the pull and the parting surface's over it; None without one."""
        if self.kind != "two_plate" or self.parting is None:
            return None
        h = _dot(p, self.pull)
        if not self.parting.steps:
            return h, self.parting.at
        _, i, j = parting_axes(self.pull)
        return h, self.parting.height(p[i], p[j])

    def _radial(self, p) -> tuple[Vec | None, float]:
        """The unit radial direction of point `p` from the axis, and its radius (None on the axis)."""
        along = _dot(p, self.axis)
        r = tuple(c - along * a for c, a in zip(p, self.axis))
        rr = math.sqrt(_dot(r, r))
        return (None, 0.0) if rr < 1e-9 else (tuple(c / rr for c in r), rr)

    def _segment_direction(self, radial: Vec) -> Vec:
        """The centre line of the segment `radial` lies in."""
        if self.segments is None:
            return radial
        # an in-plane basis: x0 the axis's perpendicular the part's +x (or +y) projects to
        ref = (1.0, 0.0, 0.0) if abs(self.axis[0]) < 0.9 else (0.0, 1.0, 0.0)
        x0 = _unit(tuple(c - _dot(ref, self.axis) * a for c, a in zip(ref, self.axis)))
        y0 = (self.axis[1] * x0[2] - self.axis[2] * x0[1], self.axis[2] * x0[0] - self.axis[0] * x0[2],
              self.axis[0] * x0[1] - self.axis[1] * x0[0])
        angle = math.degrees(math.atan2(_dot(radial, y0), _dot(radial, x0)))
        width = 360.0 / self.segments
        k = math.floor(((angle - self.start) % 360.0) / width)
        mid = math.radians(self.start + (k + 0.5) * width)
        return tuple(math.cos(mid) * a + math.sin(mid) * b for a, b in zip(x0, y0))

    def piece(self, p, n) -> tuple[tuple[Vec, ...], str]:
        """The ways out of the piece(s) that may draw a face at point `p` facing `n` (part axes, mm and a unit
        normal), and the piece's name: one direction, or two for an upright face of a two-plate mould (either half)."""
        eps = math.sin(math.radians(0.5))
        if self.kind == "two_plate":
            s = _dot(n, self.pull)
            if s > eps:
                return (self.pull,), "the half drawn along the pull"
            if s < -eps:
                return (tuple(-c for c in self.pull),), "the half drawn against the pull"
            return (self.pull, tuple(-c for c in self.pull)), "either half"
        radial, r = self._radial(p)
        if radial is not None and r > self.split:
            return (self._segment_direction(radial),), "a tread segment"
        s = _dot(n, self.axis)
        if s > eps:
            return (self.axis,), "the side plate drawn along the axis"
        if s < -eps:
            return (tuple(-c for c in self.axis),), "the side plate drawn against the axis"
        return (self.axis, tuple(-c for c in self.axis)), "either side plate"


def _square_to(v: Vec, axis: Vec) -> Vec | None:
    """`v` made square to the unit `axis`, unit; None when it runs along it."""
    w = tuple(c - _dot(v, axis) * a for c, a in zip(v, axis))
    n = math.sqrt(_dot(w, w))
    return None if n < 1e-6 else tuple(c / n for c in w)


def lifter_way(mould: Mould, toward: Vec, angle: float) -> Vec:
    """A lifter's way off the part, as the moulding lints read its faces: `toward` made square to the pull. The lifter
    rides the ejection with the part (along the pull) at `angle` off it, so against the part it moves only sideways,
    `stroke x tan(angle)` for an ejector stroke (`lifter_stroke`)."""
    pull = mould.pull if mould.kind == "two_plate" else mould.axis
    return _square_to(toward, pull) or toward


def lifter_stroke(depth: float, angle: float) -> float:
    """The ejector stroke (mm) a lifter at `angle` (deg) off the pull needs to clear an undercut `depth` (mm) deep."""
    return depth / math.tan(math.radians(angle))


def mould_problem(value: object) -> str | None:
    """Why a part's `mould` attribute is not one: None for a `Mould`."""
    if isinstance(value, Mould):
        return None
    return (f"mould must be a Mould, Mould.segmented(axis=\"+z\", split=290*mm) or Mould.two_plate(pull=\"+z\"), got "
            f"{value_text(value) if isinstance(value, (str, int, float)) else type(value).__name__}")


def mould_of(part, profile) -> ResolvedValue:
    """`part`'s mould (`aicad.kits.mould.mould.Mould`): its class's `mould`, else its nearest ancestor's class's, else a two-plate
    mould drawn along the profile's `[mould] pull_direction`. Anything but a `Mould` is `bad-profile` at the class line
    that set it. Read only for a `mould` part (`check_parts`), so a casting assembly's child named `mould` is no
    concern."""
    value, where = None, None
    node = part
    while node is not None:  # the class's own (a child or feature named `mould`, an instance's, is not a mould)
        found = getattr(type(node), "mould", None)
        if found is not None:
            value, where = found, node
            break
        node = node.__dict__.get("_owner")
    if where is None:
        return ResolvedValue(Mould("two_plate", pull=_unit(profile.settings("mould").pull_direction)), "project")
    problem = mould_problem(value)
    if problem is not None:
        raise AicadError(problem, path=where.path, source=_setter_source(where, "mould"), code="bad-profile")
    return ResolvedValue(value, _origin(part, where))
