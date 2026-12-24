"""Sketches (spec §3.4): 2D regions with named edges, made by the `Sketch`
constructors and swept by an operation (`Extrude`). A sketch is a value,
not a feature: it has no path, is never assigned, and its edges are named
through the operation that sweeps them (`pocket.side["+u"]`). Pure Python:
`aicad.kernel.sketch.sketch_face` builds the face.

| sketch | keys |
|---|---|
| `Sketch.rect(du, dv)` | `+u`, `-u`, `+v`, `-v` |
| `Sketch.circle(r)` | none: its one side is plain `side` |
| `Sketch.slot(length, width)` | `+u`, `-u` (the round ends), `+v`, `-v` (the flats) |
| `Sketch.polygon(n, across_flats= \\| across_corners=)` | `0` … `n-1`, edge 0's outward normal +u |
| `Sketch.polygon(points=[(u, v), …])` | `0` … `k-1`, edge i from point i to point i+1 |
| `Sketch.stroke(points, width)` (an open polyline drawn `width` wide: a `Rib`'s footprint) | `right0` …, `left0` … (each segment's sides, walking from the first point), `cap0`, `cap1` (the ends) |
| `Sketch.d_shape(d, across_flat)` | `arc`, `flat` (the flat faces +v) |
| `Sketch.path(start=(u, v))…close()` (lines, arcs, `spline_through`) | each segment's `key=`, else its index; `fillet[i]`; `mirror[<key>]` |
| `Sketch.text(text, size, font="sans-bold")` (lettering: an Extrude only) | none: its sides are plain `side` |
| `Sketch.ellipse(du, dv)` (centred, its seam on +u) | none: its one side is plain `side` |
| `Sketch.spline([(u, v), …])` (a closed periodic spline: one smooth edge, no seam) | none: its one side is plain `side` |

A sketch that is not one simple closed region is `invalid-sketch` at the
sketch's line; a size that is not a length is `unit-mismatch`. Placement
(`.on()`, `.at()`, `.at_each()`, `core.placement`) returns a new, placed
sketch; `.at_each()` makes the operation that sweeps it a pattern."""
import dataclasses
import math
from dataclasses import dataclass, field
from numbers import Integral

from aicad.core.graph import ModelError
from aicad.core.placement import Placeable, Placement
from aicad.core.units import Quantity, mm, number_text, to_mm, value_text
from aicad.errors import caller_source

Point = tuple[float, float]

_SIDE_KEYS = ("+u", "-u", "+v", "-v")
TEXT_FONTS = ("sans-bold", "sans", "serif", "mono")  # `Sketch.text` fonts: DejaVu, shipped with matplotlib


class InvalidSketchError(ModelError):
    """A sketch that is not one simple closed region (spec §3.4, §4.2)."""

    code = "invalid-sketch"


def _mm(value: float) -> str:
    return f"{value:g}mm"


def _positive(value: float, what: str, source: str | None) -> float:
    if not value > 0:
        raise InvalidSketchError(f"{what} {_mm(value)} must be > 0", source=source)
    return value


def _cross(o: Point, a: Point, b: Point) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _on_segment(p: Point, a: Point, b: Point, eps: float) -> bool:
    """`p`, known collinear with a-b, lies within the segment's bounds."""
    return (min(a[0], b[0]) - eps <= p[0] <= max(a[0], b[0]) + eps
            and min(a[1], b[1]) - eps <= p[1] <= max(a[1], b[1]) + eps)


def _segments_meet(a: Point, b: Point, c: Point, d: Point, eps: float, area_eps: float) -> bool:
    """Whether the segments a-b and c-d share any point (crossing or touching)."""
    o1, o2, o3, o4 = _cross(a, b, c), _cross(a, b, d), _cross(c, d, a), _cross(c, d, b)
    if ((o1 > area_eps and o2 < -area_eps) or (o1 < -area_eps and o2 > area_eps)) and (
            (o3 > area_eps and o4 < -area_eps) or (o3 < -area_eps and o4 > area_eps)):
        return True
    return ((abs(o1) <= area_eps and _on_segment(c, a, b, eps)) or (abs(o2) <= area_eps and _on_segment(d, a, b, eps))
            or (abs(o3) <= area_eps and _on_segment(a, c, d, eps))
            or (abs(o4) <= area_eps and _on_segment(b, c, d, eps)))


