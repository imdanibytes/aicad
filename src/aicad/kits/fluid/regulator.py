"""A pressure-reducing valve's force balance (fluids round two, 2026-10-28): the set point against the inlet, the
stem diameter that balances it, the lift a flow takes, the droop and the dead band. Pure Python: never imports OCP or
aicad.kernel.

The topology is the hose regulator's (the flow passes through the moving element): a sensing area (a piston's
gland or a diaphragm) with the outlet pressure on it closes the valve against a spring; the element's stem seals on
a rim or poppet against the seat on the seat line `seat_d`, and the stem passes a seal of diameter `stem_d` into the
inlet. Then, on the element:

    opening = F_spring(L) + p_in (pi/4)(stem_d^2 - seat_d^2)        the inlet on the annulus between the two seals
    closing = p_out (A_sense - (pi/4) seat_d^2)                     the outlet on the sensing area, less the seat's

so p_out = (F_spring + p_in A_in) / A_close: the set point drifts with the inlet by A_in / A_close a bar, and a stem
sealed on the seat line's own diameter (`balancing_d`) cancels it (`BALANCE`)."""
import math
from dataclasses import dataclass

from aicad.cards._core import Source
from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.fluid.diaphragm import DiaphragmSpec
from aicad.kits.fluid.flow import Line
from aicad.kits.fluid.pressure import CD, WATER
from aicad.kits.fluid.seals import Gland, SealError
from aicad.kits.mech.spec import check_of

BALANCE = Source("a direct-acting pressure-reducing valve's force balance", "spring and inlet on the stem's annulus "
                 "open, the outlet on the sensing area less the seat closes; balanced when the stem's seal and the "
                 "seat line share a diameter", "typical",
                 note="statics of the moving element (the regulator makers' design notes, from memory); the seat's "
                      "flow by the orifice equation, Cd 0.62, on the curtain pi d lift")
_FLOW = "L3 M0 T-1 A0"


