"""A camshaft turning and the followers it lifts (the engine, 2026-11-22): `CamDrive`, one more motion for `turns`,
`reach(at=)` and `aicad render --animate`, and the checks of its followers' trains.

    lobes = [mech.Lobe(INTAKE, width=14*mm, z=20*mm, phase=0*deg), mech.Lobe(INTAKE, width=14*mm, z=60*mm, phase=90*deg)]
    self.camshaft = mech.Camshaft(lobes, d=20*mm, length=100*mm)
    self.valves = [ValveSet(), ValveSet()]                     # bucket + valve + retainer + collets, face at z 0
    self.cams = mech.CamDrive(self.camshaft, [
        mech.CamFollower(v, i, along="-z", lash=0.2*mm, face=30*mm, spring=SPRING, installed=37*mm,
                         rides=[self.head, self.springs[i]]) for i, v in enumerate(self.valves)],
        axis="+x", origin=(0, 0, 60), rides=[self.head])
    mech.tie(self.cams, to=self.cycle, ratio=0.5, phase=-20*deg)   # timed to the crank: half its turn, 20deg back
    self.cams.place()                                         # the shaft turned, each follower at its lift
    ...
    yield mech.turns_ok(self, self.cycle)                     # pistons and valves together over the crank's 720deg
    yield from self.cams.checks(speed=6500*rpm)                # the crank's speed: the cam turns at the tie's ratio x it

**The drive.** The shaft (a `Camshaft` or a `Cam`) turns about the line through `origin` (x, y, z in the axes of the
assembly whose build() makes the drive, its `frame`, mm) along `axis` ("+x" ... or a direction, right-handed), its
own +z along it; the plane square to the axis has the axis' `axis_frame` x and y as its u and v. The drive's
coordinate θ (deg) is the shaft's own turn, over `range` (default 0 to 360deg), built at `at` (default its low end). A
lobe's lift on a follower on the first follower's line is lift(θ - phase), and one standing α further round the shaft
meets it α later. Timed to a crank, it is tied (`mech.tie(cams, to=cycle, ratio=0.5, phase=timing)`): θ is then
0.5·c + timing at crank angle c, its range and build angle the crank's mapped (W2, one motion state); `cams.tie.value(c)`
is θ at c, for `lift`, `travel` and `lobe_angle`, which take θ.

**Followers.** `CamFollower(part, lobe, *, along, ...)`: `part` (a sub-assembly of a bucket, a valve, its retainer and
collets, or one part) rides lobe number `lobe` of the shaft, lifting along `along` (a direction in
the assembly's axes, square to the cam's axis, pointing away from it). Its own origin is where it touches the base
circle (a flat face's centre; a roller's lowest point), its own +z toward the cam: `place()` sets it there, at the
lobe's middle along the shaft, out by the lift. The shaft and followers are parts at any depth below the drive's frame
(valves in the head): one inside a sub-assembly is placed by that one's build() where the drive stands it, `place()`
then refused, and checked when the drive is first used (`linkage-pose`, as a linkage's nested link). `lash` the gap at
the base circle (the valve opens once the lift passes it: its travel is lift - lash, never under 0); `carried` parts
move with it; `rides` (its bore, its guide, its spring and seat: what it runs in by design) are never swept against
it; nor is the shaft. `face` a flat follower's face diameter; a roller follower's is the lobe's `roller=`. `spring` (a
`mech.CompressionSpring`) and `installed` (its length with the follower on the base circle) for the checks; `mass` the
follower train's moving mass when not read from the model (its parts' and a third of the spring's).

**Sweeps.** `mech.turns_ok(self, cams)` sweeps the shaft and every follower over the drive's range, each pair of them
and each against the still parts (the shaft's `rides`, the followers' own, never). A drive tied to another motion (a
linkage's crank) is swept with its whole tied family, however it is asked for: `turns_ok(self, cycle)`,
`turns_ok(self, [cycle, intake, exhaust])` or `turns_ok(self, intake)` are one sweep along the crank (named
`turns(cycle)`), every pair of the links' and drives' parts swept continuously: a valve and a piston, an intake and an
exhaust valve, a valve and the head (`sweep_build.tied`). No follower is ever left frozen at its build pose while the
crank turns, whatever the cam's axis. `cams.to(θ)` and `cycle.to(c)` both move the whole family for `reach(at=)`; a
motion port of either animates them all (`aicad render --animate cycle`).

**Checks** (`checks(speed, ...)`, `speed` the free coordinate's the drive is tied to (the crank's), its own when
untied): each follower's acceleration peaks at that speed; no float (the spring at every lift holds the train's mass
against its negative acceleration, with a margin); coil bind at full lift (the spring's solid length and a gap); the
Hertz line contact between lobe and follower (a cylinder on a plane, or two cylinders for a roller) at the nose and on
the flanks, at rest and at speed, against an allowable; a flat face wide enough for the contact's run across it (max
|p'|), or a roller's pressure angle. Identical followers are checked once, named together.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from functools import cached_property

from aicad.checks import Moved, Planar, short_name
from aicad.core.declaration import mass
from aicad.core.motions import Settles
from aicad.core.part import Part
from aicad.core.placement import AXIS_NAMES, axis_frame
from aicad.core.relations import holder_child
from aicad.core.sources import Source
from aicad.core.units import MPa, Quantity, deg, mm, require, value_text
from aicad.core.units import g as GRAM
from aicad.core.units import rpm as RPM
from aicad.core.vec import dot
from aicad.errors import caller_source
from aicad.kits.mech.cam_lift import CamError, cam_speed
from aicad.kits.mech.camshaft import RAD, Cam, Camshaft, pitch_radius, pressure_angle
from aicad.kits.mech.checks import _children, _leaves
from aicad.kits.mech.kinds import ALL, _Kind, _refuse
from aicad.kits.mech.tie_state import family_to, read, root, stood
from aicad.kits.mech.placed import check as check_placed, frame_at, making, nested, still_making
from aicad.kits.mech.slide import Exported, carrying, expand
from aicad.kits.mech.spec import check_of
from aicad.kits.mech.spring import CompressionSpring
from aicad.kits.mech.sweep_build import build, is_tied, mixed, tied
from aicad.mechanism import Body, Coordinate, Rate

CAM_STEPS = 24  # a cam drive's samples over its range (both ends: 25); the kernel bisects between them
CAM_FIX = ("the cam's parts meet as it turns: move the part, give the follower room, or list what it runs in by "
           "design (CamFollower rides=, CamDrive rides=)")
TIED_FIX = ("they meet over the cycle: a valve on a piston wants a valve pocket in the crown, a later or shorter "
            "event (the tie's phase=, the lift curve), or more deck clearance; two trains that meet want their events "
            "further apart (each drive's tie phase=) or more room between them")
RATE_MARGIN = 1.02  # a follower's fastest travel per degree of the cam, sampled at 0.25deg: a margin for between them
HERTZ = Source("Johnson, K. L., Contact Mechanics (Cambridge, 1985), section 4.2; Shigley's Mechanical Engineering "
               "Design, section 3-19", "two cylinders in line contact (a plane: R infinite): p_max = sqrt(F E* / (pi "
               "L R)), 1/R = 1/R1 + 1/R2, 1/E* = (1 - nu1^2)/E1 + (1 - nu2^2)/E2", "typical", note="from memory")
CONTACT = Source("Cam and tappet surface fatigue: hardened steel lobes on hardened steel buckets", "a Hertz contact "
                 "pressure of about 1200MPa for a long life", "typical",
                 note="from memory of the valve-train literature (Norton's Cam Design and Manufacturing Handbook ch. 7 "
                      "lists surface-fatigue strengths by material pair); a chilled cast iron lobe on a flat tappet is "
                      "held nearer 700MPa: give the makers' figure as allowable=")
SPRING_MASS = Source("Rayleigh's equivalent mass of a helical spring", "a third of the spring's mass moves with the "
                     "follower", "typical", note="the spring's active and dead coils' wire, steel 7.85 and "
                                             "stainless 7.9 g/cm3")
WIRE_DENSITY = {"music_wire": 7.85e-3, "stainless_302": 7.9e-3}  # g/mm3


def _direction(along, what: str, source) -> tuple:
    if isinstance(along, str) and along in AXIS_NAMES:
        return AXIS_NAMES[along]
    if (isinstance(along, (tuple, list)) and len(along) == 3
            and all(isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c) for c in along)
            and any(along)):
        n = math.sqrt(sum(c * c for c in along))
        return tuple(c / n for c in along)
    raise CamError(f"{what} is '+x', '-x', '+y', '-y', '+z', '-z' or a direction (x, y, z), got {value_text(along)}",
                   source=source)


class CamFollower:
    """`CamFollower(part, lobe, *, along, carried=(), rides=(), lash=0*mm, face=None, spring=None, installed=None,
    mass=None)`: the module docstring's followers."""

    def __init__(self, part, lobe, *, along, carried=(), rides=(), lash=0 * mm, face=None, spring=None,
                 installed=None, mass=None):
        source = caller_source()
        if not isinstance(part, Part):
            raise CamError(f"CamFollower takes a child part or sub-assembly (self.valves[0]), got {value_text(part)}",
                           source=source)
        if isinstance(lobe, bool) or not isinstance(lobe, int) or lobe < 0:
            raise CamError(f"CamFollower lobe is the number of the shaft's lobe it rides (0, 1, ...), got "
                           f"{value_text(lobe)}", source=source)
        self.part, self.lobe, self.source = part, lobe, source
        self.vector = _direction(along, "CamFollower along", source)
        self.carried = expand(carried, "CamFollower carried", source)
        self.rides = expand(rides, "CamFollower rides", source)
        self.lash = require(lash, "length", "CamFollower lash", source).value
        if self.lash < 0:
            raise CamError(f"a follower's lash is 0 or more, got {value_text(lash)}", source=source)
        self.face = None if face is None else require(face, "length", "CamFollower face", source).value
        if (spring is None) != (installed is None):
            raise CamError("CamFollower spring= and installed= go together: the spring, and its length with the "
                           "follower on the base circle", source=source)
        if spring is not None and not isinstance(spring, CompressionSpring):
            raise CamError(f"CamFollower spring is a mech.CompressionSpring, got {value_text(spring)}", source=source)
        self.spring = spring
        self.installed = None if installed is None else require(installed, "length", "CamFollower installed",
                                                                source).value
        if spring is not None and self.installed > spring.free.value:
            raise CamError(f"the spring's installed length {self.installed:g}mm is over its free length "
                           f"{spring.free}: it would rattle", source=source)
        self.mass = None if mass is None else require(mass, "mass", "CamFollower mass", source).value
        self.angle = 0.0  # where it stands round the shaft (deg, in the drive's plane): its CamDrive sets it

    def __repr__(self) -> str:
        return f"CamFollower({short_name(self.part)} on lobe {self.lobe})"

    @property
    def moving(self) -> tuple:
        return carrying(self.part, self.carried)


