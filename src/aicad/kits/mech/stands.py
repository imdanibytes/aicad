"""A linkage's statics (the folding chair): `stands_ok(linkage, loads=, feet=, stops=)` holds one pose of a
`mech.Linkage` under its loads and its own weight and says whether it stands: every link a rigid body in the plane,
its pins passing forces between links, its stops (one link bearing on another, which only pushes) and the floor under
its feet (which only pushes up, and grips as far as its friction) holding it. Each link's tubes are then read as
beams between the forces on them, in bending and in buckling, its cross rails as beams between its sides, a canvas
slung between two rails as their pull, and each pin in shear, in bearing and tear-out on the tubes it passes through
and their shear beside it, and in bearing on the plate tabs it passes through (read from the build's bodies by
`kernel.hole_edge.pin_plates`: the one call out of pure Python, made only inside a build's checks()).

    seat = mech.Sling(self.seat, self.seat.rail_l, self.seat, self.seat.rail_r, load=1300 * N, sag=60 * mm,
                      at=(280, 447), pad=360 * mm, name="seat canvas")
    yield from mech.stands_ok(lk, loads=[seat], feet=[(self.front, (430, 0)), (self.rear, (-40, 0))],
                           stops=[mech.Stop(self.rear, (412, 419), self.seat, (0, 1))], name="seat load")

**The loads.** `Push(link, at, force, z=None, side=None)`: a force (Fu, Fv) along the plane's axes at `link`'s
point `at`, `z` mm across the frame along the link's own z (the plane's normal), or `side` (0 at the -normal side's
plane, 1 at the +normal side's), the middle by default. `Sling(a, rail_a, b, rail_b, load=, sag=, at=None, pad=None,
z=None)`: a canvas hung between two `weld.tube` rails (see "A sling" below). `weight=True` (the default) adds each
link's own weight: the mass and centre of the parts it moves as (its own and those carried with it, the pins' bolts
on their `a` link), read from the build in the linkage's assembly and taken back to the link's own frame, pulling
down (the assembly's -z, its part in the plane) at that centre. `weight=False` leaves it out; `weight={link: (mass,
(u, v)) or (mass, (u, v, z))}` gives it outside a build.

**The sides.** A chair has two sides, its left and right frames joined by cross rails; `sides=2` (the default) reads
each link's side planes from its in-plane tubes (their mean z on each side of its middle) and splits every load
between them by its lever across the frame, as a rigid cross frame between the two planes passes it: a load at z
between planes z- and z+ puts (z - z-) / (z+ - z-) of itself on the + side. Each side is then its own planar
statics (its own pins, stops and feet), and every check below is read on both sides, the worse reported (named by
the side: the plane's normal for the + side, "-y side"). A link with no tubes in its plane on both sides has no
planes to read: a `Push(z=)` on it is refused (give `side=`), and its own weight is split evenly. A link's tube in
its middle (z 0) is read under both sides' forces when it is the link's only kind, and not read (said so) beside side
tubes, which carry them. `sides=1` is one plane carrying everything (a linkage of single bars).

**The solve.** Three equations a link (its forces and its moment in the plane), against two unknowns a pin (the
force it passes), one a stop (how hard it bears, along its `normal`) and two a foot (the floor's push, square to the
floor, and its grip along it). A chair standing on four feet is one unknown over (how the grip is shared between its
feet is not set by statics): the solve takes the least grip that holds it, each foot's grip in proportion to its
push where the feet may share it (both feet then slip together: the least grip ratio that holds it). Loads it cannot
hold (no stop or foot against the way they move it) fail "not held", naming the drive's way.

**A sling.** A canvas hung between two rails pulls them toward each other: by the general cable theorem its pull is
H = M0 / sag, M0 the largest moment of a simply supported beam between the rails under the canvas's load (the
membrane formula T = w L^2 / (8 sag) per unit length is its uniform case: H = W L / (8 sag) in all). `load` is the
force on the canvas (a force: straight down; or (Fu, Fv) along the plane's axes), its part square to the canvas
making the pull, all of it reaching the rails as their shares by lever. `pad` the loading pad (a diameter: round; or
(length along the rails, or along the canvas between rails crossing the plane, width across)), centred at `at` (u, v
on `a`) and `z` across; no `pad`: the load spread evenly over the whole canvas. Two kinds:

- Rails in the plane (one link's two side rails, a seat's): the canvas spans across the frame; the load reaches each
  rail's side of the in-plane statics where it bears, and the pull bends each rail out of the plane between its
  supports (the cross rails coped onto it either side of the canvas, else its ends), simply supported (a welded end
  is stiffer: this is the upper bound at mid-span); those supports' reactions press the cross rails at them
  end-on. `sag` is the canvas's sag under the load at its deepest, the same along its length.
- Rails crossing the plane (a deck chair's canvas from the back's top rail to the legs' front rail, a seat's sewn
  round its front and back rails): the canvas lies in the plane between them; under the pad (`at` read along the
  line between the rails, `z` across), each strip of canvas along that line is a cable (its pull H = M0 / sag, M0
  its simply supported moment under the pad's share on it) and its load reaches the two rails by lever; the pull,
  along the line, enters the in-plane statics on their links with the load (each side's share by where along the
  rail it bears), and each rail carries both as a beam between its ends. No `pad`: the load even over the canvas.

**What it checks.** `stops`: each stop pushes (a stop that would have to pull says the loads fold it the other way);
`feet`: each foot stays on the floor (one the floor would have to hold down tips); `grip`: no foot needs more grip
than `friction` times its push (`friction=None`: the feet blocked against floor stops, as EN 1728's rig blocks a
chair's for its back test: the grip each needs is reported, not checked); `members`: each link's in-plane tubes
(`weld.tube`s in its own x and y, one a side) as beams between the forces on them, the largest bending (in the plane
and, where a sling pulls, out of it: their resultant) over the section modulus plus the axial stress, against the
metal's yield over `safety`; `cross rails`: each tube crossing the plane as a beam between its ends (simply
supported) under what sits on it (a `Push` whose point is on it, a crossing sling, its own weight) and end-on under
a sling's pull, the same stress against the same limit; `buckling`: each tube in compression against EN 1993-1-1
6.3.1's flexural buckling resistance chi A f_y / `safety` (Euler's N_cr = pi^2 E I / L^2 with L the length between
the forces holding it, k = 1 between pins; `curve` "c", Table 6.2's for cold-formed hollow sections, a stockist's
welded or drawn tube; "a" for hot-finished); `pins`: each pin (its `bolt`'s diameter as built, or `LinkPin(d=)`) in shear across the gap between its links
(0.6 f_ub / 1.25, EN 1993-1-8 Table 3.4, `f_ub` read from the property class of the pin's bolt, a `Pivot`'s
fastener, or an 8.8's 800MPa); in each tube it passes (through both
walls, along the plane's normal): each wall's bearing (1.5 f_y, a pin's, its Table 3.10), each wall's tear-out
toward the tube's end its force points to (Table 3.4's k1 alpha_b f_u d t / gamma_M2, alpha_b = e1 / (3 d0) with e1
the end's distance along the force, k1 at its 2.5: no edge across, the wall goes on round the tube; d0 taken as the
pin's, the tube's hole not read; Table 3.3's least e1, 1.2 d0, as a ratio 1.2 d0 / e1), and the tube's shear beside
the pin under the force's part across it (EN 1993-1-1 6.2.6, A_v = 2 A / pi less the two holes, all of it through the
section beside the pin: the upper bound); in each plate tab it passes (any part of the link that is no tube, holding
a round hole through a plate on the pin's axis, however cut: `kernel.hole_edge.plate_holes`, read only inside a
build): the tab's e1, its outline's distance from the hole's axis along the pin's force on it (as built, at the
plate's mid-depth), and e2, the least square to it, against Table 3.3's 1.2 d0 (a ratio 1.2 d0 / min(e1, e2)) and
its bearing, Table 3.4's F_b,Rd = k1 alpha_b f_u d t / gamma_M2 (alpha_b = min(e1 / (3 d0), f_ub / f_u, 1), k1 =
min(2.8 e2 / d0 - 1.7, 2.5): an end and edge bolt), the tabs of a link on a side sharing its force by thickness;
f_u the metal's `ultimate_strength` (`aicad.materials`, a project's own first: "steel" A36's 400MPa; a metal
without one: the tab's bearing not read). The
pin's ratio is the worst of these; its outline is the tab's own, so a tab welded to its tube reads its fishmouth as
an edge (on the safe side). Each tab is also a pin plate of given thickness (EN 1993-1-8 3.13.1 Table 3.9, type
A, `eye_plate`): a = e1 - d0 / 2 ahead of the hole along the force at least F gamma_M0 / (2 t f_y) + 2 d0 / 3, c =
e2 - d0 / 2 beside it at least F gamma_M0 / (2 t f_y) + d0 / 3, F the tab's share of the pin's force, f_y the
metal's yield (ratios need / have). Table 3.10's pin bending is not read (the bolts' bending across the layers).

**Reading it.** Every force is in the plane on each side; the out-of-plane forces are a sling's pull and the
cross rails' loads, read as beams, not solved with the frame. Not modelled: the members' beam-column interaction
(EN 1993-1-1 6.3.3: bending and buckling are separate checks here), lateral-torsional and out-of-plane buckling
lengths other than between the forces, the bolts' bending across the layers, a tab's welds, and fatigue."""
import math

from aicad.cards._core import Source
from aicad import materials as registry
from aicad.catalog import Bolt
from aicad.fastener import designation as screw_designation
from aicad.checks import short_name
from aicad.core.graph import ModelError
from aicad.core.part import Part
from aicad.core.units import Quantity, is_number, require, value_text
from aicad.errors import caller_source
from aicad.traits import capable
from aicad.kits.mech.linkage import Linkage, LinkageError, _mm, _point, _rot
from aicad.kits.mech.spec import check_of
from aicad.core.units import is_number as _number
from aicad.profile import active_profile

SAFETY = 1.1  # a member's stress against yield over this
FRICTION = 0.3  # a foot's grip on the floor: rubber on a smooth floor, typical
F_UB = 800.0  # MPa: an 8.8 bolt's ultimate strength (EN ISO 898-1)
GAMMA_M2 = 1.25  # EN 1993-1-8 Table 2.1: bolts in shear and bearing
GAMMA_M0 = 1.0  # EN 1993-1-1 6.1: resistance of cross-sections
EDGE_D = 1.2  # EN 1993-1-8 Table 3.3: a hole's least end and edge distance e1, e2, x its diameter d0
SECTIONS = 120  # points a member's line is read at, at least
REWEIGH = 3  # passes sharing the grip between the feet by their pushes
GRAVITY = 9.80665  # m/s^2: standard gravity (CGPM 1901), g of a kilogram's weight
CELLS = 16  # a sling's load read as CELLS x CELLS cells over its pad
ACROSS = 1e-6  # mm: a tube's legs level across the plane within this (relative to its length) lie in the plane
CURVES = {"a0": 0.13, "a": 0.21, "b": 0.34, "c": 0.49, "d": 0.76}  # EN 1993-1-1 Table 6.1: imperfection factors

