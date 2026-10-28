"""The weld kit (the bicycle frame): a frame of round tubes, each cut from tube stock and coped to the tubes it meets,
joined by fillet welds; and the checks and the fab pack's `welds/` that read it.

    from aicad.kits import weld

    class Frame(Assembly):
        def build(self):
            self.head = weld.tube((385*mm, 0*mm, 565*mm), (429*mm, 0*mm, 421*mm), od=38.1*mm, wall=2.11*mm)
            self.down = weld.tube((0*mm, 0*mm, 0*mm), (417*mm, 0*mm, 460*mm), od=31.75*mm, wall=0.89*mm)
            self.dt = weld.cope(self.down, onto=self.head)          # its end ground to the head tube's outside
            self.stay_drop = weld.slot(self.stay, onto=self.dropout)  # a slotted stay over a plate's tab
            self.crown_blade = weld.socket(self.blade, into=self.crown)  # a tube in a bored block

        def checks(self):
            yield from weld.checks(self)

**Tubes.** `weld.tube(a, b, od=, wall=)` is a `Tube` (a `Part`: `process = "tube"`, cut from tube stock) placed from
point `a` to point `b` of the assembly: its own +z along a to b, its origin at a, its own +x toward `up` (the
world's +z, made square to the tube; +x when the tube is upright), which is where a cope template's 0deg line is.
`cls=` a subclass of `Tube` adds its own features (bottle-boss holes) after `super().build()`. A tube that ends on
another runs to that tube's axis: the cope takes the rest away.

**Bent and ovalised tubes.** `via=[p, ...]` bends the tube through those points on its way from a to b, each corner
a bend of centreline radius `bend=` (a bender's die: often 2 to 3 times the OD), swept along a `Spine.lines`: its own
+z runs along its first leg, its 0deg line carried round each bend as the bender carries the tube's seam.
`oval=weld.Oval(minor, length=, blend=, end="end")` squashes one end to an ellipse `minor` across, its major axis
along the 0deg line (`major="y"`: square to it) and as wide as keeps the tube's girth (ovalising round stock keeps
its circumference: Ramanujan's perimeter), held for `length` and blended back to round over `blend`; `oval=` takes a
list for both ends. The bore is the ellipse a wall in from each axis (its wall within a few percent elsewhere). A
cope at a bent tube's end is read on its end leg, which must hold the cope (the copes and templates as on a straight
tube); an ovalised end's template unrolls round the ellipse.

**Joints**, each recorded as core nodes only, a `Tool` and a `Cut` (`aicad.kits`):
- `cope(branch, onto=run)`: the branch's end is cut by the run's outside (a `TubeEnvelope`, the run's solid
  cylinder): the fish-mouth a notcher or a template and a grinder makes. `onto=[a, b]` copes one end onto two tubes
  (a down tube onto the bottom bracket shell and the seat tube). `vent=True` drills a 2mm vent through the run's wall
  into the branch's bore (the bottom bracket shell's holes). The branch's OD must not pass its first run's
  (`bad-joinery`: a saddle can't wrap a smaller tube); a later run may be smaller, trimming one side.
- `slot(tube, onto=plate)`: the plate's tab cuts a slot in the tube's end (a slotted stay over a dropout's tab); the
  weld runs round the slot's edges.
- `socket(tube, into=block)`: the block is bored by the tube's outside (a fork blade in its crown); the weld runs
  round the socket's mouth.
- `tab(plate, onto=tube)`: a plate tab (a pivot lug, a stop) welded to the tube's side, its edge fitted to the tube's
  outside as a profile cut square through the plate (a `TabFit`), so a laser-cut tab (`process = "cut"`) stays one;
  the weld runs down both sides.

**Checks.** `weld.checks(self)` declares one check per joint (`aicad.kernel.welds`): the tube (or tab) touches what it
is welded to and leaves no stub past it; a cope's weld length and its smallest and largest dihedral angle (the angle
between the two tubes' surfaces along the weld, which a fillet weld fills: under 30deg warns `weld-acute`, under 15deg
fails, Dowswell / AWS D1.1), a tab's down its two sides; and `weld vents`: a tube both of whose ends are sealed by
welds, with no hole into it, warns `weld-vent` (the air in it blows through the closing weld).

**The fab pack** (`aicad export --format fab`) writes `welds.md` (the cut list: each tube's stock, its cut length,
each end's cope; the weld schedule; the tube to buy) and `welds/<id>-<tube>-<end>.svg`, each cope's template at 1:1
to print, wrap round the tube on its 0deg line and grind to.

Not modelled: butted walls, a cope onto a run's bend or ovalised stretch (read as its straight round leg), the weld
beads' own metal, lugs, mitres between tubes of one OD
(a saddle at beta 1 is a knife edge), and the frame's distortion as it cools (alignment).

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import math

from aicad.checks import Declaration, Measured, declares
from aicad.core.boolean import Cut, Tool
from aicad.core.features import Cylinder, Extrude, Sweep
from aicad.core.graph import ModelError
from aicad.core.part import Assembly, Part, PartPattern
from aicad.core.sketch import Sketch
from aicad.core.spine import Spine, cross, norm, square_to, unit
from aicad.core.units import Length, Quantity, deg, mm, to_mm, value_text
from aicad.errors import caller_source
from aicad.kits import KitJoint, check_call, role_of
from aicad.tube_rules import VENT

__all__ = ["End", "Oval", "TabFit", "Tube", "TubeEnvelope", "Vent", "WeldJoint", "WeldVents", "checks", "cope", "slot",
           "socket", "tab", "tube", "tube_ends", "tube_spine"]

KINDS = ("cope", "slot", "socket", "tab")
FIT = 0.01  # mm: a cope's and a socket's fit-up gap, each side: a branch as wide as its run (beta 1) cuts clean,
# where a cope to the run's exact outside leaves zero-volume slivers at its flanks


@dataclasses.dataclass(frozen=True)
class End:
    """One end of a tube in its own axes: the straight leg it lies on, as a straight tube of its own (`origin` and
    unit `x`, `y`, `z`, z along the tube toward the end at 1 and from it at 0; `length` mm, end 0 at s = 0 and end 1
    at s = `length`), and the outside's semi-axes there, `a` along x and `b` along y (both the radius when round)."""

    origin: tuple
    x: tuple
    y: tuple
    z: tuple
    length: float
    a: float
    b: float

    def own(self, s: float, x: float = 0.0, y: float = 0.0) -> tuple:
        """The point (x, y, s) of this end's frame in the tube's own axes."""
        return tuple(o + x * i + y * j + s * k for o, i, j, k in zip(self.origin, self.x, self.y, self.z))