@dataclass(frozen=True)
class Regulator:
    """A regulator's force balance (the module). `sensing`: a `Gland` (a piston: its `seal_d`), a diaphragm
    (`fluid.diaphragm`: its effective area at its travel) or an area. `seat_d` the seat line, `stem_d` the stem's
    seal into the inlet, `spring` an `mech.CompressionSpring` at `shut` long when the valve is shut, lengthening by
    the lift (`spring_shortens=True`: shortening). A diaphragm's `travel` is its plate's travel from mid when shut,
    and the lift moves it `lift_dir` (+1: along its +z). `glands` the sliding seals whose friction makes the dead
    band (a gland, at the outlet's pressure, or `(gland, "inlet")`); `upstream`, `between`, `downstream` the `Line`s
    the flow passes before the seat, from the seat to the sensing chamber, and after the sensing chamber."""

    sensing: object
    seat_d: float
    stem_d: float
    spring: object
    shut: float
    spring_shortens: bool = False
    travel: float = 0.0
    lift_dir: float = 1.0
    glands: tuple = ()
    upstream: Line | None = None
    downstream: Line | None = None
    between: Line | None = None

    @property
    def seat_area(self) -> float:
        return math.pi / 4 * self.seat_d ** 2

    @property
    def inlet_area(self) -> float:
        """A_in (mm²): the inlet's opening area on the stem (negative: it closes)."""
        return math.pi / 4 * (self.stem_d ** 2 - self.seat_d ** 2)

    def sense_area(self, lift: float = 0.0) -> float:
        """A_sense (mm²) at `lift` mm."""
        s = self.sensing
        if isinstance(s, Gland):
            return math.pi / 4 * s.seal_d.value ** 2
        if isinstance(s, DiaphragmSpec):
            return s.effective_area(self.travel + self.lift_dir * lift).value
        return s

    def close_area(self, lift: float = 0.0) -> float:
        """A_close (mm²): the sensing area less the seat's."""
        return self.sense_area(lift) - self.seat_area

    def spring_force(self, lift: float = 0.0) -> float:
        length = self.shut - lift if self.spring_shortens else self.shut + lift
        return self.spring.force(length * mm).value

    def _p_out(self, p_in: float, lift: float = 0.0) -> float:
        return (self.spring_force(lift) + p_in * self.inlet_area) / self.close_area(lift)

    def set_point(self, p_in, lift=0 * mm) -> Quantity:
        """The outlet pressure (a stress) that holds the element at `lift` with `p_in` at the seat: at lift 0, the
        pressure it shuts at."""
        source = caller_source()
        p = require(p_in, "stress", "Regulator.set_point p_in", source).value
        x = require(lift, "length", "Regulator.set_point lift", source).value
        return Quantity(self._p_out(p, x), "stress")

    @property
    def drift_rate(self) -> float:
        """d p_out / d p_in: A_in / A_close (a share; negative: the set point falls as the inlet rises)."""
        return self.inlet_area / self.close_area()

    @property
    def balancing_d(self) -> Quantity:
        """The stem seal's diameter that cancels the inlet's force: the seat line's."""
        return self.seat_d * mm

    def stems_for(self, drift: float, span: float) -> tuple[float, float]:
        """The stem diameters (mm) that keep the set point within `drift` (MPa) over an inlet `span` (MPa): seat_d^2
        +- (4/pi) drift A_close / span, square-rooted."""
        room = 4 / math.pi * drift * self.close_area() / span
        return math.sqrt(max(self.seat_d ** 2 - room, 0.0)), math.sqrt(self.seat_d ** 2 + room)

    def band(self, p_in: float, p_out: float) -> float:
        """The dead band (MPa, full width): the sliding seals' friction (each at its side's pressure) over the closing
        area, either way: the outlet must fall that far to open the valve, rise that far to shut it."""
        f = sum(g.friction(Quantity(p_in if side == "inlet" else p_out, "stress")).value for g, side in self.glands)
        return 2 * f / self.close_area()

    def curtain(self, lift: float, p_in: float, up: float = 0.0, flow: float = 0.0) -> float:
        """The flow (mm³/s) the seat's curtain (pi seat_d lift, an orifice) passes at `lift` mm with `p_in` at the
        inlet, `up` lost before the seat and the outlet balancing the element: 0 where the drop across it is none.
        The seat's downstream side is the sensing chamber's pressure plus the `between` line's drop at `flow`."""
        p_out = self._p_out(p_in - up, lift)
        dp = p_in - up - p_out - (self.between._drop(flow) if self.between is not None else 0.0)
        return CD * math.pi * self.seat_d * lift * math.sqrt(2 * dp * 1e6 / WATER) if dp > 0 and lift > 0 else 0.0

    def lift_for(self, flow: float, p_in: float) -> tuple[float, float]:
        """(lift mm, outlet MPa at the sensing chamber) for `flow` mm³/s with `p_in` at the inlet: the lift whose
        curtain passes it (bisected up to a lift of the seat's diameter; inf when even that does not)."""
        up = self.upstream._drop(flow) if self.upstream is not None else 0.0
        lo, hi = 0.0, self.seat_d
        if self.curtain(hi, p_in, up, flow) < flow:
            return math.inf, self._p_out(p_in - up, hi)
        for _ in range(80):
            mid = (lo + hi) / 2
            if self.curtain(mid, p_in, up, flow) < flow:
                lo = mid
            else:
                hi = mid
        return hi, self._p_out(p_in - up, hi)

    def checks(self, *, inlet, target, drift=None, flow=None, droop=None, band=None, stop=None,
               name: str = "regulator"):
        """The regulation: the set point at both ends of the `inlet` (lo, hi) range within `target` (lo, hi); its
        drift across the inlet range at most `drift` (else the fix names the stem diameters that hold it and the
        balancing one); at `flow`, the lift within `stop` and the outlet's droop (the set point less the pressure at
        the downstream line's end) at most `droop`; the glands' dead band at most `band` (full width)."""
        source = caller_source()
        p_lo, p_hi = (require(p, "stress", "Regulator.checks inlet", source).value for p in _pair(inlet, "inlet",
                                                                                                   source))
        t_lo, t_hi = (require(p, "stress", "Regulator.checks target", source).value for p in _pair(target, "target",
                                                                                                    source))
        shut = {p: self._p_out(p) for p in (p_lo, p_hi)}
        for p, out in shut.items():
            yield check_of(f"{name}: set point at {p * 10:g}bar in", t_lo - 1e-9 <= out <= t_hi + 1e-9,
                           measured=f"{out * 10:.2f}bar", expected=f"{t_lo * 10:g} to {t_hi * 10:g}bar",
                           fix="a spring force nearer (target x closing area) at the shut length",
                           note=f"(spring {self.spring_force():.1f}N + p_in x {self.inlet_area:.1f}mm²) / "
                                f"{self.close_area():.1f}mm² ({BALANCE.title}, typical)")
        if drift is not None:
            limit = require(drift, "stress", "Regulator.checks drift", source).value
            moved = shut[p_hi] - shut[p_lo]
            d0, d1 = self.stems_for(limit, p_hi - p_lo)
            yield check_of(f"{name}: set point drift over {p_lo * 10:g} to {p_hi * 10:g}bar in",
                           abs(moved) <= limit + 1e-9, measured=f"{moved * 10:+.3f}bar",
                           expected=f"within ±{limit * 10:g}bar",
                           fix=f"seal the stem on Ø{d0:.2f} to Ø{d1:.2f}mm (Ø{self.seat_d:g}, the seat line's, "
                               f"balances it)",
                           note=f"stem Ø{self.stem_d:g} against the seat line Ø{self.seat_d:g}: the inlet acts on "
                                f"{self.inlet_area:+.1f}mm², {self.drift_rate:+.1%} of the inlet's change")
        if flow is not None:
            q = flow.value if isinstance(flow, Quantity) and flow.dim == _FLOW else None
            if q is None:
                raise SealError(f"Regulator.checks flow is a volume a second, 15 * fluid.lpm, got "
                                f"{value_text(flow)}", source=source)
            lift, p_out = self.lift_for(q, p_lo)
            if stop is not None:
                most = require(stop, "length", "Regulator.checks stop", source).value
                yield check_of(f"{name}: lift for {q * 60 / 1e6:g} L/min at {p_lo * 10:g}bar", lift <= most,
                               measured=f"{lift:.2f}mm", expected=f"<= {most:g}mm",
                               fix="a larger seat or a lower set point",
                               note=f"the seat's curtain pi x Ø{self.seat_d:g} x lift, Cd {CD:g}")
            if droop is not None:
                most = require(droop, "stress", "Regulator.checks droop", source).value
                down = self.downstream._drop(q) if self.downstream is not None else 0.0
                fall = shut[p_lo] - p_out + down
                rows = (f"; the outlet line drops {down * 10:.3f}bar" if self.downstream is not None else "")
                yield check_of(f"{name}: droop at {q * 60 / 1e6:g} L/min", fall <= most + 1e-9,
                               measured=f"{fall * 10:.3f}bar", expected=f"<= {most * 10:g}bar",
                               fix="a softer spring, a larger sensing area or a larger outlet bore",
                               note=f"the set point falls {(shut[p_lo] - p_out) * 10:.3f}bar at {lift:.2f}mm lift "
                                    f"(the spring and the sensing area over the lift){rows}")
        if band is not None:
            most = require(band, "stress", "Regulator.checks band", source).value
            width = self.band(p_lo, shut[p_lo])
            yield check_of(f"{name}: dead band", width <= most + 1e-9, measured=f"±{width * 5:.2f}bar",
                           expected=f"±{most * 5:g}bar or less",
                           fix="thinner sections or an X-ring on the sliding seals, or a diaphragm",
                           note="the sliding seals' friction over the closing area" + (
                               "" if self.glands else ": no sliding seal (a diaphragm), none"))


