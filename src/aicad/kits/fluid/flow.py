"""Pressure drops along a path (fluids round two, 2026-10-28): a `Line` of elements a flow passes in turn, each
element's drop at a flow summed. Water at 20°C by default. Pure Python: never imports OCP or aicad.kernel.

    LINE = fluid.Line(fluid.holes(6, 3 * mm, 4 * mm, name="seat ports"),   # six Ø3 holes, 4mm long, in parallel
                      fluid.pipe(8 * mm, 38 * mm, name="piston tube"),     # Darcy-Weisbach, Swamee-Jain f
                      fluid.fitting(1.0, 14 * mm, name="into the outlet chamber"),   # a sudden expansion, K 1
                      fluid.orifice(7 * mm, name="nipple"))                # Cd 0.62
    LINE.drop(15 * fluid.lpm)          # the summed drop, a stress
    LINE.rows(15 * fluid.lpm)          # each element's (name, drop, velocity, Reynolds number)
    LINE.flow_at(0.3 * fluid.bar)      # the flow a drop drives
    yield from LINE.checks(15 * fluid.lpm, most=0.3 * fluid.bar)

The elements: `pipe(d, length, roughness=)` (a straight bore, f from 64/Re laminar, Swamee-Jain turbulent, the two
blended over Re 2000 to 4000), `holes(n, d, length)` (n equal bores in parallel, each an entry, a pipe and an exit),
`orifice(d or area, cd=)` (Q = Cd A sqrt(2 dp / rho)), `fitting(k, d)` (K v^2 rho / 2: a bend 0.3 to 1.1, a sudden
expansion about 1, a sharp entry 0.5; the handbooks' typical K)."""
import math
from dataclasses import dataclass

from aicad.cards import Source
from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source
from aicad.kits.fluid.pressure import CD, FLOW, WATER, flow_value
from aicad.kits.fluid.seals import SealError, not_negative
from aicad.checks import check_of

NU = 1.0  # mm²/s: water's kinematic viscosity at 20°C (1.0e-6 m²/s)
ROUGHNESS = 0.0015  # mm: drawn brass or copper tube's absolute roughness
ENTRY, EXIT = 0.5, 1.0  # K of a sharp-edged entry and of an exit into a large chamber
DARCY = Source("Darcy-Weisbach with Swamee-Jain's friction factor", "dp = f (L/d) rho v^2 / 2; f = 64/Re (laminar, Re "
               "under 2000), 0.25 / log10(e/3.7d + 5.74/Re^0.9)^2 (turbulent, over 4000), blended between; minor losses "
               "K rho v^2 / 2 (entry 0.5, exit 1, a bend 0.3 to 1.1)", "typical",
               note="from memory (the textbook forms: White, Fluid Mechanics); water 1.0mm²/s at 20°C, drawn tube "
                    "0.0015mm rough")


def _velocity_head(v: float) -> float:
    """rho v^2 / 2 in MPa for `v` in mm/s."""
    return WATER * v * v / 2 / 1e6


def friction_factor(re: float, rel: float) -> float:
    """Darcy's friction factor at Reynolds number `re` and relative roughness e/d `rel` (`DARCY`)."""
    if re <= 0:
        return 0.0
    laminar = 64 / re
    if re < 2000:
        return laminar
    turbulent = 0.25 / math.log10(rel / 3.7 + 5.74 / re ** 0.9) ** 2
    if re > 4000:
        return turbulent
    t = (re - 2000) / 2000
    return laminar * (1 - t) + turbulent * t


@dataclass(frozen=True)
class Element:
    """One element of a `Line`: `kind` ("pipe", "holes", "orifice", "fitting"), its bore `d` (mm), `length` (mm),
    `count` bores in parallel, `k` (a fitting's loss), `cd` (an orifice's), `name`."""

    kind: str
    d: float
    length: float = 0.0
    count: int = 1
    k: float = 0.0
    cd: float = CD
    roughness: float = ROUGHNESS
    name: str = ""

    @property
    def area(self) -> float:
        """One bore's area, mm²."""
        return math.pi / 4 * self.d * self.d

    def drop(self, q: float) -> tuple[float, float, float]:
        """(drop MPa, velocity mm/s, Reynolds number) at flow `q` mm³/s through the element."""
        v = q / self.count / self.area
        re = v * self.d / NU
        head = _velocity_head(v)
        if self.kind == "orifice":
            return _velocity_head(v / self.cd), v, re
        if self.kind == "fitting":
            return self.k * head, v, re
        f = friction_factor(re, self.roughness / self.d)
        k = f * self.length / self.d + (ENTRY + EXIT if self.kind == "holes" else 0.0)
        return k * head, v, re

    def __str__(self) -> str:
        if self.name:
            return self.name
        if self.kind == "holes":
            return f"{self.count} x Ø{self.d:g} holes {self.length:g}mm long"
        if self.kind == "pipe":
            return f"Ø{self.d:g} bore {self.length:g}mm long"
        if self.kind == "orifice":
            return f"Ø{self.d:g} orifice"
        return f"fitting K {self.k:g} on Ø{self.d:g}"


def _bore(d, what: str, source) -> float:
    d = require(d, "length", what, source).value
    if not d > 0:
        raise SealError(f"{what} is more than 0mm, got {d:g}mm", source=source)
    return d