EN_1993_1_1 = Source("EN 1993-1-1:2005 Eurocode 3, general rules", "6.3.1.2 (6.49) chi = 1 / (Phi + sqrt(Phi^2 - "
                     "lambda^2)), Phi = 0.5 (1 + alpha (lambda - 0.2) + lambda^2); Table 6.1 alpha; Table 6.2: "
                     "hollow sections hot finished curve a, cold formed curve c", "standard",
                     note="from memory, unread")
EN_1993_1_8_BOLTS = Source("EN 1993-1-8:2005 Eurocode 3, design of joints", "Table 3.3: least end and edge "
                           "distance e1, e2 = 1.2 d0; Table 3.4: bearing F_b,Rd = k1 alpha_b f_u d t / gamma_M2, "
                           "alpha_b = min(alpha_d, f_ub / f_u, 1), alpha_d = e1 / (3 d0) for an end bolt, k1 = "
                           "min(2.8 e2 / d0 - 1.7, 2.5) for an edge bolt (inner: min(1.4 p2 / d0 - 1.7, 2.5)); "
                           "Table 3.9: a pin plate of given thickness t, a >= F_Ed gamma_M0 / (2 t f_y) + 2 d0 / 3 "
                           "and c >= F_Ed gamma_M0 / (2 t f_y) + d0 / 3; Table 3.10: a pin's bearing 1.5 f_y t d / "
                           "gamma_M0", "standard",
                           note="from memory, unread; a pin in one hole read as an end and edge bolt")
EN_1993_1_1_SHEAR = Source("EN 1993-1-1:2005 Eurocode 3, general rules", "6.2.6 (6.18) V_pl,Rd = A_v (f_y / "
                           "sqrt 3) / gamma_M0; (3)(g) a circular hollow section's A_v = 2 A / pi", "standard",
                           note="from memory, unread; the pin's two holes taken out of A_v (d0 t each), where the "
                                "shear flow of an in-plane shear peaks")
CABLE = Source("the general cable theorem (Irvine, Cable Structures, 1981, ch. 1)", "H = M0 / f: a hanging cable's "
               "pull is the largest moment of the simply supported beam under its loads over its sag at that "
               "point; the uniform case H = w L^2 / (8 f)", "typical", note="from memory, unread")


def _bad(message: str, source) -> LinkageError:
    return LinkageError(message, source=source)


def _force(value, what: str, source) -> float:
    if isinstance(value, Quantity):
        return require(value, "force", what, source).value
    if is_number(value):
        return float(value)
    raise _bad(f"{what} is a force (N, or N as a number), got {value_text(value)}", source)


class Push:
    """`Push(link, at, force, *, z=None, side=None, name=None)`: a load on `link` at its point `at` (u, v in its own
    frame), `force` (Fu, Fv) along the plane's own axes (not the link's: gravity stays down as the link turns); `z`
    across the frame (mm along the link's own z, the plane's normal) or `side` (0 the -normal side's plane, 1 the
    +normal side's), the middle by default."""

    def __init__(self, link, at, force, *, z=None, side=None, name: str | None = None):
        source = caller_source()
        if not isinstance(link, Part):
            raise _bad(f"Push takes a link (self.seat), got {value_text(link)}", source)
        self.link, self.at, self.source = link, _point(at, "Push at", source), source
        if not isinstance(force, (tuple, list)) or len(force) != 2:
            raise _bad(f"Push force is (Fu, Fv) along the plane's axes, got {value_text(force)}", source)
        self.force = (_force(force[0], "Push force", source), _force(force[1], "Push force", source))
        if z is not None and side is not None:
            raise _bad("Push takes z= (across the frame, mm) or side= (0 to 1 between the side planes), not both",
                       source)
        self.z = None if z is None else _mm(z, "Push z", source)
        if side is not None and not (_number(side) and 0 <= side <= 1):
            raise _bad(f"Push side is where across the frame it sits, 0 (the -normal side's plane) to 1 (the "
                       f"+normal side's), got {value_text(side)}", source)
        self.side = None if side is None else float(side)
        self.name = name or f"{short_name(link)} load"


class Stop:
    """`Stop(a, at, b, normal, *, name=None)`: link `a` bears on link `b` at `a`'s point `at` (u, v in its own frame),
    pushing `b` along `normal` (a direction in `a`'s own frame); it only pushes."""

    def __init__(self, a, at, b, normal, *, name: str | None = None):
        source = caller_source()
        for what, link in (("a", a), ("b", b)):
            if not isinstance(link, Part):
                raise _bad(f"Stop {what} is a link, got {value_text(link)}", source)
        self.a, self.b, self.at = a, b, _point(at, "Stop at", source)
        if not isinstance(normal, (tuple, list)) or len(normal) != 2 or not math.hypot(*normal) > 0:
            raise _bad(f"Stop normal is a direction (du, dv) in a's own frame, got {value_text(normal)}", source)
        n = math.hypot(*normal)
        self.normal = (normal[0] / n, normal[1] / n)
        self.name = name or f"{short_name(a)} on {short_name(b)}"


def _legs(tube) -> tuple:
    return getattr(tube, "_weld_legs", None) or ()


def thinnest(t) -> float:
    """A tube's wall (mm) for a whole member: a butted tube's thinnest (its middle's), conservative: the section's
    area and modulus where it is least, which is where its stress is read against the yield, and the pin's bearing
    too; else its one wall."""
    return min(w for _, w in t.wall_stations()) if getattr(t, "butt", ()) else t.wall.value


def _in_plane(tube) -> bool:
    return all(abs(a[2] - b[2]) <= ACROSS * max(1.0, math.dist(a, b)) for a, b in _legs(tube))


def _rail(link, tube, what: str, source):
    if not capable(tube, "tube-member") or not _legs(tube):
        raise _bad(f"Sling {what} is a tube placed by weld.tube (self.seat.rail_l), got {value_text(tube)}", source)
    if tube is not link and getattr(tube, "owner", None) is not link:
        raise _bad(f"Sling {what} {short_name(tube)} is no tube of {short_name(link)}: a rail is one of its link's "
                   f"own weld.tubes", source)
    return tube


class Sling:
    """`Sling(a, rail_a, b, rail_b, *, load, sag, at=None, pad=None, z=None, name=None)`: a canvas hung between
    tube `rail_a` of link `a` and tube `rail_b` of link `b` (the module docstring's "A sling"). `load` a force
    (straight down) or (Fu, Fv) along the plane's axes; `sag` how far the canvas hangs below its rails under it;
    `pad` the loading pad (a diameter, or (length, width)) at `at` (u, v on `a`) and `z` across."""

    def __init__(self, a, rail_a, b, rail_b, *, load, sag, at=None, pad=None, z=None, name: str | None = None):
        source = caller_source()
        for what, link in (("a", a), ("b", b)):
            if not isinstance(link, Part):
                raise _bad(f"Sling {what} is a link (self.seat), got {value_text(link)}", source)
        self.a, self.b, self.source = a, b, source
        self.rail_a, self.rail_b = _rail(a, rail_a, "rail_a", source), _rail(b, rail_b, "rail_b", source)
        if rail_a is rail_b:
            raise _bad("Sling hangs between two rails: rail_a and rail_b are the same tube", source)
        if isinstance(load, (tuple, list)) and len(load) == 2:
            self.force, self.down = (_force(load[0], "Sling load", source), _force(load[1], "Sling load", source)), None
        else:
            self.force, self.down = None, _force(load, "Sling load", source)
            if self.down < 0:
                raise _bad(f"Sling load is the force on the canvas, down (a force 0 or more), or (Fu, Fv) along the "
                           f"plane's axes, got {value_text(load)}", source)
        self.sag = _mm(sag, "Sling sag", source)
        if not self.sag > 0:
            raise _bad(f"Sling sag is how far the canvas hangs below its rails under the load, more than 0, got "
                       f"{value_text(sag)}", source)
        flat = (_in_plane(self.rail_a), _in_plane(self.rail_b))
        if flat[0] != flat[1]:
            raise _bad(f"Sling hangs between two rails in the plane (a seat's side rails) or two crossing it (a deck "
                       f"chair's top and front rails): {short_name(rail_a)} "
                       f"{'lies in' if flat[0] else 'crosses'} the plane and {short_name(rail_b)} "
                       f"{'lies in' if flat[1] else 'crosses'} it", source)
        self.kind = "along" if flat[0] else "across"
        if self.kind == "along":
            if a is not b:
                raise _bad("Sling between rails in the plane hangs across one link's frame: a and b are the same "
                           "link (the seat, its two side rails)", source)
            za, zb = _legs(self.rail_a)[0][0][2], _legs(self.rail_b)[0][0][2]
            if abs(za - zb) < 1.0:
                raise _bad(f"Sling: {short_name(rail_a)} and {short_name(rail_b)} lie at the same z across the frame "
                           f"({za:g}mm): a canvas hangs between rails on its two sides", source)
        self.at = None if at is None else _point(at, "Sling at", source)
        if pad is None:
            self.pad = None
        elif isinstance(pad, (tuple, list)) and len(pad) == 2:
            self.pad = ("box", _mm(pad[0], "Sling pad", source), _mm(pad[1], "Sling pad", source))
        else:
            d = _mm(pad, "Sling pad", source)
            self.pad = ("round", d, d)
        if self.pad is not None and not (self.pad[1] > 0 and self.pad[2] > 0):
            raise _bad(f"Sling pad is the loading pad's diameter, or (length, width), more than 0, got "
                       f"{value_text(pad)}", source)
        self.z = None if z is None else _mm(z, "Sling z", source)
        self.name = name or f"sling {short_name(rail_a)} to {short_name(rail_b)}"


class LinkMember:
    """One beam of a link's: its line (u, v points in the link's own frame), its tube's `od` and `wall` (mm: a butted
    tube's thinnest, its middle's), `across` (its z along the link's own z: which side it is on) and its `tube`.
    `stands` reads them from the link's `weld.tube`s that lie in its own x and y. `sides` (1) is kept for callers
    that read it."""

    def __init__(self, link, points, od: float, wall: float, sides: int, name: str, across: float = 0.0, tube=None):
        self.link, self.points, self.od, self.wall, self.sides, self.name = link, points, od, wall, sides, name
        self.across, self.tube = across, tube
        self.segs = [(a, b, math.dist(a, b)) for a, b in zip(points, points[1:]) if math.dist(a, b) > 1e-9]
        self.length = sum(s[2] for s in self.segs)

    @property
    def area(self) -> float:
        return math.pi * (self.od ** 2 - (self.od - 2 * self.wall) ** 2) / 4

    @property
    def modulus(self) -> float:
        d = self.od - 2 * self.wall
        return math.pi * (self.od ** 4 - d ** 4) / (32 * self.od)

    @property
    def inertia(self) -> float:
        d = self.od - 2 * self.wall
        return math.pi * (self.od ** 4 - d ** 4) / 64

    def along(self, p) -> float:
        """The arc length (mm) of the line's nearest point to `p`."""
        best, at, acc = None, 0.0, 0.0
        for a, b, length in self.segs:
            t = max(0.0, min(1.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / length ** 2))
            q = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
            d = math.dist(p, q)
            if best is None or d < best - 1e-12:
                best, at = d, acc + t * length
            acc += length
        return at

    def point_at(self, s: float) -> tuple:
        """`(point, tangent)` at arc length `s` (clamped to the line)."""
        acc = 0.0
        for i, (a, b, length) in enumerate(self.segs):
            if s <= acc + length or i == len(self.segs) - 1:
                t = min(1.0, max(0.0, (s - acc) / length))
                return ((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])),
                        ((b[0] - a[0]) / length, (b[1] - a[1]) / length))
            acc += length
        return self.points[0], (1.0, 0.0)

    def distance(self, p) -> float:
        """How far `p` lies from the line."""
        q, _ = self.point_at(self.along(p))
        return math.dist(p, q)