def _check_points(points: tuple[Point, ...], source: str | None) -> None:
    """A simple, counterclockwise polygon, or `invalid-sketch` naming why.
    Points with no area (all on one line) always fold back: a crossing."""
    k = len(points)
    if k < 3:
        raise InvalidSketchError(f"polygon needs at least 3 points, got {k}", source=source)
    scale = max(max(abs(c) for p in points for c in p), 1.0)
    eps, area_eps = 1e-9 * scale, 1e-12 * scale * scale
    edges = [(points[i], points[(i + 1) % k]) for i in range(k)]
    for i, (a, b) in enumerate(edges):
        if math.dist(a, b) <= eps:
            raise InvalidSketchError(
                f"polygon points: edge {i} has zero length (points {i} and {(i + 1) % k} coincide)", source=source
            )
    for i in range(k):
        for j in range(i + 1, k):
            (a, b), (c, d) = edges[i], edges[j]
            if j == i + 1 or (i == 0 and j == k - 1):
                # adjacent: they share one point; they meet only if they fold back along each other
                shared, p, q = (b, a, d) if j == i + 1 else (a, b, c)
                meets = abs(_cross(shared, p, q)) <= area_eps and (
                    (p[0] - shared[0]) * (q[0] - shared[0]) + (p[1] - shared[1]) * (q[1] - shared[1]) > 0)
            else:
                meets = _segments_meet(a, b, c, d, eps, area_eps)
            if meets:
                raise InvalidSketchError(f"polygon points cross: edge {i} meets edge {j}", source=source)
    # a simple polygon (no zero edge, no edges meeting) always encloses an area; its sign is its orientation
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in edges) / 2
    if area < 0:
        reversed_points = ", ".join(f"({number_text(u)}*mm, {number_text(v)}*mm)" for u, v in reversed(points))
        raise InvalidSketchError(
            "polygon points run clockwise; list them counterclockwise (edges are numbered counterclockwise); "
            f"reversed: points=[{reversed_points}]",
            source=source,
        )


STROKE_TURN = 150.0  # deg: a stroke's corner may turn at most this (an inside angle of 30deg)


def _stroke_outline(path: tuple[Point, ...], w: float, source: str | None) -> tuple[tuple[Point, ...], tuple]:
    """`Sketch.stroke`'s outline (counterclockwise) round the polyline `path`, `w` wide, and its edge keys."""
    h = w / 2
    dirs, lefts = [], []
    for i in range(len(path) - 1):
        (a, b), (c, d) = path[i], path[i + 1]
        length = math.hypot(c - a, d - b)
        if length <= 1e-9 * max(1.0, *map(abs, (a, b, c, d))):
            raise InvalidSketchError(f"Sketch.stroke points {i} and {i + 1} coincide", source=source)
        t = ((c - a) / length, (d - b) / length)
        dirs.append(t)
        lefts.append((-t[1], t[0]))
    for i in range(1, len(dirs)):
        turn = math.degrees(math.acos(max(-1.0, min(1.0, dirs[i - 1][0] * dirs[i][0] + dirs[i - 1][1] * dirs[i][1]))))
        if turn > STROKE_TURN:
            raise InvalidSketchError(f"Sketch.stroke turns {turn:.4g}deg at point {i}, more than {STROKE_TURN:g}deg "
                                     "(an inside angle under 30deg): its mitre would run far past the corner",
                                     source=source)

    def offset(sign: float) -> list[Point]:  # the side `sign` h to the left, mitred at each inside point
        out = [(path[0][0] + sign * h * lefts[0][0], path[0][1] + sign * h * lefts[0][1])]
        for i in range(1, len(path) - 1):
            n1, n2 = lefts[i - 1], lefts[i]
            k = sign * h / (1.0 + n1[0] * n2[0] + n1[1] * n2[1])
            out.append((path[i][0] + k * (n1[0] + n2[0]), path[i][1] + k * (n1[1] + n2[1])))
        out.append((path[-1][0] + sign * h * lefts[-1][0], path[-1][1] + sign * h * lefts[-1][1]))
        return out

    right, left = offset(-1.0), offset(1.0)
    m = len(dirs)
    outline = (*right, *reversed(left))
    keys = (*(f"right{i}" for i in range(m)), "cap1", *(f"left{i}" for i in reversed(range(m))), "cap0")
    return outline, keys