def _major(r: float, minor: float) -> float:
    """The semi-major axis of the ellipse of semi-minor `minor` whose perimeter (Ramanujan's) is a circle's of
    radius `r`: a round tube squashed to `minor` keeps its girth."""
    def perimeter(a, b):
        return math.pi * (3 * (a + b) - math.sqrt((3 * a + b) * (a + 3 * b)))

    lo, hi = r, 2 * r
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if perimeter(mid, minor) < 2 * math.pi * r else (lo, mid)
    return (lo + hi) / 2


@dataclasses.dataclass(frozen=True)
class Oval:
    """An ovalised end of a `weld.tube`: squashed to `minor` across (a length), its major axis along the tube's 0deg
    line (`major="x"`) or square to it (`"y"`), as wide as keeps the round tube's girth; held for `length` from the
    end and blended back to round over `blend`. `end` is "start" (a) or "end" (b)."""

    minor: Quantity
    length: Quantity
    blend: Quantity
    end: str = "end"
    major: str = "x"


class Tube(Part):
    """A round tube cut from stock, `od` x `wall`, `length` long along its own +z from its origin (its own +x the
    0deg line of its copes' templates). `process = "tube"`: the `tube-stock` lint names the stock size and the cut
    length; a weld kit joint copes, slots or sockets it in its assembly. Place it with `weld.tube(a, b, ...)`.

    A bent or ovalised tube (`weld.tube(..., via=, bend=, oval=)`) carries its `centreline` (its points in its own
    axes, mm), its bends' radius `bend` (mm) and its `ovals` (`(end, a, b, length, blend)` each, mm: `a` along the
    0deg line), set by `weld.tube`; its `length` is then the centreline's, along its legs and bends."""

    process = "tube"
    od: Length = 25.4 * mm
    wall: Length = 0.889 * mm
    length: Length = 100 * mm
    centreline: tuple = ()
    bend: float = 0.0
    ovals: tuple = ()

    def build(self):
        r = self.od / 2
        if not 0 < self.wall.value < r.value:
            raise ModelError(f"a Tube's wall is more than 0mm and less than its radius ({r}), got {self.wall}",
                             path=self.path, code="bad-feature-args", source=self._call_source)
        if not self.centreline and not self.ovals:
            self.outer = Extrude(Sketch.circle(r), self.length)
            self.bore = Extrude(Sketch.circle(r - self.wall).at(0 * mm, 0 * mm, self.length), self.length, cut=True)
            return
        spine = tube_spine(self)
        outer, inner = _sections(self, 0.0), _sections(self, self.wall.value)
        self.outer = Sweep(outer[0][1], spine, sections=outer[1:])
        self.bore = Sweep(inner[0][1], spine, sections=inner[1:], cut=True)