class CamDrive(Exported, Settles):
    """`CamDrive(shaft, followers, *, axis, origin=(0, 0, 0), range=None, at=None, carried=(), rides=(),
    name="cams")`: the module docstring. `carried` parts turn with the shaft (its pulley); `rides` (its bearing caps,
    the head's bores) are never swept against it."""

    tie_unit = "deg"  # W2: what its coordinate is in, for `mech.tie`

    port_name = "cams"
    nests = True

    def __init__(self, shaft, followers, *, axis, origin=(0, 0, 0), range=None, at=None, carried=(), rides=(),
                 name: str = "cams"):
        source = caller_source()
        if not isinstance(shaft, (Camshaft, Cam)):
            raise CamError(f"CamDrive turns a mech.Camshaft or mech.Cam child, got {value_text(shaft)}", source=source)
        followers = list(followers) if isinstance(followers, (list, tuple)) else None
        if not followers or not all(isinstance(f, CamFollower) for f in followers):
            raise CamError("CamDrive followers is a list of mech.CamFollower(part, lobe, along=)", source=source)
        lobes = shaft.lobes
        self.part, self.shaft, self.lobes, self.followers, self.source, self.name = shaft, shaft, lobes, \
            tuple(followers), source, name
        self.u, self.v, self.n = axis_frame(axis, source)
        self.axis_value = axis
        if not isinstance(origin, (tuple, list)) or len(origin) != 3:
            raise CamError(f"CamDrive origin is (x, y, z), a point on the cam's axis in the assembly's axes, got "
                           f"{value_text(origin)}", source=source)
        self.origin = tuple((require(c, "length", "CamDrive origin", source).value if isinstance(c, Quantity)
                             else float(c)) for c in origin)
        for f in self.followers:
            if f.lobe >= len(lobes):
                raise CamError(f"{f!r}: the shaft has {len(lobes)} lobes (0 to {len(lobes) - 1})", source=f.source)
            if abs(dot(f.vector, self.n)) > 1e-9:
                raise CamError(f"{f!r} lifts along {f.vector}, not square to the cam's axis {self.n}: a follower "
                               f"lifts radially, square to the shaft", source=f.source)
            lobe = lobes[f.lobe]
            if f.lash >= lobe.curve.lift_max.value:
                raise CamError(f"{f!r}: its lash {f.lash:g}mm is the lobe's whole lift or more: it would never "
                               f"move", source=f.source)
            if lobe.roller is None and f.face is None:
                raise CamError(f"{f!r} rides a lobe for a flat follower: give its face diameter (face=)",
                               source=f.source)
            if lobe.roller is not None and f.face is not None:
                raise CamError(f"{f!r} rides a lobe for a {lobe.roller.value:g}mm roller (its roller=), not a flat "
                               f"face: leave face= out", source=f.source)
            f.angle = math.degrees(math.atan2(dot(f.vector, self.v), dot(f.vector, self.u)))
        self.reference = self.followers[0].angle
        if range is None:
            range = (0 * deg, 360 * deg)
        if not isinstance(range, (tuple, list)) or len(range) != 2:
            raise CamError(f"CamDrive range is (low, high), two angles of the shaft's own turn, got "
                           f"{value_text(range)}", source=source)
        self.lo, self.hi = (require(r, "angle", "CamDrive range", source).value for r in range)
        if not self.lo < self.hi:
            raise CamError(f"CamDrive range is (low, high) with low < high, got {value_text(range)}", source=source)
        self.at = self.lo if at is None else require(at, "angle", "CamDrive at", source).value
        self.at_value = at
        if not self.lo - 1e-9 <= self.at <= self.hi + 1e-9:
            raise CamError(f"CamDrive at {self.at:g}deg lies outside its range {self.lo:g} to {self.hi:g}deg",
                           source=source)
        self.carried = expand(carried, "CamDrive carried", source)
        self.rides = expand(rides, "CamDrive rides", source)
        self.ties, self.tie = [], None  # W2: the ties it drives, and the one it follows (`mech.tie`)
        self._frame = making("CamDrive", "shaft and followers", (shaft, *(f.part for f in self.followers)),
                             lambda m: CamError(m, source=source))

    def __repr__(self) -> str:
        return f"CamDrive({self.name}: {len(self.followers)} followers, {self.lo:g} to {self.hi:g}deg)"

    # --- the motion ----------------------------------------------------------------------------------------------

    def _angle(self, angle) -> float:
        """The drive's own θ (deg): `angle` (a number of degrees, or an angle), default `at`."""
        if angle is None:
            return self.at
        return require(angle, "angle", "CamDrive angle", caller_source()).value if isinstance(angle, Quantity) \
            else float(angle)

    def _follower(self, follower) -> CamFollower:
        if isinstance(follower, int) and not isinstance(follower, bool) and 0 <= follower < len(self.followers):
            return self.followers[follower]
        found = next((f for f in self.followers if f is follower or f.part is follower), None)
        if found is None:
            raise CamError(f"CamDrive {self.name} has no follower {value_text(follower)}", source=caller_source())
        return found

    def lobe_angle(self, follower, angle=None) -> float:
        """The lift-curve angle (deg from the nose) follower `follower` (its number, part or CamFollower) sees with the
        shaft at its own turn `angle` (θ, default `at`; tied, `cams.tie.value(c)` at the driver's c)."""
        f = self._follower(follower)
        return self.lobes[f.lobe].nose_angle(self._angle(angle), f.angle - self.reference)

    def lift(self, follower, angle=None) -> float:
        """The lobe's lift (mm) under follower `follower` with the shaft at θ `angle` (default `at`)."""
        f = self._follower(follower)
        return self.lobes[f.lobe].curve.lift(self.lobe_angle(f, angle))

    def travel(self, follower, angle=None) -> float:
        """How far follower `follower` stands lifted from its seat (mm) with the shaft at θ `angle`: lift - lash, never
        under 0 (a valve's lift)."""
        f = self._follower(follower)
        return max(self.lift(f, angle) - f.lash, 0.0)

    def _reach(self, f, c: float) -> float:
        """Where follower f's own origin stands from the axis (mm) with the shaft at θ c: the base circle, out by the
        lift or the lash, whichever is more (`Lobe.reach`, which a sub-assembly holding the follower reads too)."""
        return self.lobes[f.lobe].reach(c, lash=f.lash, turned=f.angle - self.reference)

    def _centre(self, f) -> tuple:
        """The point on the axis level with follower f's lobe's middle (assembly axes, mm)."""
        lobe = self.lobes[f.lobe]
        z = lobe.z.value + lobe.width.value / 2
        return tuple(o + z * n for o, n in zip(self.origin, self.n))

    @property
    def frame(self):
        """The assembly whose build() makes it (relations spec §5.5): its shaft and followers are parts at any depth
        below it, and its axis and lines are in its axes."""
        return self._frame

    def _stood(self, f) -> tuple:
        """`(point, axis)`: where follower `f`'s own origin stands at `at` (assembly axes, mm) and the axis its own +z
        lies on (toward the cam: a name where one fits)."""
        r, c = self._reach(f, self.at), self._centre(f)
        point = tuple(a + r * d for a, d in zip(c, f.vector))
        back = tuple(-d for d in f.vector)
        named = next((k for k, v in AXIS_NAMES.items() if math.dist(v, back) < 1e-12), None)
        return point, named if named is not None else back

    def place(self) -> None:
        """Place the shaft turned to its build angle (`.at(origin, turn=, axis=)`, its own x on the first follower's
        line at turn 0 of the lift curve) and each follower where it stands on its lobe (`.at(point, axis=)`, its own
        +z toward the cam), in the assembly's build(). A shaft or follower inside a sub-assembly is placed by that
        sub-assembly's build(), where the drive stands it (checked when the drive is first used: `linkage-pose`):
        `place()` refuses a drive with one."""
        inside = nested(self.frame, (self.shaft, *(f.part for f in self.followers)))
        if inside:
            raise CamError(f"CamDrive {self.name}: place() places a shaft and followers that are {self.frame.path}'s "
                           f"own children, and {inside[0].path} is inside {holder_child(self.frame, inside[0]).path}: "
                           f"place it in {type(inside[0].owner).__name__}.build() where the drive stands it, and this "
                           f"assembly's own with .at() in its build()", source=caller_source())
        o = self.origin
        stood(self)  # W2: a tie that would move the build pose after this is refused
        turn = self.at + self.reference
        self.shaft.at(o[0] * mm, o[1] * mm, o[2] * mm, turn=turn * deg, axis=self.axis_value)
        for f in self.followers:
            (x, y, z), axis = self._stood(f)
            f.part.at(x * mm, y * mm, z * mm, axis=axis)

    @cached_property
    def _placed(self) -> bool:
        """True once its shaft and each follower inside a sub-assembly of its frame are checked to stand where
        `place()` would stand them (`placed.check`, `linkage-pose`), when the motion is first used (`moves`), as
        `Linkage._placed`."""
        frame = self.frame
        if nested(frame, (self.shaft,)):
            turn = math.radians(self.at + self.reference)
            check_placed(self, self.shaft, frame_at(self.origin, self.u, self.v, self.n, turn), "shaft", self.source)
        for f in self.followers:
            if nested(frame, (f.part,)):
                point, axis = self._stood(f)
                check_placed(self, f.part, frame_at(point, *axis_frame(axis), 0.0), "follower", f.source)
        return True

    @property
    def turning(self) -> tuple:
        """The shaft and what turns with it (and rides on them)."""
        return carrying(self.shaft, self.carried)

    @property
    def moving(self) -> tuple:
        return (*self.turning, *(p for f in self.followers for p in f.moving))

    def ported_parts(self) -> tuple:
        """`Exported.ported_parts`: what it moves, and what it runs in (its `rides`, its followers'), each as the child
        of its frame holding it (a follower in the head, the head's guides and cam caps: the head), at any depth (#53,
        relations spec §5.5)."""
        rides = (*self.rides, *(p for f in self.followers for p in f.rides))
        return tuple(dict.fromkeys(holder_child(self.frame, p) or p for p in (*self.moving, *rides)))

    def moves(self, angle: float) -> tuple:
        """`((part, Planar), ...)`: the shaft turned and every follower shifted from where they are built to θ `angle`
        (deg)."""
        frame = self.frame
        if not still_making(frame):
            self._placed  # read once: the nested shaft and followers checked
        turn = Planar(round(angle - self.at, 12) + 0.0, (0.0, 0.0, 0.0), self.origin, self.n,
                      frame=frame)
        out = [(p, turn) for p in self.turning]
        for f in self.followers:
            d = self._reach(f, angle) - self._reach(f, self.at)
            shift = tuple(round(d * c, 12) + 0.0 for c in f.vector)
            out += [(p, Planar(0.0, shift, self.origin, self.n, frame=frame)) for p in f.moving]
        return tuple(out)

    def settled(self, off) -> tuple:
        """`Settles`: with its shaft off (`off(self.shaft)`), each lifted follower's train back on its seat, its
        travel at the build angle undone along its line, as its spring pushes it once no lobe holds it lifted (a
        valve shut once its camshaft is out: its collets then come out with its spring pressed, GitHub #73)."""
        if not off(self.shaft):
            return ()
        frame, out = self.frame, []
        for f in self.followers:
            back = self.travel(f)
            if back <= 0.0:
                continue
            shift = tuple(round(-back * c, 12) + 0.0 for c in f.vector)
            out += [(p, Planar(0.0, shift, self.origin, self.n, frame=frame)) for p in f.moving]
        return tuple(out)

    def label(self, angle: float) -> str:
        return f"{self.name} at {angle:g}deg"

    def to(self, angle) -> Moved:
        """The shaft and followers at θ `angle`, for `reach(..., at=)`; tied, with the whole family (`Mech`)."""
        source = caller_source()
        a = require(angle, "angle", "CamDrive.to angle", source).value
        if not self.lo - 1e-9 <= a <= self.hi + 1e-9:
            raise CamError(f"CamDrive.to {a:g}deg lies outside its range {self.lo:g} to {self.hi:g}deg", source=source)
        own = Moved(self.label(a), self.moves(a), (self,))
        return family_to(self, a, own, lambda m: CamError(f"CamDrive.to: {m}", source=source))  # W2: with its ties

    @property
    def span(self) -> Quantity:
        return Quantity(self.hi - self.lo, "angle")

    def follower_rate(self, f) -> float:
        """Follower f's fastest travel (mm per degree of θ), with a margin: the lift curve's sampled."""
        curve = self.lobes[f.lobe].curve
        return max(abs(curve.velocity(t)) for t in curve.samples()) * RATE_MARGIN

    def kinematics(self):
        """The drive as an `aicad.mechanism.MotionKind`: `CamKind` (tied, `Mech` closes over its family)."""
        read(self)  # W2: a tie made after this is refused (`mech.tie`)
        return CamKind(self)

    def drive_ratio(self) -> float:
        """θ per unit of the free coordinate it is tied down from (`ratio` composed through its ties; 1 untied): the
        cam's speed is the driver's times it. Refused where that coordinate is no turn (a slide's mm)."""
        top, r, _ = root(self)
        if top.tie_unit != "deg":
            raise CamError(f"CamDrive {self.name} is tied to {top!r}, which moves in {top.tie_unit}: its checks take a "
                           f"turning speed, so tie it to a turning motion", source=caller_source())
        return r

    # --- the checks ----------------------------------------------------------------------------------------------

    def checks(self, speed, *, margin: float = 1.2, allowable=None, E=210000 * MPa, poisson: float = 0.3,
               bind=0.5 * mm, edge=1 * mm, max_accel=None, pressure=30 * deg, name: str | None = None):
        """Each follower train's checks at `speed`, the free coordinate's it is tied down from (the crank's), its own
        untied (the module docstring): `margin` the spring's over the force
        the train's deceleration asks; `allowable` the contact pressure (default `CONTACT`'s 1200MPa), `E` and
        `poisson` both bodies'; `bind` the least gap between coils at full lift; `edge` the least of a flat face left
        beyond the contact's run; `max_accel` (an acceleration, or None: reported) the follower's limit; `pressure` a
        roller's greatest pressure angle. Mass is read from the model (inside checks()) unless the follower gives
        `mass=`."""
        source = caller_source()
        ratio = abs(self.drive_ratio())
        w = ratio * cam_speed(speed)
        if isinstance(margin, bool) or not isinstance(margin, (int, float)) or not margin >= 1:
            raise CamError(f"checks margin is a number, 1 or more, got {value_text(margin)}", source=source)
        allow = 1200.0 if allowable is None else require(allowable, "stress", "checks allowable", source).value
        e = require(E, "stress", "checks E", source).value
        estar = e / (2 * (1 - poisson ** 2))
        gap = require(bind, "length", "checks bind", source).value
        rim = require(edge, "length", "checks edge", source).value
        limit = None if max_accel is None else require(max_accel, "acceleration", "checks max_accel", source).value
        most = require(pressure, "angle", "checks pressure", source).value
        label = name or self.name
        groups: list = []
        for f in self.followers:
            m = f.mass if f.mass is not None else mass(f.part, *f.carried).value
            if f.spring is not None and f.mass is None:
                m += _spring_mass(f.spring) / 3
            key = (self.lobes[f.lobe].curve, self.lobes[f.lobe].roller, f.face, f.spring, f.installed, f.lash,
                   self.lobes[f.lobe].width, round(m, 6))
            got = next((g for g in groups if g[0] == key), None)
            if got is None:
                groups.append((key, f, m, [short_name(f.part)]))
            else:
                got[3].append(short_name(f.part))
        rpm = w / 6.0
        for _, f, m, names in groups:
            yield from self._follower_checks(f, m, f"{label} {', '.join(names)}", w, rpm, ratio, margin, allow, estar,
                                             gap, rim, limit, most, source)

    def _touch(self, f) -> list:
        """`[(θ, lift, velocity, acceleration)]` over follower f's lobe's event where it bears on the lobe (past its
        lash), at the lift curve's samples."""
        curve = self.lobes[f.lobe].curve
        return [(t, s, v, a) for t in curve.samples() for s, v, a, _ in (curve.state(t),) if s > f.lash]

    def spring_force(self, follower, lift: float) -> float:
        """Follower `follower`'s spring force (N) with its lobe's lift at `lift` (mm): rate x (free - installed +
        travel), the travel lift - lash (never under 0)."""
        f = self._follower(follower)
        if f.spring is None:
            raise CamError(f"{f!r} has no spring: give spring= and installed= (the spring that holds it on the "
                           f"lobe)", source=caller_source())
        sp = f.spring
        return sp.rate.value * (sp.free.value - f.installed + max(lift - f.lash, 0.0))

    def hold(self, follower, speed, mass) -> tuple:
        """`(ratio, spring N, needed N, θ deg, lift mm)`: where follower `follower`'s spring holds its train (`mass`,
        a mass) on the lobe with the least to spare at `speed` (the free coordinate's, as `checks`), the spring's
        force over the train's mass times its deceleration there; ratio inf where nothing decelerates it (at rest)."""
        source = caller_source()
        f = self._follower(follower)
        kg = require(mass, "mass", "CamDrive.hold mass", source).value / 1000.0
        w = abs(self.drive_ratio()) * cam_speed(speed)
        need = [(self.spring_force(f, s), kg * -a * w * w / 1000.0, t, s) for t, s, v, a in self._touch(f)
                if a < 0 and w > 0]
        if not need:
            return math.inf, 0.0, 0.0, 0.0, 0.0
        fs, fi, t, s = min(need, key=lambda x: x[0] / x[1])
        return fs / fi, fs, fi, t, s

    def _follower_checks(self, f, m, label, w, rpm, r, margin, allow, estar, gap, rim, limit, most, source):
        lobe = self.lobes[f.lobe]
        curve = lobe.curve
        touch = self._touch(f)  # the follower on the lobe
        acc = [(a * w * w / 1000.0, t) for t, s, v, a in touch]
        hi, lo = max(acc), min(acc)
        speed_text = f"the cam at {rpm:.0f}rpm"
        ok = limit is None or max(abs(hi[0]), abs(lo[0])) * 1000.0 <= limit + 1e-9
        yield check_of(f"{label}: follower acceleration", ok,
                       measured=f"+{hi[0]:.0f}m/s2 at {hi[1]:.1f}deg, {lo[0]:.0f}m/s2 at {lo[1]:.1f}deg",
                       expected=(f"within {limit / 1000:.0f}m/s2" if limit is not None else "reported") +
                       f" ({speed_text})", fix="a longer duration or a lower lift (the acceleration goes as lift / "
                       "duration² and the speed²)")
        spring = f.spring
        if spring is None:
            raise CamError(f"checks: {f!r} has no spring: give spring= and installed= (the spring that holds it on "
                           f"the lobe)", source=source)
        kg = m / 1000.0

        def force(s):  # the spring (N) at lift s
            return self.spring_force(f, s)

        ratio, fs, fi, t, s = self.hold(f, rpm / r * RPM, m * GRAM)
        if fi > 0:
            drive = rpm / r * math.sqrt(ratio / margin)
            at = f"{drive:.0f}rpm" + ("" if r == 1 else f" of the drive (the cam's {drive * r:.0f}rpm)")
            yield check_of(f"{label}: no float", ratio >= margin - 1e-9, measured=f"{ratio:.2f}x",
                           expected=f">= {margin:g}x the force the follower train's deceleration asks ({speed_text})",
                           fix=f"it holds the lobe to the cam at {at}: a stiffer spring or more preload "
                               f"(a shorter installed length), a lighter train, or a gentler nose (a longer duration)",
                           note=f"the spring's {fs:.0f}N at {s - f.lash:.2f}mm travel against {fi:.0f}N ({m:.1f}g at "
                                f"{-fi / kg:.0f}m/s2) at {t:.1f}deg; the train's mass "
                                + ("as given" if f.mass is not None else f"from the model and a third of the spring's "
                                   f"({SPRING_MASS.title})"))
        top = curve.lift_max.value - f.lash
        length = f.installed - top
        yield check_of(f"{label}: coil bind", length >= spring.solid.value + gap - 1e-9,
                       measured=f"{length:.2f}mm at full lift ({top:.2f}mm)",
                       expected=f">= {spring.solid.value + gap:.2f}mm (solid {spring.solid.value:.2f} + {gap:g})",
                       fix="a longer installed length, a spring with fewer or thinner coils, or a lower lift")
        roller = None if lobe.roller is None else lobe.roller.value
        width = lobe.width.value
        for region, pick in (("nose", lambda a: a < 0), ("flanks", lambda a: a >= 0)):
            worst = (0.0, 0.0, 0.0)
            for t, s, v, a in touch:
                if not pick(a):
                    continue
                r_cam = curve.radius_of_curvature(t) if roller is None else pitch_radius(curve, roller, t) - roller
                inv = (0.0 if not math.isfinite(r_cam) else 1.0 / r_cam) + (0.0 if roller is None else 1.0 / roller)
                if inv <= 0:
                    continue
                for omega in (0.0, w):  # at rest and at speed
                    fc = force(s) + kg * a * omega * omega / 1000.0
                    if fc > 0:
                        p = math.sqrt(fc * estar * inv / (math.pi * width))
                        worst = max(worst, (p, t, fc))
            p, t, fc = worst
            if p > 0:
                yield check_of(f"{label}: contact stress, {region}", p <= allow + 1e-9, measured=f"{p:.0f}MPa",
                               expected=f"<= {allow:.0f}MPa" + (f" ({CONTACT.title}, typical)"
                                                                if allow == 1200.0 else ""),
                               fix="a wider lobe, a larger nose radius (a longer duration or a larger base circle), "
                                   "a lighter spring, or a harder pair",
                               note=f"{fc:.0f}N at {t:.1f}deg from the nose, at rest or {speed_text}; {HERTZ.title}")
        if roller is None:
            run = max(abs(v) for _, _, v, _ in touch) * RAD
            half = f.face / 2
            yield check_of(f"{label}: follower face", run <= half - rim + 1e-9, measured=f"{run:.2f}mm",
                           expected=f"<= {half - rim:.2f}mm (the face's radius {half:g} less {rim:g})",
                           fix="a wider follower face, or a gentler flank (a longer duration, a lower lift)",
                           note="the contact runs across the face as far as the lift's velocity (mm/rad), max |p'|")
        else:
            angle = max((pressure_angle(curve, roller, t), t) for t, *_ in touch)
            yield check_of(f"{label}: pressure angle", angle[0] <= most + 1e-9, measured=f"{angle[0]:.1f}deg at "
                           f"{angle[1]:.1f}deg", expected=f"<= {most:g}deg", fix="a larger base circle or a longer "
                           "duration (a radial roller follower jams past about 30deg)")