def _pair(value, what: str, source) -> tuple:
    if not (isinstance(value, (tuple, list)) and len(value) == 2):
        raise SealError(f"Regulator.checks {what} is (lo, hi), got {value_text(value)}", source=source)
    return tuple(value)


def regulator(sensing, *, seat_d, stem_d, spring, shut, spring_shortens: bool = False, travel=0 * mm,
              lift_dir: int = 1, glands=(), upstream=None, downstream=None, between=None) -> Regulator:
    """A regulator's force balance (the module): `fluid.regulator(HEAD, seat_d=12*mm, stem_d=12*mm, spring=SPRING,
    shut=24*mm, glands=[HEAD, ROD])`."""
    source = caller_source()
    if not (isinstance(sensing, (Gland, DiaphragmSpec)) or (isinstance(sensing, Quantity) and sensing.dim == "area")):
        raise SealError(f"a regulator senses on a fluid.Gland, a fluid.diaphragm(...) or an area, got "
                        f"{value_text(sensing)}", source=source)
    if not hasattr(spring, "force"):
        raise SealError(f"a regulator's spring is a mech.CompressionSpring, got {value_text(spring)}", source=source)
    seat = require(seat_d, "length", "regulator seat_d", source).value
    stem = require(stem_d, "length", "regulator stem_d", source).value
    length = require(shut, "length", "regulator shut", source).value
    t = require(travel, "length", "regulator travel", source).value
    if not (seat > 0 and stem > 0):
        raise SealError("a regulator's seat and stem diameters are more than 0mm", source=source)
    sliding = []
    for g in glands:
        gland, side = (g, "outlet") if isinstance(g, Gland) else tuple(g) if isinstance(g, (tuple, list)) else (g, None)
        if not isinstance(gland, Gland) or side not in ("inlet", "outlet"):
            raise SealError(f'a regulator\'s glands are fluid.Glands (at the outlet\'s pressure) or (gland, "inlet"), '
                            f"got {value_text(g)}", source=source)
        sliding.append((gland, side))
    for line, what in ((upstream, "upstream"), (downstream, "downstream"), (between, "between")):
        if line is not None and not isinstance(line, Line):
            raise SealError(f"a regulator's {what} is a fluid.Line, got {value_text(line)}", source=source)
    if lift_dir not in (1, -1):
        raise SealError(f"a regulator's lift_dir is 1 or -1, got {value_text(lift_dir)}", source=source)
    area = sensing.value if isinstance(sensing, Quantity) else None
    reg = Regulator(area if area is not None else sensing, seat, stem, spring, length, bool(spring_shortens), t,
                    float(lift_dir), tuple(sliding), upstream, downstream, between)
    if not reg.close_area() > 0:
        raise SealError(f"the sensing area ({reg.sense_area():.0f}mm²) must exceed the seat's "
                        f"({reg.seat_area:.0f}mm²)", source=source)
    return reg