def pipe(d, length, *, roughness=None, name: str = "") -> Element:
    """A straight bore `d` across, `length` long (`DARCY`)."""
    source = caller_source()
    e = ROUGHNESS if roughness is None else not_negative(roughness, "length", "pipe roughness", source)
    bore = _bore(d, "pipe d", source)
    if not e < bore / 2:
        raise SealError(f"pipe roughness is under the bore's radius, {bore / 2:g}mm, got {roughness}", source=source)
    return Element("pipe", bore, _bore(length, "pipe length", source), roughness=e, name=name)


def holes(n: int, d, length, *, name: str = "") -> Element:
    """`n` equal bores `d` across and `length` long in parallel, the flow shared: each a sharp entry, a pipe and an
    exit."""
    source = caller_source()
    if not (isinstance(n, int) and not isinstance(n, bool) and n >= 1):
        raise SealError(f"holes n is a count, 1 or more, got {value_text(n)}", source=source)
    return Element("holes", _bore(d, "holes d", source), _bore(length, "holes length", source), count=n, name=name)


def orifice(size, *, cd: float = CD, name: str = "") -> Element:
    """A sharp-edged orifice: `size` its diameter (a length) or its area; `cd` the discharge coefficient."""
    source = caller_source()
    if isinstance(size, Quantity) and size.dim == "area":
        if not size.value > 0:
            raise SealError(f"orifice area is more than 0, got {size}", source=source)
        d = math.sqrt(4 * size.value / math.pi)
    else:
        d = _bore(size, "orifice size", source)
    if not (isinstance(cd, (int, float)) and 0 < cd <= 1):
        raise SealError(f"orifice cd is over 0 and at most 1, got {value_text(cd)}", source=source)
    return Element("orifice", d, cd=float(cd), name=name)


def fitting(k: float, d, *, name: str = "") -> Element:
    """A minor loss `k` (velocity heads) at bore `d`: a bend, an expansion into a chamber, a valve's port."""
    source = caller_source()
    if not (isinstance(k, (int, float)) and not isinstance(k, bool) and k >= 0):
        raise SealError(f"fitting k is a number of velocity heads, 0 or more, got {value_text(k)}", source=source)
    return Element("fitting", _bore(d, "fitting d", source), k=float(k), name=name)


class Line:
    """Elements a flow passes in turn (the module): `drop(flow)` their drops summed, `rows(flow)` each one's,
    `flow_at(dp)` the flow a drop drives, `checks(flow, most=)`."""

    def __init__(self, *elements: Element, name: str = "line"):
        source = caller_source()
        if not elements:
            raise SealError("a Line takes at least one element: fluid.pipe, holes, orifice or fitting", source=source)
        for e in elements:
            if not isinstance(e, Element):
                raise SealError(f"a Line's elements are fluid.pipe, holes, orifice or fitting, got {value_text(e)}",
                                source=source)
        self.elements, self.name = tuple(elements), name

    def __add__(self, other: "Line") -> "Line":
        return Line(*self.elements, *other.elements, name=f"{self.name} + {other.name}")

    def _drop(self, q: float) -> float:
        return sum(e.drop(q)[0] for e in self.elements)

    def drop(self, flow) -> Quantity:
        """The summed pressure drop at `flow` (a volume a second)."""
        return Quantity(self._drop(flow_value(flow, "Line.drop flow", caller_source())), "stress")

    def rows(self, flow) -> list:
        """[(element's name, drop in bar, velocity m/s, Reynolds number)] at `flow`."""
        q = flow_value(flow, "Line.rows flow", caller_source())
        return [(str(e), dp * 10, v / 1000, re) for e in self.elements for dp, v, re in (e.drop(q),)]

    def flow_at(self, dp) -> Quantity:
        """The flow (mm³/s) the drop `dp` drives through the line (the drop rises with the flow: bisection). Refused
        where no element resists the flow: nothing holds it back."""
        source = caller_source()
        p = not_negative(dp, "stress", "Line.flow_at dp", source)
        if p == 0:
            return Quantity(0.0, FLOW)
        hi = 1.0
        while self._drop(hi) < p and hi < 1e12:
            hi *= 2
        if self._drop(hi) < p:
            raise SealError(f"{self.name}: nothing in it resists the flow, so {p * 10:g}bar drives no one flow through "
                            f"it: add the bore, orifice or fitting (K over 0) that does", source=source)
        lo = 0.0
        for _ in range(100):
            mid = (lo + hi) / 2
            if self._drop(mid) < p:
                lo = mid
            else:
                hi = mid
        return Quantity((lo + hi) / 2, FLOW)

    def checks(self, flow, *, most, name: str | None = None):
        """The line's summed drop at `flow` at most `most` (a stress), each element's share in the note."""
        source = caller_source()
        q = flow_value(flow, "Line.checks flow", source)
        limit = not_negative(most, "stress", "Line.checks most", source)
        total = self._drop(q)
        rows = self.rows(flow)
        worst = max(rows, key=lambda r: r[1])
        detail = "; ".join(f"{n} {dp:.3f}bar ({v:.1f}m/s, Re {re:.0f})" for n, dp, v, re in rows)
        yield check_of(f"{name or self.name}: pressure drop at {q * 60 / 1e6:g} L/min", total <= limit + 1e-12,
                       measured=f"{total * 10:.3f}bar", expected=f"<= {limit * 10:g}bar",
                       fix=f"a larger bore where it drops most ({worst[0]}, {worst[1]:.3f}bar)",
                       note=f"{detail} ({DARCY.title}, typical)")