def _tubes(link) -> list:
    return [link] if capable(link, "tube-member") else [c for c in getattr(link, "children", {}).values()
                                                   if capable(c, "tube-member")]


def members_of(link) -> list:
    """`LinkMember`s of `link` (a sub-assembly of `weld.tube`s, or one): its tubes whose legs lie in its own x and y,
    one each (a left and a right are two, on their sides)."""
    out = []
    for t in _tubes(link):
        legs = _legs(t)
        if not legs or not _in_plane(t):
            continue
        pts = [tuple(legs[0][0][:2])] + [tuple(b[:2]) for _, b in legs]
        out.append(LinkMember(link, pts, t.od.value, thinnest(t), 1, short_name(t), across=legs[0][0][2], tube=t))
    return out


class Cross:
    """A tube of a link's crossing its plane (a cross rail): its `ends` (x, y, z in the link's own frame), `od`,
    `wall`, `name` and `tube`; `uv` its middle in the plane, `length` end to end."""

    def __init__(self, link, tube):
        legs = _legs(tube)
        self.link, self.tube, self.od, self.wall, self.name = link, tube, tube.od.value, thinnest(tube), short_name(
            tube)
        self.ends = (tuple(legs[0][0]), tuple(legs[-1][1]))
        a, b = self.ends
        self.length = math.dist(a, b)
        self.uv = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)

    def at(self, z: float) -> float:
        """Where across it (mm from its first end along it) z falls, clamped."""
        a, b = self.ends
        dz = b[2] - a[2]
        t = 0.5 if abs(dz) < 1e-9 else max(0.0, min(1.0, (z - a[2]) / dz))
        return t * self.length

    area = LinkMember.area
    modulus = LinkMember.modulus
    inertia = LinkMember.inertia


def crossings_of(link) -> list:
    """`Cross`es of `link`: its tubes that cross its plane."""
    return [Cross(link, t) for t in _tubes(link) if _legs(t) and not _in_plane(t)]


def _gauss_jordan(rows: list, rhs: list) -> tuple:
    """`(x0, null)`: a solution of rows·x = rhs (its free unknowns 0; the rows it cannot meet left unmet, so the
    caller's residual reads them) and a basis of the unknowns' moves that change no row, by Gauss-Jordan elimination
    with partial pivoting."""
    m, n = len(rows), len(rows[0]) if rows else 0
    a = [list(row) + [r] for row, r in zip(rows, rhs)]
    tol = 1e-12 * max([1.0] + [abs(v) for row in rows for v in row])
    pivots, r = [], 0
    for c in range(n):
        if r == m:
            break
        p = max(range(r, m), key=lambda i: abs(a[i][c]))
        if abs(a[p][c]) <= tol:
            continue
        a[r], a[p] = a[p], a[r]
        f = a[r][c]
        a[r] = [v / f for v in a[r]]
        for i in range(m):
            if i != r and a[i][c]:
                g = a[i][c]
                a[i] = [v - g * w for v, w in zip(a[i], a[r])]
        pivots.append(c)
        r += 1
    x0 = [0.0] * n
    for i, c in enumerate(pivots):
        x0[c] = a[i][n]
    null = []
    for f in (c for c in range(n) if c not in pivots):
        v = [0.0] * n
        v[f] = 1.0
        for i, c in enumerate(pivots):
            v[c] = -a[i][f]
        null.append(v)
    return x0, null