def tube_spine(part) -> Spine:
    """A tube's centreline as a `Spine` in its own axes (a straight tube's from its origin `length` along +z)."""
    pts = part.centreline or ((0.0, 0.0, 0.0), (0.0, 0.0, part.length.value))
    return Spine.lines([tuple(c * mm for c in p) for p in pts], bend=part.bend * mm if len(pts) > 2 else None)


def _sections(part, inset: float, grow: float = 0.0) -> list:
    """`[(at, sketch), ...]` of a tube's outside (`inset` 0) or bore (`inset` its wall), `grow` mm proud (an
    envelope's fit-up): round, and each oval held at its end and blended to round."""
    r = part.od.value / 2 - inset + grow
    length = tube_spine(part).length
    round_ = Sketch.circle(r * mm)
    marks = []
    for end, a, b, held, blend in part.ovals:
        oval = Sketch.ellipse(2 * (a - inset + grow) * mm, 2 * (b - inset + grow) * mm)
        if end == 0:
            marks += [(0.0, oval), (held, oval), (held + blend, round_)]
        else:
            marks += [(length - held - blend, round_), (length - held, oval), (length, oval)]
    marks.sort(key=lambda m: m[0])
    if not marks or marks[0][0] > 1e-9:
        marks.insert(0, (0.0, round_))
    return [(at * mm, sk) for at, sk in marks]


def tube_ends(part) -> tuple:
    """`(End, End)`: each end of a `Tube` on its own leg, in its own axes (`End`). A straight tube's two ends share
    its own frame and length; a bent tube's start lies on its first leg and its end on its last, its 0deg line
    carried round the bends (`Spine.frames`)."""
    r = part.od.value / 2
    ab = {end: (a, b) for end, a, b, _, _ in part.ovals}
    if not part.centreline:
        frame = ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), part.length.value)
        return tuple(End(*frame, *ab.get(e, (r, r))) for e in (0, 1))
    spine = tube_spine(part)
    legs, frames = spine.legs(), spine.frames((1.0, 0.0, 0.0))
    out = []
    for e, (leg, (z, x)) in ((0, (legs[0], frames[0])), (1, (legs[-1], frames[-1]))):
        start = spine.points[0] if e == 0 else leg[0]
        n = norm(tuple(q - p for p, q in zip(leg[0], leg[1])))
        out.append(End(start, x, cross(z, x), z, n, *ab.get(e, (r, r))))
    return tuple(out)


class TubeEnvelope(Tool):
    """A tube's outside as a solid cylinder, `od` x `length` along its own +z: what a cope cuts a branch with and a
    socket bores a block with. The weld kit places it where the tube is; a bent or ovalised tube's follows its
    `centreline`, `bend` and `ovals`, `grow` mm proud of them."""

    bought = False

    od: Length = 25.4 * mm
    length: Length = 100 * mm
    centreline: tuple = ()
    bend: float = 0.0
    ovals: tuple = ()
    grow: float = 0.0

    def build(self):
        if not self.centreline and not self.ovals:
            self.body = Cylinder(self.od / 2, self.length)
            return
        sections = _sections(self, 0.0, self.grow)
        self.body = Sweep(sections[0][1], tube_spine(self), sections=sections[1:])


class TabFit(Tool):
    """What a plate tab's edge is cut to where it meets a tube (`weld.tab`), placed where the tube is, in its own axes:
    along each straight leg the plate lies along (`along`, `(start, end)` each), the tube's outside `od` wide as it is
    seen square to the plate, a slot `reach` long along the plate's `normal` (made square to the leg) and `od` across,
    run along the leg `FIT` past each end: its flat sides are walls square to the plate, so the tab stays a profile a
    laser cuts (`process = "cut"`), and `reach` (the tube's two diameters) covers a tab as thick as the tube centred on
    its axis. Along each leg the plate lies square across (`across`), the tube's round itself, square to the plate
    there. A bent tube's outside (its `centreline` and `bend`), `FIT` / 2 inside those, adds each bend's curve."""

    bought = False

    od: Length = 25.4 * mm
    reach: Length = 76.2 * mm
    normal: tuple = (1.0, 0.0, 0.0)
    along: tuple = ()
    across: tuple = ()
    length: Length = 100 * mm
    centreline: tuple = ()
    bend: float = 0.0

    def build(self):
        def leg(a, b):
            d = unit(tuple(q - p for p, q in zip(a, b)))
            start = tuple(p - FIT * c for p, c in zip(a, d))
            return d, start, math.dist(a, b) + 2 * FIT

        if self.centreline:  # first: it joins the legs' bands, which meet only round a bend
            self.bends = Sweep(Sketch.circle(self.od / 2 - FIT / 2 * mm), tube_spine(self))
        for i, (a, b) in enumerate(self.along):
            d, start, length = leg(a, b)
            sketch = Sketch.slot(self.reach, self.od).at(*(c * mm for c in start), turn=_turn_for(d, self.normal) * deg,
                                                         axis=d)
            setattr(self, f"band{i}", Extrude(sketch, length * mm))
        for i, (a, b) in enumerate(self.across):
            d, start, length = leg(a, b)
            setattr(self, f"round{i}", Extrude(Sketch.circle(self.od / 2).at(*(c * mm for c in start), axis=d),
                                               length * mm))


