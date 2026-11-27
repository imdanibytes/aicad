"""A cam's lift curve (the engine, 2026-11-22): the follower's lift against the cam's turn, as a value.

`LiftCurve(base, lift, duration, *, at=0*mm, ramp=None, closing=1.0, positive=0.25, onset=0.3)`:

- `base` the base circle's radius, `lift` the most the follower rises (at the nose, the ramps' height included);
- `duration` the cam's turn (cam degrees, not crank) over which the lift is at least `at`: `at=0*mm` (the default)
  seat to seat, the ramps' feet; `at=1*mm` or `at=0.05*mm` as valve makers state it;
- `ramp=(height, length)` a constant-velocity ramp each side (the lash taken up at its velocity, height/length), or
  None;
- `closing` the closing flank's length over the opening one's (1: a symmetric lobe);
- `positive` each flank's share under positive acceleration, `onset` the share of the rest over which the negative
  acceleration builds to its constant (the nose's) value: the flank's shape.

**The law** (`LAW`): each flank is built from its acceleration, as Norton builds the SCCA family: a positive sin²
pulse over `positive` of it, then a negative region that rises by a sin² onset to a constant through the nose, the
two amplitudes solved so the flank leaves its ramp's top at the ramp's velocity and reaches the lift at the nose
with no velocity. Lift, velocity, acceleration and jerk are continuous over the whole event but at the ramps' feet,
where the velocity steps from 0 to the ramp's (the law allows it there: the lash is taken up at that speed; with no
ramp the curve is continuous to its jerk everywhere). The negative acceleration is long and low, not a mirror of the
positive pulse, so a flat follower's nose stays convex; an asymmetric lobe's closing flank takes its own positive
share so the two flanks meet at the nose with one acceleration. The flank lengths are solved so the duration at `at`
is the one stated.

Angles θ are the cam's turn in degrees from the nose (lift at 0, opening before, closing after), any value (taken
modulo 360); `lift(θ)` mm, `velocity(θ)` mm/deg, `acceleration(θ)` mm/deg², `jerk(θ)` mm/deg³: the cam designer's
units. `follower_acceleration(θ, speed)` is m/s² at a cam speed. A refused curve is `bad-cam` (`CamError`) at its
line, naming the fix.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.sources import Source
from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import AicadError, caller_source

LAW = Source("Norton, R. L., Cam Design and Manufacturing Handbook, 2nd ed. (Industrial Press, 2009), ch. 3 and 9",
             "a cam function built from acceleration segments (the SCCA family's way), boundary conditions at each "
             "segment's ends; the automotive valve cam's constant-velocity ramps that take up the lash", "typical",
             note="aicad's law in that manner, from memory of the book: a sin² positive pulse, a sin² onset to a "
                  "constant negative acceleration through the nose; jerk continuous over the flanks")
R2D = (180.0 / math.pi) ** 2  # mm/deg² -> mm/rad²
EVENT_MAX = 340.0  # cam deg: the most an event may take, leaving the base circle 20deg at least
SHARE = (0.02, 0.9)  # a flank's positive share is kept within this


class CamError(AicadError):
    """A cam, lift curve, camshaft or cam drive refused at its line, with the fix (`bad-cam`)."""

    code = "bad-cam"


def _deg(theta) -> float:
    if isinstance(theta, Quantity):
        return require(theta, "angle", "the cam angle", caller_source()).value
    if isinstance(theta, (int, float)) and not isinstance(theta, bool) and math.isfinite(theta):
        return float(theta)
    raise CamError(f"a cam angle is an angle (30*deg) or degrees as a number, got {value_text(theta)}",
                   source=caller_source())


class _Flank:
    """One flank from its ramp's top (x = 0, lift `hr`, velocity `vr`) to the nose (x = `beta` deg, lift `top`, no
    velocity): a sin² positive pulse over `f` of it (amplitude `a1`), then a sin² onset over `q` of the rest to a
    constant `-a2` through the nose (the module docstring). Lift, velocity, acceleration and jerk at x in mm and deg."""

    def __init__(self, hr: float, vr: float, top: float, beta: float, f: float, q: float):
        self.hr, self.vr, self.top, self.beta, self.f, self.q = hr, vr, top, beta, f, q
        b1, b2 = f * beta, (1 - f) * beta
        iv, is_ = 1 - q / 2, 0.5 - q / 2 + q * q / 4 - q * q / math.pi ** 2
        # vr + a1 b1/2 - a2 b2 iv = 0;  hr + vr beta + a1 (beta b1/2 - b1²/4) - a2 b2² is_ = top
        m00, m01, m10, m11 = b1 / 2, -b2 * iv, beta * b1 / 2 - b1 * b1 / 4, -is_ * b2 * b2
        r0, r1 = -vr, top - hr - vr * beta
        det = m00 * m11 - m01 * m10
        self.a1 = (r0 * m11 - m01 * r1) / det
        self.a2 = (m00 * r1 - r0 * m10) / det
        self.b1, self.b2, self.c = b1, b2, q * b2
        # the state at each segment's start
        self.v1 = vr + self.a1 * b1 / 2
        self.s1 = hr + vr * b1 + self.a1 / 2 * (b1 * b1 / 2)
        c = self.c
        self.v2 = self.v1 - self.a2 / 2 * c
        self.s2 = self.s1 + self.v1 * c - self.a2 / 2 * (c * c / 2 - 2 * (c / math.pi) ** 2)

    def state(self, x: float) -> tuple:
        """`(lift, velocity, acceleration, jerk)` at x (deg from the ramp's top)."""
        if x <= self.b1:
            k = 2 * math.pi / self.b1
            a1 = self.a1
            return (self.hr + self.vr * x + a1 / 2 * (x * x / 2 + (math.cos(k * x) - 1) / (k * k)),
                    self.vr + a1 / 2 * (x - math.sin(k * x) / k), a1 / 2 * (1 - math.cos(k * x)),
                    a1 / 2 * k * math.sin(k * x))
        x -= self.b1
        a2 = self.a2
        if x <= self.c:
            k = math.pi / self.c
            return (self.s1 + self.v1 * x - a2 / 2 * (x * x / 2 + (math.cos(k * x) - 1) / (k * k)),
                    self.v1 - a2 / 2 * (x - math.sin(k * x) / k), -a2 / 2 * (1 - math.cos(k * x)),
                    -a2 / 2 * k * math.sin(k * x))
        x -= self.c
        return self.s2 + self.v2 * x - a2 * x * x / 2, self.v2 - a2 * x, -a2, 0.0

    def at_lift(self, s: float) -> float:
        """Where (x, deg) the flank reaches lift `s` (between its ramp's top and the nose: it rises monotonically)."""
        lo, hi = 0.0, self.beta
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if self.state(mid)[0] < s else (lo, mid)
        return (lo + hi) / 2


def _closing_share(hr, vr, top, beta, q, a2) -> float | None:
    """The positive share of a closing flank `beta` long whose nose acceleration is `-a2` (the opening's), or None
    when no share within `SHARE` gives it (`a2` rises with the share)."""
    lo, hi = SHARE
    if not _Flank(hr, vr, top, beta, lo, q).a2 <= a2 <= _Flank(hr, vr, top, beta, hi, q).a2:
        return None
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _Flank(hr, vr, top, beta, mid, q).a2 < a2 else (lo, mid)
    return (lo + hi) / 2


@dataclass(frozen=True, init=False)
class LiftCurve:
    """A cam's lift against its turn (the module docstring): `base`, `lift`, `duration` at lift `at`, `ramp`,
    `closing`, `positive`, `onset`. `lift(θ)`, `velocity(θ)`, `acceleration(θ)`, `jerk(θ)` (mm, per cam degree, θ
    from the nose); `opening`, `closing_length` the flanks' lengths and `ramp_length` (deg), `event` seat to seat,
    `duration_at(s)` the turn at lift s or more, `radius_of_curvature(θ)` a flat follower's contact radius (mm),
    `peaks` the extreme velocity and accelerations."""

    kind: ClassVar[str] = "lift curve"  # a Part param type (a `Cam`'s), as catalog items are (`core.part` reads it)

    base: Quantity
    lift_max: Quantity
    duration: Quantity
    at: Quantity
    ramp: tuple
    closing: float
    positive: float
    onset: float

    def __init__(self, base, lift, duration, *, at=0 * mm, ramp=None, closing: float = 1.0, positive: float = 0.25,
                 onset: float = 0.3):
        source = caller_source()
        base = require(base, "length", "LiftCurve base", source)
        lift = require(lift, "length", "LiftCurve lift", source)
        duration = require(duration, "angle", "LiftCurve duration", source)
        at = require(at, "length", "LiftCurve at", source)
        if not base.value > 0 or not lift.value > 0:
            raise CamError(f"a lift curve's base circle and lift are over 0, got base {base} and lift {lift}",
                           source=source)
        if ramp is None:
            ramp = (0 * mm, Quantity(0.0, "angle"))
        if not isinstance(ramp, (tuple, list)) or len(ramp) != 2:
            raise CamError(f"LiftCurve ramp is (height, length), a lift and a cam angle (0.25*mm, 30*deg), or None, "
                           f"got {value_text(ramp)}", source=source)
        rh = require(ramp[0], "length", "LiftCurve ramp height", source)
        rl = require(ramp[1], "angle", "LiftCurve ramp length", source)
        if (rh.value > 0) != (rl.value > 0) or rh.value < 0 or rl.value < 0:
            raise CamError(f"a ramp has a height and a length both over 0 (0.25*mm, 30*deg), or ramp=None, got "
                           f"{rh} over {rl}", source=source)
        if rh.value >= 0.5 * lift.value:
            raise CamError(f"the ramp's height {rh} is half the lift {lift} or more: a ramp takes up the lash, a "
                           f"few tenths of a mm", source=source)
        if not 0 <= at.value < lift.value:
            raise CamError(f"LiftCurve at (the lift the duration is stated at) is 0 or more and under the lift "
                           f"{lift}, got {at}", source=source)
        for what, v, lo, hi in (("closing", closing, 0.25, 4.0), ("positive", positive, *SHARE),
                                ("onset", onset, 0.01, 1.0)):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
                raise CamError(f"LiftCurve {what} is a number from {lo:g} to {hi:g}, got {value_text(v)}",
                               source=source)
        for k, v in (("base", base), ("lift_max", lift), ("duration", duration), ("at", at), ("ramp", (rh, rl)),
                     ("closing", float(closing)), ("positive", float(positive)), ("onset", float(onset))):
            object.__setattr__(self, k, v)
        self._solve(source)

    # --- the solve ---------------------------------------------------------------------------------------------

    def _flanks(self, beta_o: float) -> tuple | None:
        """`(opening, closing)` flanks for an opening flank `beta_o` long, or None when the closing one cannot meet
        it at the nose (no positive share gives the opening's nose acceleration)."""
        hr, tr = self.ramp[0].value, self.ramp[1].value
        vr = hr / tr if tr > 0 else 0.0
        top, q = self.lift_max.value, self.onset
        beta_c = self.closing * beta_o
        if self.closing == 1.0:
            return _Flank(hr, vr, top, beta_o, self.positive, q), _Flank(hr, vr, top, beta_c, self.positive, q)
        # the longer flank keeps `positive`; the shorter one's share is solved to meet it at the nose with one
        # acceleration (a share moves the nose acceleration more one way than the other)
        if self.closing > 1.0:
            opening = _Flank(hr, vr, top, beta_o, self.positive, q)
            f = _closing_share(hr, vr, top, beta_c, q, opening.a2)
            return None if f is None else (opening, _Flank(hr, vr, top, beta_c, f, q))
        closing = _Flank(hr, vr, top, beta_c, self.positive, q)
        f = _closing_share(hr, vr, top, beta_o, q, closing.a2)
        return None if f is None else (_Flank(hr, vr, top, beta_o, f, q), closing)

    def _width(self, beta_o: float) -> float | None:
        """The turn (deg) at lift `at` or more for an opening flank `beta_o` long (None: no closing flank meets it)."""
        flanks = self._flanks(beta_o)
        if flanks is None:
            return None
        hr, tr, s = self.ramp[0].value, self.ramp[1].value, self.at.value
        o, c = flanks
        if s <= hr:  # on the ramps (seat to seat at 0)
            ramps = 2 * tr * (1 - s / hr) if hr > 0 else 0.0
            return ramps + o.beta + c.beta
        return (o.beta - o.at_lift(s)) + (c.beta - c.at_lift(s))

    def _solve(self, source) -> None:
        tr, d = self.ramp[1].value, self.duration.value
        k = 1 + self.closing
        hi = (EVENT_MAX - 2 * tr) / k  # the longest opening flank the event allows
        if hi > 0 and self._width(hi) is None:
            raise self._unmatched(source)
        if hi <= 0 or self._width(hi) < d:
            longest = None if hi <= 0 else self._width(hi)
            raise CamError(f"a duration of {d:g}deg at {self.at} does not fit a cam turn: seat to seat the event "
                           f"would pass {EVENT_MAX:g}deg (the longest it may be at {self.at}: "
                           f"{0 if longest is None else longest:.1f}deg; durations are cam degrees, half the crank's "
                           f"on a four-stroke)", source=source)
        lo = 1e-3
        if (self._width(lo) or 0.0) > d:
            raise CamError(f"a duration of {d:g}deg at {self.at} is shorter than the ramps alone give: shorten the "
                           f"ramps (ramp=) or state the duration at a higher lift (at=)", source=source)
        for _ in range(80):
            mid = (lo + hi) / 2
            w = self._width(mid)
            lo, hi = (mid, hi) if w is not None and w < d else (lo, mid)
        beta_o = (lo + hi) / 2
        flanks = self._flanks(beta_o)
        if flanks is None:
            raise self._unmatched(source)
        o, c = flanks
        for name, fl in (("opening", o), ("closing", c)):
            if not (fl.a1 > 0 and fl.a2 > 0):
                raise CamError(f"the {name} flank cannot rise from its ramp to the lift with this law: the ramp's "
                               f"velocity {fl.vr:.4f}mm/deg is too fast for its {fl.beta:.1f}deg; a gentler ramp "
                               f"(lower or longer), a longer duration or a lower lift", source=source)
        object.__setattr__(self, "_o", o)
        object.__setattr__(self, "_c", c)

    def _unmatched(self, source) -> CamError:
        return CamError(f"the closing flank ({self.closing:g} of the opening's length) cannot meet the opening one "
                        f"at the nose with one acceleration: bring closing= nearer 1, or change positive=",
                        source=source)

    # --- the curve ---------------------------------------------------------------------------------------------

    @property
    def opening(self) -> float:
        """The opening flank's length (deg, ramp's top to the nose)."""
        return self._o.beta

    @property
    def closing_length(self) -> float:
        """The closing flank's length (deg, the nose to the ramp's top)."""
        return self._c.beta

    @property
    def ramp_length(self) -> float:
        return self.ramp[1].value

    @property
    def ramp_height(self) -> float:
        return self.ramp[0].value

    @property
    def event(self) -> float:
        """Seat to seat (deg): both ramps and both flanks."""
        return 2 * self.ramp_length + self.opening + self.closing_length

    @property
    def start(self) -> float:
        """Where the event starts (deg from the nose, negative): the opening ramp's foot."""
        return -(self.opening + self.ramp_length)

    @property
    def end(self) -> float:
        """Where the event ends (deg from the nose): the closing ramp's foot."""
        return self.closing_length + self.ramp_length

    def state(self, theta) -> tuple:
        """`(lift mm, velocity mm/deg, acceleration mm/deg², jerk mm/deg³)` at cam angle θ from the nose."""
        x = (_deg(theta) - self.start) % 360.0 + self.start  # one turn from the event's start (it may pass 180)
        bo, bc, tr, hr = self.opening, self.closing_length, self.ramp_length, self.ramp_height
        if -bo <= x <= 0:
            return self._o.state(x + bo)
        if 0 < x <= bc:
            s, v, a, j = self._c.state(bc - x)
            return s, -v, a, -j
        vr = hr / tr if tr > 0 else 0.0
        if tr > 0 and -bo - tr <= x < -bo:
            return hr * (x + bo + tr) / tr, vr, 0.0, 0.0
        if tr > 0 and bc < x <= bc + tr:
            return hr * (bc + tr - x) / tr, -vr, 0.0, 0.0
        return 0.0, 0.0, 0.0, 0.0

    def lift(self, theta) -> float:
        """The lift (mm) at cam angle θ (deg from the nose)."""
        return self.state(theta)[0]

    def velocity(self, theta) -> float:
        """dlift/dθ (mm per cam degree)."""
        return self.state(theta)[1]

    def acceleration(self, theta) -> float:
        """d²lift/dθ² (mm per cam degree²)."""
        return self.state(theta)[2]

    def jerk(self, theta) -> float:
        """d³lift/dθ³ (mm per cam degree³)."""
        return self.state(theta)[3]

    def follower_acceleration(self, theta, speed) -> float:
        """The follower's acceleration (m/s²) at cam angle θ with the cam turning at `speed` (an angular speed, the
        cam's own: half the crank's on a four-stroke)."""
        w = cam_speed(speed)
        return self.acceleration(theta) * w * w / 1000.0

    def duration_at(self, s) -> float:
        """The cam's turn (deg) over which the lift is `s` (a length, or mm) or more."""
        v = s.value if isinstance(s, Quantity) else float(s)
        hr, tr = self.ramp_height, self.ramp_length
        if v <= 0:
            return self.event
        if v >= self.lift_max.value:
            return 0.0
        if v <= hr:
            return 2 * tr * (1 - v / hr) + self.opening + self.closing_length
        return (self.opening - self._o.at_lift(v)) + (self.closing_length - self._c.at_lift(v))

    def radius_of_curvature(self, theta) -> float:
        """A flat follower's contact radius on the cam (mm) at cam angle θ: base + lift + d²lift/dψ² (ψ in rad); a
        flank under 0 is concave, which a flat follower cannot follow."""
        s, _, a, _ = self.state(theta)
        return self.base.value + s + a * R2D

    def samples(self, step: float = 0.25) -> tuple:
        """The cam angles (deg from the nose) over the event at `step` or finer, both ends and the nose among them."""
        lo, hi = self.start, self.end
        n = max(8, math.ceil((hi - lo) / step))
        return tuple(lo + (hi - lo) * k / n for k in range(n + 1))

    @property
    def peaks(self) -> dict:
        """The extreme velocity (mm/deg) and accelerations (mm/deg², the positive and the negative) over the event."""
        o, c = self._o, self._c
        return {"velocity": max(o.v1, c.v1), "positive": max(o.a1, c.a1), "negative": -o.a2}

    @property
    def min_radius(self) -> tuple:
        """`(radius mm, θ deg)`: a flat follower's least contact radius over the event (`radius_of_curvature`)."""
        cached = self.__dict__.get("_min_radius")
        if cached is None:
            cached = min((self.radius_of_curvature(t), t) for t in self.samples(0.1))
            object.__setattr__(self, "_min_radius", cached)
        return cached

    def __str__(self) -> str:
        ramp = (f", ramps {self.ramp_height:g}mm over {self.ramp_length:g}deg" if self.ramp_length > 0 else "")
        return (f"lift {self.lift_max.value:g}mm on a {self.base.value:g}mm base circle, {self.duration.value:g}deg at "
                f"{self.at.value:g}mm{ramp}")


def cam_speed(speed) -> float:
    """An angular speed as cam degrees per second."""
    return require(speed, "angular speed", "the cam's speed", caller_source()).value * 6.0
