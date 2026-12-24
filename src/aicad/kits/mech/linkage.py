"""Planar linkages (the folding chair): parts joined by pins into closed loops, one turn driving them all.
`Linkage` solves where every link stands at any drive angle (Newton's method on the loops' closure, followed from
the links' own frames by small steps, so it keeps to one branch), places them there, and is one more motion for
`turns` (the fold swept between its ends), `reach(at=)` and `aicad render --animate`. `stands` is its statics: the
loads on one pose held by its pins, its stops and the floor, each link's tubes read as beams. Pure Python.

    lk = mech.Linkage(ground=self.front, normal="-y", drive="a", range=(0 * deg, 80 * deg), at=self.fold,
                      pins=[mech.LinkPin("a", self.front, (236, 246), self.rear, (236, 246), d=6 * mm),
                            mech.LinkPin("b", self.front, (95, 418), self.seat, (95, 418), d=6 * mm), ...])
    lk.place()                                  # each link .at() its pose for `at` (in build())
    yield mech.turns_ok(self, lk)                  # the fold, continuous, every pair of links
    yield from mech.stands_ok(lk, loads=[mech.Push(self.seat, (280, 430), (0 * N, -1300 * N))],
                           feet=[(self.front, (430, 0)), (self.rear, (-40, 0))],
                           stops=[mech.Stop(self.seat, (60, 425), self.front, (0, 1))], name="seat load")

**The plane.** Every link moves in one plane, the one square to `normal` ("+z", "-y", ... or a direction, in the
assembly's axes): its own (u, v) are the plane's axes, `axis_frame(normal)`'s x and y (for "-y", u is +x and v
+z), so a link built in its own x and y, its pins along its own z, is placed `.at(..., turn=, axis=normal)`. A
point on a link is (u, v) in its own frame (mm, or lengths), and so are the pins: the same numbers its part builds
its holes from.

**The links' own frames.** At drive angle 0 every link stands where its own frame is (`guess`: (u, v, turn) of its
frame in the plane, default the plane's origin, unturned): a chair built open has every frame at the origin and the
pins' points the open chair's. The pins must meet there (within `CLOSE`, else `bad-linkage` naming the pin and how
far apart); the solve then corrects any rounding.

**The drive.** `drive` names a pin; its second link turns about it relative to its first by the drive angle, 0 where
the frames are. Or it names a slide (#34.2: a press, a hydraulic cylinder, a lead screw's nut): its link `a`'s point
runs along the line by the drive's length, 0 where the frames are, and the linkage's coordinate is a length (mm):
`range`, `at`, `to()`, a catch's `at` and every pose in mm, its poses labelled `rocker at 12.5mm`. `range` (low,
high) is how far it goes; `at` where the links are built (default low). A linkage
must move with one degree of freedom: 3 unknowns per link but the ground, 2 equations per pin and per slide and 1
for the drive, so 3(links - 1) = 2 (pins + slides) + 1 (else `bad-linkage`, saying how many it has); a pose where the
loops will not close, or lock (two pins lined up: a toggle), is refused at the angle it happens. The range may run
past a turn, (0, 720deg) or (-360deg, 360deg): an engine's crank through its four strokes; it must take in 0.

**At any depth.** A linkage is made in an assembly's build(), its frame (`frame`): its plane, `origin` and motions are
in that assembly's axes, and its links are parts at any depth below it (a rod and its piston in one sub-assembly, the
crank beside it; else `bad-linkage`). A link inside a sub-assembly is placed by that sub-assembly's build(), where the
solve stands it at `at` (`pose()`, `world()`): `place()` refuses a linkage with one, and when the linkage is first used
(a sweep, a pose, an animation) each nested link is checked to stand there, anywhere along the plane's normal (an
engine's cylinders along its crank), within 1e-6mm and 1e-6deg (`linkage-pose`, naming the link, how far off it
stands and the `.at()` that places it in its own sub-assembly's axes). It exports as a motion port of its frame
(`self.port("cycle", lk)`), each link as the child holding it.

**Nested.** A linkage grounded on a link another linkage moves (a desk lamp's upper arm on the elbow block its lower
arm carries): place the outer one first; the inner one's `place()` leaves its ground where it stands and places its
other links on it, its plane moved with it, and `mech.turns_ok(self, [lower, upper])` sweeps the two together, the
outer carrying the inner. Nothing else is needed: the inner's parts ride the outer's link through its ground.

**Pins.** `LinkPin(name, a, pa, b, pb, *, d=None, bolt=None, ports=None)`: link `a`'s point `pa` turns on link `b`'s
point `pb`. `bolt` the pin's own part, or a list (a part each: a shoulder bolt a side), moving with `a`; `turns`
never sweeps it against `b` (their motion is a turn about the bolt's own axis), only against the other links. A part of `a`'s own, at
any depth, may be a bolt too: the bearing it turns in (a rod's big-end shells on the crank pin, a gudgeon pin in the
rod's small end), which already moves with `a` and is only kept out of the sweep against `b`. Its body must fill the
hole in both links (`turns_ok` fails it otherwise), and `stands` rates the pin at the diameter it has there. `d` the
pin's diameter where no `bolt` gives it; with one, the two must agree. `ports` (the two
links' ports on the pin's axis) is checked by `pinned`.

**Slides.** `LinkSlide(name, a, pa, b, pb, *, along, guides=())`, in `Linkage(slides=[...])`: link `a`'s point `pa`
runs on the line through link `b`'s point `pb` in direction `along` (a direction in `b`'s own frame), and `a` keeps
the turn it has on `b` at drive 0 (a prismatic joint: a piston in its bore, a press ram, a pump plunger). A
slider-crank is 4 links, 3 pins and 1 slide:

    lk = mech.Linkage(self.block, slides=[mech.LinkSlide("bore", self.piston, (0, 0), self.block, (0, 0),
                                                         along=(1, 0))],
                      pins=[mech.LinkPin("main", self.block, (0, 0), self.crank, (0, 0)),
                            mech.LinkPin("big end", self.rod, (0, 0), self.crank, (40, 0)),
                            mech.LinkPin("gudgeon", self.piston, (0, 0), self.rod, (140, 0))],
                      drive="main", range=(0 * deg, 720 * deg),
                      guess={self.rod: (40, 0, 0 * deg), self.piston: (180, 0, 0 * deg)})
    lk.travel("bore", 90 * deg)                 # how far the piston's point lies along the bore from pb (mm)

`a`'s point must lie on the line at drive 0 (within `CLOSE`). `guides`: pairs `(x, y)` (x moving with `a`, y with
`b`) that run on each other by design (a piston's skirt and its bore), which `turns` never sweeps against each other;
every other pair of the two links' parts is swept. A slide may drive (`drive=` its name: the drive above), its
coordinate then a length: a rocker worked by a cylinder, its barrel pinned to the frame and its rod to the rocker, is
4 links, 3 pins and 1 slide:

    lk = mech.Linkage(self.frame, slides=[mech.LinkSlide("ram", self.rod, (0, 0), self.barrel, (0, 0), along=(1, 0))],
                      pins=[mech.LinkPin("trunnion", self.frame, (0, 0), self.barrel, (0, 0)),
                            mech.LinkPin("eye", self.rod, (120, 0), self.rocker, (0, -60)),
                            mech.LinkPin("pivot", self.frame, (120, 60), self.rocker, (0, 0))],
                      drive="ram", range=(-20 * mm, 30 * mm), guess={...})
    lk.to(15 * mm)                              # the rod 15mm out of the barrel
    mech.tie(lk, to=self.screw_turn, ratio=2 / 360)   # a 2mm lead screw's turn drives it (mm per deg)

`stands` reads pins only: a linkage with slides is refused there (#34.1).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from functools import cached_property

from aicad.checks import Moved, Planar, short_name
from aicad.core.graph import ModelError
from aicad.core.noted import Record, note, records_of
from aicad.core.part import Part, PartPattern, part_in_build, moved_child
from aicad.core.relations import below, holder_child
from aicad.core.placement import AXIS_NAMES as AXES, axis_frame
from aicad.core.units import Quantity, deg, is_number, mm, require, value_text
from aicad.errors import AicadError, caller_source
from aicad.kits.mech.tie_state import family_to, read, stood
from aicad.kits.mech.placed import check as check_placed, frame_at, making, nested, stands, still_making
from aicad.kits.mech.slide import expand
from aicad.mechanism.moving import Exported

CLOSE = 0.05  # mm: the pins meet at drive 0 within this (the frames as typed)
TOL = 1e-9  # mm: a solve's closure
STEP = 2.0  # deg: the most one continuation step turns the drive
SINGULAR = 1e-6  # the Jacobian's smallest singular value against its largest: a toggle below it
MAX_ITER = 40
LIFT_TOL = 1e-6  # mm: two nested links a pin or slide joins stand at one lift along the plane's normal within this


class LinkageError(AicadError):
    """A linkage refused at its line, with the fix (`bad-linkage`)."""

    code = "bad-linkage"


def _bad(message: str, source) -> LinkageError:
    return LinkageError(message, source=source)


def _mm(value, what: str, source) -> float:
    if isinstance(value, Quantity):
        return require(value, "length", what, source).value
    if is_number(value):
        return float(value)
    raise _bad(f"{what} is a length (or mm as a number), got {value_text(value)}", source)


def _point(p, what: str, source) -> tuple:
    if not isinstance(p, (tuple, list)) or len(p) != 2:
        raise _bad(f"{what} is a point (u, v) in its link's own frame, got {value_text(p)}", source)
    return (_mm(p[0], what, source), _mm(p[1], what, source))


def _deg(value, what: str, source) -> float:
    return require(value, "angle", what, source).value


def _either(value, what: str, source) -> float:
    """An angle (deg) or a length (mm): a drive coordinate before its linkage says which (a `Catch`'s `at`)."""
    if isinstance(value, Quantity) and value.dim in ("angle", "length"):
        return value.value
    raise _bad(f"{what} is an angle (30 * deg), or a length (12 * mm) on a linkage a slide drives, got "
               f"{value_text(value)}", source)


ENGAGE = {"deg": 3.0, "mm": 1.0}  # a catch's default `engage`, by its linkage's drive unit


def _rot(phi: float, p: tuple) -> tuple:
    c, s = math.cos(phi), math.sin(phi)
    return (c * p[0] - s * p[1], s * p[0] + c * p[1])


def _among(part, parts) -> bool:
    """Whether `part` (a part or a part pattern) is one of `parts` or below one of them, at any depth."""
    return isinstance(part, (Part, PartPattern)) and any(part is p or below(p, part) for p in parts)


def _link_parts(link) -> tuple:
    return tuple(link.instances) if isinstance(link, PartPattern) else (link,)


def _slide_frame(poses, slide) -> tuple:
    """A slide at `poses`: a's point less b's (u, v), the line's direction (u, v), and a's turn on b (radians)."""
    ax, ay, af = poses[id(slide.a)]
    bx, by, bf = poses[id(slide.b)]
    pa, pb, d = _rot(af, slide.pa), _rot(bf, slide.pb), _rot(bf, slide.along)
    return (ax + pa[0] - bx - pb[0], ay + pa[1] - by - pb[1]), d, af - bf


class LinkPin:
    """`Pin(name, a, pa, b, pb, *, d=None, bolt=None, ports=None)`: the module docstring's pins."""

    def __init__(self, name, a, pa, b, pb, *, d=None, bolt=None, ports=None):
        source = caller_source()
        if not isinstance(name, str) or not name:
            raise _bad(f"Pin name is a name (\"a\"), got {value_text(name)}", source)
        for what, link in (("a", a), ("b", b)):
            if not isinstance(link, (Part, PartPattern)):
                raise _bad(f"Pin {name}: {what} is a link, a child part or sub-assembly (self.rear), got "
                           f"{value_text(link)}", source)
        if a is b:
            raise _bad(f"Pin {name} joins {short_name(a)} to itself: a pin joins two links", source)
        self.name, self.a, self.b, self.source = name, a, b, source
        self.pa, self.pb = _point(pa, f"Pin {name} pa", source), _point(pb, f"Pin {name} pb", source)
        self.d = None if d is None else _mm(d, f"Pin {name} d", source)
        bolts = () if bolt is None else tuple(bolt) if isinstance(bolt, (list, tuple)) else (bolt,)
        self.bolts = expand(bolts, f"Pin {name} bolt", source)
        if ports is not None and (not isinstance(ports, (tuple, list)) or len(ports) != 2):
            raise _bad(f"Pin {name} ports is (a's port, b's port) on the pin's axis, got {value_text(ports)}", source)
        self.ports = None if ports is None else tuple(ports)

    def __repr__(self) -> str:
        return f"Pin({self.name}: {short_name(self.a)} on {short_name(self.b)})"


class LinkSlide:
    """`LinkSlide(name, a, pa, b, pb, *, along, guides=())`: the module docstring's slides (a prismatic joint)."""

    def __init__(self, name, a, pa, b, pb, *, along, guides=()):
        source = caller_source()
        if not isinstance(name, str) or not name:
            raise _bad(f"Slide name is a name (\"bore\"), got {value_text(name)}", source)
        for what, link in (("a", a), ("b", b)):
            if not isinstance(link, (Part, PartPattern)):
                raise _bad(f"Slide {name}: {what} is a link, a child part or sub-assembly (self.piston), got "
                           f"{value_text(link)}", source)
        if a is b:
            raise _bad(f"Slide {name} joins {short_name(a)} to itself: a slide joins two links (a piston to the "
                       f"block it runs in)", source)
        self.name, self.a, self.b, self.source = name, a, b, source
        self.pa, self.pb = _point(pa, f"Slide {name} pa", source), _point(pb, f"Slide {name} pb", source)
        if not isinstance(along, (tuple, list)) or len(along) != 2 or not all(is_number(c) for c in along):
            raise _bad(f"Slide {name} along is a direction (u, v) in {short_name(b)}'s own frame, two numbers "
                       f"((1, 0): along its own x), got {value_text(along)}", source)
        size = math.hypot(*along)
        if size < 1e-9:
            raise _bad(f"Slide {name} along has no direction: give the line's direction in {short_name(b)}'s own "
                       f"frame ((1, 0): along its own x)", source)
        self.along = (along[0] / size, along[1] / size)
        pairs = []
        for pair in guides if isinstance(guides, (list, tuple)) else [None]:
            if not isinstance(pair, (tuple, list)) or len(pair) != 2:
                raise _bad(f"Slide {name} guides are pairs (x, y), x moving with {short_name(a)} and y with "
                           f"{short_name(b)}, got {value_text(pair)}", source)
            pairs.append(tuple(pair))
        self.guides = tuple(pairs)

    def __repr__(self) -> str:
        return f"Slide({self.name}: {short_name(self.a)} along {short_name(self.b)})"


class Catch:
    """`Catch(name, a, pa, b, *, at, normal=None, parts=(), gap=0.5mm, engage=None)`: what holds the linkage at drive
    `at` (an end of its range, or a detent between; with `engage`, in the drive's unit: an angle, or a length for a
    linkage a slide drives): link `a`'s point `pa` (u, v in its own frame) meets link `b`
    there. With `normal` (a direction in `a`'s own frame, the way `a` pushes `b`) it is a stop, which holds one way
    only: the range must lie on the side it opens toward. Without, a latch (a snap clip, a detent, a hand-set catch),
    which holds both ways by its shape; its detent force is not modelled. `parts` are the pairs `(x, y)` that make it
    (x moving with `a`, y with `b`: a pad and the leg it bears on, a clip and the tube it grips): `mech.catches_ok` checks
    each pair seats at `at` (closer than `gap`, not touching) and sweeps them clear over the rest of the range but
    within `engage` of `at` (default 3deg, or 1mm on a slide's drive: where a stop closes, or a snap's jaws ride over
    what they grip); `turns` leaves them to
    it."""

    def __init__(self, name, a, pa, b, *, at, normal=None, parts=(), gap=0.5 * mm, engage=None):
        source = caller_source()
        if not isinstance(name, str) or not name:
            raise _bad(f"Catch name is a name (\"open stop\"), got {value_text(name)}", source)
        for what, link in (("a", a), ("b", b)):
            if not isinstance(link, (Part, PartPattern)):
                raise _bad(f"Catch {name}: {what} is a link, a child part or sub-assembly, got {value_text(link)}",
                           source)
        if a is b:
            raise _bad(f"Catch {name} holds {short_name(a)} on itself: a catch is between two links", source)
        self.name, self.a, self.b, self.source = name, a, b, source
        self.pa = _point(pa, f"Catch {name} pa", source)
        # at and engage in the linkage's drive's unit (deg, or mm for a slide's drive): read by the linkage it holds
        self.at_value, self.engage_value = at, engage
        self.at = _either(at, f"Catch {name} at", source)
        self.normal = None
        if normal is not None:
            n = _point(normal, f"Catch {name} normal", source)
            size = math.hypot(*n)
            if size < 1e-9:
                raise _bad(f"Catch {name} normal has no direction", source)
            self.normal = (n[0] / size, n[1] / size)
        pairs = []
        for pair in parts:
            if not isinstance(pair, (tuple, list)) or len(pair) != 2:
                raise _bad(f"Catch {name} parts are pairs (x, y), x moving with {short_name(a)} and y with "
                           f"{short_name(b)}, got {value_text(pair)}", source)
            pairs.append(tuple(pair))
        if not pairs:
            raise _bad(f"Catch {name} needs parts=[(x, y), ...]: what makes it, so it is checked to seat and swept "
                       f"clear", source)
        self.parts = tuple(pairs)
        self.gap = _mm(gap, f"Catch {name} gap", source)
        self.engage = None if engage is None else _either(engage, f"Catch {name} engage", source)
        if self.gap <= 0 or (self.engage is not None and self.engage < 0):
            raise _bad(f"Catch {name}: gap is positive and engage zero or more, got {value_text(gap)}, "
                       f"{value_text(engage)}", source)

    @property
    def kind(self) -> str:
        return "latch" if self.normal is None else "stop"

    def __repr__(self) -> str:
        return f"Catch({self.name}: {self.kind} at {self.at:g}{self.unit})"

    @property
    def unit(self) -> str:
        return "mm" if self.at_value.dim == "length" else "deg"

    def resolve(self, lk) -> None:
        """Read `at` and `engage` in `lk`'s drive's unit (an angle for a pin's turn, a length for a slide's), `engage`
        defaulting to `ENGAGE` of it: refused where they are the other dimension."""
        for what, value in (("at", self.at_value), ("engage", self.engage_value)):
            if value is not None and isinstance(value, Quantity) and value.dim != lk.dim:
                lk.coordinate(value, f"Catch {self.name} {what}", self.source)  # refused: the drive's unit named
        if self.engage is None:
            self.engage = ENGAGE[lk.unit]


@dataclass(frozen=True)
class Drawn(Record):
    """That an assembly's build() draws `linkage`: how an analysis finds a design's linkages."""

    linkage: object


class Linkage(Exported):
    """`Linkage(ground, pins, *, drive, range, at=None, normal="+z", origin=(0, 0, 0), guess=None, carried=None,
    rides=(), catches=(), slides=(), name="linkage")`: the module docstring. `carried` maps a link to parts that move
    with it (a strap's bushes; what rides on a link's parts, `Assembly.ride`, moves with it too); `rides` pairs
    `(x, y)` that touch by design at one end of the range (a stop and the rail it bears on), swept against each other
    everywhere but at that pose (where they touch at the range's end, and just before); `catches` the `Catch`es that
    hold it at an end (a stop, a latch), whose parts `mech.catches_ok` checks; `slides` its `LinkSlide`s (a piston in
    its bore). `name` labels its poses ("fold at 40deg")."""

    port_name = "linkage"
    nests = True

    def __init__(self, ground, pins, *, drive, range, at=None, normal="+z", origin=(0, 0, 0), guess=None,
                 carried=None, rides=(), catches=(), slides=(), name: str = "linkage"):
        source = caller_source()
        if not isinstance(ground, Part):
            raise _bad(f"Linkage ground is the link that stays, a child part or sub-assembly (self.front), got "
                       f"{value_text(ground)}", source)
        pins = list(pins) if isinstance(pins, (list, tuple)) else None
        if not pins or not all(isinstance(p, LinkPin) for p in pins):
            raise _bad("Linkage pins is a list of mech.LinkPin(name, a, pa, b, pb)", source)
        slides = list(slides) if isinstance(slides, (list, tuple)) else None
        if slides is None or not all(isinstance(s, LinkSlide) for s in slides):
            raise _bad("Linkage slides is a list of mech.LinkSlide(name, a, pa, b, pb, along=)", source)
        names = [p.name for p in pins]
        joints = names + [s.name for s in slides]
        twice = next((n for n in joints if joints.count(n) > 1), None)
        if twice is not None:
            raise _bad(f"Linkage: two joints (pins and slides) are named {twice!r}", source)
        self.part, self.ground, self.pins, self.source, self.name = ground, ground, tuple(pins), source, name
        self.slides = tuple(slides)
        links = [ground]
        for p in (*pins, *slides):
            for link in (p.a, p.b):
                if not any(link is k for k in links):
                    links.append(link)
        self.links = tuple(links)
        self._frame = making("Linkage", "links", links, lambda m: _bad(m, source))
        n, p = len(links), len(pins) + len(slides)
        if 3 * (n - 1) != 2 * p + 1:
            had = f"{len(pins)} pin{'s' * (len(pins) != 1)}" + (
                f" and {len(slides)} slide{'s' * (len(slides) != 1)}" if slides else "")
            raise _bad(f"Linkage: {n} links, {had} move with {3 * (n - 1) - 2 * p} degrees of freedom; a "
                       f"linkage with one drive has 3(links - 1) = 2 (pins + slides) + 1 (a four-bar: 4 links, 4 "
                       f"pins; a slider-crank: 4 links, 3 pins and 1 slide)", source)
        self.drive = next((q for q in (*pins, *slides) if q is drive or (isinstance(drive, str) and q.name == drive)),
                          None)
        if self.drive is None:
            raise _bad(f"Linkage drive names one of its pins or slides ({', '.join(joints)}), got {value_text(drive)}",
                       source)
        # #34.2: a pin's turn drives in deg, a slide's displacement along its line in mm
        self.unit, self.dim = ("mm", "length") if isinstance(self.drive, LinkSlide) else ("deg", "angle")
        self.tie_unit = self.unit  # W2: what its coordinate is in, for `mech.tie`
        if not isinstance(range, (tuple, list)) or len(range) != 2:
            raise _bad(f"Linkage range is (low, high), two {self.dim}s (its drive {self.drive.name}'s), got "
                       f"{value_text(range)}", source)
        self.lo, self.hi = (self.coordinate(r, "Linkage range", source) for r in range)
        if not self.lo < self.hi:
            raise _bad(f"Linkage range is (low, high) with low < high, got {value_text(range)}", source)
        self.at = self.lo if at is None else self.coordinate(at, "Linkage at", source)
        self.at_value = at  # a parameter's own value, so a pose is named as its -o override
        if not self.lo - 1e-9 <= self.at <= self.hi + 1e-9:
            raise _bad(f"Linkage at {self.text(self.at)} lies outside its range {self.text(self.lo)} to "
                       f"{self.text(self.hi)}", source)
        axes = axis_frame(normal, source)
        self.normal_value = normal
        self.u, self.v, self.n = axes
        if not isinstance(origin, (tuple, list)) or len(origin) != 3:
            raise _bad(f"Linkage origin is (x, y, z), the plane's origin in the assembly's axes, got "
                       f"{value_text(origin)}", source)
        self.origin = tuple(_mm(c, "Linkage origin", source) for c in origin)
        guessed = []  # (link, (u, v, turn)): kept by the link itself, `guess` keys them by id (see `carried`)
        for link, g in (guess or {}).items():
            if not any(link is k for k in links) or not isinstance(g, (tuple, list)) or len(g) != 3:
                raise _bad(f"Linkage guess maps a link to (u, v, turn) of its frame at drive 0, got "
                           f"{value_text(g)}", source)
            guessed.append((link, (_mm(g[0], "guess u", source), _mm(g[1], "guess v", source),
                                   math.radians(_deg(g[2], "guess turn", source)))))
        self._guessed = tuple(guessed)
        carrying = []  # (link, parts), in order: `carried` keys them by id
        for link, parts in (carried or {}).items():
            if not any(link is k for k in links):
                raise _bad(f"Linkage carried maps a link to the parts that move with it; {value_text(link)} is no "
                           f"link of it", source)
            carrying.append((link, expand(parts, "Linkage carried", source)))
        for pin in pins:  # a bolt inside link a already moves with it (a rod's big-end shells): never carried twice
            bolts = tuple(bolt for bolt in pin.bolts if not _among(bolt, _link_parts(pin.a)))
            if bolts:
                carrying.append((pin.a, bolts))
        self._carrying = tuple(carrying)
        self.rides = tuple((x, y) for x, y in rides)
        self.ties, self.tie = [], None  # W2: the ties it drives, and the one it follows (`mech.tie`)
        self.catches = tuple(catches)
        for c in self.catches:
            if not isinstance(c, Catch):
                raise _bad(f"Linkage catches is a list of mech.Catch(name, a, pa, b, at=), got {value_text(c)}", source)
            for link in (c.a, c.b):
                if not any(link is k for k in links):
                    raise _bad(f"Catch {c.name}: {short_name(link)} is no link of this linkage", c.source)
            c.resolve(self)
            if not self.lo - 1e-9 <= c.at <= self.hi + 1e-9:
                raise _bad(f"Catch {c.name} at {self.text(c.at)} lies outside the range {self.text(self.lo)} to "
                           f"{self.text(self.hi)}", c.source)
        if len({c.name for c in self.catches}) != len(self.catches):
            raise _bad("Linkage: two catches share a name", source)
        for c in self.catches:
            for x, y in c.parts:
                for part, link in ((x, c.a), (y, c.b)):
                    if not self._on(part, link):
                        raise _bad(f"Catch {c.name}: {value_text(part)} does not move with {short_name(link)} (parts "
                                   f"are (x on a, y on b))", c.source)
        for s in slides:
            for x, y in s.guides:
                for part, link in ((x, s.a), (y, s.b)):
                    if not self._on(part, link):
                        raise _bad(f"Slide {s.name}: {value_text(part)} does not move with {short_name(link)} "
                                   f"(guides are (x on a, y on b))", s.source)
        self._size = max([1.0] + [math.hypot(*pt) for q in (*pins, *slides) for pt in (q.pa, q.pb)])
        zero = self._close_at_zero(source)
        self._cache[0.0] = zero
        if not self.lo - 1e-9 <= 0.0 <= self.hi + 1e-9:
            raise _bad(f"Linkage range {self.text(self.lo)} to {self.text(self.hi)} leaves out 0, where its links "
                       f"stand in their own frames: a range runs through 0", source)
        self.solve(self.at)  # refused now, at the line, if the build pose does not close
        self.holder = part_in_build()  # the assembly whose build() draws it; None outside one
        if self.holder is not None:
            note(Drawn(self))

    @property
    def entity(self) -> tuple:
        """What it is to an analysis (`core.situation.Subject`): the kind `linkage`, at its assembly's path and its name,
        numbered where that assembly names another the same."""
        if self.holder is None:
            raise _bad(f"{self.name} is in no assembly's build(): nothing can be given of it", self.source)
        drawn = [d.linkage for d in records_of(self.holder, Drawn) if d.linkage.name == self.name]
        at = next((i for i, k in enumerate(drawn) if k is self), 0)
        return "linkage", f"{self.holder.path}.{self.name}" + (f"#{at + 1}" if at else "")

    def __repr__(self) -> str:
        return f"Linkage({self.name}: {len(self.links)} links, {self.text(self.lo)} to {self.text(self.hi)})"

    def coordinate(self, value, what: str, source) -> float:
        """A drive value in its unit: an angle (deg) for a pin's turn, a length (mm) for a slide's displacement."""
        if isinstance(value, Quantity) and value.dim in ("angle", "length") and value.dim != self.dim:
            how = (f"slide {self.drive.name}'s displacement along its line" if self.unit == "mm" else
                   f"pin {self.drive.name}'s turn")
            raise _bad(f"{what} is {value_text(value)}, but {self.name} is driven by {how}: give it as "
                       f"{'a length (12 * mm)' if self.unit == 'mm' else 'an angle (30 * deg)'}", source)
        return require(value, self.dim, what, source).value

    def text(self, x: float) -> str:
        """A drive value with its unit: `40deg`, `12.5mm`."""
        return f"{x:g}{self.unit}"

    @property
    def step(self) -> float:
        """The most one continuation step moves the drive: `STEP` deg, or a slide's displacement turning a link of
        the linkage's size about as far."""
        return STEP if self.unit == "deg" else math.radians(STEP) * self._size

    def _reading(self, poses) -> float:
        """The drive's own reading at `poses`: its pin's turn of b on a (rad), or its slide's travel along its line
        (mm)."""
        if isinstance(self.drive, LinkSlide):
            rel, d, _ = _slide_frame(poses, self.drive)
            return rel[0] * d[0] + rel[1] * d[1]
        return poses[id(self.drive.b)][2] - poses[id(self.drive.a)][2]

    @staticmethod
    def synthesise(**kw):
        """A four-bar designed through two or three positions (`aicad.kits.mech.synthesis.synthesise`): function
        generation (`turns=`, `input=`, `output=`, `pin=`, `centre=`) or motion generation (`poses=`, `pins=`,
        `centres=`), ranked by the least transmission angle, then clearance."""
        from aicad.kits.mech.synthesis import synthesise

        return synthesise(**kw)

    # --- the solve ---------------------------------------------------------------------------------------------

    def _moving(self) -> list:
        return [k for k in self.links if k is not self.ground]

    def _start(self) -> list:
        out = []
        for k in self._moving():
            out.extend(self.guess.get(id(k), (0.0, 0.0, 0.0)))
        return out

    def _poses(self, q) -> dict:
        poses = {id(self.ground): self.guess.get(id(self.ground), (0.0, 0.0, 0.0))}
        for i, k in enumerate(self._moving()):
            poses[id(k)] = (q[3 * i], q[3 * i + 1], q[3 * i + 2])
        return poses

    def _residual(self, q, theta: float, offset: float) -> list:
        poses = self._poses(q)
        out = []
        for pin in self.pins:
            ax, ay, af = poses[id(pin.a)]
            bx, by, bf = poses[id(pin.b)]
            pa, pb = _rot(af, pin.pa), _rot(bf, pin.pb)
            out += [ax + pa[0] - bx - pb[0], ay + pa[1] - by - pb[1]]
        for slide, kept in zip(self.slides, self._kept):
            rel, d, turn = _slide_frame(poses, slide)
            # a's point on the line (its offset square to it), and a's turn on b kept (in mm, as the drive's)
            out += [rel[0] * -d[1] + rel[1] * d[0], (turn - kept) * self._size]
        # the drive: its slide's travel (mm), or its pin's turn in mm at the linkage's own scale (so its row weighs as
        # the closure rows do), less where it reads at 0
        if self.unit == "mm":
            out.append(self._reading(poses) - offset - theta)
        else:
            out.append((self._reading(poses) - offset - math.radians(theta)) * self._size)
        return out

    def _jacobian(self, q, theta, offset) -> list:
        base = self._residual(q, theta, offset)
        rows = [[0.0] * len(q) for _ in base]
        for j in range(len(q)):
            h = 1e-7 * max(1.0, abs(q[j]))
            dq = list(q)
            dq[j] += h
            r = self._residual(dq, theta, offset)
            for i in range(len(base)):
                rows[i][j] = (r[i] - base[i]) / h
        return rows

    def _newton(self, q, theta, offset):
        """`(q, ok, conditioning)`: Newton's method from `q` at drive `theta` (deg or mm), each link's turn scaled by the
        linkage's size so the Jacobian's columns weigh alike (its conditioning then reads a toggle, not units)."""
        q = list(q)
        cond = 1.0
        scale = [self._size if j % 3 == 2 else 1.0 for j in range(len(q))]
        for _ in range(MAX_ITER):
            r = self._residual(q, theta, offset)
            if max(abs(x) for x in r) < TOL:
                return q, True, cond
            jac = [[x / s for x, s in zip(row, scale)] for row in self._jacobian(q, theta, offset)]
            step, cond = _solve(jac, [-x for x in r])
            if step is None:
                return q, False, 0.0
            q = [a + b / s for a, b, s in zip(q, step, scale)]
        r = self._residual(q, theta, offset)
        return q, max(abs(x) for x in r) < 1e-6, cond

    def _close_at_zero(self, source):
        q0 = self._start()
        poses = self._poses(q0)
        for pin in self.pins:
            ax, ay, af = poses[id(pin.a)]
            bx, by, bf = poses[id(pin.b)]
            pa, pb = _rot(af, pin.pa), _rot(bf, pin.pb)
            gap = math.hypot(ax + pa[0] - bx - pb[0], ay + pa[1] - by - pb[1])
            if gap > CLOSE:
                raise _bad(f"Linkage: pin {pin.name}'s points on {short_name(pin.a)} and {short_name(pin.b)} lie "
                           f"{gap:.3g}mm apart where the links stand in their own frames (drive 0); give each link's "
                           f"frame there (guess=), or the pin's points in each link's own frame", source)
        kept = []
        for slide in self.slides:
            rel, d, turn = _slide_frame(poses, slide)
            off = rel[0] * -d[1] + rel[1] * d[0]
            if abs(off) > CLOSE:
                raise _bad(f"Linkage: slide {slide.name}'s point on {short_name(slide.a)} lies {abs(off):.3g}mm off its "
                           f"line on {short_name(slide.b)} where the links stand in their own frames (drive 0); give "
                           f"each link's frame there (guess=), or the slide's points in each link's own frame", source)
            kept.append(turn)
        self._kept = tuple(kept)
        self._offset = self._reading(poses)
        q, ok, cond = self._newton(q0, 0.0, self._offset)
        if not ok or cond < SINGULAR:
            raise _bad("Linkage: its pins lock it where the links stand in their own frames (a toggle: two pins in "
                       "line with a third); start the range where it moves", source)
        return q

    def solve(self, angle) -> dict:
        """`{id(link): (u, v, turn rad)}` at drive `angle` (deg or mm, its unit, or a Quantity): followed from 0 in
        steps of at most `step`, so the links keep to the branch they are built on. Refuses a value outside the
        range, or one the loops do not reach."""
        theta = self.coordinate(angle, "Linkage drive", self.source) if isinstance(angle, Quantity) else float(angle)
        if not self.lo - 1e-9 <= theta <= self.hi + 1e-9:
            raise _bad(f"Linkage {self.name} at {self.text(theta)} lies outside its range {self.text(self.lo)} to "
                       f"{self.text(self.hi)}", caller_source())
        return self.closes(theta)

    def closes(self, theta: float) -> dict:
        """`solve` at drive `theta` (its unit) whatever its range: `mech.tie` reads the range it would give the linkage
        before giving it. Refuses an angle the loops do not reach from 0."""
        key = round(theta, 9) + 0.0
        if key not in self._cache:
            grid = sorted(self._cache)
            near = min(grid, key=lambda g: abs(g - key))
            q = self._cache[near]
            n = max(1, math.ceil(abs(key - near) / self.step))
            for i in range(1, n + 1):
                t = near + (key - near) * i / n
                q = self._follow(q, t, near + (key - near) * (i - 1) / n)
                self._cache[round(t, 9) + 0.0] = q
        return self._poses(self._cache[key])

    def _follow(self, q, theta, was, depth: int = 0):
        got, ok, cond = self._newton(q, theta, self._offset)
        jump = max((abs(a - b) for a, b in zip(got, q)), default=0.0)
        if ok and cond >= SINGULAR and jump < 200.0:
            return got
        if depth < 6:  # halve the step: a turn too far may jump branch or miss
            mid = (theta + was) / 2
            return self._follow(self._follow(q, mid, was, depth + 1), theta, mid, depth + 1)
        what = "lock (a toggle: two pins in line with a third)" if ok else "do not close (a link too short to reach)"
        raise _bad(f"Linkage {self.name}: its loops {what} at {theta:.3g}{self.unit}; end the range before it "
                   f"(range=), or change the links", self.source)

    def pose(self, link, angle=None) -> tuple:
        """`(u, v, turn deg)` of `link`'s frame in the plane at drive `angle` (its unit; default `at`)."""
        poses = self.solve(self.at if angle is None else angle)
        u, v, f = poses[id(link)]
        return (u, v, math.degrees(f))

    def pin_point(self, pin, angle=None) -> tuple:
        """Where pin `pin` (its name or the Pin) stands in the plane at drive `angle`, (u, v) mm."""
        pin = self._pin(pin)
        poses = self.solve(self.at if angle is None else angle)
        ax, ay, af = poses[id(pin.a)]
        p = _rot(af, pin.pa)
        return (ax + p[0], ay + p[1])

    def point(self, link, p, angle=None) -> tuple:
        """Where `link`'s point `p` (u, v in its own frame) stands in the plane at drive `angle`, (u, v) mm."""
        x, y, f = self.solve(self.at if angle is None else angle)[id(link)]
        q = _rot(f, _point(p, "Linkage.point", caller_source()))
        return (x + q[0], y + q[1])

    def travel(self, slide, angle=None) -> float:
        """How far slide `slide`'s (its name or the LinkSlide) point on `a` lies along its line from `b`'s point
        `pb`, in `along`'s direction, at drive `angle` (default `at`), mm: a piston's height in its bore."""
        found = next((s for s in self.slides if s is slide or s.name == slide), None)
        if found is None:
            raise _bad(f"Linkage {self.name} has no slide {value_text(slide)}", caller_source())
        poses = self.solve(self.at if angle is None else angle)
        rel, d, _ = _slide_frame(poses, found)
        return rel[0] * d[0] + rel[1] * d[1]

    def _pin(self, pin) -> LinkPin:
        found = next((p for p in self.pins if p is pin or p.name == pin), None)
        if found is None:
            raise _bad(f"Linkage {self.name} has no pin {value_text(pin)}", caller_source())
        return found

    def world(self, u: float, v: float, across: float = 0.0) -> tuple:
        """A plane point (u, v mm), `across` along the normal, in the assembly's axes (mm)."""
        return tuple(o + u * a + v * b + across * c for o, a, b, c in zip(self.origin, self.u, self.v, self.n))

    # --- placing -------------------------------------------------------------------------------------------------

    @cached_property
    def _cache(self) -> dict:
        """`{drive value (deg or mm): solved state}`, filled as poses are solved (0 at construction). Derived state, so a
        `cached_property`: a check's key leaves it out, and solving a pose never changes the key (a check worker that
        measured one line of a mixed sweep keyed the next one differently, and quit)."""
        return {}

    @cached_property
    def _rates(self) -> dict:
        """`{samples: rates}` (`rates`), read once: derived state, as `_cache`."""
        return {}

    @cached_property
    def carried(self) -> dict:
        """`{id(link): parts}` that move with each link (`carried=`, then each pin's bolts with its link `a`). Derived
        from `_carrying`, which holds the links themselves: a check's key reads the links, never their ids, which
        differ from one process to the next (a check worker's key then matched the parent's no more)."""
        out: dict = {}
        for link, parts in self._carrying:
            out[id(link)] = out.get(id(link), ()) + tuple(parts)
        return out

    @cached_property
    def guess(self) -> dict:
        """`{id(link): (u, v, turn rad)}` of `guess=`, from `_guessed` (as `carried`)."""
        return {id(link): g for link, g in self._guessed}

    def place(self) -> None:
        """Place every link at its pose for `at` (in the assembly's build()): `.at(origin + u·U + v·V, turn=,
        axis=normal)`, its own z along the normal.

        **Nested.** A ground already placed (a link another linkage has placed, as a lamp's upper arm is grounded on
        the elbow block its lower arm moves; or a part placed by `.at()`) stays where it is, and the other links are
        placed relative to it as built: the plane (`origin` and its axes: `world()`, `planar()`) is moved with the
        ground from where the plane puts it to where it stands. Place the outer linkage first.

        **At any depth.** A link inside a sub-assembly is placed by that sub-assembly's own build(), where the
        linkage stands it (checked when the linkage is first used: `linkage-pose`): `place()` refuses a linkage with
        one; place its links that are the assembly's own children with `.at()` (`pose()`, `world()`)."""
        inside = nested(self.frame, [p for link in self.links for p in _link_parts(link)])
        if inside:
            raise _bad(f"Linkage {self.name}: place() places links that are {self.frame.path}'s own children, and "
                       f"{inside[0].path} is inside {holder_child(self.frame, inside[0]).path}: place it in "
                       f"{type(inside[0].owner).__name__}.build() where the linkage stands it (lk.pose(), lk.world()), "
                       f"and this assembly's own links with .at() in its build()", caller_source())
        poses = self.solve(self.at)
        stood(self)  # W2: a tie that would move the build pose after this is refused
        ground = self.ground.__dict__.get("_placement")
        owner = self.ground._owner
        jointed = None if ground is not None or owner is None else next(
            (j for j in owner._joints if moved_child(owner, j.moving) is self.ground), None)
        if jointed is not None:
            raise _bad(f"Linkage {self.name}: its ground {short_name(self.ground)} is placed by {jointed._how} (at "
                       f"{jointed._source}), which place() cannot read: a nested linkage reads where its ground stands "
                       f"from its .at(). Place the ground with .at() (or by another linkage's place()), or leave "
                       f"place() out and place the links yourself", self.source)
        if ground is not None:
            self._nest(ground, poses[id(self.ground)])
        named = isinstance(self.normal_value, str) and self.normal_value == "+z"
        for link in self.links:
            if ground is not None and link is self.ground:
                continue
            u, v, f = poses[id(link)]
            x, y, z = self.world(u, v)
            for part in _link_parts(link):
                if ground is not None:
                    part.at(x * mm, y * mm, z * mm, turn=(math.degrees(f) + self._turned) * deg, axis=self._axis)
                elif named:
                    part.at(x * mm, y * mm, z * mm, turn=math.degrees(f) * deg)
                else:
                    part.at(x * mm, y * mm, z * mm, turn=math.degrees(f) * deg, axis=self.normal_value)

    def _nest(self, placement, pose) -> None:
        """Move the plane with the ground (`place()`, nested): from where the plane puts the ground's frame
        (`pose`: (u, v, turn rad) in it) to where `placement` (its `.at()`) stands it, in the assembly's axes. Sets
        `_axis` and `_turned`: the `.at()` axis and the turn (deg) a link's own turn adds to lie on the moved plane."""
        if (placement.ref is not None or placement.poses is not None or placement.targets is not None
                or placement.point is not None or isinstance(self.ground, PartPattern)):
            raise _bad(f"Linkage {self.name}: its ground {short_name(self.ground)} is placed already, but not by "
                       f".at(): a nested linkage reads where its ground stands from its .at() (another linkage's "
                       f"place() places a link so)", self.source)
        ax, ay, az = placement.axes or ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
        c, s = math.cos(math.radians(placement.turn)), math.sin(math.radians(placement.turn))
        stands = (tuple(c * a + s * b for a, b in zip(ax, ay)), tuple(c * b - s * a for a, b in zip(ax, ay)), az)
        gu, gv, gf = pose
        c, s = math.cos(gf), math.sin(gf)
        put = (tuple(c * a + s * b for a, b in zip(self.u, self.v)), tuple(c * b - s * a for a, b in zip(self.u, self.v)),
               self.n)
        at = (placement.offset[0], placement.offset[1], placement.lift)
        was = self.world(gu, gv)

        def turned(d) -> tuple:  # a direction moved as the ground's frame is: put's components onto stands
            k = [sum(x * y for x, y in zip(d, e)) for e in put]
            return tuple(sum(k[i] * stands[i][j] for i in range(3)) for j in range(3))

        self.origin = tuple(a + b for a, b in zip(at, turned(tuple(o - w for o, w in zip(self.origin, was)))))
        self.u, self.v, self.n = (turned(d) for d in (self.u, self.v, self.n))
        named = AXES.get(self.normal_value) if isinstance(self.normal_value, str) else None
        self._axis = (self.normal_value if named is not None and math.dist(named, self.n) < 1e-9
                      else tuple(round(c, 15) + 0.0 for c in self.n))
        a0, b0, _ = axis_frame(self._axis, self.source)
        self._turned = math.degrees(math.atan2(sum(x * y for x, y in zip(self.u, b0)),
                                               sum(x * y for x, y in zip(self.u, a0))))

    # --- motion ------------------------------------------------------------------------------------------------

    @property
    def moving(self) -> tuple:
        out = []
        for link in self._moving():
            out.extend(self.members(link))
        return tuple(out)

    def _on(self, part, link) -> bool:
        """Whether `part` is `link`, below it, or carried with it."""
        return _among(part, self.members(link))

    def _carried(self, link) -> tuple:
        """The parts carried with `link`: `carried=`'s, its pins' bolts, and what rides on them and on the link's own
        parts (`Assembly.ride`), but a part of another link."""
        own = _link_parts(link) + tuple(self.carried.get(id(link), ()))
        links = {id(p) for other in self.links for p in _link_parts(other)}
        from aicad.core.part import riders_on

        return tuple(self.carried.get(id(link), ())) + tuple(r for r in riders_on(own) if id(r) not in links)

    def link_of(self, part) -> object | None:
        """The link `part` is (or moves with), else None."""
        for link in self.links:
            if any(part is p for p in _link_parts(link)) or any(part is p for p in self._carried(link)):
                return link
        return None

    def members(self, link) -> tuple:
        """The parts that move as `link`: its own and those carried with it (and what rides on them)."""
        return _link_parts(link) + self._carried(link)

    def ported_parts(self) -> tuple:
        """`Exported.ported_parts`: every link's members, each as the child of its frame holding it, at any depth
        (#53, relations spec §5.5): the moving and the still alike, so a linkage of nested links exports as a motion
        port of the assembly that makes it."""
        frame = self.frame
        return tuple(dict.fromkeys(holder_child(frame, p) or p for link in self.links for p in self.members(link)))

    @property
    def frame(self):
        """The assembly whose build() makes it (relations spec §5.5): its links are parts at any depth below it, and
        its plane and motions are in its axes. None for a linkage of unassigned parts (a solve alone)."""
        return self._frame

    @property
    def span(self) -> Quantity:
        return Quantity(self.hi - self.lo, self.dim)

    @cached_property
    def _placed(self) -> bool:
        """True once each link inside a sub-assembly of its frame is checked to stand where the solve puts it at `at`
        (`placed.check`, `linkage-pose`): when the motion is first used (`planar`), its frame's build() done, every
        assembly down to the link placed. Derived state (a `cached_property`), as `_cache`."""
        frame, poses = self.frame, self.solve(self.at)
        lifts: dict = {}  # id(link) -> (its lift, the part read): a nested link's stand along the plane's normal
        for link in self.links:
            u, v, f = poses[id(link)]
            for part in nested(frame, _link_parts(link)):
                origin = self.world(u, v)
                got, _ = stands(frame, part)
                if got is not None:  # a link may stand anywhere along the plane's normal (an engine's cylinders)
                    lift = sum((g - o) * n for g, o, n in zip(got[0], origin, self.n))
                    origin = tuple(o + lift * n for o, n in zip(origin, self.n))
                    lifts.setdefault(id(link), (lift, part))
                check_placed(self, part, frame_at(origin, self.u, self.v, self.n, f), "link", self.source)
        self._joints_share_lift(lifts)
        return True

    def _joints_share_lift(self, lifts: dict) -> None:
        """Refuse (`linkage-pose`) a pin or slide between two nested links that stand at different lifts along the
        plane's normal (`LIFT_TOL`): a rod at 0 and its piston 40mm along would read as pinned though their holes
        are 40mm apart. A link read in the plane (the frame's own child: a crank, the ground) may meet a lifted one
        anywhere along its length (a crank's throws), so only two nested links are compared."""
        for joint in (*self.pins, *self.slides):
            a, b = lifts.get(id(joint.a)), lifts.get(id(joint.b))
            if a is None or b is None or abs(a[0] - b[0]) <= LIFT_TOL:
                continue
            kind = "pin" if isinstance(joint, LinkPin) else "slide"
            raise ModelError(f"the {type(self).__name__} {self.name}'s {kind} {joint.name} joins {a[1].path}, "
                             f"standing {a[0]:.6g}mm along the plane's normal, to {b[1].path} at {b[0]:.6g}mm: its two "
                             f"ends stand {abs(a[0] - b[0]):.6g}mm apart along its axis; place the two links at one "
                             f"lift", path=a[1].path, code="linkage-pose",
                             source=self.source)

    def planar(self, link, angle) -> Planar:
        """`link`'s motion from where it is built (`at`) to drive `angle` (deg or mm): a turn about the plane's origin's
        axis, then a shift, in the assembly's axes."""
        if not still_making(self.frame):
            self._placed  # read once: the nested links checked
        b = self.solve(self.at)[id(link)]
        p = self.solve(angle)[id(link)]
        turn = p[2] - b[2]
        moved = _rot(turn, (b[0], b[1]))
        du, dv = p[0] - moved[0], p[1] - moved[1]
        shift = tuple(round(du * a + dv * c, 12) + 0.0 for a, c in zip(self.u, self.v))
        return Planar(round(math.degrees(turn), 12) + 0.0, shift, self.origin, self.n, frame=self.frame)

    def label(self, angle: float) -> str:
        return f"{self.name} at {self.text(angle)}"

    def moves(self, angle: float) -> tuple:
        """`((part, Planar), ...)` of every moving part at drive `angle` (deg or mm)."""
        out = []
        for link in self._moving():
            motion = self.planar(link, angle)
            out.extend((part, motion) for part in self.members(link))
        return tuple(out)

    def to(self, angle) -> Moved:
        """The links at drive `angle`, for `reach(..., at=)` and a picture of the pose; every motion tied to it moved
        there too (`family_to`)."""
        source = caller_source()
        a = self.coordinate(angle, "Linkage.to", source)
        if not self.lo - 1e-9 <= a <= self.hi + 1e-9:
            raise _bad(f"Linkage.to {self.text(a)} lies outside its range {self.text(self.lo)} to "
                       f"{self.text(self.hi)}", source)
        own = Moved(self.label(a), self.moves(a), (self,))
        return family_to(self, a, own, lambda m: _bad(f"Linkage.to: {m}", source))  # W2: with its ties

    def kinematics(self):
        """The linkage as an `aicad.mechanism.MotionKind` (`kits.mech.kinds.LinkageKind`): its coordinates, bodies and
        poses, and its `turns` sweep (tied, `Mech` closes over its family)."""
        # lazily: kinds imports mech.checks, which imports this module
        from aicad.kits.mech.kinds import LinkageKind

        read(self)  # W2: a tie made after this is refused (`mech.tie`)
        return LinkageKind(self)

    def _velocity(self, theta: float) -> tuple:
        """`({id(link): (du, dv, dturn)}, conditioning)`: each moving link's frame's exact rate per unit of the drive
        (its unit) at `theta`, from the closure's Jacobian (`dq/dθ = -J_q⁻¹ ∂r/∂θ`: only the drive's row reads θ, at
        -1 per mm, or -size per rad), and the Jacobian's conditioning there (a toggle as it nears 0)."""
        self.closes(theta)
        q = self._cache[round(theta, 9) + 0.0]
        scale = [self._size if j % 3 == 2 else 1.0 for j in range(len(q))]
        jac = [[x / sc for x, sc in zip(row, scale)] for row in self._jacobian(q, theta, self._offset)]
        rhs = [0.0] * (len(jac) - 1) + [1.0 if self.unit == "mm" else math.radians(1.0) * self._size]
        dq, cond = _solve(jac, rhs)
        if dq is None:
            return None, 0.0
        dq = [d / sc for d, sc in zip(dq, scale)]
        return {id(k): tuple(dq[3 * n:3 * n + 3]) for n, k in enumerate(self._moving())}, cond

    def rates(self, samples: int = 64) -> dict:
        """`{id(link): (w, s)}`: each moving link's fastest turn (rad) and the fastest its frame's plane origin
        point moves (mm), per unit of the range's fraction (t from 0 at low to 1 at high), with a margin; a sweep's
        bound between samples (`kernel.measure`).

        Read at `samples` steps of the range from the solve's chords and from the exact rates at each step
        (`_velocity`): an interval whose ends' rates differ from each other or from its chord by more than
        `RATE_MARGIN` (a dead centre's rate growing fast near it) is halved until they agree (or `RATE_DEPTH` times),
        so a rate climbing toward a range end is read at the end, not from the chord before it; each interval is then
        bounded by its chord times `RATE_MARGIN` (between samples a link may turn faster than its chord says), and by
        its ends' exact rates where they are faster still (an interval that never agreed). Refused: a range that reaches within `TOGGLE_NEAR` of a toggle
        (the Jacobian's conditioning under it), where the rate runs away and no bound holds."""
        if samples in self._rates:
            return self._rates[samples]
        span = self.hi - self.lo
        moving = self._moving()
        memo: dict = {}

        def at(t):
            if t not in memo:
                v, cond = self._velocity(self.lo + span * t)
                if v is None or cond < TOGGLE_NEAR:
                    raise _bad(f"Linkage {self.name}: its range reaches {self.text(self.lo + span * t)}, too near a "
                               f"toggle (two pins nearly in line with a third: conditioning {cond:.2g}, under "
                               f"{TOGGLE_NEAR:g}), where its links' rates run away and no sweep can bound them; end "
                               f"the range further from it (range=)", self.source)
                poses = self.closes(self.lo + span * t)
                memo[t] = {id(k): (poses[id(k)], v[id(k)]) for k in moving}
            return memo[t]

        def rate(a, b, dt, key, which) -> tuple:  # one link's turn (which 0) or shift (1) per unit t: (chord, ends)
            (pa, va), (pb, vb) = a[key], b[key]
            if which == 0:
                return abs(pb[2] - pa[2]) / dt, (abs(va[2]) * span, abs(vb[2]) * span)
            return (math.hypot(pb[0] - pa[0], pb[1] - pa[1]) / dt,
                    (math.hypot(va[0], va[1]) * span, math.hypot(vb[0], vb[1]) * span))

        whole = [(n / samples, (n + 1) / samples) for n in range(samples)]
        keys = [id(k) for k in moving]
        # rates under a thousandth of the linkage's fastest are read as agreeing (a still frame's 1e-13 noise, a
        # rocker's turn through 0, never split down to nothing)
        floor = [RATE_FLOOR * max((max(c, *e) for key in keys for a, b in whole
                                   for c, e in (rate(at(a), at(b), b - a, key, which),)), default=0.0)
                 for which in (0, 1)]
        best = {key: [0.0, 0.0] for key in keys}
        for key in keys:  # each link's turn and shift split on their own: one's dead centre never re-reads another
            for which in (0, 1):
                stack = [(a, b, 0) for a, b in whole]
                while stack:
                    a, b, depth = stack.pop()
                    chord, ends = rate(at(a), at(b), b - a, key, which)
                    got = (chord, *ends)
                    if depth < RATE_DEPTH and max(got) > RATE_MARGIN * min(got) + floor[which]:
                        mid = (a + b) / 2
                        stack += [(a, mid, depth + 1), (mid, b, depth + 1)]
                        continue
                    # agreeing, its ends are under the chord's margin (an end over it by less than the floor is the
                    # Jacobian's noise); one that never agreed is bounded by its ends' exact rates as well
                    fast = max(ends) if max(ends) > chord * RATE_MARGIN + floor[which] else 0.0
                    best[key][which] = max(best[key][which], chord * RATE_MARGIN, fast)
        built = self.solve(self.at)
        out = {}
        for link in moving:
            w, s = best[id(link)]
            # a point p of the link moves as O + R(dturn)(p_b - O) + d, d = T - R(dturn)·T_b (`planar`): its speed
            # is at most w·|p_b - O| + |T'| + w·|T_b|; the kernel adds w times the point's reach from the axis
            tb = math.hypot(built[id(link)][0], built[id(link)][1])
            out[id(link)] = (w, s + w * tb)
        self._rates[samples] = out
        return out


RATE_MARGIN = 1.25  # a sampled rate's margin: between samples a link may turn faster than the chord says
RATE_DEPTH = 12  # halvings of one of `rates`' intervals at most (1/64 of the range down to 1/262144)
RATE_FLOOR = 1e-3  # `rates`: a rate under this fraction of the linkage's fastest agrees with any other
ROUNDING = 1e-15  # `_solve`: a column's length left over, relative, that is rounding alone
TOGGLE_NEAR = 1e-3  # the closure Jacobian's conditioning under which `rates` refuses a range: a toggle too near


def _solve(a: list, b: list):
    """`(x, conditioning)`: the least-squares solution of a x = b by Householder's QR of `a`, the longest column left
    taken first (never aᵀa, whose conditioning is the square of a's; in plain Python, so it rounds alike on every
    machine), and the ratio of R's smallest diagonal to its largest (a toggle when tiny); `(None, 0)` when singular."""
    m, n = [[*row, rhs] for row, rhs in zip(a, b)], len(a[0])
    order, diagonal = list(range(n)), []
    for c in range(n):
        p = max(range(c, n), key=lambda j: math.hypot(*(row[j] for row in m[c:])))
        order[c], order[p] = order[p], order[c]
        for row in m:
            row[c], row[p] = row[p], row[c]
        v = [row[c] for row in m[c:]]
        size = math.hypot(*v)
        if size <= ROUNDING * max(diagonal, default=0.0):
            return None, 0.0
        diagonal.append(size)
        v[0] += math.copysign(size, v[0])
        across = 2 / sum(x * x for x in v)
        for j in range(c, n + 1):
            f = across * sum(x * row[j] for x, row in zip(v, m[c:]))
            for x, row in zip(v, m[c:]):
                row[j] -= f * x
    x = [0.0] * n
    for c in reversed(range(n)):
        x[order[c]] = (m[c][n] - sum(m[c][k] * x[order[k]] for k in range(c + 1, n))) / m[c][c]
    return x, min(diagonal) / max(diagonal)