class Vent(Tool):
    """A vent drill, `d` x `length` along its own +z: `weld.cope(vent=True)` drills it through the run's wall into
    the branch, on the branch's axis."""

    bought = False

    d: Length = VENT * mm
    length: Length = 50 * mm

    def build(self):
        self.body = Cylinder(self.d / 2, self.length)


# --- placing a tube ---------------------------------------------------------------------------------------------

def _point(p, what: str, source) -> tuple:
    if not (isinstance(p, (tuple, list)) and len(p) == 3):
        raise ModelError(f"weld.tube {what} is a point (x, y, z) of lengths, like (0*mm, 0*mm, 0*mm), got "
                         f"{value_text(p)}", code="bad-feature-args", source=source)
    return tuple(to_mm(c, f"weld.tube {what}", source) for c in p)


def _unit(v) -> tuple:
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b) -> tuple:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _turn_for(axis: tuple, up: tuple) -> float:
    """The turn (deg) about `axis` that lays a part's own +x (as `axis_frame` sets it) on `up` made square to the
    axis, or on +x when `up` runs along the axis."""
    from aicad.core.placement import axis_frame

    u, v, n = axis_frame(axis)
    want = tuple(c - _dot(up, n) * a for c, a in zip(up, n))
    if math.sqrt(_dot(want, want)) < 1e-6:
        want = tuple(c - _dot((1.0, 0.0, 0.0), n) * a for c, a in zip((1.0, 0.0, 0.0), n))
    want = _unit(want)
    return math.degrees(math.atan2(_dot(want, v), _dot(want, u)))


