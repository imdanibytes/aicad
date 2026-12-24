"""A rotating link and a part that rides on it (G2b spec §4): `Swing`, a part turned about an axis over a range (a
servo's horn), and `Follower`, a part lifted by a swing and falling back under gravity (a pen's sleeve on the horn).
One more motion for `turns`, as `Slide` is. Pure Python.

    lift = mech.Swing(self.horn, about=self.servo.shaft, range=(-25 * deg, 5 * deg), at=-25 * deg)
    pen = mech.Follower(self.sleeve, along="+z", rides_on=lift, carried=[self.pen])
    yield mech.turns_ok(self, [lift, pen])            # the horn over its range, the sleeve solved at each angle
    yield mech.lifts_ok(self.servo, pen)              # half the stall against the pen's weight on the horn's arm
    yield reach(self.tabs, at=lift.to(5 * deg))     # with the horn up"""
import math

from aicad.checks import Moved, Rotate, short_name
from aicad.core.part import Part, Port
from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.slide import AXES, carrying, expand
from aicad.mechanism.moving import Exported
from aicad.kits.mech.spec import GearError
from aicad.kits.mech.tie_state import family_to, read, stood


class Swing(Exported):
    """`mech.Swing(part, about, range, *, at=None, carried=(), rides=())` (G2b spec §4): `part` (a direct child)
    turns about `about` (a frame or datum port of a direct child: its origin and n, right-handed) over `range` (low,
    high angles), built at `at` (default low); `carried` parts turn with it; `rides` are never swept against them.
    `range=None` (W2): a part turned at a ratio of another motion, its range and build angle its tie's
    (`mech.tie(swing, to=self.cycle, ratio=8 / 9)`); untied, it is refused where it is first used.
    `turns(self, swing)` proves the range; `swing.to(angle)` is the swing elsewhere, for `reach(..., at=)`."""

    tie_unit = "deg"  # W2: what its coordinate is in, for `mech.tie`

    port_name = "swing"

    def __init__(self, part, about, range, *, at=None, carried=(), rides=()):
        source = caller_source()
        if not isinstance(part, Part):
            raise GearError(f"Swing takes a child part (self.horn), got {value_text(part)}", source=source)
        if not isinstance(about, Port) or about.kind not in ("frame", "datum"):
            feature = _feature_port_fix(about)
            if feature is not None:
                raise GearError(f"Swing about takes a port, {feature} (a frame or datum port on the axis: its origin "
                                f"on it, n along it)", source=source)
            raise GearError(f"Swing about is a frame or datum port on its axis (self.servo.shaft: its origin on the "
                            f"axis, n along it), got {value_text(about)}", source=source)
        if range is None:  # W2: a swing turned at a ratio of another motion takes its range from its tie
            self.lo = self.hi = None
            position = None if at is None else require(at, "angle", "Swing at", source).value
        else:
            if not isinstance(range, (tuple, list)) or len(range) != 2:
                raise GearError(f"Swing range is (low, high), two angles (or None for a swing tied to another motion: "
                                f"mech.tie(swing, to=...)), got {value_text(range)}", source=source)
            lo, hi = (require(r, "angle", "Swing range", source).value for r in range)
            if not lo < hi:
                raise GearError(f"Swing range is (low, high) with low < high, got {value_text(range)}", source=source)
            self.lo, self.hi = lo, hi
            position = lo if at is None else require(at, "angle", "Swing at", source).value
            if not lo - 1e-9 <= position <= hi + 1e-9:
                raise GearError(f"Swing at {position:g}deg lies outside its range {lo:g} to {hi:g}deg", source=source)
        self.part, self.about, self.at = part, about, position
        self.at_value = at  # W1: the value given (a parameter's own), so a pose is named as its -o override
        self.ties, self.tie = [], None  # W2: the ties it drives, and the one it follows (`mech.tie`)
        self.carried = expand(carried, "Swing carried", source)
        self.rides = expand(rides, "Swing rides", source)
        stood(self)  # W2: its part stands at `at` as built: a tie must build it there (`mech.tie`)

    def __repr__(self) -> str:
        if self.lo is None:
            return f"Swing({short_name(self.part)}, range=None)"
        return f"Swing({short_name(self.part)}, {self.lo:g} to {self.hi:g}deg)"

    def ranged(self, what: str, source) -> None:
        """Refuse (`bad-gear`) a swing of range=None that no tie has given a range: it has none to move over."""
        if self.lo is None:
            raise GearError(self.unranged(what), source=source)

    def unranged(self, what: str) -> str:
        """`ranged`'s refusal of `what` (a swing of range=None no tie has given a range), for its own error or a tied
        motion's (`tie_state.family_to`)."""
        return (f"{what}: the Swing of {short_name(self.part)} has range=None, which is for a swing tied to another "
                f"motion (mech.tie(swing, to=driver, ratio=)): tie it, or give it its range (range=(low, high))")

    @property
    def moving(self) -> tuple:
        return carrying(self.part, self.carried)

    def ports_read(self) -> tuple:
        """Its axis, `about` (the `unused-port` lint counts it used)."""
        return (self.about,)

    def kinematics(self):
        """The swing as an `aicad.mechanism.MotionKind` (`kits.mech.kinds.SwingKind`): its coordinates, bodies and
        poses, and its `turns` sweep."""
        # lazily: kinds imports mech.checks, which imports this module
        from aicad.kits.mech.kinds import SwingKind

        self.ranged(f"{short_name(self.part)}'s swing", caller_source())
        read(self)  # W2: a tie made after this is refused (`mech.tie`)
        return SwingKind(self)

    @property
    def span(self) -> Quantity:
        self.ranged("Swing.span", caller_source())
        return Quantity(self.hi - self.lo, "angle")

    def rotate(self, angle: float) -> Rotate:
        """The motion from where the part is built to `angle` (deg)."""
        return Rotate(self.about, round(angle - self.at, 12) + 0.0)

    def label(self, angle: float) -> str:
        return f"{short_name(self.part)} at {angle:g}deg"

    def to(self, angle) -> Moved:
        """The swing's part and carried parts at `angle`, for `reach(..., at=)`."""
        source = caller_source()
        a = require(angle, "angle", "Swing.to angle", source).value
        self.ranged("Swing.to", source)
        if not self.lo - 1e-9 <= a <= self.hi + 1e-9:
            raise GearError(f"Swing.to {a:g}deg lies outside its range {self.lo:g} to {self.hi:g}deg", source=source)
        move = self.rotate(a)
        own = Moved(self.label(a), tuple((m, move) for m in self.moving), (self,))  # A1: held to its export
        return family_to(self, a, own, lambda m: GearError(f"Swing.to: {m}", source=source))  # W2: with its ties