def inradius_of(kind: str, dims) -> float | None:
    """The radius of the largest circle inside a sketch of `kind` with sizes
    `dims` (mm): the half-width at which its section, offset inward, closes,
    so where an inward taper closes it (spec §3.4, §5.5). A rect
    `min(du, dv)/2`; a circle `r`; a slot `width/2`; a regular polygon its
    apothem, `across_flats/2` (`across_corners/2 * cos(180deg/n)`); a D
    shape `across_flat/2`; a stroke `width/2`. None for a `points` polygon."""
    if kind == "rect":
        return min(dims["du"], dims["dv"]) / 2
    if kind == "circle":
        return dims["r"]
    if kind == "ellipse":
        return min(dims["du"], dims["dv"]) / 2
    if kind == "slot":
        return dims["width"] / 2
    if kind == "d_shape":
        return dims["across_flat"] / 2
    if kind == "stroke":
        return dims["width"] / 2
    if kind == "polygon" and "n" in dims:
        if "across_flats" in dims:
            return dims["across_flats"] / 2
        return dims["across_corners"] / 2 * math.cos(math.pi / dims["n"])
    return None


def _on_arc(a: Point, b: Point, centre: Point, ccw: bool, angle: float) -> bool:
    """Whether the arc from `a` to `b` about `centre` (counterclockwise when `ccw`) passes the direction `angle`."""
    start = math.atan2(a[1] - centre[1], a[0] - centre[0])
    end = math.atan2(b[1] - centre[1], b[0] - centre[0])
    sweep, travel = ((x - start if ccw else start - x) % math.tau for x in (end, angle))
    return travel <= sweep


def _arc_span(a: Point, b: Point, centre: Point, radius: float, ccw: bool, k: int) -> tuple[float, float]:
    """The least and greatest coordinate `k` of the arc from `a` to `b`
    about `centre` (counterclockwise when `ccw`): its ends, and the
    circle's extremes along `k` that the arc passes."""
    lo, hi = min(a[k], b[k]), max(a[k], b[k])
    extremes = ((0.0, 1), (math.pi, -1)) if k == 0 else ((math.pi / 2, 1), (-math.pi / 2, -1))
    for angle, extreme in extremes:
        if _on_arc(a, b, centre, ccw, angle):
            value = centre[k] + extreme * radius
            lo, hi = min(lo, value), max(hi, value)
    return lo, hi


def _arc_reach(a: Point, b: Point, centre: Point, radius: float, ccw: bool, p: Point) -> float:
    """The greatest distance from `p` to the arc from `a` to `b`: to an end, or to the point across `centre` from `p`
    where the arc passes it."""
    across = math.atan2(centre[1] - p[1], centre[0] - p[0])
    far = math.dist(p, centre) + radius if _on_arc(a, b, centre, ccw, across) else 0.0
    return max(far, math.dist(p, a), math.dist(p, b))


def _ellipse_reach(a: float, b: float, p: Point) -> float:
    """The greatest distance from `p` to the ellipse of half-axes `a` and `b`: from each corner's direction, the
    ellipse's point farthest that way, again from there until it stays."""
    best = 0.0
    for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        was, now = -1.0, 0.0
        while now > was + 1e-12:
            n = math.hypot(a * dx, b * dy)
            dx, dy = a * a * dx / n - p[0], b * b * dy / n - p[1]
            was, now = now, math.hypot(dx, dy)
        best = max(best, now)
    return best


def _reach_of(kind: str, dims, p: Point) -> float:
    """`Sketch.reach` of a `kind` sketch with sizes `dims` from the point `p` of its plane."""
    if kind == "circle":
        return math.hypot(*p) + dims["r"]
    if kind == "ellipse":
        return _ellipse_reach(dims["du"] / 2, dims["dv"] / 2, p)
    if kind == "slot":
        h, r = (dims["length"] - dims["width"]) / 2, dims["width"] / 2
        ends = ((0.0, h), (0.0, -h)) if dims.get("along") == "v" else ((h, 0.0), (-h, 0.0))
        return max(math.dist(p, c) for c in ends) + r
    if kind == "d_shape":
        r = dims["d"] / 2
        flat = dims["across_flat"] - r
        half = math.sqrt(max(r * r - flat * flat, 0.0))
        return _arc_reach((-half, flat), (half, flat), (0.0, 0.0), r, True, p)
    if kind == "path":
        return max(_arc_reach(s[2][0], s[2][2], *s[3:6], p) if s[1] == "arc" else max(math.dist(p, q) for q in s[2])
                   for s in dims["segments"])
    if kind == "rect":
        points = [(x * dims["du"] / 2, y * dims["dv"] / 2) for x in (-1, 1) for y in (-1, 1)]
    else:  # a polygon, a stroke or a spline (the curve between its points may bulge a little past them)
        points = dims["points"]
    return max(math.dist(p, q) for q in points)