def tube(a, b, *, od: Quantity, wall: Quantity, cls: type = Tube, up=(0, 0, 1), via=(), bend: Quantity | None = None,
         oval=None, **params) -> Tube:
    """A `cls` (a `Tube`), `od` x `wall`, from point `a` to point `b` of the assembly: its own +z along a to b (along
    its first leg, bent through `via`) and its own +x toward `up` (made square to it). `via=[p, ...]`: points it is
    bent through, each corner a bend of centreline radius `bend`. `oval=Oval(...)` (or a list, one an end) squashes an
    end. `params`: `cls`'s own parameters. Assign it in an Assembly's `build()`:
    `self.top = weld.tube((x0, y0, z0), (x1, y1, z1), od=28.6*mm, wall=0.9*mm)`."""
    source = caller_source()
    if not (isinstance(cls, type) and issubclass(cls, Tube)):
        raise ModelError(f"weld.tube cls= is Tube or a subclass of it, got {value_text(cls)}",
                         code="bad-feature-args", source=source)
    if not isinstance(via, (list, tuple)):
        raise ModelError(f"weld.tube via= is a list of points the tube is bent through, got {value_text(via)}",
                         code="bad-feature-args", source=source)
    pts = [_point(a, "a", source)] + [_point(p, f"via[{i}]", source) for i, p in enumerate(via)] + [
        _point(b, "b", source)]
    p0, p1 = pts[0], pts[-1]
    d = tuple(y - x for x, y in zip(p0, pts[1]))
    if math.sqrt(_dot(d, d)) < 1e-6:
        raise ModelError(f"weld.tube a and {'b' if not via else 'via[0]'} are the same point {value_text(a)}: a tube "
                         f"runs between two points", code="bad-feature-args", source=source)
    if not (isinstance(up, (tuple, list)) and len(up) == 3 and math.sqrt(_dot(up, up)) > 1e-9):
        raise ModelError(f"weld.tube up= is a direction (x, y, z), got {value_text(up)}", code="bad-feature-args",
                         source=source)
    if via and bend is None:
        raise ModelError("weld.tube via= bends the tube: give bend= the bends' centreline radius (a bender's die, "
                         "often 2 to 3 times the OD)", code="bad-feature-args", source=source)
    if bend is not None and not via:
        raise ModelError("weld.tube bend= is the radius of the bends through via=; a tube with no via= is straight",
                         code="bad-feature-args", source=source)
    axis = _unit(d)
    turn = _turn_for(axis, _unit(tuple(float(c) for c in up)))
    x = square_to(_unit(tuple(float(c) for c in up)), axis) or square_to((1.0, 0.0, 0.0), axis)
    frame = (x, cross(axis, x), axis)
    own = tuple(tuple(round(_dot(tuple(c - o for c, o in zip(p, p0)), e), 9) + 0.0 for e in frame) for p in pts)
    r = to_mm(od, "weld.tube od", source) / 2
    ovals = []
    for o in ([] if oval is None else oval if isinstance(oval, (list, tuple)) else [oval]):
        if not isinstance(o, Oval):
            raise ModelError(f"weld.tube oval= is a weld.Oval(minor, length=, blend=, end=), got {value_text(o)}",
                             code="bad-feature-args", source=source)
        if o.end not in ("start", "end") or o.major not in ("x", "y"):
            raise ModelError(f'weld.Oval end= is "start" or "end" and major= "x" or "y", got {value_text(o.end)}, '
                             f'{value_text(o.major)}', code="bad-feature-args", source=source)
        minor = to_mm(o.minor, "weld.Oval minor", source) / 2
        if not 0 < minor < r:
            raise ModelError(f"weld.Oval minor {value_text(o.minor)} squashes the tube: it is more than 0 and less "
                             f"than its OD ({value_text(od)})", code="bad-feature-args", source=source)
        major = _major(r, minor)
        held, blend = to_mm(o.length, "weld.Oval length", source), to_mm(o.blend, "weld.Oval blend", source)
        if held < 0 or not blend > 0:
            raise ModelError("weld.Oval length= is at least 0 and blend= more than 0", code="bad-feature-args",
                             source=source)
        a_, b_ = (major, minor) if o.major == "x" else (minor, major)
        ovals.append((0 if o.end == "start" else 1, a_, b_, held, blend))
    if len({o[0] for o in ovals}) < len(ovals):
        raise ModelError("weld.tube oval= ovalises each end once", code="bad-feature-args", source=source)
    if via:
        bend_mm = to_mm(bend, "weld.tube bend", source)
        spine = Spine.lines([tuple(c * mm for c in p) for p in own], bend=bend)  # its checks: legs, folds
        length = spine.length
        if any(max(a_, b_) >= bend_mm for _, a_, b_, _, _ in ovals) or r >= bend_mm:
            raise ModelError(f"weld.tube bend {value_text(bend)} is no larger than the tube's radius: the bend's "
                             f"inside would fold over itself", code="bad-feature-args", source=source)
    else:
        length = math.sqrt(_dot(d, d))
    if sum(held + blend for _, _, _, held, blend in ovals) > length + 1e-9:
        raise ModelError(f"weld.tube's ovals take more than its length ({length:.4g}mm)", code="bad-feature-args",
                         source=source)
    part = cls(od=od, wall=wall, length=length * mm, **params)
    part.at(p0[0] * mm, p0[1] * mm, p0[2] * mm, turn=turn * deg, axis=axis)
    if via:
        part.centreline = own
        part.bend = bend_mm
    if ovals:
        part.ovals = tuple(sorted(ovals))
    object.__setattr__(part, "_weld_line", (p0, p1))
    object.__setattr__(part, "_weld_legs", _world_legs(pts, bend_mm if via else 0.0))
    return part


def _world_legs(pts: list, bend: float) -> tuple:
    """The straight legs of a tube through `pts` (world, mm), each `(start, end)`, its bends' tangent lengths cut
    off."""
    if len(pts) == 2:
        return ((pts[0], pts[1]),)
    spine = Spine.lines([tuple(c * mm for c in p) for p in pts], bend=bend * mm)
    return tuple(spine.legs())


# --- the joints ---------------------------------------------------------------------------------------------------

def _line(part: Part, call: str, source) -> tuple:
    """`(start, end)` of a tube placed by `weld.tube`, in its assembly's axes (mm)."""
    line = part.__dict__.get("_weld_line")
    if line is None or not isinstance(part, Tube):
        raise ModelError(f"{call}: {part.path} is not a tube placed by weld.tube(a, b, ...); a {call.split('.')[1]} "
                         f"reads where the tube runs", code="bad-feature-args", source=source)
    return line


def _legs(part: Part) -> tuple:
    """The straight legs of a tube placed by `weld.tube`, world `(start, end)` each, in order."""
    return part.__dict__.get("_weld_legs") or (part.__dict__["_weld_line"],)


def _leg_near(part: Part, p: tuple) -> tuple:
    """The leg of `part` whose segment passes nearest `p`."""
    def gap(leg):
        a, b = leg
        d = tuple(y - x for x, y in zip(a, b))
        n = _dot(d, d)
        t = 0.0 if n < 1e-18 else max(0.0, min(1.0, _dot(tuple(c - x for c, x in zip(p, a)), d) / n))
        q = tuple(x + t * c for x, c in zip(a, d))
        return math.dist(p, q)

    return min(_legs(part), key=gap)