def _spring_mass(spring: CompressionSpring) -> float:
    """The spring's mass (g): its wire's volume over its total coils."""
    d, D = spring.d.value, spring.D.value
    return WIRE_DENSITY[spring.material] * math.pi * d * d / 4 * math.pi * D * spring.total


class CamKind(_Kind):
    """A `CamDrive`: one coordinate, the shaft's own turn θ (deg); the shaft one body, each follower another,
    dependent on it. Tied to another motion, it is swept with its family (`sweep_build.tied`)."""

    word = "cam"
    posed = True

    def coordinates(self) -> tuple:
        d = self.motion
        return (Coordinate(d.name, d.lo, d.hi, d.at, "deg", CAM_STEPS),)

    def _groups(self) -> tuple:
        d = self.motion
        return (_leaves(d.turning), *(_leaves(f.moving) for f in d.followers))

    def bodies(self) -> tuple:
        shaft, *followers = self._groups()
        return (Body(shaft, 0), *(Body(g, 0, True) for g in followers))

    def moves(self, values) -> Moved:
        d, (c,) = self.motion, values
        return Moved(d.label(round(c, 6)), d.moves(c), (d,))

    def _plane(self) -> tuple:
        d = self.motion
        return d.origin, d.n, d.frame

    def rates(self) -> tuple:
        d = self.motion
        plane = self._plane()
        return (Rate(1.0, 0.0, plane=plane),
                *(Rate(0.0, d.follower_rate(f), plane=plane) for f in d.followers))

    def touching(self) -> tuple:
        """The shaft and what it runs in (its `rides`); each follower and the shaft, and what it runs in."""
        d = self.motion
        shaft = _leaves(d.turning)
        out = [(s, r) for s in shaft for r in _leaves(d.rides)]
        for f in d.followers:
            units = _leaves(f.moving)
            out += [(u, s) for u in units for s in shaft] + [(u, r) for u in units for r in _leaves(f.rides)]
        return tuple(out)

    def check_args(self, given: dict, source) -> None:
        _refuse(given, (*ALL, "allow"), "turns of a cam drive takes no {what}: it sweeps its whole range (CamDrive "
                "range=, or its tied family's), mech.turns_ok(self, cams)", source)

    sections = ("links", "moving_still", "also", "belts")
    names_also = False
    empty = "turns: a cam drive with nothing to sweep its parts against"

    def declared(self) -> tuple:
        return tuple(self.motion.moving)

    def groups(self) -> tuple:
        return self._groups()

    def check_parts(self, assembly, others, source) -> None:
        d = self.motion
        _children(assembly, tuple(d.moving), "cam", source, motion=d)

    def terms(self) -> dict:
        return {"fix": CAM_FIX}

    tied_fix = TIED_FIX

    def sweep(self, assembly, *, others=(), steps=None, over=None, also=None, allow=None, name=None, source=None):
        if is_tied((self, *others)):  # W2: its tied family (a crank and every drive tied to it), one sweep
            return tied(assembly, (self, *others), steps=steps, over=over, also=also, allow=allow, name=name,
                        source=source)
        if others:  # in a list with slides, swings and linkages (W2, #52.2)
            return mixed(assembly, (self, *others), steps=steps, also=also, name=name, source=source)
        return build(assembly, (self,), steps=steps, also=also, name=name, source=source)