def _span_of(kind: str, dims, k: int) -> tuple[float, float]:
    """`Sketch.span` of a `kind` sketch with sizes `dims`, across coordinate `k` (0: u, 1: v)."""
    if kind == "rect":
        half = (dims["du"], dims["dv"])[k] / 2
        return -half, half
    if kind == "circle":
        return -dims["r"], dims["r"]
    if kind == "ellipse":
        half = (dims["du"], dims["dv"])[k] / 2
        return -half, half
    if kind == "slot":
        sizes = (dims["length"], dims["width"])
        half = (sizes[::-1] if dims.get("along") == "v" else sizes)[k] / 2
        return -half, half
    if kind == "d_shape":
        r = dims["d"] / 2
        flat = dims["across_flat"] - r  # the flat's v
        if k == 1:
            return -r, flat
        half = r if flat >= 0 else math.sqrt(max(r * r - flat * flat, 0.0))
        return -half, half
    if kind in ("polygon", "stroke"):
        values = [p[k] for p in dims["points"]]
        return min(values), max(values)
    if kind == "text":
        raise ModelError("a text sketch has no span: it is for an Extrude only", code="bad-feature-args")
    if kind == "spline":  # its points (the curve between them may bulge a little past them)
        values = [p[k] for p in dims["points"]]
        return min(values), max(values)
    if kind == "path":
        lo, hi = math.inf, -math.inf
        for entry in dims["segments"]:
            if entry[1] == "line":
                a, b = entry[2]
                lo, hi = min(lo, a[k], b[k]), max(hi, a[k], b[k])
            elif entry[1] == "spline":  # its points (the curve between them may bulge a little past them)
                lo, hi = min(lo, *(p[k] for p in entry[2])), max(hi, *(p[k] for p in entry[2]))
            else:
                (a, _, b), centre, radius, ccw = entry[2], entry[3], entry[4], entry[5]
                s = _arc_span(a, b, centre, radius, ccw, k)
                lo, hi = min(lo, s[0]), max(hi, s[1])
        return lo, hi
    raise ModelError(f"unknown sketch kind {value_text(kind)}", code="bad-feature-args")


@dataclass(frozen=True)
class TurnedLimits:
    """What the drawing of a groove cut by a `Revolve` of one sketch gives beside its sizes: `fits`, `(radius mm, ISO
    286 class)` of each diameter it turns to a fit, and `width`, its `(upper, lower)` tolerance (mm) along the axis."""

    fits: tuple = ()
    width: tuple | None = None


