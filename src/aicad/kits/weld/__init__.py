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
tube); an ovalised end's template unrolls round the ellipse. The `tube-bend` lint reads each bend on a rotary-draw
bender (its D of bend against a standard die, the mandrel its wall factor wants) and its springback, the overbend
and the die to set, which `welds.md` lists per bend (`aicad.kits.weld.tube_rules.springback`).

**Butted tubes.** `butt=weld.Butt(middle, length=, taper=)` thins the tube's middle to `middle`, its ends (the butts,
`wall=`) held for `length` (one length, or `(start, end)`; 0 at an end: single-butted) and tapered to the middle over
`taper`; `ends=(start, end)` gives the butts walls of their own (triple-butted). The bore is swept through the
stations (`butt_stations`; a cone along each taper where the tube is round) on any tube, bent or ovalised; the outside
is the stock's. Refused (`bad-feature-args`): a butt no thicker than the middle, butts and tapers longer than the
tube. The `tube-stock` lint, the BOM and `welds.md` name the profile ("0.9/0.6/0.9mm double-butted"), against the
ranges a 4130 butted set's tubes fall in (`tube_rules.BUTTED_TUBE`); the mass is the body's.

**Joints**, each recorded as core nodes only, a `Tool` and a `Cut` (`aicad.kits`):
- `cope(branch, onto=run)`: the branch's end is cut by the run's outside (a `TubeEnvelope`, the run's solid
  cylinder): the fish-mouth a notcher or a template and a grinder makes. `onto=[a, b]` copes one end onto two tubes
  (a down tube onto the bottom bracket shell and the seat tube). `vent=True` drills a 2mm vent through the run's wall
  into the branch's bore (the bottom bracket shell's holes). The branch's OD must not pass its first run's
  (`bad-joinery`: a saddle can't wrap a smaller tube); a later run may be smaller, trimming one side. Its fillet's
  leg is the thinner wall where it is welded (a butted tube's wall there), or `leg=`. Each run's weld is a body too,
  `<name>_bead_<run>` (a `Bead`: the region within g = leg/√2 of both tubes and outside both, trimmed clear of the
  tubes that end there by a `BeadTrim`), counted in the mass and drawn, with no BOM row or build step of its own;
  `beads=False` leaves them out (each costs a boolean: the bicycle's ten add about a quarter to its build).
- `slot(tube, onto=plate)`: the plate's tab cuts a slot in the tube's end (a slotted stay over a dropout's tab); the
  weld runs round the slot's edges.
- `socket(tube, into=block)`: the block is bored by the tube's outside (a fork blade in its crown); the weld runs
  round the socket's mouth.
- `tab(plate, onto=tube)`: a plate tab (a pivot lug, a stop) welded to the tube's side, its edge fitted to the tube's
  outside as a profile cut square through the plate (a `TabFit`), so a laser-cut tab (`process = "cut"`) stays one;
  the weld runs down both sides.

**Checks.** `weld.checks(self)` declares one check per joint (`aicad.kits.weld.kernel.welds`): the tube (or tab) touches what it
is welded to and leaves no stub past it; a cope's weld length and its smallest and largest dihedral angle (the angle
between the two tubes' surfaces along the weld, which a fillet weld fills: under 30deg warns `weld-acute`, under 15deg
fails, Dowswell / AWS D1.1), a tab's down its two sides; and `weld vents`: a tube both of whose ends are sealed by
welds, with no hole into it, warns `weld-vent` (the air in it blows through the closing weld).

**The frame's stiffness and strength** (`aicad.kits.weld.weld_frame`). `weld.frame_checks(self, holds=, cases=,
fatigue=, stiffness=)` reads the joints' tubes as a space frame of round beams welded rigidly
(`aicad.kits.weld.space_frame`, solved by `aicad.structure.frame`), holds it (`weld.Hold(at=, fix="xyz", on=None)`)
and loads it (`weld.FrameLoad(at=, force=, moment=None, on=None)`, by case; `weld.pedalling(bb, axle)` is ISO 4210-6's
pedalling test, from memory): each case's tubes against yield, each `weld.Cycles((a, b), count)`'s stress ranges
against a weld's FAT 71 and the tube's S-N line, each `weld.Stiffness(case, at=, along=)` the load per mm a point
moves; a case's `weld.Weight(factor)` adds the tubes' own weight, and `buckling=weld.Buckling(...)`,
`deflection=[weld.Deflection(...)]` and `frequency=[weld.Frequency(...)]` read EN 1993-1-1 buckling, a sag and the
first vertical frequency (the truss bridge's).

        yield from weld.frame_checks(self, holds=[weld.Hold(axle_l, on=self.drop_l), ...],
                                     cases={**weld.pedalling(bb, axle), "saddle": [weld.FrameLoad(top, (0*N, 0*N, -1200*N))]},
                                     fatigue=[weld.Cycles(("pedal left", "pedal right"), 100_000)],
                                     stiffness=[weld.Stiffness("pedal right", at=bb)])

**The fab pack** (`aicad export --format fab`) writes `welds.md` (the cut list: each tube's stock, its cut length,
each end's cope; the weld schedule with each bead's metal; the bends with their springback; the tube to buy) and
`welds/<id>-<tube>-<end>.svg`, each cope's template at 1:1 to print, wrap round the tube on its 0deg line and grind
to.

Not modelled: a cope onto a run's bend or ovalised stretch (read as its straight round leg; a bead there too), a
slot's and a socket's bead (their weld is a length and a leg only), a bead's own shape beyond the region it fills
(no convex face, no toe angle: it overstates the metal where the dihedral is far from 90deg), where the butts fall
once the copes take the ends back, a bend's ovalising and wall thinning on the bender, lugs, mitres between tubes of
one OD (a saddle at beta 1 is a knife edge), and the frame's distortion as it cools (alignment); in the frame's
checks, a joint's flexibility and its hot-spot stress, and the heat-affected zone's softening.

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import math
import types

from aicad.checks import Declaration, Measured, declares
from aicad.core.boolean import Cut, Tool
from aicad.core.features import Box, Cylinder, Extrude, Sweep
from aicad.core.graph import ModelError
from aicad.core.part import Assembly, Part, PartPattern
from aicad.core.sketch import Sketch
from aicad.core.datums import square_to
from aicad.core.features import Spine
from aicad.core.spine import norm, unit
from aicad.core.vec import cross
from aicad.core.units import Length, Quantity, deg, is_number, mm, to_mm, value_text
from aicad.errors import caller_source
from aicad.kit import Kit, register
from aicad.kits import Join, KitJoint, check_call, role_of
from aicad.kits.weld.tube_rules import VENT
from aicad.core.vec import dot as _dot
from aicad.core.vec import unit as _unit
from aicad.core.part_fields import optional

__all__ = [
    "Buckling",
    "Butt",
    "Cycles",
    "Deflection",
    "End",
    "Frequency",
    "Hold",
    "FrameLoad",
    "Oval",
    "Stiffness",
    "TabFit",
    "Tube",
    "TubeEnvelope",
    "Vent",
    "Weight",
    "WeldJoint",
    "WeldVents",
    "bend_stations",
    "butt_profile",
    "butt_stations",
    "checks",
    "cope",
    "end_walls",
    "frame_checks",
    "pedalling",
    "slot",
    "socket",
    "tab",
    "tube",
    "tube_ends",
    "tube_frame",
    "tube_spine",
    "wall_at",
]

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


@dataclasses.dataclass(frozen=True)
class Butt:
    """A butted wall of a `weld.tube`: thicker at its ends (the butts, where it is welded and stressed most) than in
    its middle, drawn so by the tube mill. `middle` is the middle's wall, thinner than every butt; `length` each
    butt's length from its end (one length for both, or `(start, end)`; 0 at an end leaves that end at the middle's
    wall: single-butted); `taper` the length over which each butt thins to the middle. The butts' wall is the tube's
    `wall=`; `ends=(start, end)` gives each its own (triple-butted: a down tube thicker at the head tube). A tube
    is single, double or triple butted by what is given; its bore is swept through the stations."""

    middle: Quantity
    length: object
    taper: Quantity = 40 * mm
    ends: tuple | None = None


class Tube(Part):
    """A round tube cut from stock, `od` x `wall`, `length` long along its own +z from its origin (its own +x the
    0deg line of its copes' templates). `process = "tube"`: the `tube-stock` lint names the stock size and the cut
    length; a weld kit joint copes, slots or sockets it in its assembly. Place it with `weld.tube(a, b, ...)`.

    A bent or ovalised tube (`weld.tube(..., via=, bend=, oval=)`) carries its `centreline` (its points in its own
    axes, mm), its bends' radius `bend` (mm) and its `ovals` (`(end, a, b, length, blend)` each, mm: `a` along the
    0deg line), set by `weld.tube`; its `length` is then the centreline's, along its legs and bends. A butted tube
    (`weld.tube(..., butt=weld.Butt(...))`) carries `butt`, `(start wall, start butt, middle wall, end wall, end butt,
    taper)` (mm; a butt of 0 at an end that is at the middle's wall), and its bore is swept through those stations
    (`butt_stations`); `wall` is then its butts' wall (`end_walls`)."""

    traits = frozenset({"tube"})  # `aicad.traits`

    process = "tube"
    od: Length = 25.4 * mm
    wall: Length = 0.889 * mm
    length: Length = 100 * mm
    centreline: tuple = ()
    bend: float = 0.0
    ovals: tuple = ()
    butt: tuple = ()

    def wall_stations(self) -> list:
        """`[(at, wall), ...]` (mm) along its centreline (`butt_stations`): how a kit that reads tubes by their trait
        (`mech.stands`' slings and links) reads a butted tube's wall without importing this kit."""
        return butt_stations(self)

    def build(self):
        r = self.od / 2
        walls = [self.wall.value] + ([self.butt[0], self.butt[2], self.butt[3]] if self.butt else [])
        if not all(0 < w < r.value for w in walls):
            got = "/".join(f"{w:g}" for w in walls[1:]) + "mm" if self.butt else self.wall
            raise ModelError(f"a Tube's wall is more than 0mm and less than its radius ({r}), got {got}",
                             path=self.path, code="bad-feature-args", source=self._call_source)
        if not self.centreline and not self.ovals and not self.butt:
            self.outer = Extrude(Sketch.circle(r), self.length)
            self.bore = Extrude(Sketch.circle(r - self.wall).at(0 * mm, 0 * mm, self.length), self.length, cut=True)
            return
        spine = tube_spine(self)
        outer, inner = _sections(self, 0.0), _sections(self, self.wall.value, bore=True)
        self.outer = Sweep(outer[0][1], spine, sections=outer[1:])
        self.bore = Sweep(inner[0][1], spine, sections=inner[1:], cut=True)


def tube_spine(part) -> Spine:
    """A tube's centreline as a `Spine` in its own axes (a straight tube's from its origin `length` along +z)."""
    pts = part.centreline or ((0.0, 0.0, 0.0), (0.0, 0.0, part.length.value))
    return Spine.lines([tuple(c * mm for c in p) for p in pts], bend=part.bend * mm if len(pts) > 2 else None)


def _marks(part, grow: float = 0.0) -> list:
    """`[(at, a, b), ...]` (mm): the outside's semi-axes along a tube's centreline, `grow` mm proud: round, and each
    oval held at its end and blended to round; between two marks the section blends from one to the next."""
    r = part.od.value / 2 + grow
    length = tube_spine(part).length
    marks = []
    for end, a, b, held, blend in part.ovals:
        oval = (a + grow, b + grow)
        if end == 0:
            marks += [(0.0, *oval), (held, *oval), (held + blend, r, r)]
        else:
            marks += [(length - held - blend, r, r), (length - held, *oval), (length, *oval)]
    marks.sort(key=lambda m: m[0])
    if not marks or marks[0][0] > 1e-9:
        marks.insert(0, (0.0, r, r))
    return marks


def _between(marks: list, s: float) -> tuple:
    """The `(a, b)` of `marks` at `s`, read linearly between the two marks it lies between (the last past them)."""
    for (s0, a0, b0), (s1, a1, b1) in zip(marks, marks[1:]):
        if s0 - 1e-9 <= s <= s1 + 1e-9:
            k = 0.0 if s1 - s0 < 1e-12 else min(max((s - s0) / (s1 - s0), 0.0), 1.0)
            return a0 + k * (a1 - a0), b0 + k * (b1 - b0)
    return marks[-1][1:]


def _sketch(a: float, b: float) -> Sketch:
    return Sketch.circle(a * mm) if abs(a - b) < 1e-9 else Sketch.ellipse(2 * a * mm, 2 * b * mm)


def _sections(part, inset: float, grow: float = 0.0, bore: bool = False) -> list:
    """`[(at, sketch), ...]` of a tube's outside (`inset` 0) or bore (`inset` its wall), `grow` mm proud (an
    envelope's fit-up): round, and each oval held at its end and blended to round. A butted tube's bore (`bore`)
    takes its wall from `butt_stations` instead: a section at each station and at each oval's mark, the outside's
    semi-axes read linearly between marks (as the sweep blends them) and the wall between stations (a taper: a cone
    where the tube is round)."""
    marks = _marks(part, grow)
    if bore and optional(part, "butt"):
        at = sorted({round(m[0], 9) for m in marks} | {round(s, 9) for s, _ in butt_stations(part)})
        out = []
        for s in (s for i, s in enumerate(at) if i == 0 or s - at[i - 1] > 1e-6):
            a, b = _between(marks, s)
            t = wall_at(part, s)
            out.append((s * mm, _sketch(a - t, b - t)))
        return out
    return [(at * mm, _sketch(a - inset, b - inset)) for at, a, b in marks]


def bend_stations(part) -> list:
    """`[(at, angle, radius), ...]`: each bend of a bent tube, `at` mm along its centreline to the bend's middle,
    turning `angle` deg on centreline `radius` mm. Empty for a straight tube."""
    if not optional(part, "centreline"):
        return []
    spine = tube_spine(part)
    out, s = [], 0.0
    for (a, b), bend in zip(spine.legs(), spine.bends()):
        s += norm(tuple(q - p for p, q in zip(a, b)))
        arc = bend.radius * bend.angle
        out.append((s + arc / 2, math.degrees(bend.angle), bend.radius))
        s += arc
    return out


def butt_stations(part) -> list:
    """`[(at, wall), ...]` (mm) along a tube's centreline: its wall at each station, read linearly between (a
    butted tube's butts, tapers and middle), or its one wall at both ends."""
    length = tube_spine(part).length
    if not optional(part, "butt"):
        return [(0.0, part.wall.value), (length, part.wall.value)]
    t0, l0, tm, t1, l1, taper = part.butt
    out = [(0.0, t0)]
    if l0 > 0:
        out += [(l0, t0), (l0 + taper, tm)]
    if l1 > 0:
        out += [(length - l1 - taper, tm), (length - l1, t1)]
    out.append((length, t1))
    return out


def wall_at(part, s: float) -> float:
    """A tube's wall (mm) `s` mm along its centreline (`butt_stations`, read linearly between them)."""
    st = butt_stations(part)
    for (s0, w0), (s1, w1) in zip(st, st[1:]):
        if s <= s1 + 1e-9:
            return w0 if s1 - s0 < 1e-12 else w0 + (w1 - w0) * min(max((s - s0) / (s1 - s0), 0.0), 1.0)
    return st[-1][1]


def end_walls(part) -> tuple:
    """`(start, end)`: a tube's wall at each end (mm): its butts' on a butted tube (the middle's at an end with no
    butt), else its wall."""
    if not optional(part, "butt"):
        return part.wall.value, part.wall.value
    return part.butt[0], part.butt[3]


def butt_profile(part) -> tuple | None:
    """A butted tube's profile, `(kind, walls, butts)` in words: `("double", "0.9/0.6/0.9mm", "butts 100 and 100mm,
    tapers 40mm")`; None for a straight-gauge tube. Single-butted: one end at the middle's wall; triple: two butts
    of different walls."""
    if not optional(part, "butt"):
        return None
    t0, l0, tm, t1, l1, taper = part.butt
    kind = "single" if not (l0 > 0 and l1 > 0) else "double" if abs(t0 - t1) < 1e-9 else "triple"
    many = "s" if kind != "single" else ""
    butts = " and ".join(f"{v:g}" for v in (l0, l1) if v > 0)
    walls = "/".join(f"{t:.1f}" if abs(round(t, 1) - t) < 1e-9 else f"{t:.3g}" for t in (t0, tm, t1))
    return kind, walls + "mm", f"butt{many} {butts}mm, taper{many} {taper:g}mm"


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


class Bead(Part):
    """A cope's fillet weld bead as a body (`weld.cope(..., beads=True)`): the weld metal round the branch's end on
    one run, counted in the mass, drawn in renders and in the assembly STEP. `bought = False`: it is no BOM row and no
    build step of its own (it is laid as the joint is welded), and `parts-overlap` does not read it against the
    tubes it was trimmed by (`against`) or another bead (welds that meet run into one pool).

    In the branch's own axes (the branch's placement, copied), its body starts as the branch's outside grown by
    `g` (semi-axes `a` and `b`, mm: g over the branch's at its end), `h` mm long from the branch's coped end inward
    along that end's leg (`start`, `axis`, `turn`: where it starts), less the branch's own envelope (its outside
    `FIT` proud, along its bends and ovals: `od`, `length`, `centreline`, `bend`, `ovals`, the branch's); the cope's
    `Cut` by a `BeadTrim` then keeps what lies within `g` of the run's outside and outside it, on the branch's side of
    the run's axis, clear of the other tubes that end there. What is left is the region within `g` of both outsides,
    outside both: in the section square to a square tee's weld line a g x g square, the area of a fillet of leg
    L = g·√2 (L²/2); more where the dihedral is far from 90deg (g²/sin ψ, where a fillet's is L²·sin ψ / 2).
    `leg` (mm) is that L."""

    process = "none"
    bought = False

    a: float = 1.0
    b: float = 1.0
    h: float = 1.0
    start: tuple = (0.0, 0.0, 0.0)
    axis: tuple = (0.0, 0.0, 1.0)
    turn: float = 0.0
    leg: float = 1.0
    od: float = 25.4
    length: float = 100.0
    centreline: tuple = ()
    bend: float = 0.0
    ovals: tuple = ()

    def build(self):
        o = self.start
        sketch = _sketch(self.a, self.b).at(o[0] * mm, o[1] * mm, o[2] * mm, turn=self.turn * deg, axis=self.axis)
        self.body = Extrude(sketch, self.h * mm)
        if not self.centreline and not self.ovals:
            self.branch = Extrude(Sketch.circle((self.od / 2 + FIT) * mm).at(0 * mm, 0 * mm, self.length * mm),
                                  self.length * mm, cut=True)
            return
        shape = types.SimpleNamespace(od=self.od * mm, length=self.length * mm, centreline=self.centreline,
                                      bend=self.bend, ovals=self.ovals)  # the branch's shape, as `_sections` reads it
        sections = _sections(shape, 0.0, FIT)
        self.branch = Sweep(sections[0][1], tube_spine(shape), sections=sections[1:], cut=True)


class BeadTrim(Tool):
    """What trims a `Bead` at one run, in the run's own frame along its leg (+z along the leg from its start): a
    `w` x `w` box `z0` to `z0 + lz` along it, less the run's outside grown by the bead's g (radius `r`, mm, only
    along the run itself, `lo` to `hi`), with the run's envelope (`core`, its radius `FIT` proud), the ends of the
    other tubes that end on the run or that it ends on there (`others`: `(start, axis, turn, a, b, length)` each, in
    this frame, an elliptic or round cylinder `FIT` proud of that end's leg) and the half on the far side of the run's
    axis from the branch (`far`, the unit direction toward the branch in the frame's x and y) put back. A bead cut by
    it keeps only what lies within g of the run and outside it, on the branch's side, clear of those tubes. One tool
    for all of it: each tool of a `Cut` must remove something, and which of the tubes near a bead reaches it is the
    kernel's to know."""

    bought = False

    r: float = 1.0
    core: float = 0.5
    w: float = 10.0
    z0: float = 0.0
    lz: float = 10.0
    lo: float = 0.0
    hi: float = 10.0
    far: tuple = (1.0, 0.0)
    others: tuple = ()

    def build(self):
        self.block = Box(self.w * mm, self.w * mm, (self.lz + 2) * mm).at(0 * mm, 0 * mm, (self.z0 - 1) * mm)
        a, b = max(self.z0, self.lo), min(self.z0 + self.lz, self.hi)
        # the run's grown outside, only where the run is (past its end a bead has nothing to sit on), less the run
        self.run = Extrude(Sketch.circle(self.r * mm).at(0 * mm, 0 * mm, b * mm), (b - a) * mm, cut=True)
        self.inside = Extrude(Sketch.circle(self.core * mm).at(0 * mm, 0 * mm, a * mm), (b - a) * mm)
        for i, (o, d, turn, ea, eb, length) in enumerate(self.others):  # before the far half: each adds something
            setattr(self, f"tube_{i}", Extrude(_sketch(ea, eb).at(o[0] * mm, o[1] * mm, o[2] * mm, turn=turn * deg,
                                                                  axis=d), length * mm))
        fx, fy = self.far
        self.far_side = Box(self.w / 2 * mm, self.w * mm, (self.lz + 2) * mm).at(
            -fx * self.w / 4 * mm, -fy * self.w / 4 * mm, (self.z0 - 1) * mm,
            turn=math.degrees(math.atan2(fy, fx)) * deg)


# --- placing a tube ---------------------------------------------------------------------------------------------

def _point(p, what: str, source) -> tuple:
    if not (isinstance(p, (tuple, list)) and len(p) == 3):
        raise ModelError(f"weld.tube {what} is a point (x, y, z) of lengths, like (0*mm, 0*mm, 0*mm), got "
                         f"{value_text(p)}", code="bad-feature-args", source=source)
    return tuple(to_mm(c, f"weld.tube {what}", source) for c in p)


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
         oval=None, butt=None, **params) -> Tube:
    """A `cls` (a `Tube`), `od` x `wall`, from point `a` to point `b` of the assembly: its own +z along a to b (along
    its first leg, bent through `via`) and its own +x toward `up` (made square to it). `via=[p, ...]`: points it is
    bent through, each corner a bend of centreline radius `bend`. `oval=Oval(...)` (or a list, one an end) squashes an
    end. `butt=Butt(middle, length=, taper=)` thins its middle (`wall` the butts'); refused (`bad-feature-args`): a
    butt no thicker than the middle, or butts and tapers longer than the tube. `params`: `cls`'s own parameters.
    Assign it in an Assembly's `build()`:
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
    butted = _butt(butt, wall, length, source)
    part = cls(od=od, wall=wall, length=length * mm, **params)
    if butted:
        part.butt = butted
    part.at(p0[0] * mm, p0[1] * mm, p0[2] * mm, turn=turn * deg, axis=axis)
    if via:
        part.centreline = own
        part.bend = bend_mm
    if ovals:
        part.ovals = tuple(sorted(ovals))
    object.__setattr__(part, "_weld_line", (p0, p1))
    object.__setattr__(part, "_weld_frame", (p0, *frame))  # its own axes in the assembly's: origin, x, y, z
    object.__setattr__(part, "_weld_legs", _world_legs(pts, bend_mm if via else 0.0))
    return part


def _butt(butt, wall, length: float, source) -> tuple:
    """`Tube.butt`'s tuple for `butt` (a `Butt`, or None: `()`) on a tube of `wall` and centreline `length` (mm)."""
    if butt is None:
        return ()
    if not isinstance(butt, Butt):
        raise ModelError(f"weld.tube butt= is a weld.Butt(middle, length=, taper=), got {value_text(butt)}",
                         code="bad-feature-args", source=source)
    tm = to_mm(butt.middle, "weld.Butt middle", source)
    taper = to_mm(butt.taper, "weld.Butt taper", source)
    lengths = butt.length if isinstance(butt.length, (tuple, list)) else (butt.length, butt.length)
    ends = butt.ends if butt.ends is not None else (wall, wall)
    if len(lengths) != 2 or not (isinstance(ends, (tuple, list)) and len(ends) == 2):
        raise ModelError("weld.Butt length= is one length or (start, end), and ends= (start wall, end wall)",
                         code="bad-feature-args", source=source)
    l0, l1 = (to_mm(v, "weld.Butt length", source) for v in lengths)
    t0, t1 = (to_mm(v, "weld.Butt ends", source) for v in ends)
    if l0 < 0 or l1 < 0 or not (l0 > 0 or l1 > 0) or not taper > 0 or not tm > 0:
        raise ModelError("weld.Butt middle= and taper= are more than 0mm, and length= at least 0 at each end and "
                         "more than 0 at one (a butt at neither end is a straight-gauge tube: leave butt= out)",
                         code="bad-feature-args", source=source)
    for e, (t, l) in enumerate(((t0, l0), (t1, l1))):
        if l > 0 and not t > tm + 1e-9:
            raise ModelError(f"weld.Butt: the {('start', 'end')[e]}'s butt ({t:g}mm) is no thicker than the middle "
                             f"({tm:g}mm): a butt is the thicker wall at an end; give middle= the thinner wall",
                             code="bad-feature-args", source=source)
    used = sum(l + taper for l in (l0, l1) if l > 0)
    if used > length + 1e-9:
        raise ModelError(f"weld.Butt: the butts and their tapers take {used:.4g}mm of the tube's {length:.4g}mm: "
                         f"shorter butts or tapers, or a longer tube", code="bad-feature-args", source=source)
    return (t0 if l0 > 0 else tm, l0, tm, t1 if l1 > 0 else tm, l1, taper)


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


def _closest_on(run: tuple, p: tuple) -> tuple:
    """The point of `run`'s infinite axis nearest `p`."""
    d = _unit(tuple(y - x for x, y in zip(*run)))
    t = _dot(tuple(a - b for a, b in zip(p, run[0])), d)
    return tuple(x + t * c for x, c in zip(run[0], d))


def cope(branch: Part, *, onto, vent: bool = False, leg: Quantity | None = None, beads: bool = True,
         reason: str | None = None) -> KitJoint:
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
        b_leg = _legs(branch)[0 if end == 0 else -1]
        inward = _unit(tuple(y - x for x, y in zip(b_leg[end], b_leg[1 - end])))
        r_axis = _unit(tuple(y - x for x, y in zip(*r_line)))
        sin = math.sqrt(max(1 - _dot(inward, r_axis) ** 2, 1e-6))
        reach = (run.od.value / 2 + 1.0) / sin + _off_axis(r_line, tip)
        drill = Vent(length=reach * mm)
        drill.at(tip[0] * mm, tip[1] * mm, tip[2] * mm, axis=inward)
        drill.record()
        nodes["vent"] = drill
        # `run` bound now, as a default: the beads below reuse the name before the deferred cut is made
        nodes[f"{role_of(run)}_vented"] = lambda run=run: Cut(run, by=drill)
    if leg is not None:
        given = to_mm(leg, "weld.cope leg", source)
        if not given > 0:
            raise ModelError(f"weld.cope leg= is the fillet's leg, more than 0mm, got {value_text(leg)}",
                             code="bad-feature-args", source=source)
    if not isinstance(beads, bool):
        raise ModelError(f"weld.cope beads= is True or False, got {value_text(beads)}", code="bad-feature-args",
                         source=source)
    legs, made = [], []
    assembly = check_call("weld.cope", branch, runs[0], reason, source)
    for run in runs:
        end = min((0, 1), key=lambda i: _off_axis(_leg_near(run, b_line[i]), b_line[i]))
        tip = b_line[end]
        legs.append(given if leg is not None else min(end_walls(branch)[end], _wall_near(run, tip)))
        if beads and _bead(assembly, branch, run, end, legs[-1], nodes, runs):
            made.append(f"bead_{role_of(run)}")
    return KitJoint("weld.cope", reason, nodes, source,
                    {"kind": "cope", "branch": branch.name, "onto": [r.name for r in runs], "vent": vent,
                     "legs": legs, "beads": made})


def _wall_near(run: Tube, p: tuple) -> float:
    """The wall of `run` (mm) where its centreline passes nearest `p` (assembly axes): a butted run's there, read
    along its legs and bends."""
    if not run.butt:
        return run.wall.value
    near = _leg_near(run, p)
    s = 0.0
    bends = tube_spine(run).bends() if run.centreline else []
    for k, (a, b) in enumerate(_legs(run)):
        d = tuple(y - x for x, y in zip(a, b))
        n = math.sqrt(_dot(d, d))
        if (a, b) == near:
            t = 0.0 if n < 1e-12 else max(0.0, min(n, _dot(tuple(c - x for c, x in zip(p, a)), d) / n))
            return wall_at(run, s + t)
        s += n + (bends[k].radius * bends[k].angle if k < len(bends) else 0.0)
    return min(w for _, w in butt_stations(run))


def _gap(part: Tube, p: tuple) -> float:
    """How far `p` lies from `part`'s centreline (its nearest leg's segment, mm)."""
    a, b = _leg_near(part, p)
    d = tuple(y - x for x, y in zip(a, b))
    n = _dot(d, d)
    t = 0.0 if n < 1e-18 else max(0.0, min(1.0, _dot(tuple(c - x for c, x in zip(p, a)), d) / n))
    return math.dist(p, tuple(x + t * c for x, c in zip(a, d)))


def _plain(part, **values):
    """`part` with its plain class attributes set (its shape's numbers, as `weld.tube` sets a tube's centreline)."""
    for k, v in values.items():
        setattr(part, k, v)
    return part


def _bead(assembly, branch: Tube, run: Tube, end: int, leg: float, nodes: dict, runs: list) -> bool:
    """Add a `Bead` of fillet leg `leg` (mm) where `branch`'s `end` meets `run` to `nodes` (the cope's): the bead, its
    `BeadTrim` and the `Cut` that trims it. Whether it made one (none where the branch runs along its run)."""
    from aicad.core.placement import axis_frame

    g = leg / math.sqrt(2)  # a g x g square's area is a fillet's of leg L, L²/2
    tip = _line(branch, "weld.cope", None)[end]
    inward = _inward(branch, end)
    r_line = _leg_near(run, tip)
    r_axis = _unit(tuple(y - x for x, y in zip(*r_line)))
    c = _dot(inward, r_axis)
    sin = math.sqrt(max(1 - c * c, 0.0))
    if sin < 0.05:
        return False
    side = _unit(tuple(x - c * y for x, y in zip(inward, r_axis)))
    frame = tube_ends(branch)[end]
    a, b = frame.a + g, frame.b + g
    rho, big = max(a, b), run.od.value / 2 + g
    off = _off_axis(r_line, tip)
    h = min((big + rho * abs(c) + off) / sin + 1.0, frame.length)
    bead = _plain(Bead(), a=a, b=b, h=h, start=frame.own(0.0 if end == 0 else frame.length - h), axis=frame.z,
                  turn=_turn_for(frame.z, frame.x), leg=leg, od=branch.od.value, length=branch.length.value,
                  centreline=branch.centreline, bend=branch.bend, ovals=branch.ovals)
    object.__setattr__(bead, "_placement", dataclasses.replace(branch._placement))
    object.__setattr__(bead, "_placed_by", branch._placed_by)
    from aicad.process import declared_value

    material, _ = declared_value(branch, "material")
    if material is not None:  # the branch's filler: its own material (a 4130 frame's), not the assembly's
        _plain(bead, material=material)
    bead.record()
    u, v, _ = axis_frame(r_axis)
    origin = r_line[0]

    def local(p, direction=False):
        w = p if direction else tuple(x - o for x, o in zip(p, origin))
        return tuple(_dot(w, e) for e in (u, v, r_axis))

    z_tip = local(tip)[2]
    reach = h * abs(c) / 2 + rho + 2.0
    z0, lz, length = z_tip + h * c / 2 - reach, 2 * reach, math.dist(*r_line)
    lo, hi = max(z0, 0.0), min(z0 + lz, length)
    if not hi > lo + 1.0:
        return False
    others, by = [], []
    for other in assembly._children.values():
        if other is branch or other is run or not (isinstance(other, Tube) and "_weld_line" in other.__dict__):
            continue
        piece = _trims_by(other, run, r_line, big, lo, hi, local)
        if piece is not None:
            others.append(piece)
            by.append(other)
    trim = _plain(BeadTrim(), r=big, core=run.od.value / 2 + FIT, w=2 * (off + h * sin + rho + 2.0), z0=z0, lz=lz,
                  lo=0.0, hi=length, far=(_dot(side, u), _dot(side, v)), others=tuple(others))
    trim.at(origin[0] * mm, origin[1] * mm, origin[2] * mm, axis=r_axis)
    trim.record()
    key = role_of(run)
    nodes[f"bead_{key}"] = bead
    nodes[f"trim_{key}"] = trim
    nodes[f"bead_{key}_trimmed"] = lambda: Cut(bead, by=trim)
    object.__setattr__(bead, "_bead_joint", (branch, run))
    tabs = _tabs_on(assembly, (branch, run))  # the tab plates welded on already (a gusset beside the joint)
    if tabs:
        nodes[f"bead_{key}_tabbed"] = lambda: _tab_cut(bead, tabs)
    object.__setattr__(bead, "_bead_against", tuple(dict.fromkeys((branch, *runs, *by, *tabs))))
    return True


def _tabs_on(assembly, tubes) -> list:
    """The plates of `assembly`'s `weld.tab` calls so far welded onto one of `tubes`, in order."""
    out = []
    for call in assembly.__dict__.get("_kit_calls", ()):
        a = call.args
        if call.call == "weld.tab" and any(t.name in a["onto"] for t in tubes):
            out.append(getattr(assembly, a["branch"]))
    return out


def _tab_cut(bead: "Bead", tabs: list) -> Cut:
    """`bead` cut by the tab `tabs` welded beside its joint (a gusset against the branch's foot): weld metal and
    plate don't share the space, nor count its mass twice. A tab clear of the bead is passed over (`Cut._may_miss`):
    which plate reaches it is the kernel's to know."""
    cut = Cut(bead, by=list(tabs))
    cut._may_miss = True
    return cut


def _inward(tube: Tube, end: int) -> tuple:
    """The unit direction from `tube`'s `end` into it, along that end's leg (assembly axes)."""
    leg = _legs(tube)[0 if end == 0 else -1]
    return _unit(tuple(y - x for x, y in zip(leg[end], leg[1 - end])))


def _world(tube: Tube, p: tuple, direction: bool = False) -> tuple:
    """A point (or `direction`) of `tube`'s own axes in its assembly's (`weld.tube` placed it so)."""
    o, x, y, z = tube.__dict__["_weld_frame"]
    base = (0.0, 0.0, 0.0) if direction else o
    return tuple(base[k] + p[0] * x[k] + p[1] * y[k] + p[2] * z[k] for k in range(3))


def _trims_by(other: Tube, run: Tube, r_line: tuple, big: float, lo: float, hi: float, local) -> tuple | None:
    """`other`'s end as a `BeadTrim.others` entry (in the trim's frame, `local` maps assembly axes to it), when it
    surely reaches into the bead's shell round `run` (radius `run`'s to `big`, `lo` to `hi` along the run's leg):
    an end of `other` coped onto `run` whose axis crosses the shell's middle there, or `other` holding the end of
    `run` (the run coped onto it) there. Else None: a tube that only might reach the bead is left out, since each
    feature of the trim must add something (a tube passing a bead without a joint is not trimmed away)."""
    r = run.od.value / 2
    mid = (r + big) / 2

    def piece(e, round_=False):
        end = tube_ends(other)[e]
        a, b = (other.od.value / 2,) * 2 if round_ else (end.a, end.b)
        o, z, x = _world(other, end.own(0.0)), _world(other, end.z, True), _world(other, end.x, True)
        zl, xl = local(z, True), local(x, True)
        return (local(o), zl, _turn_for(zl, xl), a + FIT, b + FIT, end.length)

    for e in (0, 1):  # an end of other coped onto run: its axis from that end out through the shell's middle
        q = other.__dict__["_weld_line"][e]
        if _off_axis(r_line, q) >= r:
            continue
        d = _inward(other, e)
        lo_s, hi_s = 0.0, 4 * big + other.od.value
        if _off_axis(r_line, tuple(p + hi_s * k for p, k in zip(q, d))) < mid:
            continue
        for _ in range(60):
            m = (lo_s + hi_s) / 2
            lo_s, hi_s = (m, hi_s) if _off_axis(r_line, tuple(p + m * k for p, k in zip(q, d))) < mid else (lo_s, m)
        z = local(tuple(p + lo_s * k for p, k in zip(q, d)))[2]
        if lo + 0.5 < z < hi - 0.5:
            return piece(e)
    for at in (0.0, math.dist(*r_line)):  # run's end held in other: the shell's first stretch lies inside it
        if not lo - 1e-9 <= at <= hi + 1e-9 or hi - lo < 1.0:
            continue
        p = tuple(x + at * k for x, k in zip(r_line[0], _unit(tuple(b - a for a, b in zip(*r_line)))))
        if _gap(other, p) + big < other.od.value / 2 and not other.centreline:
            return piece(0, round_=True)
    return None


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
            and all(is_number(c) for c in normal) and math.sqrt(_dot(normal, normal)) > 1e-9):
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
    nodes = {"fit": fit, role_of(tab): lambda: Cut(tab, by=fit)}
    assembly = check_call("weld.tab", tab, onto, reason, source)
    for bead in [c for c in assembly._children.values() if "_bead_joint" in c.__dict__]:  # beads welded already
        if any(onto is t for t in bead.__dict__["_bead_joint"]):  # the plate trims it (`_tab_cut`), fitted first
            nodes[f"{role_of(bead)}_tabbed"] = lambda bead=bead: _tab_cut(bead, [tab])
            object.__setattr__(bead, "_bead_against", (*bead.__dict__["_bead_against"], tab))
    return KitJoint("weld.tab", reason, nodes, source,
                    {"kind": "tab", "branch": tab.name, "onto": [onto.name], "vent": False})


# --- the checks ---------------------------------------------------------------------------------------------------

@dataclasses.dataclass(frozen=True)
class WeldJoint(Declaration):
    """One weld kit joint of the checking assembly (`aicad.kits.weld.kernel.welds.run_joint`): `kind` ("cope", "slot",
    "socket"), the `branch` tube, the parts it is welded `onto`, and the kit call's `call` name."""

    measured_by = Measured("aicad.kits.weld.kernel.welds:run_joint")
    scope = "joint"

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
    """`weld vents` (`aicad.kits.weld.kernel.welds.run_vents`): every tube of the checking assembly's weld joints has a way
    out for its air: an end no joint seals, a hole into it, or a vent a cope drilled."""

    measured_by = Measured("aicad.kits.weld.kernel.welds:run_vents")
    scope = "joint"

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


def joins(assembly: Assembly) -> list:
    """Each weld's branch and each part it is welded onto (`Kit(joins=...)`)."""
    return [Join(branch, o, "welded", for_good=True, fused=True) for _, _, branch, onto, _ in joints_of(assembly) for o in onto]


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


from aicad.kits.weld.weld_frame import (  # the frame checks, which read this module (imported last)
    Buckling,
    Cycles,
    Deflection,
    Frequency,
    Hold,
    FrameLoad,
    Stiffness,
    Weight,
    frame_checks,
    pedalling,
    tube_frame,
)

from aicad.kits.weld.weld_process import PROCESSES  # noqa: E402 (its processes, declared beside it)

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/weld.kit`
from aicad.kits.weld import weld_traits  # noqa: E402

KIT = register(Kit(
    name="weld", module=__name__, joins=("aicad.kits.weld:joins",), requires=("mech",),
    summary="welded tube frames: tubes cut from stock, coped and fillet-welded, and their frame checks",
    processes=PROCESSES, traits=weld_traits.TRAITS,
    # its checks' warnings (`kernel.welds`): a dihedral under 30deg, a tube sealed with no vent
    warnings=("weld-acute", "weld-vent")))