def _least(x0: list, null: list, weights: list) -> list:
    """`x0` moved along `null` to the least sum(w_i x_i^2) (a tiny ridge on the moves, so ones no weight sees stay
    0)."""
    k = len(null)
    if not k:
        return list(x0)
    ata = [[sum(w * u[i] * v[i] for i, w in enumerate(weights)) for v in null] for u in null]
    atb = [-sum(w * u[i] * x0[i] for i, w in enumerate(weights)) for u in null]
    ridge = 1e-12 * max([1e-300] + [ata[i][i] for i in range(k)])
    m = [row[:] + [atb[i]] for i, row in enumerate(ata)]
    for i in range(k):
        m[i][i] += ridge
    for c in range(k):
        p = max(range(c, k), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(c + 1, k):
            f = m[r][c] / m[c][c]
            for j in range(c, k + 1):
                m[r][j] -= f * m[c][j]
    z = [0.0] * k
    for c in range(k - 1, -1, -1):
        z[c] = (m[c][k] - sum(m[c][j] * z[j] for j in range(c + 1, k))) / m[c][c]
    return [x + sum(zj * v[i] for zj, v in zip(z, null)) for i, x in enumerate(x0)]


class _Load:
    """One point force of the statics: on `link` at its point `at`, `force` along the plane's axes, `plus` its share
    on the + side (None: one plane), `what` it is (a Push's name, "weight", a sling's)."""

    __slots__ = ("at", "force", "link", "plus", "what")

    def __init__(self, link, at, force, plus, what):
        self.link, self.at, self.force, self.plus, self.what = link, at, force, plus, what


class _Pose:
    """One pose's statics: each unknown's column, each link's three rows."""

    def __init__(self, lk: Linkage, angle: float, loads, feet, stops, up, source):
        self.lk, self.angle, self.loads, self.feet, self.stops, self.up = lk, angle, loads, feet, stops, up
        self.poses = lk.solve(angle)
        self.links = list(lk.links)
        self.cols: list = []  # (kind, item, component)
        for pin in lk.pins:
            self.cols += [("pin", pin, 0), ("pin", pin, 1)]
        for stop in stops:
            self.cols.append(("stop", stop, 0))
        for foot in feet:
            self.cols += [("foot", foot, "n"), ("foot", foot, "t")]
        self.source = source

    def world(self, link, p) -> tuple:
        x, y, f = self.poses[id(link)]
        q = _rot(f, p)
        return (x + q[0], y + q[1])

    def turned(self, link, d) -> tuple:
        return _rot(self.poses[id(link)][2], d)

    def system(self):
        """Rows (three a link: Fu, Fv, moment about the plane's origin) and their right-hand sides (minus the
        loads)."""
        index = {id(k): i for i, k in enumerate(self.links)}
        rows = [[0.0] * len(self.cols) for _ in range(3 * len(self.links))]
        rhs = [0.0] * len(rows)

        def add(link, j, point, f):
            r = 3 * index[id(link)]
            rows[r][j] += f[0]
            rows[r + 1][j] += f[1]
            rows[r + 2][j] += point[0] * f[1] - point[1] * f[0]

        tangent = (self.up[1], -self.up[0])
        for j, (kind, item, c) in enumerate(self.cols):
            if kind == "pin":  # the force on b; a feels it back
                p = self.world(item.a, item.pa)
                unit = (1.0, 0.0) if c == 0 else (0.0, 1.0)
                add(item.b, j, p, unit)
                add(item.a, j, p, (-unit[0], -unit[1]))
            elif kind == "stop":
                p = self.world(item.a, item.at)
                n = self.turned(item.a, item.normal)
                add(item.b, j, p, n)
                add(item.a, j, p, (-n[0], -n[1]))
            else:
                link, at = item
                p = self.world(link, at)
                add(link, j, p, self.up if c == "n" else tangent)
        for load in self.loads:
            p = self.world(load.link, load.at)
            r = 3 * index[id(load.link)]
            rhs[r] -= load.force[0]
            rhs[r + 1] -= load.force[1]
            rhs[r + 2] -= p[0] * load.force[1] - p[1] * load.force[0]
        return rows, rhs

    def solve(self):
        """`(x, miss)`: the least grip that holds it, each foot's grip weighed by its push (so where the feet may
        share it, each takes it in proportion to how hard it presses: the least grip ratio, `REWEIGH` passes, since a
        foot's push can move with the share)."""
        rows, rhs = self.system()
        x0, null = _gauss_jordan(rows, rhs)
        grip = [kind == "foot" and c == "t" for kind, _, c in self.cols]
        x = _least(x0, null, [1.0 if g else 0.0 for g in grip])
        for _ in range(REWEIGH):
            push = {id(item): v for (kind, item, c), v in zip(self.cols, x) if kind == "foot" and c == "n"}
            scale = max([1.0] + [abs(v) for v in push.values()])
            # sum(f^2 / n) is least where every f / n is the same: each foot's grip in proportion to its push
            x = _least(x0, null, [1.0 / max(push[id(item)], 1e-3 * scale) if g else 0.0
                                  for g, (_, item, _c) in zip(grip, self.cols)])
        miss = max(abs(sum(a * b for a, b in zip(row, x)) - r) for row, r in zip(rows, rhs))
        return x, miss


def _up(lk: Linkage, source) -> tuple:
    """The floor's up in the plane: the assembly's +z on the plane's (u, v)."""
    up = (lk.u[2], lk.v[2])
    n = math.hypot(*up)
    if n < 1e-6:
        raise _bad(f"stands: linkage {lk.name}'s plane is level (its normal is up): a floor under it pushes square "
                   f"to the plane, which a planar statics does not take", source)
    return (up[0] / n, up[1] / n)


def _sections(member: LinkMember, forces: list, more=()) -> tuple:
    """`(placed, rows)`: `forces` `(point, (Fu, Fv))` in the link's own frame placed along the member's line at
    their nearest points (`(s, point, force)`, by s), and at each of `SECTIONS` + 1 marks (and the forces' own, and
    `more`) `(s, q, m, n)`: the bending moment (N·mm) and the axial push (N, compression positive) from the forces
    before it."""
    placed = sorted(((member.along(p), p, f) for p, f in forces), key=lambda x: x[0])
    total = member.length
    marks = sorted({s for s, _, _ in placed} | {total * k / SECTIONS for k in range(SECTIONS + 1)}
                   | {min(total, max(0.0, s)) for s in more})
    rows = []
    for s in marks:
        q, tan = member.point_at(s)
        m = n = 0.0
        for at, p, f in placed:
            if at < s - 1e-9:
                m += (p[0] - q[0]) * f[1] - (p[1] - q[1]) * f[0]
                n += f[0] * tan[0] + f[1] * tan[1]
        rows.append((s, q, m, n))
    return placed, rows


def _beam(loads: list, s1: float, s2: float):
    """The bending moment along a beam simply supported at `s1` and `s2` under point `loads` `(s, P)` (one way
    across it): `(moment(s), r1, r2)`, the supports' reactions."""
    span = s2 - s1
    total = sum(p for _, p in loads)
    r2 = sum(p * (s - s1) for s, p in loads) / span if span > 1e-9 else total / 2
    r1 = total - r2

    def moment(s: float) -> float:
        m = 0.0
        for at, p in loads:
            if at < s:
                m -= p * (s - at)
        if s1 < s:
            m += r1 * (s - s1)
        if s2 < s:
            m += r2 * (s - s2)
        return m

    return moment, r1, r2


def chi(slenderness: float, curve: str = "c") -> float:
    """EN 1993-1-1 6.3.1.2's reduction factor for flexural buckling at non-dimensional slenderness `slenderness`
    (lambda-bar) on buckling `curve` ("a0", "a", "b", "c", "d")."""
    lam = slenderness
    if lam <= 0.2:
        return 1.0
    alpha = CURVES[curve]
    phi = 0.5 * (1 + alpha * (lam - 0.2) + lam ** 2)
    return min(1.0, 1 / (phi + math.sqrt(phi ** 2 - lam ** 2)))


def buckling(area: float, inertia: float, length: float, yield_: float, e: float, curve: str = "c",
             safety: float = 1.0) -> tuple:
    """`(N_b,Rd, N_cr, lambda-bar, chi)` (N) of a pinned strut (k = 1) of `area` (mm^2), `inertia` (mm^4) and
    `length` (mm) in a metal of `yield_` and `e` (MPa): Euler's N_cr = pi^2 E I / L^2, and EN 1993-1-1 6.3.1's
    chi A f_y / `safety`."""
    n_cr = math.pi ** 2 * e * inertia / length ** 2 if length > 1e-9 else math.inf
    lam = math.sqrt(area * yield_ / n_cr)
    c = chi(lam, curve)
    return c * area * yield_ / safety, n_cr, lam, c


def sling_pull(loads: list, za: float, zb: float, sag: float) -> float:
    """A canvas strip's pull (N) between rails at `za` and `zb` (mm across) under `loads` `(z, P)` square to it:
    the general cable theorem's H = M0 / `sag`, M0 the largest moment of the simply supported beam between the rails
    (read at each load and between them)."""
    lo, hi = min(za, zb), max(za, zb)
    moment, _, _ = _beam([(min(hi, max(lo, z)), p) for z, p in loads], lo, hi)
    zs = sorted({min(hi, max(lo, z)) for z, _ in loads} | {(lo + hi) / 2})
    probe = zs + [(a + b) / 2 for a, b in zip(zs, zs[1:])]
    return max(abs(moment(z)) for z in probe) / sag if probe else 0.0


def _kn(newtons: float) -> str:
    return f"{newtons / 1000:.3g}kN" if abs(newtons) >= 1000 else f"{newtons:.3g}N"


def _mass_g(value, what: str, source) -> float:
    if isinstance(value, Quantity):
        return require(value, "mass", what, source).value
    if _number(value):
        return float(value) * 1000  # kg as a number
    raise _bad(f"{what} is a mass (kg, or kg as a number), got {value_text(value)}", source)


def _planes(link) -> tuple:
    """`(z-, z+)`: the link's side planes, its in-plane tubes' mean z each side of its middle (None: none there)."""
    zs = [m.across for m in members_of(link)]
    lo = [z for z in zs if z < -1e-6]
    hi = [z for z in zs if z > 1e-6]
    return (sum(lo) / len(lo) if lo else None, sum(hi) / len(hi) if hi else None)


def _share(link, z: float):
    """The + side's share of a load at `z` across `link` by lever between its side planes, or None (no planes)."""
    lo, hi = _planes(link)
    if lo is None or hi is None:
        return None
    return (z - lo) / (hi - lo)


class _Rail:
    """A sling's pull on one in-plane rail: point pulls `(s, P)` across, the supports `(s, Cross or None)` either
    side."""

    def __init__(self, member, pulls, supports, sling):
        self.member, self.pulls, self.supports, self.sling = member, pulls, supports, sling


def _supports(link, member: LinkMember) -> list:
    """`(s, Cross)` along an in-plane rail where a cross rail of its link meets it end-on."""
    out = []
    for c in crossings_of(link):
        for e in c.ends:
            reach = member.od / 2 + c.od / 2 + 1.0
            if abs(e[2] - member.across) <= reach and member.distance(e[:2]) <= reach:
                out.append((member.along(e[:2]), c))
    return sorted(out, key=lambda x: x[0])


def _expand_sling(sling: Sling, pose: _Pose, gravity: tuple, sides: int, source):
    """`(loads, rails, cross_loads, text)`: a sling's point loads for the statics, its pulls on in-plane rails
    (`_Rail`s), its loads on crossing rails (`{id(tube): [(z, (Fu, Fv) in the link's frame)]}`) and its line for
    the report."""
    # straight down: the weight's pull in the plane, as a link's own weight's (the assembly's -z on the plane)
    force = sling.force if sling.force is not None else (gravity[0] * sling.down, gravity[1] * sling.down)
    total = math.hypot(*force)
    if sling.kind == "across":
        ca = next(c for c in crossings_of(sling.a) if c.tube is sling.rail_a)
        cb = next(c for c in crossings_of(sling.b) if c.tube is sling.rail_b)
        pa, pb = pose.world(sling.a, ca.uv), pose.world(sling.b, cb.uv)
        span = math.dist(pa, pb)
        if span < 1.0:
            raise _bad(f"Sling {sling.name}: its rails stand at one point in the plane at this pose", sling.source)
        e = ((pb[0] - pa[0]) / span, (pb[1] - pa[1]) / span)
        normal = abs(force[0] * -e[1] + force[1] * e[0])
        za = sorted((ca.ends[0][2], ca.ends[1][2]))
        zb = sorted((cb.ends[0][2], cb.ends[1][2]))
        lo, hi = max(za[0], zb[0]), min(za[1], zb[1])  # the canvas's width: where both rails run
        if hi - lo < 1.0:
            lo, hi = min(za[0], zb[0]), max(za[1], zb[1])
        # the cells: CELLS x CELLS over the pad's box (a round pad's those inside it), `ds` along the span from rail
        # a, `z` across; no pad: the whole canvas evenly
        if sling.pad is None:
            shape, length, wide, d0, zc = "box", span, hi - lo, span / 2, (lo + hi) / 2
        else:
            shape, length, wide = sling.pad
            if sling.at is None:
                d0 = span / 2
            else:
                w = pose.world(sling.a, sling.at)
                d0 = min(span, max(0.0, (w[0] - pa[0]) * e[0] + (w[1] - pa[1]) * e[1]))
            zc = (lo + hi) / 2 if sling.z is None else sling.z
        cells = []
        for i in range(CELLS):
            dd = length * ((i + 0.5) / CELLS - 0.5)
            for j in range(CELLS):
                dz = wide * ((j + 0.5) / CELLS - 0.5)
                if shape == "round" and (2 * dd / length) ** 2 + (2 * dz / wide) ** 2 > 1:
                    continue
                cells.append((j, min(span, max(0.0, d0 + dd)), min(hi, max(lo, zc + dz))))
        if not cells:
            raise _bad(f"Sling {sling.name}: its pad covers no canvas", sling.source)
        each = 1.0 / len(cells)
        rows: dict = {}  # a strip of canvas along the span at one z: [(ds, share)]
        for j, ds, z in cells:
            rows.setdefault(j, (z, []))[1].append((ds, each))
        loads, cross, h_total = [], {}, 0.0
        per = {id(ca.tube): [], id(cb.tube): []}  # each rail's (z, (Fu, Fv)) along it
        for z, row in rows.values():
            w = sum(p for _, p in row)
            to_a = sum(p * (span - ds) / span for ds, p in row)
            h = sling_pull([(ds, p * normal) for ds, p in row], 0.0, span, sling.sag)
            h_total += h
            for c, share, sign in ((ca, to_a, 1), (cb, w - to_a, -1)):
                per[id(c.tube)].append((z, (force[0] * share + sign * h * e[0], force[1] * share + sign * h * e[1])))
        for link, c in ((sling.a, ca), (sling.b, cb)):
            got = per[id(c.tube)]
            f = (sum(v[0] for _, v in got), sum(v[1] for _, v in got))
            weight = [math.hypot(*v) for _, v in got]
            zbar = sum(z * k for (z, _), k in zip(got, weight)) / sum(weight) if sum(weight) > 0 else (lo + hi) / 2
            plus = None if sides == 1 else (_share(link, zbar) if _share(link, zbar) is not None else 0.5)
            loads.append(_Load(link, c.uv, f, plus, sling.name))
            cross[id(c.tube)] = [(z, _rot(-pose.poses[id(link)][2], v)) for z, v in got]
        where = "the whole canvas" if sling.pad is None else (
            f"a Ø{sling.pad[1]:g}mm pad" if sling.pad[0] == "round" else f"a {sling.pad[1]:g} x {sling.pad[2]:g}mm pad")
        text = (f"{sling.name}: {_kn(total)} on {where} of a canvas {span:.0f}mm between {ca.name} and {cb.name}, "
                f"sagging {sling.sag:g}mm: pulls them together {_kn(h_total)} (H = M0 / sag, {CABLE.title})")
        return loads, [], cross, text
    link = sling.a
    members = {id(m.tube): m for m in members_of(link)}
    ra, rb = members[id(sling.rail_a)], members[id(sling.rail_b)]
    za, zb = ra.across, rb.across
    width = abs(zb - za)
    sup_a, sup_b = _supports(link, ra), _supports(link, rb)
    # the canvas's along-rail extent: the pad's, else between the rails' supports (else their ends)
    sa = [s for s, _ in sup_a] if len(sup_a) > 1 else [0.0, ra.length]
    if sling.at is not None and sling.pad is not None:  # no pad: the whole canvas, wherever `at` is
        centre_a, centre_b = ra.along(sling.at), rb.along(sling.at)
    else:
        centre_a = (sa[0] + sa[-1]) / 2
        centre_b = rb.along(ra.point_at(centre_a)[0])
    if sling.pad is None:
        length, wide, shape = sa[-1] - sa[0], width, "box"
        zc = (za + zb) / 2
    else:
        shape, length, wide = sling.pad
        zc = (za + zb) / 2 if sling.z is None else sling.z
    # the cells: CELLS x CELLS over the pad's box, a round pad's those inside it
    cells = []
    for i in range(CELLS):
        ds = length * ((i + 0.5) / CELLS - 0.5)
        for j in range(CELLS):
            dz = wide * ((j + 0.5) / CELLS - 0.5)
            if shape == "round" and (2 * ds / length) ** 2 + (2 * dz / wide) ** 2 > 1:
                continue
            cells.append((i, ds, zc + dz))
    if not cells:
        raise _bad(f"Sling {sling.name}: its pad covers no canvas", sling.source)
    each = 1.0 / len(cells)
    lo, hi = min(za, zb), max(za, zb)
    dirn = ra.point_at(centre_a)[1]
    turned = _rot(-pose.poses[id(link)][2], force)  # the load in the link's own frame, for the canvas's normal
    normal = abs(turned[0] * -dirn[1] + turned[1] * dirn[0])
    bins: dict = {}
    for i, ds, z in cells:
        bins.setdefault(i, (ds, []))[1].append((min(hi, max(lo, z)), each))
    loads, pulls_a, pulls_b, h_total = [], [], [], 0.0
    for i, (ds, row) in sorted(bins.items()):
        w = sum(p for _, p in row)
        share_a = sum(p * (zb - z) / (zb - za) for z, p in row)
        for member, centre, share in ((ra, centre_a, share_a), (rb, centre_b, w - share_a)):
            q, _ = member.point_at(centre + ds)
            plus = None if sides == 1 else (1.0 if member.across > 1e-6 else 0.0 if member.across < -1e-6 else 0.5)
            loads.append(_Load(link, q, (force[0] * share, force[1] * share), plus, sling.name))
        h = sling_pull([(z, p * normal) for z, p in row], za, zb, sling.sag)
        h_total += h
        pulls_a.append((centre_a + ds, h))
        pulls_b.append((centre_b + ds, h))
    rails = []
    for member, pulls, sup in ((ra, pulls_a, sup_a), (rb, pulls_b, sup_b)):
        lo_s, hi_s = min(s for s, _ in pulls), max(s for s, _ in pulls)
        if len(sup) < 2:  # no two cross rails meet it: its ends hold it
            sup = [(0.0, None), (member.length, None)]
        below = [x for x in sup if x[0] <= lo_s + 1e-6]
        above = [x for x in sup if x[0] >= hi_s - 1e-6]
        s1 = below[-1] if below else sup[0]
        s2 = above[0] if above else sup[-1]
        if s2[0] - s1[0] < 1e-6:
            s1, s2 = sup[0], sup[-1]
        rails.append(_Rail(member, pulls, (s1, s2), sling))
    where = "the whole canvas" if sling.pad is None else (
        f"a Ø{sling.pad[1]:g}mm pad" if sling.pad[0] == "round" else f"a {sling.pad[1]:g} x {sling.pad[2]:g}mm pad")
    text = (f"{sling.name}: {_kn(total)} on {where} of a canvas {width:.0f}mm between {ra.name} and {rb.name}, "
            f"sagging {sling.sag:g}mm: pulls each rail in {_kn(h_total)} (H = M0 / sag, {CABLE.title})")
    return loads, rails, {}, text


def _expand(linkage, loads, weight, sides: int, pose: "_Pose", up: tuple, source) -> tuple:
    """`stands`' loads read out: `(points, weights, own, even, tubes_g, rails, cross_loads, sling_text, applied)`:
    every point force (`_Load`, its + side's share), each link's weight read `(link, grams, (u, v), z)`, their
    total (N), the links split evenly, each cross rail's grams, the slings' pulls on in-plane rails and loads on
    crossing ones, their report lines, and the applied loads' total (N)."""
    gravity = (-linkage.u[2], -linkage.v[2])  # a unit weight's pull in the plane
    points: list = []
    for load in loads:
        if not isinstance(load, Push):
            continue
        plus = None
        if sides == 1:
            if load.z is not None or load.side is not None:
                raise _bad(f"Push {load.name}: sides=1 is one plane, so a load's z= or side= across the frame has "
                           f"nothing to split between", load.source)
        elif load.side is not None:
            plus = load.side
        elif load.z is not None:
            plus = _share(load.link, load.z)
            if plus is None:
                raise _bad(f"Push {load.name}: {short_name(load.link)} has no tubes in its plane on both sides to "
                           f"read its side planes from; give side= (0 to 1 across the frame) instead of z=",
                           load.source)
        else:
            plus = 0.5
        points.append(_Load(load.link, load.at, load.force, plus, load.name))
    weights, own, even, tubes_g = [], 0.0, [], {}
    if weight is not False:
        if weight is True:
            from aicad.check_run import current

            run = current()
            reader = None if run is None else run.mass
            if reader is None:
                raise _bad("stands reads each link's own weight from the build (weight=True): call it inside "
                           "checks(); outside a build give weight={link: (mass, (u, v))}, or weight=False", source)
            built = linkage.solve(linkage.at)
            for link in linkage.links:
                try:
                    grams, c = reader.centre(linkage.members(link), linkage.frame)
                except ModelError as err:  # a part of no build: say which
                    raise _bad(f"stands weight: {short_name(link)}'s mass is not read from this build "
                               f"({getattr(err, 'message', err)}); give weight={{link: (mass, (u, v))}}, or "
                               f"weight=False", source) from None
                if c is None or grams <= 0:
                    continue
                d = [ci - oi for ci, oi in zip(c, linkage.origin)]
                pu, pv, pz = (sum(a * b for a, b in zip(d, axis)) for axis in (linkage.u, linkage.v, linkage.n))
                x, y, f = built[id(link)]
                weights.append((link, grams, _rot(-f, (pu - x, pv - y)), pz))
                for c_ in crossings_of(link):
                    tubes_g[id(c_.tube)] = reader.centre([c_.tube])[0]  # a tube of a link read just above
        elif isinstance(weight, dict):
            for link, given in weight.items():
                if linkage.link_of(link) is not link:
                    raise _bad(f"stands weight: {value_text(link)} is no link of {linkage.name}", source)
                if not isinstance(given, (tuple, list)) or len(given) != 2 or not isinstance(given[1], (tuple, list)) \
                        or len(given[1]) not in (2, 3):
                    raise _bad(f"stands weight maps a link to (mass, (u, v)) or (mass, (u, v, z)), got "
                               f"{value_text(given)}", source)
                grams = _mass_g(given[0], "stands weight", source)
                p = given[1]
                uv = _point(p[:2], "stands weight centre", source)
                z = _mm(p[2], "stands weight centre", source) if len(p) == 3 else 0.0
                weights.append((link, grams, uv, z))
        else:
            raise _bad(f"stands weight is True (each link's own weight, read from the build), False, or {{link: "
                       f"(mass, (u, v))}}, got {value_text(weight)}", source)
    for link, grams, uv, z in weights:
        w = grams / 1000 * GRAVITY
        own += w
        plus = None
        if sides == 2:
            plus = _share(link, z)
            if plus is None:
                plus = 0.5
                even.append(short_name(link))
        points.append(_Load(link, uv, (gravity[0] * w, gravity[1] * w), plus, "weight"))
    rails, cross_loads, sling_text = [], {}, []
    for load in loads:
        if isinstance(load, Sling):
            got, r, c, text = _expand_sling(load, pose, gravity, sides, load.source)
            points += got
            rails += r
            for k, v in c.items():
                cross_loads.setdefault(k, []).extend(v)
            sling_text.append(text)
    applied = sum(math.hypot(*load.force) for load in loads if isinstance(load, Push)) + sum(
        (math.hypot(*load.force) if load.force is not None else load.down) for load in loads
        if isinstance(load, Sling))
    return points, weights, own, even, tubes_g, rails, cross_loads, sling_text, applied


def stands_ok(linkage, *, loads, feet, stops=(), at=None, friction: float | None = FRICTION, material: str = "steel",
           safety: float = SAFETY, sides: int = 2, weight=True, curve: str = "c", name: str | None = None) -> list:
    """The module docstring's checks of `linkage` at drive `at` (default: where it is built) under `loads` (`Push`es
    and `Sling`s) and its own weight (`weight`), on `feet` (`(link, (u, v))`: where it stands on the floor) and
    `stops` (`Stop`s). `material` the tubes' metal (`aicad.structure.data`), `sides` 2 (a chair's left and right,
    each load split between them by lever) or 1 (one plane), `curve` the tubes' EN 1993-1-1 buckling curve."""
    from aicad.process import active_project, service_temp_of
    from aicad.structure.data import material as metal_of

    source = caller_source()
    if friction is not None and (not is_number(friction) or friction < 0):
        raise _bad(f"stands friction is the floor's grip on a foot, a number 0 or more (0.3), or None for feet blocked "
                   f"against floor stops, got {value_text(friction)}", source)
    if not isinstance(linkage, Linkage):
        raise _bad(f"stands takes a mech.Linkage, got {value_text(linkage)}", source)
    if linkage.slides:
        raise _bad(f"stands reads a linkage held by its pins: {linkage.name}'s slides "
                   f"({', '.join(s.name for s in linkage.slides)}) are not modelled yet (a slide holds square to its line, "
                   f"and against a turn); check its statics another way", source)
    loads = list(loads) if isinstance(loads, (list, tuple)) else [loads]
    if not loads or not all(isinstance(x, (Push, Sling)) for x in loads):
        raise _bad("stands loads is a list of mech.Push(link, at, force) and mech.Sling(a, rail_a, b, rail_b, load=, "
                   "sag=)", source)
    stops = list(stops)
    if not all(isinstance(x, Stop) for x in stops):
        raise _bad("stands stops is a list of mech.Stop(a, at, b, normal)", source)
    if sides not in (1, 2) or isinstance(sides, bool):
        raise _bad(f"stands sides is 2 (a chair's left and right frames) or 1 (one plane), got {value_text(sides)}",
                   source)
    if curve not in CURVES:
        raise _bad(f"stands curve is EN 1993-1-1 Table 6.2's buckling curve, one of {', '.join(CURVES)} (c: "
                   f"cold-formed hollow sections; a: hot-finished), got {value_text(curve)}", source)
    feet = [(link, _point(p, "stands foot", source)) for link, p in feet]
    if not feet:
        raise _bad(f"stands feet is where {linkage.name} stands on the floor, a list of (link, (u, v)): give at least "
                   f"one foot", source)
    parts = [x.link for x in loads if isinstance(x, Push)] + [x.a for x in loads if isinstance(x, Sling)] + [
        x.b for x in loads if isinstance(x, Sling)] + [s.a for s in stops] + [s.b for s in stops] + [f[0] for f in feet]
    for link in parts:
        if linkage.link_of(link) is not link:
            raise _bad(f"stands: {short_name(link)} is no link of {linkage.name}", source)
    metal = metal_of(material, project=active_project())  # the project's own values of it too
    if metal is None or not hasattr(metal, "yield_"):
        raise _bad(f"stands material {material!r} has no metal's yield in aicad.structure.data", source)
    for link in linkage.links:
        temp = service_temp_of(link, active_profile()).value
        if metal.at(temp).melted:
            raise _bad(f"stands: {short_name(link)} runs at {temp:g}°C, over the {metal.heat.gone} aicad's figures for "
                       f"{material} hold to: a metal for that heat, or its max_service_temp in project.toml's "
                       f"[materials.{material}]", source)
    yield_, e_mod = float(metal.yield_.value), float(metal.e.value)  # MPa
    angle = linkage.at if at is None else require(at, "angle", "stands at", source).value
    label = name or f"stands({linkage.name} at {angle:g}deg)"
    up = _up(linkage, source)
    pose = _Pose(linkage, angle, [], feet, stops, up, source)
    points, weights, own, even, tubes_g, rails, cross_loads, sling_text, applied = _expand(
        linkage, loads, weight, sides, pose, up, source)
    gravity = (-linkage.u[2], -linkage.v[2])
    # --- each side's statics -----------------------------------------------------------------------------------
    names = _side_names(linkage) if sides == 2 else (None,)
    solved = []
    for k, side in enumerate(names):
        side_loads = []
        for p in points:
            share = 1.0 if p.plus is None else (p.plus if k == 0 else 1.0 - p.plus)
            side_loads.append(_Load(p.link, p.at, (p.force[0] * share, p.force[1] * share), None, p.what))
        sp = _Pose(linkage, angle, side_loads, feet, stops, up, source)
        x, miss = sp.solve()
        scale = max([1.0] + [math.hypot(*p.force) for p in side_loads])
        solved.append((side, sp, side_loads, x, miss, scale))
    on = (lambda side: f" on the {side}" if side else "")
    for side, sp, side_loads, x, miss, scale in solved:
        if x is None or miss > 1e-6 * scale:
            return [check_of(f"{label}: held", False, None, None,
                             fix=f"the loads move it ({linkage.name} turns{on(side)}): no stop or foot holds that way; "
                                 f"add a stop (mech.Stop) where its links meet at this pose",
                             note=None)]
    held = f"held at {linkage.name} {angle:g}deg under {_kn(applied)}"
    if weights:
        held += f" and its own weight {_kn(own)}"
        if even:
            held += f" (split evenly between the sides: {', '.join(even)} has no tubes in its plane to read them from)"
    elif weight is not False:
        held += " (its own weight: none read)"
    else:
        held += " (its own weight left out: weight=False)"
    out = [check_of(f"{label}: held", True, note=held)]
    out += [check_of(f"{label}: {t.split(':', 1)[0]}", True, note=t) for t in sling_text]
    gots = []
    for side, sp, side_loads, x, miss, scale in solved:
        got = {}
        for (kind, item, c), v in zip(sp.cols, x):
            got.setdefault((kind, id(item)), {})[c] = v
        gots.append(got)
    scale = max(s[5] for s in solved)
    both = len(solved) == 2

    def per_side(values, fmt):
        if not both:
            return fmt(values[0])
        if abs(values[0] - values[1]) <= 1e-9 * max(1.0, abs(values[0]), abs(values[1])):
            return f"{fmt(values[0])} a side"
        return ", ".join(f"{fmt(v)} on the {s}" for v, s in zip(values, names))

    # stops
    for stop in stops:
        lams = [g[("stop", id(stop))][0] for g in gots]
        lam = min(lams)
        out.append(check_of(f"{label}: stop {stop.name}", lam >= -1e-6 * scale, _kn(lam), ">= 0 (it only pushes)",
                            fix=f"the stop would have to pull {_kn(-lam)}"
                                f"{on(names[lams.index(lam)]) if both else ''}: the loads turn {linkage.name} away "
                                f"from it; stop it the other way, or move the pins so the loads close it",
                            note=f"bears {per_side(lams, _kn)}"))
    # feet
    worst_n, worst_foot, worst_side, grips = math.inf, None, None, []
    for k, got in enumerate(gots):
        for foot in feet:
            f = got[("foot", id(foot))]
            if f["n"] < worst_n:
                worst_n, worst_foot, worst_side = f["n"], foot, names[k]
            pushed = abs(f["t"]) if abs(f["t"]) > 1e-9 * scale else 0.0  # less is the solve's own rounding
            grips.append((pushed / f["n"] if f["n"] > 1e-9 else (math.inf if pushed else 0.0), foot, f, names[k]))
    where = lambda foot: f"{short_name(foot[0])} at ({foot[1][0]:g}, {foot[1][1]:g})"
    side_of = (lambda s: f" ({s})" if both and s else "")
    out.append(check_of(f"{label}: on its feet", worst_n >= -1e-6 * scale, _kn(worst_n), ">= 0 on every foot",
                        fix=f"the foot of {where(worst_foot)}{side_of(worst_side)} lifts ({_kn(worst_n)}): it tips; "
                            f"widen its feet past the load, or move the load in",
                        note=f"the lightest foot, {where(worst_foot)}{side_of(worst_side)}, takes {_kn(worst_n)}"
                             + (" (each side's foot)" if both else "")))
    need, foot, f, gside = max(grips, key=lambda g: g[0])
    if friction is None:  # the feet blocked against floor stops (a test rig's): they take the push along the floor
        out.append(check_of(f"{label}: grip", True, note=f"the feet blocked (friction=None): the most a foot is "
                                                         f"pushed along the floor, {where(foot)}{side_of(gside)}: "
                                                         f"{_kn(abs(f['t']))}, {need:.3g} of its push"))
    else:
        out.append(check_of(f"{label}: grip", need <= friction + 1e-9, f"{need:.3g}", f"<= {friction:g} (friction)",
                            fix=f"the foot of {where(foot)}{side_of(gside)} needs a grip of {need:.3g} times its push "
                                f"({_kn(f['t'])} along the floor on {_kn(f['n'])}): it slides; tie the feet, or lower "
                                f"the load's push along the floor",
                            note=f"the most grip a foot needs, {where(foot)}{side_of(gside)}: {need:.3g} of its push "
                                 f"(friction {friction:g})"))
    # --- members: each link's forces in its own frame, a side at a time --------------------------------------------
    allow = yield_ / safety
    link_forces = [_link_forces(sp, x, side_loads, linkage, up) for _, sp, side_loads, x, _, _ in solved]
    by_tube = {id(r.member.tube): r for r in rails}
    worst = worst_buckle = None
    sections: dict = {}  # (side index, id(tube)) -> rows, for the pins' k_p
    unread, middle = [], []
    held_at = _restraints(solved[0][1], linkage, feet, stops)
    for link in linkage.links:
        members = members_of(link)
        if not members:
            unread.append(short_name(link))
            continue
        f = solved[0][1].poses[id(link)][2]
        # a link with tubes on both sides: its forces are theirs; a tube in its middle is given none of them (the
        # side planes carry it all), so it is not read rather than read twice
        sided = both and any(m.across > 1e-6 for m in members) and any(m.across < -1e-6 for m in members)
        for k, side in enumerate(names):
            for m in members:
                if both and ((k == 0 and m.across < -1e-6) or (k == 1 and m.across > 1e-6)):
                    continue
                if sided and abs(m.across) <= 1e-6:
                    if k == 0:
                        middle.append(f"{m.name} of {short_name(link)}")
                    continue
                ks = [k] if not both or abs(m.across) > 1e-6 else [0, 1]  # a link's only, middle tube: both sides
                local = [(p, _rot(-f, F)) for kk in ks for p, F in link_forces[kk][id(link)]]
                rail = by_tube.get(id(m.tube))
                more = []
                out_of = None
                if rail is not None:
                    (s1, _), (s2, _) = rail.supports
                    out_of, _, _ = _beam(rail.pulls, s1, s2)
                    more = [s for s, _ in rail.pulls] + [s1, s2]
                placed, rows = _sections(m, local, more)
                sections[(k, id(m.tube))] = rows
                for s, q, mm_, nn in rows:
                    mo = out_of(s) if out_of is not None else 0.0
                    stress = math.hypot(mm_, mo) / m.modulus + abs(nn) / m.area
                    ratio = stress / allow
                    if worst is None or ratio > worst[0]:
                        worst = (ratio, stress, m, s, q, mm_, mo, nn, side)
                # buckling: each stretch between the points holding it (its pins, stops and feet, not its loads),
                # its most compression there
                ats = sorted({m.along(p) for p in held_at[id(link)]})
                for s0, s1_ in zip(ats, ats[1:]):
                    if s1_ - s0 < 1e-6:
                        continue
                    n_c = max([nn for s, _, _, nn in rows if s0 + 1e-9 < s < s1_ - 1e-9] + [0.0])
                    if n_c <= 0:
                        continue
                    nb, n_cr, lam, c_ = buckling(m.area, m.inertia, s1_ - s0, yield_, e_mod, curve, safety)
                    r = n_c / nb
                    if worst_buckle is None or r > worst_buckle[0]:
                        worst_buckle = (r, (f"{m.name} of {short_name(link)}{side_of(side)}, {s0:.0f} to "
                                            f"{s1_:.0f}mm along it"), n_c, nb, n_cr, lam, c_, s1_ - s0, m)
    if worst is not None:
        ratio, stress, m, s, q, mm_, mo, nn, side = worst
        bend = f"{abs(mm_) / 1000:.3g}N·m in the plane"
        if abs(mo) > 1e-9:
            bend += f" and {abs(mo) / 1000:.3g}N·m out of it (the sling's pull)"
        text = (f"{m.name} of {short_name(m.link)}{side_of(side)}, {s:.0f}mm along it at ({q[0]:.0f}, {q[1]:.0f}): "
                f"{stress:.3g}MPa ({bend}, {_kn(abs(nn))} {'pushing' if nn > 0 else 'pulling'}, a {m.od:g} x "
                f"{m.wall:g}mm tube) against {allow:.3g}MPa (yield {yield_:g}MPa / {safety:g})")
        if unread:
            text += f"; not read as beams: {', '.join(unread)} (no tube in its own x and y)"
        if middle:
            text += (f"; not read: {', '.join(middle)} (a tube in the middle of a link whose side tubes carry its "
                     f"forces)")
        out.append(check_of(f"{label}: members", ratio <= 1.0, f"{stress:.3g}MPa", f"<= {allow:.3g}MPa",
                            fix=f"{text}: a larger or thicker tube, or a brace", note=f"most stressed: {text}"))
    # --- cross rails ---------------------------------------------------------------------------------------------
    worst_cross = None
    axial: dict = {}
    per_sling: dict = {}  # (id(sling), id(tube)) -> the end reactions of its rails there (N, pulled in: positive)
    for rail in rails:
        (s1, c1), (s2, c2) = rail.supports
        _, r1, r2 = _beam(rail.pulls, s1, s2)
        for c, r in ((c1, r1), (c2, r2)):
            if c is not None:
                per_sling.setdefault((id(rail.sling), id(c.tube)), []).append(r)
    for (_, tube), rs in per_sling.items():
        # a sling's two rails press a cross rail between them from its two ends: it is pushed by one end's
        # reaction (the larger, if they differ); several slings' add; a support pushed outward is a pull
        r = max(rs, key=abs)
        axial[tube] = axial.get(tube, 0.0) + r
    any_cross = False
    for link in linkage.links:
        f = solved[0][1].poses[id(link)][2]
        for c in crossings_of(link):
            any_cross = True
            lo, hi = c.ends[0][2], c.ends[1][2]
            mid = (lo + hi) / 2
            transverse = []  # (z, (Fx, Fy) in the link's frame)
            for load in loads:
                if isinstance(load, Push) and load.link is link and _on_cross(c, load.at):
                    planes = _planes(link)
                    z = load.z if load.z is not None else mid if load.side is None or None in planes else (
                        planes[0] + load.side * (planes[1] - planes[0]))
                    transverse.append((z, _rot(-f, load.force)))
            transverse += cross_loads.get(id(c.tube), [])
            g = tubes_g.get(id(c.tube), 0.0) / 1000 * GRAVITY
            if g > 0:
                wl = _rot(-f, (gravity[0] * g, gravity[1] * g))
                zl, zh = sorted((lo, hi))
                transverse += [(zl + (zh - zl) * (k + 0.5) / CELLS, (wl[0] / CELLS, wl[1] / CELLS))
                               for k in range(CELLS)]
            n_c = axial.get(id(c.tube), 0.0)  # positive: pushed end-on; negative: pulled
            if not transverse and abs(n_c) <= 1e-9:
                continue
            spans = [(c.at(z), F) for z, F in transverse]
            mx, _, _ = _beam([(s, F[0]) for s, F in spans], 0.0, c.length)
            my, _, _ = _beam([(s, F[1]) for s, F in spans], 0.0, c.length)
            probe = sorted({s for s, _ in spans} | {c.length * k / SECTIONS for k in range(SECTIONS + 1)})
            along = [(s, math.hypot(mx(s), my(s))) for s in probe]
            moment = max(m for _, m in along)
            s_at = next(s for s, m in along if m >= moment * (1 - 1e-9))  # the first of equals, on any machine
            stress = moment / c.modulus + abs(n_c) / c.area
            r = stress / allow
            if worst_cross is None or r > worst_cross[0]:
                worst_cross = (r, stress, c, s_at, moment, n_c)
            if n_c > 0:
                nb, n_cr, lam, c_ = buckling(c.area, c.inertia, c.length, yield_, e_mod, curve, safety)
                rb = n_c / nb
                if worst_buckle is None or rb > worst_buckle[0]:
                    worst_buckle = (rb, f"cross rail {c.name} of {short_name(link)}, end to end", n_c, nb, n_cr, lam,
                                    c_, c.length, c)
    if any_cross:
        if worst_cross is None:
            out.append(check_of(f"{label}: cross rails", True, note="no load on a cross rail (none on one, no sling, "
                                                                    "its own weight not read)"))
        else:
            r, stress, c, s_at, moment, n_c = worst_cross
            text = (f"{c.name} of {short_name(c.link)}, {s_at:.0f}mm along it: {stress:.3g}MPa "
                    f"({moment / 1000:.3g}N·m across it, between its ends simply supported"
                    + (f", {_kn(abs(n_c))} {'pushed' if n_c > 0 else 'pulled'} end-on by a sling's pull"
                       if abs(n_c) > 1e-9 else "")
                    + f", a {c.od:g} x {c.wall:g}mm tube) against {allow:.3g}MPa")
            out.append(check_of(f"{label}: cross rails", r <= 1.0, f"{stress:.3g}MPa", f"<= {allow:.3g}MPa",
                                fix=f"{text}: a larger or thicker cross rail", note=f"most stressed: {text}"))
    # --- buckling ------------------------------------------------------------------------------------------------
    if worst_buckle is None:
        out.append(check_of(f"{label}: buckling", True, note="no tube in compression"))
    else:
        r, what, n_c, nb, n_cr, lam, c_, length, m = worst_buckle
        text = (f"{what}: {_kn(n_c)} pushing against {_kn(nb)} (N_cr {_kn(n_cr)} over {length:.0f}mm, k = 1; "
                f"lambda {lam:.3g}, curve {curve}, chi {c_:.3g}; chi A f_y / {safety:g}, a {m.od:g} x {m.wall:g}mm "
                f"tube; EN 1993-1-1 6.3.1)")
        out.append(check_of(f"{label}: buckling", r <= 1.0, f"{r:.3g}", "<= 1", fix=f"{text}: a larger or thicker "
                            f"tube, or a brace halfway", note=f"nearest buckling: {text}"))
    # --- pins ----------------------------------------------------------------------------------------------------
    out.append(_pins(linkage, gots, solved, names, both, sides, material, yield_, label, side_of))
    return out


def _ultimate(material: str) -> float | None:
    """The metal's ultimate tensile strength f_u (MPa): its `ultimate_strength`, the project's own values laid over the
    registry's (`aicad.materials`), else None."""
    from aicad.process import active_project

    found = registry.value(material, "ultimate_strength", project=active_project())
    return None if found is None or found.number is None else float(found.number)


def _pins(linkage, gots, solved, names, both: bool, sides: int, material: str, yield_: float, label: str,
          side_of):
    """The `pins` check (the module docstring's): each pin in shear, in bearing and tear-out on each tube wall it
    passes and the tube's shear beside it, and in bearing on each plate tab it passes (EN 1993-1-8 Tables 3.3 and
    3.4, the tab's e1 read along the pin's force on it); the worst pin and side reported."""
    from aicad.check_run import current

    f_u = _ultimate(material)
    run = current()
    reader = None if run is None else run.mass
    plates: dict = {}  # (id(pin), id(link)) -> [PinPlate]
    ds = {id(p): {None: p.d} for p in linkage.pins if p.d is not None}  # id(pin) -> its diameter, in each id(link)
    spread: dict = {}  # (id(pin), id(link)) -> how much more a tab bears where the pin fills part of its hole
    if reader is not None:
        from aicad.process import named

        # the kernel's, by name: this layer never imports it
        pin_plates = named("aicad.hole.kernel.hole_edge:pin_plates")
        seats, fault = (named(f"aicad.kits.mech.kernel.pin_seats:{f}") for f in ("seats", "fault"))

        for pin in linkage.pins:
            found = _in_build(lambda: seats(reader.nodes, linkage, pin)) or ()
            why = fault(pin, found)
            if why is not None:
                return check_of(f"{label}: pins", False, fix=why, note=why)
            if found:  # the bolt's own diameter, not the typed one
                ds[id(pin)] = {None: min(s.d for s in found), **{id(s.link): s.d for s in found}}
                spread.update({(id(pin), id(s.link)): s.t / s.filled for s in found})
            if id(pin) not in ds:
                continue
            u, v = linkage.pin_point(pin)
            for link in (pin.a, pin.b):
                tubes = [p for top in linkage.members(link) for p in _parts_under(top) if capable(p, "tube-member")]
                plates[(id(pin), id(link))] = _in_build(lambda: pin_plates(
                    reader, linkage.members(link), linkage.frame, linkage.origin, linkage.world(u, v), linkage.n,
                    ds[id(pin)][None], skip=tubes)) or []
    built = linkage.solve(linkage.at)
    worst = None
    for pin in linkage.pins:
        if id(pin) not in ds:
            continue
        d = ds[id(pin)][None]
        for k, got in enumerate(gots):
            g = got[("pin", id(pin))]
            share = 1 if both else sides
            r = math.hypot(g[0], g[1]) / share
            shear = r / (math.pi * d ** 2 / 4)
            f_ub, bolt = _bolt_grade(pin)
            allow_shear = 0.6 * f_ub / GAMMA_M2
            items = [(shear / allow_shear, f"shear {shear:.3g}MPa against {allow_shear:.3g}MPa{bolt}")]
            for link, sign in ((pin.a, -1.0), (pin.b, 1.0)):
                d_here = ds[id(pin)].get(id(link), d)
                p_local = pin.pa if link is pin.a else pin.pb
                f = solved[k][1].poses[id(link)][2]
                force = _rot(-f, (sign * g[0] / share, sign * g[1] / share))  # on this link, in its own frame
                for m in members_of(link):
                    if both and ((k == 0 and m.across < -1e-6) or (k == 1 and m.across > 1e-6)):
                        continue
                    if not _near(m, p_local, m.od):
                        continue
                    items += _tube_at_pin(m, p_local, force, d_here, yield_, f_u, f_ub)
                found = plates.get((id(pin), id(link)), [])
                mine = [pl for pl in found if not (both and ((k == 0 and pl.across < -1e-6)
                                                             or (k == 1 and pl.across > 1e-6)))]
                total_t = sum(pl.hole.t for pl in mine)
                fb = _rot(built[id(link)][2], force)  # the force as built, in the plane's axes
                along = tuple(fb[0] * a + fb[1] * b for a, b in zip(linkage.u, linkage.v))
                size = math.hypot(*fb) * spread.get((id(pin), id(link)), 1.0)
                for pl in mine:
                    items.append(_tab_at_pin(pl, along, size * pl.hole.t / total_t, d_here, linkage.n, f_u, f_ub,
                                             yield_))
            ratio, _ = max(items, key=lambda x: x[0])
            if worst is None or ratio > worst[0]:
                worst = (ratio, pin, r, items, names[k])
    if worst is None:
        return check_of(f"{label}: pins", True, note="no pin with a diameter (LinkPin(bolt=) or d=) to read")
    ratio, pin, r, items, side = worst
    text = (f"pin {pin.name} ({short_name(pin.a)} on {short_name(pin.b)}){side_of(side)}, {_kn(r)} a side on a "
            f"Ø{ds[id(pin)][None]:.4g}mm pin: " + "; ".join(t for _, t in items))
    if reader is None:
        text += "; its tabs not read (outside a build)"
    elif not any(plates.values()):
        text += "; no plate tab found on a pin"
    return check_of(f"{label}: pins", ratio <= 1.0, f"{ratio:.3g}", "<= 1",
                    fix=f"{text}: a larger pin, a thicker or wider tab, or a sleeve in the tube",
                    note=f"most loaded: {text}")


def _in_build(read):
    """`read()`, None where a part it reads is in no build (its bodies are not read)."""
    try:
        return read()
    except ModelError:
        return None


def _bolt_grade(pin) -> tuple:
    """`(f_ub, text)`: the ultimate strength (MPa) of the bolt in `pin`, read from its fastener's property class (a
    `Pivot`'s fastener or a bolt part's spec, its `grade` "8.8": 8 x 100MPa, EN ISO 898-1), and a note naming it; an
    8.8's 800MPa when the pin holds no graded bolt."""
    for b in pin.bolts:
        spec = getattr(b, "fastener", None) or getattr(b, "spec", None)
        if isinstance(spec, Bolt):  # a made screw's property class is its form's (aicad.fastener)
            grade = spec.form.grade if spec.form is not None else None
            name = screw_designation(spec)
        else:
            grade, name = getattr(spec, "grade", None), (spec.name if spec is not None else "")
        if isinstance(grade, str) and "." in grade:
            whole = grade.partition(".")[0]
            if whole.isdigit():
                return float(whole) * 100.0, f" (its {name} {grade} bolt's f_ub {whole}00MPa)"
    return F_UB, " (an 8.8's f_ub 800MPa: no graded bolt on the pin)"


def _parts_under(part) -> list:
    """`part` and every part under it."""
    out = [part]
    for c in getattr(part, "children", {}).values():
        out += _parts_under(c)
    return out


def bearing_resistance(d: float, d0: float, t: float, e1: float, e2: float | None, f_u: float, f_ub: float) -> tuple:
    """`(F_b,Rd, k1, alpha_b)` (N): EN 1993-1-8 Table 3.4's bearing resistance of one bolt or pin of diameter `d`
    and ultimate strength `f_ub` (MPa) in a hole `d0` through `t` of plate of ultimate strength `f_u` (MPa), an end
    bolt `e1` from the end along the force and an edge bolt `e2` from the edge across it (None: no edge across, k1 at
    its 2.5 cap): k1 alpha_b f_u d t / gamma_M2, alpha_b = min(e1 / (3 d0), f_ub / f_u, 1),
    k1 = min(2.8 e2 / d0 - 1.7, 2.5) (at least 0)."""
    alpha = min(e1 / (3 * d0), f_ub / f_u, 1.0)
    k1 = 2.5 if e2 is None else max(0.0, min(2.8 * e2 / d0 - 1.7, 2.5))
    return k1 * alpha * f_u * d * t / GAMMA_M2, k1, alpha


def tube_shear(od: float, wall: float, d0: float, yield_: float) -> tuple:
    """`(V_Rd, A_v)` (N, mm^2): a round tube's plastic shear resistance beside a pin through both its walls, EN
    1993-1-1 6.2.6: A_v f_y / (sqrt(3) gamma_M0), A_v = 2 A / pi (6.2.6(3)(g)) less the two holes' d0 t, which lie
    where an in-plane shear's flow is greatest (the walls square to the plane's normal): 2 t (D - t - d0), for a pin
    narrower than the tube's bore."""
    area = math.pi * (od ** 2 - (od - 2 * wall) ** 2) / 4
    a_v = max(0.0, 2 * area / math.pi - 2 * d0 * wall)
    return a_v * yield_ / (math.sqrt(3) * GAMMA_M0), a_v


def _tube_at_pin(m: LinkMember, p, force, d: float, yield_: float, f_u: float | None, f_ub: float) -> list:
    """`[(ratio, text)]` of a pin of ultimate strength `f_ub` through tube `m`'s two walls at `p` (its link's frame)
    under `force` (N, the link's frame): each wall's bearing (Table 3.10's 1.5 f_y, a pin's), its tear-out toward the
    tube's end the force points to (Table 3.4, alpha_b from e1 along the force, no edge across: the wall goes on
    round the tube), and the tube's shear beside the pin under the force's part across it."""
    size = math.hypot(*force)
    s = m.along(p)
    _, tan = m.point_at(s)
    axial = force[0] * tan[0] + force[1] * tan[1]
    across = abs(force[0] * -tan[1] + force[1] * tan[0])
    out = []
    bearing = size / (2 * m.wall * d)
    text = (f"bearing {bearing:.3g}MPa on {m.name}'s {m.wall:g}mm wall against {1.5 * yield_:.3g}MPa (1.5 f_y, "
            f"EN 1993-1-8 Table 3.10)")
    out.append((bearing / (1.5 * yield_), text))
    if f_u is not None and size > 1e-9 and abs(axial) > 1e-3 * size:  # along it past noise: its end distance
        end = m.length - s if axial > 0 else s
        e1 = end * size / abs(axial)  # along the force, to the tube's end
        rd, k1, alpha = bearing_resistance(d, d, m.wall, e1, None, f_u, f_ub)
        need = EDGE_D * d
        ratio = math.inf if rd <= 0 or e1 <= 0 else max((size / 2) / rd, need / e1)
        text = (f"{m.name}'s wall torn toward its end: {_kn(size / 2)} a wall against {_kn(rd)} (e1 {e1:.1f}mm "
                f"along the force, at least {need:.3g}mm; alpha_b {alpha:.3g}, k1 {k1:g}, d0 taken as the pin's; "
                f"EN 1993-1-8 Tables 3.3, 3.4)")
        out.append((ratio, text))
    v_rd, a_v = tube_shear(m.od, m.wall, d, yield_)
    ratio = across / v_rd if v_rd > 0 else math.inf
    text = (f"{m.name}'s shear beside it {_kn(across)} against {_kn(v_rd)} (A_v {a_v:.3g}mm^2 net of the holes; "
            f"EN 1993-1-1 6.2.6)")
    out.append((ratio, text))
    return out


def _tab_at_pin(pl, along, force: float, d: float, normal, f_u: float | None, f_ub: float, f_y: float) -> tuple:
    """`(ratio, text)` of a pin of ultimate strength `f_ub` in plate tab `pl` (`kernel.hole_edge.PinPlate`) pushed
    `force` (N) along `along` (the force's direction on the tab, in the assembly's axes): its e1 the outline's distance
    along it, e2 the least square to it either way; EN 1993-1-8 Table 3.3's least e1, e2 (1.2 d0), Table 3.9's pin plate (`eye_plate`,
    the tab's yield `f_y`) and Table 3.4's bearing."""
    h = pl.hole
    d0, t = h.d0, h.t
    name = short_name(pl.part)
    need = EDGE_D * d0
    if force <= 1e-9:
        e1 = min(pl.reach(h.radial(k * math.pi / 8)) for k in range(16))
        e2 = e1
    else:
        size = math.sqrt(sum(c * c for c in along))
        e = tuple(c / size for c in along)
        n = normal
        across = (n[1] * e[2] - n[2] * e[1], n[2] * e[0] - n[0] * e[2], n[0] * e[1] - n[1] * e[0])
        e1 = pl.reach(e)
        e2 = min(pl.reach(across), pl.reach(tuple(-c for c in across)))
    edges = need / min(e1, e2) if min(e1, e2) > 0 else math.inf
    a, c = e1 - d0 / 2, e2 - d0 / 2
    need_a, need_c = eye_plate(force, t, d0, f_y)
    eye = max(need_a / a if a > 0 else math.inf, need_c / c if c > 0 else math.inf)
    edges = max(edges, eye)
    text = (f"the tab {name} ({t:g}mm, Ø{d0:g}mm hole): e1 {e1:.1f}mm along the force, e2 {e2:.1f}mm across, at least "
            f"{need:.3g}mm (1.2 d0, EN 1993-1-8 Table 3.3); a pin plate's a {a:.1f}mm ahead of the hole, c {c:.1f}mm "
            f"beside it, at least {need_a:.3g}mm and {need_c:.3g}mm (F / (2 t f_y) + 2 d0 / 3, + d0 / 3; f_y "
            f"{f_y:g}MPa; Table 3.9)")
    if f_u is None:
        return edges, text + "; its bearing not read (no f_u for the metal)"
    rd, k1, alpha = bearing_resistance(d, d0, t, e1, e2, f_u, f_ub)
    ratio = force / rd if rd > 0 else math.inf
    return max(edges, ratio), (text + f", bearing {_kn(force)} against {_kn(rd)} (k1 {k1:.3g}, alpha_b {alpha:.3g}, "
                                      f"f_u {f_u:g}MPa; Table 3.4)")


def eye_plate(force: float, t: float, d0: float, f_y: float) -> tuple:
    """`(a, c)` (mm): EN 1993-1-8 3.13.1 Table 3.9's least pin plate of given thickness `t` round a pin's hole `d0`
    under `force` (N, the design force on the plate) of yield `f_y` (MPa): a = F gamma_M0 / (2 t f_y) + 2 d0 / 3 from
    the hole's edge to the plate's end along the force, c = F gamma_M0 / (2 t f_y) + d0 / 3 beside it."""
    k = force * GAMMA_M0 / (2 * t * f_y)
    return k + 2 * d0 / 3, k + d0 / 3


def _side_names(lk: Linkage) -> tuple:
    """The + and - sides' names: the plane's normal ("-y side"), its opposite."""
    n = lk.normal_value
    if isinstance(n, str) and len(n) == 2 and n[0] in "+-":
        return (f"{n} side", f"{'+' if n[0] == '-' else '-'}{n[1]} side")
    return ("+normal side", "-normal side")


def _link_forces(pose: _Pose, x: list, loads: list, lk: Linkage, up: tuple) -> dict:
    """`{id(link): [(point in its own frame, (Fu, Fv) along the plane's axes)]}` of one side's solve."""
    forces: dict = {id(k): [] for k in lk.links}
    for (kind, item, c), v in zip(pose.cols, x):
        if kind == "pin":
            f = (v, 0.0) if c == 0 else (0.0, v)
            forces[id(item.b)].append((item.pb, f))
            forces[id(item.a)].append((item.pa, (-f[0], -f[1])))
        elif kind == "stop":
            n = pose.turned(item.a, item.normal)
            forces[id(item.a)].append((item.at, (-n[0] * v, -n[1] * v)))
            pb = _inverse(pose, item.b, pose.world(item.a, item.at))
            forces[id(item.b)].append((pb, (n[0] * v, n[1] * v)))
        else:
            link, p = item
            d = up if c == "n" else (up[1], -up[0])
            forces[id(link)].append((p, (d[0] * v, d[1] * v)))
    for load in loads:
        forces[id(load.link)].append((load.at, load.force))
    return forces


def _restraints(pose: _Pose, lk: Linkage, feet, stops) -> dict:
    """`{id(link): [points in its own frame]}` where a link is held: its pins, the stops on and of it, its feet; a
    tube's buckling length runs between these, not between its loads."""
    out: dict = {id(k): [] for k in lk.links}
    for pin in lk.pins:
        out[id(pin.a)].append(pin.pa)
        out[id(pin.b)].append(pin.pb)
    for stop in stops:
        out[id(stop.a)].append(stop.at)
        out[id(stop.b)].append(_inverse(pose, stop.b, pose.world(stop.a, stop.at)))
    for link, p in feet:
        out[id(link)].append(p)
    return out


def _on_cross(c: Cross, p) -> bool:
    """Whether a link's point `p` (u, v) lies on cross rail `c` seen along the normal."""
    a, b = c.ends
    da = (b[0] - a[0], b[1] - a[1])
    length = math.hypot(*da)
    if length < 1e-9:
        return math.dist(p, a[:2]) <= c.od / 2 + 1.0
    t = max(0.0, min(1.0, ((p[0] - a[0]) * da[0] + (p[1] - a[1]) * da[1]) / length ** 2))
    return math.dist(p, (a[0] + t * da[0], a[1] + t * da[1])) <= c.od / 2 + 1.0


def _near(member: LinkMember, p, od: float) -> bool:
    """Whether point `p` lies on `member`'s tube (within its radius and a little)."""
    return member.distance(p) <= od / 2 + 1.0


def _inverse(pose: _Pose, link, p) -> tuple:
    """The plane point `p` in `link`'s own frame at the pose."""
    x, y, f = pose.poses[id(link)]
    return _rot(-f, (p[0] - x, p[1] - y))


__all__ = ["Cross", "LinkMember", "Push", "Sling", "Stop", "bearing_resistance", "buckling", "chi", "crossings_of",
           "eye_plate", "members_of", "sling_pull", "stands_ok", "tube_shear"]