@dataclass(frozen=True)
class Sketch(Placeable):
    """A sketch value: its `kind`, its sizes `dims` in mm (a polygon's
    corner points under `"points"`), its edge `keys` in order, and its
    `placement` (None: unplaced, on the owner's origin), and the `kit` that
    drew it (`"mech"` for `mech.gear_sketch`, G1; None for the core's own),
    which the tree records on its feature and skill matching reads, and its
    `limits` (`TurnedLimits`: what a drawing of it says beside its sizes, None:
    nothing). Make one with a constructor (`Sketch.rect(...)`); `.on()`/`.at()` return a placed
    copy."""

    kind: str
    dims: dict
    keys: tuple
    placement: Placement | None = None
    kit: str | None = None
    source: str | None = field(default=None, compare=False, repr=False)
    limits: TurnedLimits | None = field(default=None, repr=False)

    def _set_placement(self, p: Placement, again: bool = False) -> "Sketch":
        # a second .on()/.at() would replace the first without a word (`.at(x, y).on(face)` lost the offset):
        # a sketch is placed once, its offset given with the frame, `.on(face, offset=(x, y))`
        if not again and self.placement is not None:
            raise ModelError(
                "the sketch is already placed" + (f" (at {self.placement.source})" if self.placement.source else "") + "; place it once: give the offset with "
                "the frame, as .on(face, offset=(x, y)), or use .at(x, y) alone for the owner's origin",
                code="bad-feature-args", source=p.source,
            )
        return dataclasses.replace(self, placement=p)

    def span(self, axis: str) -> tuple[float, float]:
        """The sketch's least and greatest coordinate across a line along
        `axis` (mm, in its own frame): along v for `axis="u"`, along u for
        `axis="v"`. An arc's bulge counts, not only its ends (a revolve's
        one-side check, spec §3.4)."""
        if axis not in ("u", "v"):
            raise ModelError(f"span axis must be 'u' or 'v', got {value_text(axis)}", code="bad-feature-args")
        k = 0 if axis == "v" else 1  # the coordinate measured across the line
        return _span_of(self.kind, self.dims, k)

    def reach(self) -> float:
        """How far the sketch, as its placement moves and turns it in its plane, reaches from that plane's origin (mm):
        a sweep's profile from its spine."""
        if self.placement is None:
            return _reach_of(self.kind, self.dims, (0.0, 0.0))
        (du, dv), a = self.placement.offset, math.radians(self.placement.turn)
        c, s = math.cos(a), math.sin(a)  # the origin as the unplaced sketch sees it
        return _reach_of(self.kind, self.dims, (-c * du - s * dv, s * du - c * dv))

    def inradius(self) -> float | None:
        """The half-width at which an inward taper closes this section, in
        mm (`inradius_of`); None for a `points` polygon, whose inradius the
        kernel finds from its geometry."""
        return inradius_of(self.kind, self.dims)

    # --- constructors ----------------------------------------------------------------------------

    @classmethod
    def rect(cls, du: Quantity, dv: Quantity) -> "Sketch":
        """A `du` x `dv` rectangle, centred; keys `+u`, `-u`, `+v`, `-v`."""
        source = caller_source()
        du_mm, dv_mm = to_mm(du, "Sketch.rect du", source), to_mm(dv, "Sketch.rect dv", source)
        _positive(du_mm, "rect du", source)
        _positive(dv_mm, "rect dv", source)
        return cls("rect", {"du": du_mm, "dv": dv_mm}, _SIDE_KEYS, source=source)

    @classmethod
    def circle(cls, r: Quantity) -> "Sketch":
        """A circle of radius `r`, centred; one edge with no key."""
        source = caller_source()
        r_mm = _positive(to_mm(r, "Sketch.circle r", source), "circle r", source)
        return cls("circle", {"r": r_mm}, (), source=source)

    @classmethod
    def slot(cls, length: Quantity, width: Quantity, *, along: str = "u") -> "Sketch":
        """A slot `length` long overall (end to end, round ends included)
        and `width` wide, centred, its length along u (`along="v"`: along
        v, the same slot turned 90deg): keys `+u`, `-u`, `+v`, `-v` name the
        side each edge faces, so the round ends are `±u` (`±v` when
        `along="v"`) and the flats the other two (friction 24)."""
        source = caller_source()
        length_mm, width_mm = to_mm(length, "Sketch.slot length", source), to_mm(width, "Sketch.slot width", source)
        _positive(width_mm, "slot width", source)
        if along not in ("u", "v"):
            raise ModelError(f"Sketch.slot along must be \"u\" or \"v\", got {value_text(along)}", code="bad-feature-args",
                             source=source)
        if not length_mm > width_mm:
            raise InvalidSketchError(
                f"slot length {_mm(length_mm)} must be longer than its width {_mm(width_mm)} (Sketch.slot(length, "
                "width, along=\"u\"): length end to end, then width)", source=source
            )
        dims = {"length": length_mm, "width": width_mm, **({"along": "v"} if along == "v" else {})}
        return cls("slot", dims, _SIDE_KEYS, source=source)

    @classmethod
    def polygon(
        cls, n: int | None = None, *, across_flats: Quantity | None = None, across_corners: Quantity | None = None,
        points: list | dict | None = None,
    ) -> "Sketch":
        """A regular `n`-gon, centred, sized by exactly one of
        `across_flats` or `across_corners`, with edge 0's outward normal +u
        and edges numbered counterclockwise; or the polygon through
        `points` [(u, v), ...], kept in the order given (counterclockwise),
        edge i running from point i to point i+1. Keys `0` … `k-1`; with
        `points` a dict {name: (u, v)}, each edge's is the name of the point
        it starts at, which stays its own when points are added."""
        source = caller_source()
        if (n is None) == (points is None) or (points is not None and (across_flats, across_corners) != (None, None)):
            raise ModelError(
                "Sketch.polygon takes n with across_flats= or across_corners= (a regular polygon), "
                "or points=[(u, v), ...], not both",
                code="bad-feature-args", source=source,
            )
        if points is not None:
            return cls._from_points(points, source)
        if not isinstance(n, Integral) or isinstance(n, bool):
            raise ModelError(f"Sketch.polygon n must be a whole number of sides, got {value_text(n)}",
                             code="bad-feature-args", source=source)
        if (across_flats is None) == (across_corners is None):
            raise ModelError(
                "Sketch.polygon(n) needs exactly one of across_flats= or across_corners=",
                code="bad-feature-args", source=source,
            )
        if n < 3:
            raise InvalidSketchError(f"polygon needs at least 3 sides, got {n}", source=source)
        n = int(n)
        if across_flats is not None:
            size = _positive(to_mm(across_flats, "Sketch.polygon across_flats", source), "polygon across_flats", source)
            radius = size / 2 / math.cos(math.pi / n)
            dims = {"n": n, "across_flats": size}
        else:
            size = _positive(to_mm(across_corners, "Sketch.polygon across_corners", source),
                             "polygon across_corners", source)
            radius = size / 2
            dims = {"n": n, "across_corners": size}
        # vertex i at angle -180/n + 360i/n: edge i (vertex i to i+1) faces 360i/n, so edge 0 faces +u
        angles = [-math.pi / n + 2 * math.pi * i / n for i in range(n)]
        dims["points"] = tuple((radius * math.cos(a), radius * math.sin(a)) for a in angles)
        return cls("polygon", dims, tuple(range(n)), source=source)

    @classmethod
    def _from_points(cls, points: object, source: str | None) -> "Sketch":
        names = None
        if isinstance(points, dict):
            names, points = tuple(points), list(points.values())
            if not all(isinstance(n, str) for n in names):
                raise ModelError(f"Sketch.polygon points are named by text, got {value_text(names)}",
                                 code="bad-feature-args", source=source)
        if not isinstance(points, (list, tuple)) or not all(
                isinstance(p, (list, tuple)) and len(p) == 2 for p in points):
            raise ModelError(
                f"Sketch.polygon points must be a list of (u, v) pairs of lengths, got {value_text(points)}",
                code="bad-feature-args", source=source,
            )
        pts = tuple(
            (to_mm(u, f"Sketch.polygon point {i} u", source), to_mm(v, f"Sketch.polygon point {i} v", source))
            for i, (u, v) in enumerate(points)
        )
        _check_points(pts, source)
        return cls("polygon", {"points": pts, **({"keys": names} if names else {})}, names or tuple(range(len(pts))),
                   source=source)

    @classmethod
    def stroke(cls, points: list, width: Quantity) -> "Sketch":
        """The outline round an open polyline (a rib's footprint, `Rib`): `points` [(u, v), ...], at least two, drawn
        `width` wide about it, its ends square and its corners mitred. Keys, walking from the first point to the last:
        `right0` … and `left0` …, the sides of segment i on that hand, and `cap0` (at the first point) and `cap1`
        (at the last). A corner turning more than 150deg (an inside angle under 30deg) is `invalid-sketch`: its mitre
        would run far past the corner; so is an outline that crosses itself."""
        source = caller_source()
        w = to_mm(width, "Sketch.stroke width", source)
        if not w > 0:
            raise ModelError(f"Sketch.stroke width must be more than 0mm, got {_mm(w)}", code="bad-feature-args",
                             source=source)
        if not isinstance(points, (list, tuple)) or len(points) < 2 or not all(
                isinstance(p, (list, tuple)) and len(p) == 2 for p in points):
            raise ModelError(f"Sketch.stroke points must be a list of at least two (u, v) pairs of lengths, got "
                             f"{value_text(points)}", code="bad-feature-args", source=source)
        path = tuple((to_mm(u, f"Sketch.stroke point {i} u", source), to_mm(v, f"Sketch.stroke point {i} v", source))
                     for i, (u, v) in enumerate(points))
        outline, keys = _stroke_outline(path, w, source)
        _check_points(outline, source)
        return cls("stroke", {"points": outline, "path": path, "width": w, "keys": keys}, keys, source=source)

    @classmethod
    def text(cls, text: str, size: Quantity, *, font: str = "sans-bold") -> "Sketch":
        """Lettering: `text` (one line) whose capitals stand `size` high (the font's em size), centred on the sketch
        origin and reading along +u. `font` is `"sans-bold"` (the default), `"sans"`, `"serif"` or `"mono"` (DejaVu,
        which ships with aicad's dependencies, so a build reads the same everywhere). Each glyph is its own face, and an `Extrude` of it raises or sinks every letter at once:
        `Extrude(Sketch.text("18V", 6*mm).on(frame), until=wall, offset=0.4*mm)`. No keys: its sides are plain
        `side`. For an Extrude only (with a depth or until=; a taper drafts every letter's sides)."""
        source = caller_source()
        if not isinstance(text, str) or not text.strip() or "\n" in text:
            raise InvalidSketchError(f"Sketch.text needs one line of text, got {value_text(text)}", source=source)
        size_mm = _positive(to_mm(size, "Sketch.text size", source), "text size", source)
        if font not in TEXT_FONTS:
            raise ModelError(f"Sketch.text font must be one of {', '.join(map(repr, TEXT_FONTS))}, got "
                             f"{value_text(font)}", code="bad-feature-args", source=source)
        return cls("text", {"text": text, "size": size_mm, "font": font}, (), source=source)

    @classmethod
    def ellipse(cls, du: Quantity, dv: Quantity) -> "Sketch":
        """An ellipse `du` across u and `dv` across v, centred: one edge, its seam on +u whichever axis is the
        longer (so a sweep blends it from a circle with no twist). No keys: its one side is plain `side`."""
        source = caller_source()
        du_mm, dv_mm = to_mm(du, "Sketch.ellipse du", source), to_mm(dv, "Sketch.ellipse dv", source)
        _positive(du_mm, "ellipse du", source)
        _positive(dv_mm, "ellipse dv", source)
        return cls("ellipse", {"du": du_mm, "dv": dv_mm}, (), source=source)

    @classmethod
    def spline(cls, points: list) -> "Sketch":
        """A closed periodic spline through `points` [(u, v), ...], at least 3, back to the first with no seam
        and no corner: one smooth edge (`GeomAPI_Interpolate`, periodic), so an oval or a mouse's outline needs
        no second spline meeting the first tangent. The points are kept counterclockwise (a clockwise list is
        reversed); the curve is checked as its closed polyline, which may not cross itself (the curve can bulge
        a little past its points). No keys: its one side is plain `side`."""
        source = caller_source()
        if not isinstance(points, (list, tuple)) or not all(
                isinstance(p, (list, tuple)) and len(p) == 2 for p in points):
            raise ModelError(f"Sketch.spline points must be a list of (u, v) pairs of lengths, got {value_text(points)}",
                             code="bad-feature-args", source=source)
        pts = tuple((to_mm(u, f"Sketch.spline point {i} u", source) + 0.0, to_mm(v, f"Sketch.spline point {i} v",
                                                                                 source) + 0.0)
                    for i, (u, v) in enumerate(points))
        if len(pts) < 3:
            raise InvalidSketchError(f"a closed spline needs at least 3 points, got {len(pts)}", source=source)
        if math.dist(pts[0], pts[-1]) <= 1e-6:
            raise InvalidSketchError("Sketch.spline returns to its first point by itself: leave the repeated last "
                                     "point out", source=source)
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) / 2
        ordered = pts if area >= 0 else tuple(reversed(pts))
        try:
            _check_points(ordered, source)
        except InvalidSketchError as err:
            raise InvalidSketchError(f"Sketch.spline: its points, joined in order, {err.message.removeprefix('polygon points ')}"
                                     .replace("polygon points", "points"), source=source) from None
        return cls("spline", {"points": ordered}, (), source=source)

    @classmethod
    def polar(cls, r, *, samples: int = 72) -> "Sketch":
        """A closed smooth outline about the sketch origin whose radius at angle `t` (radians, from +u toward +v)
        is `r(t)`, a length above 0: one periodic spline (`Sketch.spline`) through `samples` points of it. A cam, a
        lobed knob, a petal: `Sketch.polar(lambda t: (20 + 3 * math.cos(5 * t)) * mm)`."""
        source = caller_source()
        if isinstance(samples, bool) or not isinstance(samples, int) or samples < 6:
            raise ModelError(f"Sketch.polar samples is a whole number, at least 6, got {value_text(samples)}",
                             code="bad-feature-args", source=source)
        if not callable(r):
            raise ModelError(f"Sketch.polar r is a function of the angle (a lambda t: ... * mm), got {value_text(r)}",
                             code="bad-feature-args", source=source)
        points = []
        for i in range(samples):
            t = 2 * math.pi * i / samples
            try:
                value = r(t)
            except Exception as err:  # the formula's own fault, named with the angle
                raise ModelError(f"Sketch.polar r failed at t {t:.4g}: {type(err).__name__}: {err}",
                                 code="bad-feature-args", source=source) from None
            rr = to_mm(value, f"Sketch.polar r({t:.4g})", source)
            if not rr > 0:
                raise InvalidSketchError(f"Sketch.polar r({t:.4g}) is {rr:.4g}mm: the radius is above 0 all round",
                                         source=source)
            points.append((rr * math.cos(t) * mm, rr * math.sin(t) * mm))
        return cls.spline(points)

    @classmethod
    def fourier(cls, r0: Quantity, *, cos: dict | None = None, sin: dict | None = None,
                samples: int = 72) -> "Sketch":
        """The outline whose radius is a Fourier series in the angle `t`: `r0 + sum(a * cos(n t) for n, a in cos)
        + sum(b * sin(n t) for n, b in sin)`, `cos` and `sin` dicts of harmonic (a whole number, 1 or more) to
        amplitude (a length): `Sketch.fourier(30*mm, cos={3: 4*mm}, sin={5: 1.5*mm})` is a rounded trefoil with a
        ripple. A few numbers make a whole smooth outline (`Sketch.polar` through it); the radius must stay above
        0."""
        source = caller_source()
        base = to_mm(r0, "Sketch.fourier r0", source)
        terms = []
        for name, table, wave in (("cos", cos, math.cos), ("sin", sin, math.sin)):
            if table is None:
                continue
            if not isinstance(table, dict):
                raise ModelError(f"Sketch.fourier {name}= is a dict of harmonic to amplitude, like {{3: 4*mm}}, got "
                                 f"{value_text(table)}", code="bad-feature-args", source=source)
            for n, a in table.items():
                if isinstance(n, bool) or not isinstance(n, int) or n < 1:
                    raise ModelError(f"Sketch.fourier {name}= harmonic {value_text(n)} is a whole number, 1 or more",
                                     code="bad-feature-args", source=source)
                terms.append((n, to_mm(a, f"Sketch.fourier {name}[{n}]", source), wave))
        return cls.polar(lambda t: (base + sum(a * wave(n * t) for n, a, wave in terms)) * mm, samples=samples)

    @classmethod
    def d_shape(cls, d: Quantity, across_flat: Quantity) -> "Sketch":
        """A D-shaft section: a circle of diameter `d`, centred, cut by a
        flat facing +v, `across_flat` from the far side of the circle
        (`0 < across_flat < d`). Keys `arc`, `flat`."""
        source = caller_source()
        d_mm = to_mm(d, "Sketch.d_shape d", source)
        flat_mm = to_mm(across_flat, "Sketch.d_shape across_flat", source)
        _positive(d_mm, "d_shape d", source)
        if not 0 < flat_mm < d_mm:
            raise InvalidSketchError(
                f"d_shape across_flat {_mm(flat_mm)} must be between 0 and d {_mm(d_mm)}", source=source
            )
        return cls("d_shape", {"d": d_mm, "across_flat": flat_mm}, ("arc", "flat"), source=source)

    @classmethod
    def path(cls, start: tuple = (0 * mm, 0 * mm)):
        """An outline of lines, arcs and fillets from `start` (u, v),
        relative to the sketch origin (not centred): a builder
        (`core.sketch_path.SketchPath`) whose `line_to`, `arc_to`,
        `tangent_arc_to`, `spline_through` and `fillet` add to it and whose `close()` or
        `mirror("v")` returns the sketch. Keys: each segment's `key=`, else
        its index; `fillet[i]`; `mirror[<key>]` for a mirrored copy."""
        from aicad.core.sketch_path import path
        return path(start)