def _envelope(of: Tube) -> TubeEnvelope:
    """A `TubeEnvelope` placed where `of` is (its placement, copied), following its bends and ovals."""
    tool = TubeEnvelope(od=of.od + 2 * FIT * mm, length=of.length)
    if of.centreline or of.ovals:
        tool.centreline, tool.bend, tool.ovals, tool.grow = of.centreline, of.bend, of.ovals, FIT
    object.__setattr__(tool, "_placement", dataclasses.replace(of._placement))
    object.__setattr__(tool, "_placed_by", of._placed_by)
    tool.record()
    return tool


def _reason(call: str, reason, source):
    if reason is not None and not isinstance(reason, str):
        raise ModelError(f"{call}() reason= is a sentence saying why this joint, got {value_text(reason)}",
                         code="bad-feature-args", source=source)


def _closest_on(run: tuple, p: tuple) -> tuple:
    """The point of `run`'s infinite axis nearest `p`."""
    d = _unit(tuple(y - x for x, y in zip(*run)))
    t = _dot(tuple(a - b for a, b in zip(p, run[0])), d)
    return tuple(x + t * c for x, c in zip(run[0], d))


def cope(branch: Part, *, onto, vent: bool = False, reason: str | None = None) -> KitJoint:
    """Cope `branch`'s end onto `onto` (a tube, or a list of tubes one end meets): the branch is cut by each run's
    outside, so its end fits the run's surface; welded all round. Its end is the one nearer the first run's axis.
    `vent=True` drills a 2mm vent through the first run's wall into the branch's bore, on the branch's axis.

    Assigned (`self.dt = weld.cope(self.down, onto=self.head)`), it registers `dt_<run>` (each run's envelope, a
    Tool), `dt_vent` (with vent=True) and the cuts `dt_<branch>` (and `dt_<run>_vented`). Refused (`bad-joinery`): a
    branch wider than its first run (a saddle can't wrap a smaller tube; a later run only trims a side, as the seat tube
    does a down tube's end at the shell); (`bad-feature-args`) a part not placed by
    `weld.tube`, a branch coped onto itself."""
    source = caller_source()
    runs = list(onto) if isinstance(onto, (list, tuple)) else [onto]
    if not runs:
        raise ModelError("weld.cope onto= names at least one tube", code="bad-feature-args", source=source)
    for run in runs:
        check_call("weld.cope", branch, run, reason, source)
        if run is branch:
            raise ModelError(f"weld.cope: {branch.path} can't be coped onto itself", code="bad-feature-args",
                             source=source)
    if not isinstance(vent, bool):
        raise ModelError(f"weld.cope vent= is True or False, got {value_text(vent)}", code="bad-feature-args",
                         source=source)
    b_line = _line(branch, "weld.cope", source)
    for i, run in enumerate(runs):
        _line(run, "weld.cope", source)
        if i == 0 and branch.od.value > run.od.value + 1e-9:  # a later run only trims a side: a partial cope
            raise ModelError(f"weld.cope: {branch.name} (Ø{branch.od.value:g}) is wider than {run.name} "
                             f"(Ø{run.od.value:g}): a cope wraps the branch round a run at least as wide; cope "
                             f"{run.name} onto {branch.name}, or use a larger run", code="bad-joinery",
                             source=source)
    tools = [_envelope(run) for run in runs]
    nodes = {role_of(run): tool for run, tool in zip(runs, tools)}
    nodes[role_of(branch)] = lambda: Cut(branch, by=tools)
    if vent:
        run = runs[0]
        _line(run, "weld.cope", source)
        end = min((0, 1), key=lambda i: _off_axis(_leg_near(run, b_line[i]), b_line[i]))
        r_line = _leg_near(run, b_line[end])
        tip = b_line[end]
        leg = _legs(branch)[0 if end == 0 else -1]
        inward = _unit(tuple(y - x for x, y in zip(leg[end], leg[1 - end])))
        r_axis = _unit(tuple(y - x for x, y in zip(*r_line)))
        sin = math.sqrt(max(1 - _dot(inward, r_axis) ** 2, 1e-6))
        reach = (run.od.value / 2 + 1.0) / sin + _off_axis(r_line, tip)
        drill = Vent(length=reach * mm)
        drill.at(tip[0] * mm, tip[1] * mm, tip[2] * mm, axis=inward)
        drill.record()
        nodes["vent"] = drill
        nodes[f"{role_of(run)}_vented"] = lambda: Cut(run, by=drill)
    return KitJoint("weld.cope", reason, nodes, source,
                    {"kind": "cope", "branch": branch.name, "onto": [r.name for r in runs], "vent": vent})


def _off_axis(line: tuple, p: tuple) -> float:
    """How far `p` lies from `line`'s infinite axis (mm)."""
    q = _closest_on(line, p)
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(p, q)))