def _feature_port_fix(about) -> str | None:
    """For a Datum feature passed where a port goes (`about=self.link1.elbow_axis`), `got the Datum
    feature link1.elbow_axis: pass its port link1.elbow`, or how to declare one when it has none; else None."""
    from aicad.core.datums import Datum

    owner = getattr(about, "_owner", None)
    if not isinstance(about, Datum) or owner is None or about._name is None:
        return None
    where = short_name(owner)
    got = f"got the Datum feature {where}.{about._name}"
    port = next((name for name, p in owner._ports.items() if getattr(p, "ref", None) is about), None)
    if port is not None:
        return f"{got}: pass its port {where}.{port}"
    name = next((about._name.removesuffix(end) for end in ("_axis", "_frame", "_datum")
                 if about._name.endswith(end) and about._name != end), f"{about._name}_port")
    return (f"{got}: declare a port on it, self.port(\"{name}\", self.{about._name}) in {type(owner).__name__}, and "
            f"pass {where}.{name}")


class Follower(Exported):
    """`mech.Follower(part, along, rides_on, *, carried=(), stop=None)` (G2b spec §4): `part` (a direct child) moves
    on the line `along` (`"+z"` ... or a direction, in the assembly's axes): it rises along it, whichever way points up
    in the built root (gravity is its -z; a line square to gravity is refused when checked), when what it rides on
    pushes it, and falls back under gravity to `stop` (a length along `along` from where it is built; default 0: it
    rests where built, a pen on the paper). `rides_on` is the `Swing` (or its part) that lifts it; `carried` parts move with it. At each angle of a
    `turns(self, [swing, follower])` the kernel finds its lowest position clear of the swing's part; it is never swept
    against that part (it touches it by design), and its travel is in the pass message."""

    port_name = "follower"

    def __init__(self, part, along, rides_on, *, carried=(), stop=None):
        source = caller_source()
        if not isinstance(part, Part):
            raise GearError(f"Follower takes a child part (self.sleeve), got {value_text(part)}", source=source)
        if isinstance(along, str) and along in AXES:
            vector = AXES[along]
        elif (isinstance(along, (tuple, list)) and len(along) == 3
              and all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in along) and any(along)):
            n = math.sqrt(sum(c * c for c in along))
            vector = tuple(c / n for c in along)
        else:
            raise GearError(f"Follower along is '+x', '-x', '+y', '-y', '+z', '-z' or a direction (x, y, z), got "
                            f"{value_text(along)}", source=source)
        if isinstance(rides_on, Swing):
            swing, base = rides_on, rides_on.part
        elif isinstance(rides_on, Part):
            swing, base = None, rides_on
        else:
            raise GearError(f"Follower rides_on is the Swing (or its part) that lifts it, got {value_text(rides_on)}",
                            source=source)
        self.part, self.vector, self.swing, self.rides_on = part, vector, swing, base
        self.along, self.source = along, source
        self.carried = expand(carried, "Follower carried", source)
        self.stop = 0.0 if stop is None else require(stop, "length", "Follower stop", source).value

    def kinematics(self):
        """The follower as an `aicad.mechanism.MotionKind` (`kits.mech.kinds.FollowerKind`): its coordinates, bodies and
        poses, and its `turns` sweep."""
        # lazily: kinds imports mech.checks, which imports this module
        from aicad.kits.mech.kinds import FollowerKind

        return FollowerKind(self)

    def __repr__(self) -> str:
        return f"Follower({short_name(self.part)} on {short_name(self.rides_on)})"

    @property
    def moving(self) -> tuple:
        return carrying(self.part, self.carried)