def slot(tube: Part, *, onto: Part, reason: str | None = None) -> KitJoint:
    """Slot `tube`'s end over `onto` (a plate's tab: a dropout): the plate's body cuts the slot, and the weld runs
    round the slot's edges. Assigned (`self.cs = weld.slot(self.stay, onto=self.dropout)`), it registers the cut
    `cs_<tube>`."""
    source = caller_source()
    check_call("weld.slot", tube, onto, reason, source)
    _line(tube, "weld.slot", source)
    if isinstance(onto, Tool):
        raise ModelError(f"weld.slot onto= is the part the tube is welded to, not a Tool ({onto.path})",
                         code="bad-feature-args", source=source)
    return KitJoint("weld.slot", reason, {role_of(tube): lambda: Cut(tube, by=onto)}, source,
                    {"kind": "slot", "branch": tube.name, "onto": [onto.name], "vent": False})


def socket(tube: Part, *, into: Part, reason: str | None = None) -> KitJoint:
    """Set `tube`'s end in a socket bored in `into` (a block: a fork crown), the bore the tube's outside; the weld
    runs round the socket's mouth. Assigned (`self.cb = weld.socket(self.blade, into=self.crown)`), it registers
    `cb_<tube>` (the tube's envelope, a Tool) and the cut `cb_<into>`."""
    source = caller_source()
    check_call("weld.socket", tube, into, reason, source)
    _line(tube, "weld.socket", source)
    if isinstance(into, Tube):
        raise ModelError(f"weld.socket into= is a block bored for the tube; {into.name} is a tube: weld.cope "
                         f"{tube.name} onto it", code="bad-feature-args", source=source)
    tool = _envelope(tube)
    return KitJoint("weld.socket", reason, {role_of(tube): tool, role_of(into): lambda: Cut(into, by=tool)}, source,
                    {"kind": "socket", "branch": tube.name, "onto": [into.name], "vent": False})


ALONG = 1e-3  # |cos| between a tab's plate normal and a tube's leg under this: the tab lies along the leg
ACROSS = 1 - 1e-6  # and over this: the tab lies square across it


def tab(tab: Part, *, onto: Part, normal=(0, 0, 1), reason: str | None = None) -> KitJoint:
    """Weld a plate tab (a pivot lug, a gusset, a stop) to the side of tube `onto`: its edge is fitted to the tube's
    outside and fillet welded along both sides. `normal` is the tab's plate normal in its own axes (its thickness
    direction: its own +z by default).

    The fit is a profile, so a laser-cut tab (`process = "cut"`) stays one: along each straight leg of the tube the
    tab's plate lies along (its normal square to the leg), the tab is cut by a `TabFit`, the tube's outside as seen
    square to the plate (a slot as wide as the tube, run along the leg): the tab's foot is then square through the
    plate and touches the tube along its mid-plane, the weld filling the gap that opens to each face (0.26mm for a
    5mm tab on a 1in tube). That is exact for a tab whose thickness straddles the tube's axis (a radial lug); one off
    to the side is cut back to the tube's full width and the check says it does not touch. A tab square across a leg
    (a disc or gusset round the tube) is cut by the tube's outside itself, which is square to it there. A bent tube's
    outside adds each bend's curve: a tab that reaches onto a bend is cut to it, which `cut-profile` names.

    Assigned (`self.ft = weld.tab(self.tab, onto=self.leg)`), it registers `ft_fit` (the `TabFit`, placed where the
    tube is) and the cut `ft_<tab>`. `weld.checks` checks that it touches,
    leaves one piece, its weld length (both sides of the tab, read off the fitted edges) and its dihedral angles;
    a tab is no vent concern. Refused (`bad-feature-args`): a tube as the tab (`weld.cope` it), a Tool, a tube not
    placed by `weld.tube`, a normal that is not a direction; (`bad-joinery`) a tab whose plate lies neither along any
    leg of the tube nor square across one."""
    from aicad.kits import _frame_of

    source = caller_source()
    check_call("weld.tab", tab, onto, reason, source)
    if isinstance(tab, Tube):
        raise ModelError(f"weld.tab: {tab.name} is a tube: weld.cope it onto {onto.name}", code="bad-feature-args",
                         source=source)
    if isinstance(tab, Tool) or isinstance(onto, Tool):
        raise ModelError("weld.tab joins a plate part to a tube, not a Tool", code="bad-feature-args", source=source)
    _line(onto, "weld.tab", source)
    if not (isinstance(normal, (tuple, list)) and len(normal) == 3
            and all(isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c) for c in normal)
            and math.sqrt(_dot(normal, normal)) > 1e-9):
        raise ModelError(f"weld.tab normal= is the tab's plate normal in its own axes, three numbers like (0, 0, 1), "
                         f"got {value_text(normal)}", code="bad-feature-args", source=source)
    _, u, v, w = _frame_of(tab.__dict__.get("_placement"))
    m = _unit(tuple(float(c) for c in normal))
    n = _unit(tuple(m[0] * a + m[1] * b + m[2] * c for a, b, c in zip(u, v, w)))  # in the assembly's axes
    _, tu, tv, tw = _frame_of(onto._placement)
    own = _unit((_dot(n, tu), _dot(n, tv), _dot(n, tw)))  # in the tube's own axes
    legs = (tuple(tube_spine(onto).legs()) if onto.centreline else
            (((0.0, 0.0, 0.0), (0.0, 0.0, onto.length.value)),))
    along, across = [], []
    for a, b in legs:
        if math.dist(a, b) < 1e-9:
            continue
        cos = abs(_dot(own, unit(tuple(q - p for p, q in zip(a, b)))))
        if cos < ALONG:
            along.append((tuple(a), tuple(b)))
        elif cos > ACROSS:
            across.append((tuple(a), tuple(b)))
    if not along and not across:
        raise ModelError(f"weld.tab: {tab.name}'s plate (its normal {tuple(round(c, 3) for c in n)}) lies neither "
                         f"along {onto.name} nor square across it: its edge can't be cut as a profile to the tube; "
                         f"turn the tab to lie along the tube (a radial lug) or across it, or fit it with Cut(tab, "
                         f"by=tube)", code="bad-joinery", source=source)
    r = onto.od.value / 2 + FIT
    fit = TabFit(od=2 * r * mm, reach=(4 * r - 2 * FIT) * mm, length=onto.length)
    fit.normal, fit.along, fit.across = own, tuple(along), tuple(across)
    if onto.centreline:
        fit.centreline, fit.bend = onto.centreline, onto.bend
    object.__setattr__(fit, "_placement", dataclasses.replace(onto._placement))
    object.__setattr__(fit, "_placed_by", onto._placed_by)
    fit.record()
    return KitJoint("weld.tab", reason, {"fit": fit, role_of(tab): lambda: Cut(tab, by=fit)}, source,
                    {"kind": "tab", "branch": tab.name, "onto": [onto.name], "vent": False})


# --- the checks ---------------------------------------------------------------------------------------------------

@dataclasses.dataclass(frozen=True)
class WeldJoint(Declaration):
    """One weld kit joint of the checking assembly (`aicad.kernel.welds.run_joint`): `kind` ("cope", "slot",
    "socket"), the `branch` tube, the parts it is welded `onto`, and the kit call's `call` name."""

    measured_by = Measured("aicad.kernel.welds:run_joint")

    kind: str = "cope"
    branch: object = None
    onto: tuple = ()
    call: str = ""

    def default_name(self) -> str:
        what = {"cope": "coped onto", "slot": "slotted onto", "socket": "socketed into",
                "tab": "welded onto"}[self.kind]
        return f"weld {self.call}: {self.branch.name} {what} {', '.join(p.name for p in self.onto)}"


@dataclasses.dataclass(frozen=True)
class WeldVents(Declaration):
    """`weld vents` (`aicad.kernel.welds.run_vents`): every tube of the checking assembly's weld joints has a way
    out for its air: an end no joint seals, a hole into it, or a vent a cope drilled."""

    measured_by = Measured("aicad.kernel.welds:run_vents")

    joints: tuple = ()  # `(kind, branch, onto parts, vent)` of each joint

    def default_name(self) -> str:
        return "weld vents"


def joints_of(assembly: Assembly) -> list:
    """`(call, kind, branch, onto, vent)` of each weld kit call `assembly` recorded, in order."""
    out = []
    for call in assembly.__dict__.get("_kit_calls", ()):
        if not call.call.startswith("weld."):
            continue
        a = call.args
        out.append((call.name, a["kind"], getattr(assembly, a["branch"]),
                    tuple(getattr(assembly, n) for n in a["onto"]), bool(a.get("vent"))))
    return out


@declares(many=True)
def checks(assembly: Assembly) -> tuple:
    """A `WeldJoint` check for each weld kit joint `assembly` made, and `weld vents` over its tubes. In the
    assembly's `checks()`: `yield from weld.checks(self)`."""
    source = caller_source()
    if not isinstance(assembly, Assembly) or isinstance(assembly, PartPattern):
        raise ModelError(f"weld.checks takes the assembly whose build() made the joints (self), got "
                         f"{value_text(assembly)}", code="bad-check-args", source=source)
    found = joints_of(assembly)
    if not found:
        raise ModelError(f"weld.checks: {assembly.path} made no weld joint (weld.cope, weld.slot, weld.socket, "
                         f"weld.tab) in its build()", code="bad-check-args", source=source)
    out = [WeldJoint(kind, branch, onto, name, source=source) for name, kind, branch, onto, _ in found]
    out.append(WeldVents(tuple((kind, branch, onto, vent) for _, kind, branch, onto, vent in found), source=source))
    return tuple(out)
